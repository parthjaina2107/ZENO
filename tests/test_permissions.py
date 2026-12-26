"""
Unit tests for PermissionManager.
"""

import pytest
from brain.planner import PlannedAction
from executor.permissions import PermissionManager


def test_permission_audit_log(tmp_path):
    audit_file = tmp_path / "test_audit.jsonl"
    pm = PermissionManager(audit_log_path=str(audit_file))

    action = PlannedAction(
        action_type="open_app",
        parameters={"app_name": "notepad"},
        description="Open Notepad",
        risk_level="low"
    )

    pm.log_decision(action, approved=True, source="test")
    assert audit_file.exists()
    content = audit_file.read_text(encoding="utf-8")
    assert "open_app" in content
    assert '"approved": true' in content


@pytest.mark.asyncio
async def test_remote_permission_resolution():
    pm = PermissionManager()
    action = PlannedAction(
        action_type="run_command",
        parameters={"command": "dir"},
        description="List files",
        risk_level="medium"
    )

    sent_payloads = []

    async def mock_send(payload):
        sent_payloads.append(payload)

    # Launch permission request in task
    import asyncio
    req_task = asyncio.create_task(pm.request_permission_remote(action, mock_send, timeout=5))
    
    # Give time for future creation
    await asyncio.sleep(0.05)
    assert len(sent_payloads) == 1
    assert sent_payloads[0]["message"] == 'Run command: "dir"'
    req_id = sent_payloads[0]["request_id"]

    # Client approves
    resolved = pm.resolve_remote_permission(req_id, True, action_id=sent_payloads[0]["action_id"])
    assert resolved is True

    result = await req_task
    assert result is True


def test_action_id_hash_deterministic():
    a1 = PlannedAction(action_type="run_command", parameters={"command": "dir"})
    a2 = PlannedAction(action_type="run_command", parameters={"command": "dir"})
    a3 = PlannedAction(action_type="run_command", parameters={"command": "whoami"})

    assert hasattr(a1, "action_id")
    assert a1.action_id
    assert a1.action_id == a2.action_id
    assert a1.action_id != a3.action_id


@pytest.mark.asyncio
async def test_remote_permission_binding_mismatch_rejected():
    pm = PermissionManager()
    action = PlannedAction(
        action_type="run_command",
        parameters={"command": "dir"},
        description="List files",
        risk_level="high"
    )

    sent_payloads = []
    async def mock_send(payload):
        sent_payloads.append(payload)

    import asyncio
    req_task = asyncio.create_task(pm.request_permission_remote(action, mock_send, timeout=5))
    await asyncio.sleep(0.05)

    assert len(sent_payloads) == 1
    assert "action_id" in sent_payloads[0]
    assert sent_payloads[0]["action_id"] == action.action_id
    req_id = sent_payloads[0]["request_id"]

    # Attempt to approve with mismatched action_id
    resolved = pm.resolve_remote_permission(req_id, approved=True, action_id="wrong_tampered_action_id")
    assert resolved is False

    result = await req_task
    assert result is False


@pytest.mark.asyncio
async def test_tts_echo_speaks_sync_before_listen():
    from unittest.mock import MagicMock
    speaker = MagicMock()
    listener = MagicMock()
    listener.is_mic_available.return_value = True
    listener.listen_for_confirmation.return_value = True

    pm = PermissionManager(listener=listener, speaker=speaker)
    action = PlannedAction(action_type="open_app", parameters={"app_name": "notepad"}, risk_level="low")

    res = await pm.request_permission_local(action)
    assert res is True
    assert speaker.speak_sync.called


def test_permission_audit_log_records_execution_result(tmp_path):
    from brain.planner import ActionResult
    audit_file = tmp_path / "test_audit.jsonl"
    pm = PermissionManager(audit_log_path=str(audit_file))

    action = PlannedAction(
        action_type="run_command",
        parameters={"command": "private-argument"},
        description="Run private-argument",
        risk_level="medium"
    )

    pm.log_decision(action, approved=True, source="test")
    res = ActionResult(success=True, message="private-result")
    pm.log_result(action, res, source="test")

    lines = audit_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    import json
    entry1 = json.loads(lines[0])
    entry2 = json.loads(lines[1])
    assert entry1["approved"] is True
    assert entry2["event"] == "execution_result"
    assert entry2["success"] is True
    assert "parameters" not in entry1 and "description" not in entry1
    assert "private-result" not in lines[1]





@pytest.mark.asyncio
@pytest.mark.parametrize("plan", [False, True])
@pytest.mark.parametrize("failure", ["cancel", "disconnect"])
async def test_interrupted_review_clears_pending(plan, failure):
    import asyncio
    pm = PermissionManager()
    action = PlannedAction("open_app", {"app_name": "notepad"})
    ready = asyncio.Event()

    async def send(payload):
        if failure == "disconnect":
            raise ConnectionError
        ready.set()

    task = asyncio.create_task(pm.request_plan_review_remote([action], send, "phone")
                               if plan else pm.request_permission_remote(action, send))
    if failure == "cancel":
        await asyncio.wait_for(ready.wait(), 2)
        task.cancel()
    with pytest.raises(asyncio.CancelledError if failure == "cancel" else ConnectionError):
        await task
    assert not pm._pending_remote_requests


@pytest.mark.asyncio
@pytest.mark.parametrize("plan", [False, True])
async def test_review_deadline_includes_delivery(plan, tmp_path):
    import asyncio
    pm = PermissionManager(audit_log_path=str(tmp_path / "audit.jsonl"))
    action = PlannedAction("open_app", {"app_name": "notepad"})

    async def blocked(payload):
        await asyncio.Event().wait()

    review = (pm.request_plan_review_remote([action], blocked, "phone", timeout=0.02)
              if plan else pm.request_permission_remote(action, blocked, timeout=0.02))
    assert not await asyncio.wait_for(review, 2)
    assert not pm._pending_remote_requests
