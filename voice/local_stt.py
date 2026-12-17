"""Local CPU speech recognition, with explicit setup instead of surprise downloads."""
import io
from config import config


def load_model(download=False):
    from faster_whisper import WhisperModel
    return WhisperModel(
        config.WHISPER_MODEL or 'base', device='cpu', compute_type='int8',
        cpu_threads=4, download_root=str(config.DATA_DIR / 'models'),
        local_files_only=not download,
    )


def transcribe(model, audio_data, quality=None, *, language=None):
    audio = io.BytesIO(audio_data.get_wav_data(convert_rate=16000, convert_width=2))
    language = language or config.STT_LANGUAGE or None
    # Avoid biasing unrelated speech toward application names or command verbs.
    segments, info = model.transcribe(
        audio, language=language, beam_size=5, temperature=0.0,
        vad_filter=True, condition_on_previous_text=False,
    )
    segments = list(segments)
    if quality is not None:
        # Decoder diagnostics are heuristics, not calibrated confidence percentages.
        quality['uncertain'] = (not language and getattr(info, "language_probability", 1) < 0.45) or any(
            getattr(segment, 'avg_logprob', 0) < -0.85
            or getattr(segment, 'no_speech_prob', 0) > 0.6
            or getattr(segment, 'compression_ratio', 0) > 2.4
            for segment in segments)
    return ' '.join(segment.text.strip() for segment in segments).strip() or None
