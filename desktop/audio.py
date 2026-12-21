"""Bounded PCM capture, with cancellation checked between microphone buffers."""
import app_access
import math
import struct
import time
from collections import deque
from contextlib import ExitStack


def rms(data):
    samples = struct.unpack("<" + "h" * (len(data) // 2), data)
    return math.sqrt(sum(sample * sample for sample in samples) / max(1, len(samples)))


def _open_input(stack, microphone, device, control):
    # Some Windows inputs require their native rate. SpeechRecognition can
    # swallow the stream-open error and return a source with no stream.
    for rate in (16000, None):
        control.check()
        if rate is None and not app_access.allowed("microphone"):
            raise PermissionError(app_access.denial("microphone"))
        try:
            mic = microphone(device_index=device, sample_rate=rate, chunk_size=512)
            if rate is None:
                mic.CHUNK = round(mic.SAMPLE_RATE * 0.032)
            source = mic.__enter__()
        except PermissionError:
            raise
        except AssertionError as exc:
            raise OSError("Selected microphone unavailable") from exc
        except OSError:
            if rate is None:
                raise
            continue
        if source.stream is not None:
            stack.push(mic)
            return source
        # With a missing stream sr.Microphone has already terminated PyAudio.
        # Its __exit__ unconditionally calls stream.close().
    raise OSError("No usable microphone stream")


def capture(control, device=None, wait_seconds=15, phrase_seconds=25, pause_seconds=0.6, on_level=None,
            on_open=None, on_close=None):
    import speech_recognition as sr
    control.check()
    if not app_access.allowed("microphone"):
        raise PermissionError(app_access.denial("microphone"))
    # Construct/open only after explicit activation. The context closes on ALL exits.
    with ExitStack() as stack:
        if on_close:
            stack.callback(on_close)
        source = _open_input(stack, sr.Microphone, device, control)
        control.check()
        if on_open:
            on_open()
        started = time.monotonic()
        speech_started = None
        last_voice = started
        frames = []
        preroll = deque(maxlen=14)
        recent_levels = deque(maxlen=8)
        background = deque(maxlen=32)
        threshold = 65.0
        last_meter = 0.0
        next_permission_check = started + 0.5
        while True:
            control.check()
            chunk = source.stream.read(source.CHUNK)
            if not chunk:
                raise OSError("The microphone stopped providing audio. Check your input device.")
            now = time.monotonic()
            if now >= next_permission_check:
                if not app_access.allowed("microphone"):
                    raise PermissionError(app_access.denial("microphone"))
                next_permission_check = now + 0.5
            level = rms(chunk)
            if on_level and now - last_meter >= 0.05:
                on_level(min(1.0, math.sqrt(level / 4000.0)))
                last_meter = now
            recent_levels.append(level)
            peak = max(recent_levels)
            # Require variation, plus several buffers above the room noise for
            # quiet speech. A single soft click should not start a recording.
            voiced = (peak > threshold
                      and peak - min(recent_levels) > max(30, peak * 0.25)
                      and (peak > 250 or sum(v > threshold for v in recent_levels) >= 2))
            if speech_started is None:
                preroll.append(chunk)
                if voiced:
                    speech_started = last_voice = now
                    frames.extend(preroll)
                elif now - started >= wait_seconds:
                    return None
                else:
                    background.append(level)
                    if len(background) >= 8:
                        floor = sorted(background)[len(background) // 4]
                        threshold = max(65.0, min(1500.0, floor * 2.0))
            else:
                frames.append(chunk)
                if voiced:
                    last_voice = now
                if now - last_voice >= pause_seconds or now - speech_started >= phrase_seconds:
                    break
        control.check()

        class CapturedAudio(sr.AudioData):
            capture_truncated: bool

        audio = CapturedAudio(b"".join(frames), source.SAMPLE_RATE, source.SAMPLE_WIDTH)
        audio.capture_truncated = now - speech_started >= phrase_seconds and now - last_voice < pause_seconds
        return audio
