"""One request, native user decision, no access file changes for temporary grants."""
from dataclasses import dataclass
from time import monotonic

import app_access
from brain.planner import ActionResult, compute_action_id
from executor.system_ops import APP_EXECUTABLE_MAP


def identity(action):
    return compute_action_id(action.action_type, action.parameters)


@dataclass
class Permit:
    once: frozenset
    actions: dict
    expires: float

    def execute(self, dispatch, action):
        from server.remote_access import desktop_unlocked
        if (self.actions.pop(id(action), None) != identity(action)
                or monotonic() >= self.expires or not desktop_unlocked()):
            return ActionResult(False, "The request changed or expired. Please ask again.", error="ACCESS_DISABLED")
        with app_access.for_step(self.once):
            return dispatch(action)


async def prepare(actions, control):
    """Only local, explicitly targeted app actions qualify for a grant."""
    ask = getattr(control, "request_access", None)
    if not ask or not actions:
        return None, ""
    titles = []
    groups = []
    for action in actions:
        if action.action_type == "open_app" and action.parameters["app_name"].lower() in APP_EXECUTABLE_MAP:
            titles.append("Open " + action.parameters["app_name"])
        elif action.action_type == "type_text" and action.input_app == "notepad":
            titles.append("Append to Notepad: " + action.parameters["text"])
        else:
            return None, ""
        groups.append(app_access.action_feature(action))
    targets = {id(a): identity(a) for a in actions}
    try:
        existing = app_access.choices()
        for key in groups:
            if existing.get(key) is False:
                return None, app_access.denial(key)
        missing = tuple(dict.fromkeys(key for key in groups if key not in existing))
        once = frozenset()
        if missing:
            labels = ", ".join(app_access.LABELS[key] for key in missing)
            prompt = ". ".join(titles) + ". Allow once for this request? Always allow enables " + labels + " in App access."
            decision = await control.wait(ask(prompt, missing))
            control.check()
            if decision == "always":
                app_access.enable_unset(missing)
            elif decision == "once":
                once = frozenset(missing)
            else:
                return None, "Access cancelled. No apps opened."
        return Permit(once, targets, monotonic() + 90), ""
    except (ValueError, OSError):
        return None, "Cannot read or update App access. No apps opened."
