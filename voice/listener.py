"""
Voice Listener (Speech-to-Text) supporting microphone capture,
energy threshold calibration, speech recognition with graceful fallback,
and confirmation parsing.
"""

import logging
import threading
import app_access
import time
import re
from typing import Optional, Callable, Protocol, cast

from config import config

logger = logging.getLogger("VoiceAgent.Listener")

APPROVE_TOKENS = {
    "yes", "yeah", "yep", "approve", "approved",
    "proceed", "confirm", "confirmed", "ok", "okay", "sure", "execute", "accept",
    "yea", "haan", "chalo", "allow"
}
APPROVE_PHRASES = {
    "go ahead", "do it", "kar do", "thik hai", "theek hai"
}

DENY_TOKENS = {
    "no", "nope", "cancel", "cancelled", "stop", "don't", "dont", "deny",
    "denied", "abort", "never", "negative", "reject",
    "nahi", "naa", "ruk"
}
DENY_PHRASES = {
    "mat karo", "band karo"
}


def parse_confirmation(text: Optional[str]) -> Optional[bool]:
    """
    Pure function to parse confirmation responses.
    Tokenizes using [a-z']+, checks whole words and multi-word phrases.
    Returns:
        False if denial detected and no approval detected
        True if approval detected and no denial detected
        None if both or neither detected
    """
    if not text or not text.strip():
        return None

    cleaned = text.lower().strip()
    tokens = set(re.findall(r"[a-z']+", cleaned))

    has_deny = any(token in DENY_TOKENS for token in tokens) or any(phrase in cleaned for phrase in DENY_PHRASES)
    has_approve = any(token in APPROVE_TOKENS for token in tokens) or any(phrase in cleaned for phrase in APPROVE_PHRASES)

    if has_deny and has_approve:
        return None  # Conflicting signals, ask again

    if has_deny:
        return False

    affirmative = " ".join(cleaned.strip(" .!,").split())
    if affirmative in APPROVE_TOKENS or affirmative in APPROVE_PHRASES:
        return True

    return None


class _RecognizerSettings(Protocol):
    # SpeechRecognition initializes this writable option to None.
    operation_timeout: float | None


class VoiceListener:
    def __init__(self, model_size: str = "base", initialize_microphone: bool = True):
        self.model_size = model_size
        self._recognizer = None
        self._microphone = None
        self._whisper_model = None
        self._model_retry_at = 0.0
        self._running = False
        self._thread = None
        self._mic_available = False
        self.tts_state: Callable[[], tuple[int, bool]] | None = None
        self.desktop_language = ""
        self.last_uncertain = False
        self.transcription_error = None

        self._initialize_microphone = initialize_microphone
        self._init_speech_recognition()

    def _init_speech_recognition(self):
        try:
            import speech_recognition as sr
            self._recognizer = sr.Recognizer()
            self._recognizer.dynamic_energy_threshold = True
            self._recognizer.pause_threshold = 0.8
            cast(_RecognizerSettings, self._recognizer).operation_timeout = 10
            if not self._initialize_microphone or not app_access.allowed("microphone"):
                return
            
            # Check for microphone
            try:
                self._microphone = sr.Microphone()
                # Test microphone access
                with self._microphone as source:
                    self._recognizer.adjust_for_ambient_noise(source, duration=0.5)
                self._mic_available = True
                logger.info("Microphone initialized and calibrated successfully.")
            except Exception as e:
                logger.warning(f"No working microphone detected: {e}. VoiceListener will offer console/text input.")
                self._mic_available = False
                self._microphone = None
        except Exception as e:
            logger.error(f"Failed to import or initialize speech_recognition: {e}")
            self._mic_available = False

    def is_mic_available(self) -> bool:
        return self._mic_available and app_access.allowed("microphone")

    def calibrate(self, duration: float = 2.0):
        """Listen to ambient noise to set energy threshold."""
        if not self.is_mic_available() or not self._microphone or self._recognizer is None:
            return
        try:
            with self._microphone as source:
                logger.info(f"Calibrating ambient noise for {duration} seconds...")
                self._recognizer.adjust_for_ambient_noise(source, duration=duration)
                logger.info(f"Calibration complete. Energy threshold: {self._recognizer.energy_threshold}")
        except Exception as e:
            logger.warning(f"Calibration failed: {e}")

    def _get_whisper_model(self):
        """Lazy-load Whisper model when configured."""
        if config.STT_BACKEND == 'google':
            return None
        if time.monotonic() < self._model_retry_at:
            return None
        if self._whisper_model is None:
            model_name = getattr(config, "WHISPER_MODEL", self.model_size or "base").strip()
            if model_name:
                try:
                    logger.info(f"Loading Whisper model '{model_name}'...")
                    if config.STT_BACKEND == 'faster-whisper':
                        from .local_stt import load_model
                        self._whisper_model = load_model()
                    elif config.STT_BACKEND == 'whisper':
                        from importlib import import_module
                        whisper = import_module("whisper")
                        self._whisper_model = whisper.load_model(model_name)
                    else:
                        raise ValueError('Unknown STT_BACKEND')
                    logger.info("Local speech recognition ready (%s).", config.STT_BACKEND)
                except Exception as e:
                    self._model_retry_at = time.monotonic() + 300
                    fallback = 'Google online fallback is enabled.' if config.STT_ALLOW_ONLINE_FALLBACK else 'Online fallback is disabled; use --text for now.'
                    logger.warning('Local speech is not ready (%s). Run python main.py --setup-speech. %s', type(e).__name__, fallback)
        return self._whisper_model

    def _transcribe_audio(self, audio_data, local_only=False) -> Optional[str]:
        """Transcribe captured audio using SpeechRecognition or Whisper."""
        self.last_uncertain = False
        self.transcription_error = None
        # 1. Try local whisper if loaded or available
        whisper_model = self._get_whisper_model()
        if whisper_model is not None:
            try:
                if config.STT_BACKEND == 'faster-whisper':
                    from .local_stt import transcribe
                    quality = {}
                    language = getattr(self, "desktop_language", "")
                    text = transcribe(whisper_model, audio_data, quality, **({"language": language} if language else {}))
                    self.last_uncertain = quality.get('uncertain', False)
                    return text
                import tempfile
                import os
                wav_bytes = audio_data.get_wav_data()
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                    f.write(wav_bytes)
                    tmp_name = f.name
                try:
                    result = whisper_model.transcribe(tmp_name)
                    if not isinstance(result, dict):
                        raise ValueError("Unexpected Whisper response")
                    text = result.get("text", "").strip()
                    return text if text else None
                finally:
                    if os.path.exists(tmp_name):
                        os.remove(tmp_name)
            except Exception as e:
                logger.warning(f"Whisper transcription failed, falling back: {e}")
                self.transcription_error = "Local speech recognition failed to process the recording. Try again or type your request."
        elif config.STT_BACKEND == 'faster-whisper':
            self.transcription_error = "The local speech model couldn't load. Run --setup-speech as shown in the setup guide, then restart ZENO."
        elif config.STT_BACKEND != 'google':
            self.transcription_error = "The configured speech recognizer couldn't load. Check your speech settings."

        if local_only or (config.STT_BACKEND != 'google' and not config.STT_ALLOW_ONLINE_FALLBACK):
            return None
        if not app_access.allowed("online_transcription"):
            if config.STT_BACKEND == 'google':
                self.transcription_error = "Online transcription is off in App access. Enable it to use Google speech recognition."
            return None
        # Google fallback sends captured audio online; it can be disabled in .env.
        self.transcription_error = None
        try:
            recognize = getattr(self._recognizer, "recognize_google", None)
            if not callable(recognize):
                return None
            text = recognize(audio_data)
            return text.strip() if isinstance(text, str) else None
        except Exception:
            # Silence or uncomprehended speech
            return None

    def listen_once(self, timeout: int = 5, phrase_time_limit: int = 10, local_only=False, interrupt_only=False) -> Optional[str]:
        """Listen for one phrase, return text or None if silence/error."""
        self.last_uncertain = False
        if not self.is_mic_available() or not self._microphone:
            # Fall back to console input if no microphone
            try:
                print("🎤 [Local Mic Not Available - Type command or press Enter]: ", end="", flush=True)
                # Read line with quick return
                import sys
                line = sys.stdin.readline()
                return line.strip() if line and line.strip() else None
            except Exception:
                return None

        import speech_recognition as sr
        try:
            before = self.tts_state() if self.tts_state else (0, False)
            if before[1] and not interrupt_only:
                time.sleep(0.05)
                return None
            with self._microphone as source:
                logger.debug("Listening for audio...")
                if self._recognizer is None:
                    return None
                audio = self._recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
            after = self.tts_state() if self.tts_state else (0, False)
            if not interrupt_only and (after[1] or before[0] != after[0]):
                return None
            if not app_access.allowed("microphone"):
                return None
            # Release the microphone before CPU/network transcription.
            text = self._transcribe_audio(audio, local_only=local_only or interrupt_only)
            if interrupt_only:
                from .conversation import interrupt_intent
                return text if text and not self.last_uncertain and interrupt_intent(text, config.ASSISTANT_NAME) else None
            if text:
                if local_only:
                    logger.debug('Local wake/interruption phrase processed; transcript not logged.')
                else:
                    logger.debug("Speech transcribed for a command.")
            return text
        except sr.WaitTimeoutError:
            return None
        except Exception as e:
            logger.debug(f"Audio capture issue: {e}")
            return None

    def listen_for_confirmation(self, timeout: int = 8) -> Optional[bool]:
        """
        Listen specifically for approval or denial.
        Returns:
            True: if approved
            False: if denied
            None: if timeout or unclear
        """
        start_time = time.time()
        while time.time() - start_time < timeout:
            remaining = int(timeout - (time.time() - start_time))
            if remaining <= 0:
                break
            text = self.listen_once(timeout=min(3, remaining), phrase_time_limit=3)
            if not text or self.last_uncertain:
                continue

            decision = parse_confirmation(text)
            if decision is not None:
                return decision

        return None

    def start_continuous(self, callback: Callable[[str], None], timeout: int = 5):
        """Start background thread that calls callback(text) on each detected phrase."""
        if self._running:
            return

        self._running = True

        def loop():
            logger.info("Continuous voice listening started.")
            while self._running:
                text = self.listen_once(timeout=timeout)
                if text and self._running:
                    callback(text)

        self._thread = threading.Thread(target=loop, daemon=True, name="Listener-Thread")
        self._thread.start()

    def stop(self):
        """Stop listening and clean up resources."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        logger.info("VoiceListener stopped.")
