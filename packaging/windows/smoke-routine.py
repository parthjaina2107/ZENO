"""Validate the saved variable routine without dispatching its action."""
from desktop.workflows import expand_steps, workflow_actions
from executor.desktop_data import routines

saved = routines()["install check"]
preview = expand_steps(saved, {"week": "Week 14"})
assert preview == ["open note Documents/Week 14.md"]
command = "Run routine Install check"
actions = workflow_actions(command, None, (saved, preview))
assert actions and len(actions) == 1 and actions[0].parameters["path"] == "Documents/Week 14.md"

for reviewed in (None, (["open Notepad"], preview)):
    try:
        workflow_actions(command, None, reviewed)
    except ValueError:
        continue
    raise AssertionError("Missing or stale routine review was accepted")

for value in ("", "../outside", "ok\nopen Notepad"):
    try:
        expand_steps(saved, {"week": value})
    except ValueError:
        continue
    raise AssertionError("Invalid variable value was accepted")
print("Verified routine name, preview, input restrictions and stale review rejection.")
