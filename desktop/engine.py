"""Desktop command pipeline. Reuses the existing brain, tools and permission policy."""
import asyncio
import json
import time
import re

from brain.interaction import action_record, outcome_reply
from brain.planner import describe_action
from brain.task_runner import TaskRunner
from config import config


class DesktopEngine:
    def __init__(self, awareness=None):
        from brain import ZenoBrain
        from executor.task_executor import TaskExecutor
        from executor.permissions import PermissionManager
        from voice.listener import VoiceListener
        from voice.speaker import VoiceSpeaker
        from awareness.service import AwarenessService
        self.brain = ZenoBrain(executor=TaskExecutor())
        self.permissions = PermissionManager()
        self.speaker = VoiceSpeaker()
        # No ambient calibration or microphone access at startup.
        self.listener = VoiceListener(config.WHISPER_MODEL, initialize_microphone=False)
        self.awareness = awareness or (AwarenessService() if config.AWARENESS_ENABLED else None)
        self.brain.awareness = self.awareness
        if self.awareness:
            self.awareness.start()

    async def command(self, text, control, approve, emit):
        self.reasoning_unavailable = False
        from brain.coding_intent import CodingIntent
        from brain.drafts import DRAFT
        from executor.coding_workspace import CodingRunner
        if not hasattr(self, 'coding_intent'):
            self.coding_intent = CodingIntent()
        from brain.companion import conversation_text, social_opening, request_body, CLEAR_REQUESTS, CAPABILITY_REQUESTS
        from awareness.gmail import mail_request
        from awareness import task_commands
        from brain.folder_intent import folder_request
        from brain.interaction import is_direct_command
        from brain.vision import ScreenVision
        routing_text = request_body(getattr(self.brain, 'strip_wake_prefix', lambda value: value)(text))
        from .requests import Dialogue, EditorReference, Plan, Request, RoutineSuggestion, work_summary
        if not hasattr(self, "dialogue"):
            self.dialogue = Dialogue()
        voice = getattr(control, "from_microphone", False)
        mode = "chat" if getattr(control, "chat_only", False) else (
            "coding" if getattr(control, "coding_workspace", "") else "command")
        request = Request(text, "voice" if voice else "typed", mode, "final" if voice else "none")

        def clear_pending():
            self.coding_intent.pending_goal = ""
            self.brain.pending_folder_location = None
            self.brain.selected_task = None
            self.brain.awaiting_clarification = False
            if mailbox := getattr(self.brain, "gmail_mailbox", None):
                mailbox.composing = None

        if mode == "command":
            from .guidance import choice_number, point, target_label
            if re.fullmatch(r"(?:where|which button|which control) (?:do|should|can) i click[ ?!.]*", routing_text, re.I):
                clear_pending()
                self.dialogue.clear()
                return "Which control should I look for? Try “Where is the Export button?”"
            number = choice_number(routing_text)
            label = target_label(routing_text)
            if label or number is not None:
                clear_pending()
                pending = self.dialogue.screen_choices if time.monotonic() < self.dialogue.expires else None
                self.dialogue.clear()
                import app_access
                if not app_access.allowed("screen"):
                    return app_access.denial("screen") + " You can also paste text in Assist."
                window = getattr(control, "screen_window", None)
                selection = None
                if number is not None:
                    if not pending or window != pending[0] or not 1 <= number <= len(pending[2].targets):
                        return "No matching choice in this window. Ask where the control is again."
                    _, label, choices = pending
                    selection = (choices, number - 1)
                return await point(window, label, control, emit, self.dialogue, selection)
            from .assist import from_selection, selection_request
            selection = selection_request(routing_text)
            if selection or ScreenVision.is_vision_query(routing_text):
                clear_pending()
                self.dialogue.clear()
                if selection:
                    result = await from_selection(selection, control)
                else:
                    result = dict(message="Choose Capture region, then read the crop locally, or paste text here.")
                control.check()
                control.assist_result = result
                emit("assist_offer", "")
                return "Review the preview in Assist." if "preview" in result else result["message"]
        intent = await control.wait(self.dialogue.resolve(request, routing_text))
        if intent:
            clear_pending()
            if intent.meeting:
                from .meetings import availability
                from awareness.gmail import GmailMailbox
                mailbox = getattr(self.brain, "gmail_mailbox", None)
                if mailbox and not intent.meeting.minutes:
                    mailbox.pending = mailbox.reply_hint = None
                message, context, words = await control.call(availability, intent.meeting, control)
                control.check()
                if context:
                    self.dialogue.remember(availability=context)
                if words:
                    return (mailbox or GmailMailbox()).local_reply(words)
                return message
            if intent.launch_query:
                from .app_launch import launch
                return await launch(self, intent, control, approve, emit)
            if intent.installed_query:
                from .installed_apps import find_installed
                return await find_installed(intent.installed_query, control)
            if intent.routine:
                if intent.reminder_due is not None:
                    return await control.call(self.save_routine_reminder, intent.routine.label(),
                                              intent.reminder_due, control)
                emit("shortcut_offer", json.dumps(dict(target="routine", name=intent.routine.name,
                                                       steps=intent.routine.steps)))
                return "Review and save your shortcut. It runs only when you ask."
            if intent.lookup:
                if intent.lookup.error:
                    return intent.lookup.error
                from .documents import lookup_document
                reply, invoice = await control.call(
                    lookup_document, intent.lookup, control, self.awareness)
                control.check()
                if invoice:
                    self.dialogue.remember(invoice=invoice)
                return reply
            if intent.save_work or intent.forget_work:
                from executor.desktop_data import set_setting
                data = dict(apps=list(intent.apps), today=intent.today) if intent.save_work else None
                await control.call(set_setting, "work_apps", data)
                if not data:
                    return "Forgot the work preference."
                return f"Saved for work: {work_summary(intent)}."
            if not intent.apps and not intent.editor:
                if intent.today:
                    emit("show_today", "")
                    self.dialogue.remember(work=intent)
                    return "Opening Today."
                return intent.reply
        personal = task_commands.parse(routing_text)
        if not personal:
            self.brain.selected_task = None
        from .workflows import model_check, workflow_actions, shortcut_request
        from brain.zeno_brain import BrainResponse
        if routing_text.strip().lower() == "check local model setup":
            return await control.wait(model_check())
        rule = re.fullmatch(r"always put (?:my )?screenshots in (?:my )?(pictures|desktop)[.!]?", routing_text.strip(), re.I)
        if rule:
            from executor.desktop_data import set_setting
            location = rule[1].title()
            await control.call(set_setting, "screenshots", location)
            return f"Saved. Future cleanup previews group screenshots in {location}/Screenshots."
        try:
            offer = shortcut_request(routing_text) if mode == "command" else None
            if offer and offer["target"] == "routine" and routing_text.lower().startswith("every "):
                self.dialogue.remember(repeat=RoutineSuggestion(offer["name"], tuple(offer["steps"])))
                return ("Say Save for later to review a routine, or Remind me tomorrow at 9 AM for a "
                        "one-time reminder. Automatic launches aren’t scheduled.")
            if offer:
                emit("shortcut_offer", json.dumps(offer))
                return {"routine": "Review and save your shortcut. It runs only when you ask.",
                        "report": "Choose notes or enter highlights and next steps. Preview before saving.",
                        "search": "Choose a permitted folder and select Search."}[offer["target"]]
            workflow = workflow_actions(routing_text, self.brain, getattr(control, "reviewed", None))
        except ValueError as error:
            emit("outcome", "blocked")
            return str(error)
        if (intent or personal or workflow or DRAFT.fullmatch(routing_text) or conversation_text(routing_text) is not None or social_opening(routing_text)
                or mail_request(routing_text) is not None or folder_request(routing_text)
                or is_direct_command(routing_text) or ScreenVision.is_vision_query(routing_text)
                or getattr(getattr(self.brain, 'gmail_mailbox', None), 'composing', None)
                or routing_text.strip().lower().rstrip('.!?') in CLEAR_REQUESTS
                or routing_text.lower().startswith(('conversation style ', 'assistant profile '))
                or routing_text.lower().rstrip('.!?') in CAPABILITY_REQUESTS):
            self.coding_intent.pending_goal = ''
            coding = None
        else:
            coding = self.coding_intent.route(routing_text)
        if coding:
            if coding.question:
                return coding.question
            try:
                if self.brain.planner.executor is None:
                    return "Coding workspace is unavailable."
                runner = CodingRunner(self.permissions, self.brain.planner.executor.file)
                reply = await runner.run(coding, approve, emit, control)
                if runner.needs_clarification:
                    self.coding_intent.pending_goal = coding.goal
                return reply
            except (ValueError, RuntimeError, OSError) as exc:
                return 'Coding task could not start: ' + str(exc)
        emit("state", "Thinking")
        mailbox = getattr(self.brain, 'gmail_mailbox', None)
        previous_draft = mailbox.pending if mailbox else None
        if intent:
            response = BrainResponse(kind="action", actions=intent.actions(self.brain.planner), message=text)
        elif workflow:
            response = BrainResponse(kind="action", actions=workflow, message=text)
        else:
            options = {"task_control": control} if personal else {}
            response = await control.wait(self.brain.think(text, **options))
        control.check()
        response_data = getattr(response, 'data', None) or {}
        if response_data.get('service_error'):
            self.reasoning_unavailable = True
            emit('service_error', response_data['service_error'])
        if response.kind == "task":
            async def progress(message):
                control.check()
                emit("state", "Working")
                emit("detail", message)
            def on_step(step):
                self.report_step(emit, step.get("description") or step["action"], step["message"],
                                 step["success"], step.get("verified"))
            report = await TaskRunner(self.brain, self.permissions).run(
                response.message, approve, progress, control=control, on_step=on_step)
            control.check()
            emit("outcome", report.status)
            if self.awareness:
                self.awareness.record_task(report)
            emit("detail", report.summary())
            reply = await control.wait(outcome_reply(self.brain, text, report.steps, report.status, report.message))
        elif response.kind in {"chat", "vision", "memory", "abort"}:
            reply = response.message
        else:
            records = []
            from .access import prepare
            from executor.desktop_data import routines
            recovery_plan = intent
            if workflow and not intent and len(response.actions) > 1 and all(
                    step.action_type == "open_app" for step in response.actions):
                name = routing_text.lower().strip().rstrip(".!?").removeprefix("run routine ")
                apps = tuple(step.parameters["app_name"] for step in response.actions)
                lines = tuple("open " + app for app in apps)
                if tuple(routines().get(name, ())) == lines:
                    recovery_plan = Plan(apps, routine_source=(name, lines))

            def routine_changed():
                if not recovery_plan or not recovery_plan.routine_source:
                    return False
                key, expected = recovery_plan.routine_source
                return tuple(routines().get(key, ())) != expected

            def condition_met():
                import app_access
                if self.brain.planner.executor is None or not app_access.allowed("files"):
                    return False
                ok, path, _ = self.brain.planner.executor.file._resolve_and_validate_path(intent.condition)
                return ok and path is not None and path.is_file()

            if intent and intent.condition and not await control.call(condition_met):
                return "File missing or outside Files and folders access. Nothing opened."
            if intent and intent.editor and not response.actions:
                return "Could not verify the append request. Nothing entered."
            if routine_changed():
                emit("outcome", "blocked")
                return "The saved routine changed. Review it again. Nothing opened."
            permit, blocked = await prepare(response.actions, control)
            if blocked:
                emit("outcome", "blocked")
                return (intent.reply + " " if intent and intent.reply else "") + blocked
            for action in response.actions:
                control.check()
                if action.action_type in {"unknown", "unhandled"}:
                    emit("outcome", "blocked")
                    return action.confirmation_message or "Please rephrase that request."
                if action.requires_permission:
                    if not await control.wait(approve(action)):
                        self.report_step(emit, describe_action(action), "Approval declined or expired.", False, status="stopped")
                        emit("outcome", "cancelled")
                        return "Cancelled. No further actions will run."
                else:
                    self.permissions.log_decision(action, True, source="desktop", reason="Routine action permitted by configured policy")
                control.check()
                emit("state", "Working")
                emit("detail", describe_action(action))
                if routine_changed():
                    self.report_step(emit, describe_action(action), "Routine changed.", False, status="blocked")
                    emit("outcome", "blocked")
                    return "The saved routine changed. No further steps were run."
                if intent and intent.editor:
                    import app_access
                    from server.remote_access import desktop_unlocked
                    ref = intent.editor
                    if (time.monotonic() >= ref.expires or not desktop_unlocked()
                            or not app_access.allowed("notepad") or not app_access.allowed("input")
                            or action.launch != {"window": ref.window, "editor": ref.editor}
                            or action.parameters != {"text": intent.value} or action.input_app != "notepad"
                            or action.action_type != "type_text"):
                        emit("outcome", "blocked")
                        return "The editor, access or request changed. Nothing entered."
                if intent and intent.condition and not await control.call(condition_met):
                    return "File or access changed. Nothing opened."
                if permit:
                    result = await control.call(permit.execute, self.brain.planner.execute_action, action)
                else:
                    result = await control.call(self.brain.planner.execute_action, action)
                self.permissions.log_result(action, result, source="desktop")
                records.append(action_record(action, result))
                if (recovery_plan and recovery_plan.apps and not recovery_plan.value and not recovery_plan.condition
                        and action.action_type == "open_app" and not result.success
                        and result.error in {"ACCESS_DISABLED", "APP_NOT_FOUND"}
                        and (len(recovery_plan.apps) > 1 or permit or recovery_plan.today)):
                    return self.offer_launch_recovery(recovery_plan, records, action, result, emit)
                if not result.success and result.error == "ACCESS_DISABLED" and action.action_type == "open_app":
                    import app_access
                    feature = app_access.action_feature(action) or "other_apps"
                    emit("shortcut_offer", json.dumps(dict(target="permission", feature=feature,
                         label=app_access.LABELS[feature])))
                if (action.action_type == "type_text" and action.input_app == "notepad"
                        and result.success and records[-1].get("verified") is not True):
                    message = "I couldn't verify the Notepad entry. Check the tab before trying again."
                    self.report_step(emit, describe_action(action), message, False, status="unverified")
                    emit("outcome", "unverified")
                    return message
                self.report_step(emit, describe_action(action), result.message, result.success, records[-1].get("verified"))
                if (intent and intent.value and action.action_type == "open_app"
                        and records[-1].get("verified") is not True):
                    emit("outcome", "unverified" if result.success else "failed")
                    return "I couldn't confirm Notepad. No text was sent."
                if (workflow or (intent and intent.routine_source)) and result.success and records[-1].get("verified") is False:
                    emit("outcome", "unverified")
                    return "Could not verify this step. No further routine steps were run."
                if not result.success:
                    emit("outcome", "failed")
                control.check()
                emit("detail", result.message)
                if not result.success:
                    break
            if records and all(r["success"] and r.get("verified") is not False for r in records):
                from .workflows import reusable_step
                reusable = [reusable_step(action) for action in response.actions]
                last = response.actions[-1]
                if (last.action_type == "type_text" and last.input_app == "notepad"
                        and last.launch.get("window") and last.launch.get("editor")
                        and records[-1].get("verified") is True):
                    import app_access
                    if app_access.allowed("input") and app_access.allowed("notepad"):
                        self.dialogue.remember(editor=EditorReference(last.launch["window"], last.launch["editor"],
                                                                      time.monotonic() + 90))
                if intent and not intent.value:
                    self.dialogue.remember(launched=True, work=intent if intent.work else None,
                                           number=self.dialogue.number)
                    if intent.today:
                        emit("show_today", "")
                if all(reusable) and len(reusable) <= 12:
                    emit("reusable", json.dumps(reusable))
            if (response.data or {}).get("personal_task") and records:
                return records[-1]["message"]
            reply = await control.wait(outcome_reply(self.brain, text, records))
            if intent and intent.reply:
                reply = intent.reply + " " + reply
            following = (response.data or {}).get('following_mail')
            if following and records and all(record['success'] and record.get("verified") is True for record in records):
                mail_reply = await control.wait(self.brain.respond_to_mail(following))
                reply += '\n' + mail_reply
                mailbox = self.brain.gmail_mailbox
                status = "draft saved" if mailbox and mailbox.pending else "needs input" if mailbox and mailbox.composing else "unconfirmed"
                self.report_step(emit, "Prepare email", mail_reply, True, status=status,
                                 recovery=response_data.get("following_mail_text") if status == "unconfirmed" else None)
                emit("outcome", status)
        control.check()
        mailbox = getattr(self.brain, 'gmail_mailbox', None)
        if mailbox and mailbox.pending and (mailbox.pending is not previous_draft
                or (getattr(response, 'data', None) or {}).get('review_send')):
            emit("mail_review", mailbox.pending[0])
        return reply

    def save_routine_reminder(self, label, due, control):
        """Store only reminder text. No executable steps or grants survive."""
        from datetime import datetime
        from sqlite3 import Error as DatabaseError
        from uuid import uuid4

        if not self.awareness:
            return "Enable local reminders first. Nothing saved or opened."
        local = datetime.fromtimestamp(due)
        if local.replace(fold=0).timestamp() != local.replace(fold=1).timestamp():
            return "That local time occurs twice. Choose another time. Nothing saved."
        if len(label) > 300:
            return "That list is too long for one reminder. Ask again with fewer apps."
        try:
            with self.awareness.lock, self.awareness.store.edit_reminders() as (_, items):
                control.check()
                if due <= time.time():
                    return "That time has passed. Nothing saved."
                duplicate = any(item["due"] == due and item["text"] == label for item in items)
                if not duplicate:
                    items.append(dict(id=uuid4().hex, due=due, text=label))
        except (DatabaseError, OSError, ValueError, KeyError):
            return "I couldn't verify the reminder. Check List reminders before retrying."
        status = "Already set" if duplicate else "One-time reminder set"
        shown = local.strftime("%Y-%m-%d at %H:%M:%S" if local.second else "%Y-%m-%d at %H:%M")
        return (f"{status} for {shown} local time. {label}. "
                "Keep ZENO running. No apps will open automatically.")

    def offer_launch_recovery(self, intent, records, action, result, emit):
        """Only a known pre-dispatch failure is safe to include in a retry."""
        from .requests import LaunchRecovery

        missing = result.error == "APP_NOT_FOUND"
        pending = LaunchRecovery(intent.apps[len(records) - 1:], intent.today, missing, intent.routine_source)
        self.dialogue.remember(remaining=pending, number=self.dialogue.number)
        parts = [intent.reply] if intent.reply else []
        for record in records[:-1]:
            name = record["parameters"]["app_name"]
            parts.append(f"Confirmed {name}." if record.get("verified") else f"Could not confirm {name}.")
        parts.append(f"{pending.apps[0]}: {result.message}")
        remedy = "installing the app" if missing else "restoring access"
        parts.append(f"After {remedy}, say Resume launches within 90 seconds.")
        if missing and len(pending.apps) > 1:
            parts.append("Or say Skip missing app to open " + ", ".join(pending.apps[1:]) + ".")
        status = "failed" if missing else "blocked"
        self.report_step(emit, describe_action(action), result.message, False, status=status,
                         recovery=pending.command())
        emit("outcome", status)
        return " ".join(parts)

    @staticmethod
    def report_step(emit, title, message, success, verified=None, status=None, recovery=None):
        state = status or ("failed" if not success else "verified" if verified else
                           "unverified" if verified is False else "reported by tool")
        emit("step", json.dumps(dict(title=title, message=message, status=state, recovery=recovery)))

    async def run(self, text, control, approve, emit, settings):
        microphone_test = isinstance(text, str) and text.casefold() == "test my microphone"
        truncated = False
        from_microphone = text is None or microphone_test
        def retry():
            if microphone_test:
                emit("voice_retry", "test")
            elif not getattr(control, "chat_only", False) and not getattr(control, "coding_workspace", ""):
                emit("voice_retry", "command")

        if from_microphone:
            import app_access
            if not app_access.allowed("microphone"):
                return app_access.denial("microphone")
            from .audio import capture
            emit("state", "Opening microphone")
            def microphone_opened():
                emit('microphone', 'on')
                emit('state', 'Listening')
            def microphone_closed():
                emit('microphone', 'off')
                if not control.cancelled.is_set():
                    emit('state', 'Processing audio')
            # Load only the configured recognizer while the user speaks. Both
            # workers drain on cancellation; the microphone still opens on demand.
            try:
                audio, _ = await asyncio.gather(
                    control.call(capture, control, settings.microphone,
                                 pause_seconds=settings.pause_seconds,
                                 on_open=microphone_opened,
                                 on_close=microphone_closed,
                                 on_level=lambda level: emit("level", str(level))),
                    control.call(self.listener._get_whisper_model),
                )
            except PermissionError:
                if not app_access.allowed("microphone"):
                    return app_access.denial("microphone")
                return "Windows blocked the microphone. Allow desktop apps to use it in Windows Settings, then tap Talk."
            except (OSError, ImportError, AttributeError):
                return ("I couldn't use that microphone. Check Windows microphone access and select an input "
                        "in Preferences, then choose Test microphone.")
            control.check()
            if audio is None:
                retry()
                return "I didn't hear a command. Check the selected microphone and wait for Listening."
            emit("state", "Transcribing")
            self.listener.desktop_language = getattr(settings, "speech_language", "")
            # Keep this serial: a cancelled recognizer must finish before it is reused.
            text = await control.call(self.listener._transcribe_audio, audio)
            control.check()
            if not text:
                retry()
                return self.listener.transcription_error or "I heard audio but could not recognize the words."
            truncated = getattr(audio, "capture_truncated", False) is True
            if microphone_test:
                if truncated or self.listener.last_uncertain:
                    retry()
                note = " Recording reached the time limit." if truncated else (
                    " Uncertain transcription." if self.listener.last_uncertain else "")
                return f'Microphone test heard “{text}”.{note}'
        if text is None:
            return "No request received."
        # Bind the mode selected at microphone activation, including on uncertain drafts.
        if getattr(control, 'chat_only', False):
            text = 'Chat: ' + text
        elif from_microphone and getattr(control, 'coding_workspace', ''):
            text = f'Coding task in "{control.coding_workspace}": {text}'
        emit("transcript", text)
        ambiguous = from_microphone and re.fullmatch(
            r"(?:hey zeno[, ]+)?(?:please )?(?:open|launch) (?:the )?(?:calculate|calculation|calculater)[.!?]?",
            text.strip(), re.I)
        unclear_export = from_microphone and re.fullmatch(
            r"(?:hey zeno[, ]+)?where(?: is|['’]s) (?:the )?x[- ]?sport(?: button)?[.!?]?",
            text.strip(), re.I)
        if from_microphone and (truncated or self.listener.last_uncertain or ambiguous or unclear_export):
            retry()
            emit("draft", text)
            if truncated:
                return "Recording reached the time limit. Review the incomplete request before sending."
            if ambiguous:
                return "Did you mean Calculator? Edit the words or say Open Calculator again."
            if unclear_export:
                return "Did you mean Export? Try saying “Where do I click to export this?”"
            return "I'm not confident I heard that correctly. Review the words before sending."
        control.from_microphone = from_microphone
        reply = await self.command(text, control, approve, emit)
        control.check()
        emit("reply", reply)
        if settings.spoken_replies and not getattr(self, 'reasoning_unavailable', False):
            emit("state", "Speaking")
            control.immediate(self.speaker.speak, reply)
            while self.speaker.is_busy:
                if control.cancelled.is_set():
                    self.speaker.interrupt()
                await asyncio.sleep(0.05)
            control.check()
        return None

    def close(self):
        if self.awareness:
            self.awareness.stop()
        self.listener.stop()
        self.speaker.stop()
