from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from brain.zeno_brain import ZenoBrain
from config import config
from voice.local_stt import transcribe


def test_low_language_confidence_and_no_command_hints(monkeypatch):
    monkeypatch.setattr(config, "STT_LANGUAGE", "")
    audio, model = Mock(), Mock()
    audio.get_wav_data.return_value = b"sample"
    model.transcribe.return_value = ([SimpleNamespace(text="Hi")], SimpleNamespace(language_probability=.35))
    quality = {}
    transcribe(model, audio, quality)
    assert quality["uncertain"] and "hotwords" not in model.transcribe.call_args.kwargs
    transcribe(model, audio, quality, language="en")
    assert not quality["uncertain"] and model.transcribe.call_args.kwargs["language"] == "en"


@pytest.mark.asyncio
async def test_local_questions_after_notepad(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORY_FILE", str(tmp_path / "mem.json"))
    brain = ZenoBrain(api_key="")
    brain.memory.add_turn("user", "Open Notepad")
    brain.awaiting_clarification = True
    for message in ("What is eighteen per cent of seven hundred and fifty?", "Chat: 18% of 750"):
        assert (await brain.think(message)).message == "135."
    for message in ("Convert five K M to miles.", "Convert five kilo meters into miles"):
        assert "3.106" in (await brain.think(message)).message
    brain.awaiting_clarification = True
    response = await brain.think("Open Note Pad & Calculator.")
    assert [a.parameters["app_name"] for a in response.actions] == ["notepad", "calculator"]
    assert not (await brain.think("Open calculate")).actions
