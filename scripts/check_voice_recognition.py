"""Offline Windows speech diagnostic. No microphone, playback or command execution."""
import json
import math
from pathlib import Path
import re
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter
import wave


def words(text: str | None) -> list[str]:
    """Ignore case, punctuation and spaces in thousands, preserving decimals and signs."""
    clean = re.sub(r"(?<=\d),(?=\d{3}\b)", "", (text or "").casefold().replace("’", "'"))
    return re.findall(r"-?\d+(?:\.\d+)?|[a-z]+(?:'[a-z]+)?|%", clean)


def ordered_digits(text):
    numbers = {"one": "1", "two": "2", "three": "3"}
    return "".join(numbers.get(w, w) for w in words(text)) == "123123"


def render(speaker, text, path):
    import win32com.client
    import numpy as np
    stream = win32com.client.Dispatch("SAPI.SpFileStream")
    stream.Open(str(path), 3, False)  # SSFMCreateForWrite
    try:
        speaker.AudioOutputStream = stream
        speaker.Speak(text, 16)  # SVSFIsNotXML
    finally:
        stream.Close()
    with wave.open(str(path), "rb") as wav:
        if wav.getnchannels() != 1 or wav.getsampwidth() != 2:
            raise ValueError("Expected mono 16-bit PCM from the Windows speech voice.")
        samples = np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
        return samples.astype(float), wav.getframerate()


def main():
    import numpy as np
    from speech_recognition import AudioData
    import win32com.client
    from config import config
    from scripts.score_voice_trial import english_prompts
    from voice.local_stt import load_model, transcribe

    speaker = win32com.client.Dispatch("SAPI.SpVoice")
    voices = speaker.GetVoices("Language=409")
    if not voices.Count:
        raise RuntimeError("Install a US English SAPI voice to run this diagnostic.")
    speaker.Voice = voices.Item(0)
    start = perf_counter()
    model = load_model(download=False)
    report = {"voice": speaker.Voice.GetDescription(), "model": config.WHISPER_MODEL,
              "load_ms": round((perf_counter() - start) * 1000)}
    with TemporaryDirectory() as folder:
        root = Path(folder)
        prompts = english_prompts()
        clips = [render(speaker, row[2], root / f"{i}.wav") for i, row in enumerate(prompts)]
        rng = np.random.default_rng(2107)
        for condition in ("clean", "white_noise_15db"):
            misses, uncertain, times = [], [], []
            for i, ((samples, rate), row) in enumerate(zip(clips, prompts, strict=True), 1):
                if condition != "clean":
                    sigma = np.sqrt(np.mean(samples ** 2)) / 10 ** (15 / 20)
                    samples = samples + rng.normal(0, sigma, len(samples))
                audio = AudioData(np.clip(samples, -32768, 32767).astype("<i2").tobytes(), rate, 2)
                quality = {}
                start = perf_counter()
                result = transcribe(model, audio, quality, language="en")
                times.append(round((perf_counter() - start) * 1000))
                if words(result) != words(row[2]):
                    misses.append(i)
                if quality["uncertain"]:
                    uncertain.append(i)
            report[condition] = dict(exact_words=len(clips)-len(misses), different=misses,
                                     uncertain=uncertain, first_ms=times[0], median_ms=median(times),
                                     p95_ms=sorted(times)[math.ceil(.95 * len(times))-1])
        digits = "one two three one two three"
        samples, rate = render(speaker, digits, root / "sequence.wav")
        sequence = AudioData(samples.astype("<i2").tobytes(), rate, 2)
        report["ordered_digits"] = []
        for _ in range(2):
            result = transcribe(model, sequence, language="en")
            report["ordered_digits"].append(ordered_digits(result))
        silence = AudioData(bytes(16000 * 2 * 2), 16000, 2)
        report["silence_empty"] = transcribe(model, silence, language="en") is None
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    main()
