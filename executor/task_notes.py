"""A saved note is a reference, never a recorded action or a grant of access."""
import app_access
from .file_ops import FileOps


def reference(path):
    if not app_access.allowed("files"):
        raise ValueError(app_access.denial("files"))
    if not isinstance(path, str):
        raise ValueError("Choose a task note in Today.")
    valid, target, _ = FileOps()._resolve_and_validate_path(path)
    if not valid or target is None or target.suffix.lower() not in {".txt", ".md"} or not target.is_file():
        raise ValueError("Choose an existing .txt or .md note in a permitted folder using Attach in Today.")
    stat = target.stat()
    if not stat.st_ino:
        raise ValueError("This file has no stable identity. Choose another note.")
    return str(target), f"{stat.st_dev}:{stat.st_ino}"


def check_note(task):
    path, identity = reference(task["note"])
    if path != task["note"] or identity != task["identity"]:
        raise ValueError("The note changed or moved. Use Attach in Today to select it again.")
    return path


def resume_action(task):
    from brain.planner import PlannedAction
    path = check_note(task)
    if not app_access.allowed("notepad"):
        raise ValueError(app_access.denial("notepad"))
    return PlannedAction("open_work_note", dict(path=path, task_id=task["id"], revision=task["revision"]),
                         description=f"Open this task note in Notepad? {path}", requires_permission=True)


def verify_resume(params):
    from awareness.tasks import Tasks
    tasks = Tasks()
    with tasks.store.connect() as db:
        task = tasks.read(db, params["task_id"], params["revision"])
    if task["done"] or check_note(task) != params["path"]:
        raise ValueError("The task changed. Review it in Today.")
