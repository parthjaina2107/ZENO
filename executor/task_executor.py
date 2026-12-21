"""
Task Executor
Central dispatching engine routing PlannedAction objects to specialized subsystems
(SystemOps, BrowserOps, FileOps).
"""

import logging
import app_access
from brain.planner import PlannedAction, ActionResult
from .system_ops import SystemOps, check_input_target
from .browser_ops import BrowserOps
from .file_ops import FileOps
from .ui_inspector import UIInspector

logger = logging.getLogger("VoiceAgent.TaskExecutor")


class TaskExecutor:
    def __init__(self):
        self.system = SystemOps()
        self.browser = BrowserOps()
        self.file = FileOps()
        self.ui = UIInspector()

    def execute(self, action: PlannedAction) -> ActionResult:
        """Execute a planned action and return an ActionResult."""
        act_type = action.action_type
        params = action.parameters or {}
        feature = app_access.action_feature(action)
        if feature and not app_access.allowed(feature):
            return ActionResult(False, app_access.denial(feature), error="ACCESS_DISABLED")
        logger.info("Executing action '%s'", act_type)

        try:
            if act_type == "undo_cleanup":
                from .desktop_organizer import undo_cleanup
                return undo_cleanup(self.file, params["batch"])
            if act_type == "open_work_folder":
                import os
                valid, target, error = self.file._resolve_and_validate_path(params["path"])
                if not valid or target is None or not target.is_dir():
                    return ActionResult(False, error or "Choose an existing folder.")
                os.startfile(str(target), "explore")
                return ActionResult(True, f"Asked Explorer to open {target}.")
            if act_type == "open_work_note":
                import subprocess
                from .system_ops import installed_application
                if not app_access.allowed("notepad"):
                    return ActionResult(False, app_access.denial("notepad"))
                valid, target, error = self.file._resolve_and_validate_path(params["path"])
                if not valid or target is None or target.suffix.lower() not in {".md", ".txt"} or not target.is_file():
                    return ActionResult(False, error or "Choose an existing .txt or .md note.")
                program = installed_application("notepad.exe")
                if not program:
                    return ActionResult(False, "Notepad is unavailable.")
                if "task_id" in params:
                    from .task_notes import verify_resume
                    verify_resume(params)
                    if str(target) != params["path"]:
                        return ActionResult(False, "The note changed. Review it in Today.")
                subprocess.Popen([str(program), str(target)])
                return ActionResult(True, f"Asked Notepad to open {target.name}.")
            if act_type == "organize_desktop":
                from .desktop_organizer import apply_desktop
                return apply_desktop(self.file, params["moves"])
            if act_type == "media_control":
                return self.system.media_control(params.get("command", ""))

            if act_type == "wait":
                import time
                time.sleep(min(10, max(0, float(params.get("seconds", 1)))))
                return ActionResult(True, "Wait finished.")

            # === APPLICATION MANAGEMENT ===
            if act_type == "open_app":
                app_name = params.get("app_name", "")
                result = self.system.open_app(app_name)
                binding = action.launch
                bind_editor = binding.get("bind_editor")
                binding.clear()
                if result.success and isinstance(result.output, dict) and result.output.get("verified"):
                    target = result.output.get("window")
                    binding["window"] = target
                    if (target and bind_editor and app_name.lower() in {"notepad", "notepad.exe"}
                            and app_access.allowed("input")):
                        from .notepad_input import NotepadInput
                        check_input_target(target)
                        binding["editor"] = NotepadInput().current_id(target)
                return result

            elif act_type == "close_app":
                proc_name = params.get("process_name", "")
                return self.system.close_app(proc_name)

            elif act_type == "list_apps":
                return self.system.list_running_apps()
            elif act_type == "ui_inspect":
                return self.ui.active_window()

            # === BROWSER OPERATIONS ===
            elif act_type == "open_url":
                url = params.get("url", "")
                return self.browser.open_url(url)

            elif act_type == "web_search":
                query = params.get("query", "")
                return self.browser.web_search(query)

            # === KEYBOARD & MOUSE ===
            if act_type in {"type_text", "keyboard_shortcut", "mouse_click"}:
                target = action.launch.get("window") if action.input_app else action.input_target
                if target is None:
                    return ActionResult(False, "Focus the intended application and retry.", error="FOCUS_CHANGED")
                check_input_target(target)
                if act_type == "type_text":
                    text = params.get("text", "")
                    if action.input_app in {"notepad", "notepad.exe"}:
                        if not action.launch.get("editor") or not app_access.allowed("notepad"):
                            return ActionResult(False, "Cannot confirm the Notepad editor.", error="FOCUS_CHANGED")
                        return self.system.type_text(text, target, editor_id=action.launch["editor"])
                    return self.system.type_text(text, target)

                elif act_type == "keyboard_shortcut":
                    keys = params.get("keys", [])
                    return self.system.keyboard_shortcut(keys, target)

                else:  # mouse_click
                    x = params.get("x", 0)
                    y = params.get("y", 0)
                    btn = params.get("button", "left")
                    return self.system.mouse_click(x, y, btn, target)

            # === TERMINAL ===
            elif act_type == "run_command":
                cmd = params.get("command", "")
                return self.system.run_command(cmd)

            # === FILE OPERATIONS ===
            elif act_type == "folder_create":
                return self.file.folder_create(params.get('path', ''))
            elif act_type == "file_create":
                path = params.get("path", "")
                content = params.get("content", "")
                return self.file.file_create(path, content)

            elif act_type == "file_delete":
                path = params.get("path", "")
                return self.file.file_delete(path)

            elif act_type == "file_move":
                src = params.get("source", "")
                dst = params.get("destination", "")
                return self.file.file_move(src, dst)

            elif act_type == "file_copy":
                src = params.get("source", "")
                dst = params.get("destination", "")
                return self.file.file_copy(src, dst)

            elif act_type == "file_search":
                directory = params.get("directory", "Desktop")
                pattern = params.get("pattern", "*")
                return self.file.file_search(directory, pattern)

            elif act_type == "file_read":
                path = params.get("path", "")
                return self.file.file_read(path)

            # === SYSTEM & POWER ===
            elif act_type == "screenshot":
                return self.system.screenshot()

            elif act_type == "volume_mute":
                return self.system.volume_mute(params["muted"])

            elif act_type == "volume_set":
                lvl = params.get("level", 50)
                return self.system.volume_set(lvl)

            elif act_type == "system_info":
                info_type = params.get("type", "battery")
                return self.system.system_info(info_type)

            elif act_type == "shutdown":
                mode = params.get("mode", "lock")
                return self.system.shutdown(mode)

            elif act_type in ("unhandled", "unknown"):
                return ActionResult(
                    success=False,
                    message=action.description or "I didn't understand that command.",
                    error="UNRECOGNIZED_COMMAND"
                )

            else:
                return ActionResult(
                    success=False,
                    message=f"No execution handler registered for action type: '{act_type}'",
                    error="UNREGISTERED_ACTION"
                )

        except Exception as e:
            logger.error("Unexpected %s executing action '%s'", type(e).__name__, act_type)
            return ActionResult(success=False, message=f"Execution failed: {e}", error=str(e))
