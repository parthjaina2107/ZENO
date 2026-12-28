"""Native desktop turns. Proposals carry literal values, never executable prose."""
from dataclasses import dataclass, field
import json
import re
import time
from uuid import uuid4

from brain.everyday import NUMBER, answer, normalize_numbers
from brain.workflows import controls
from brain.companion import request_body
from brain.nlu import excludes_execution
from .documents import Lookup, parse_lookup
from .guidance import Choices
from .installed_apps import app_query
from .meetings import MeetingRequest, parse_meeting


@dataclass(frozen=True)
class Request:
    original: str
    source: str = "typed"
    mode: str = "command"
    speech: str = "none"
    turn: str = field(default_factory=lambda: uuid4().hex)


@dataclass(frozen=True)
class RoutineSuggestion:
    name: str
    steps: tuple[str, ...]

    def label(self):
        return "Open " + " and ".join(step.removeprefix("open ") for step in self.steps)


@dataclass(frozen=True)
class EditorReference:
    window: tuple
    editor: tuple
    expires: float


@dataclass(frozen=True)
class Plan:
    apps: tuple = ()
    value: str = ""
    reply: str = ""
    today: bool = False
    work: bool = False
    save_work: bool = False
    forget_work: bool = False
    condition: str = ""
    lookup: Lookup | None = None
    meeting: MeetingRequest | None = None
    installed_query: str = ""
    launch_query: str = ""
    selection: object | None = None
    editor: EditorReference | None = None
    routine_source: tuple = ()
    routine: RoutineSuggestion | None = None
    reminder_due: float | None = None

    def actions(self, planner):
        steps = [{"action": "open_app", "parameters": {"app_name": app}} for app in self.apps]
        if self.value:
            steps.append({"action": "type_text", "parameters": {"text": self.value}})
        actions = planner.plan({"understood": True, "action": "multi_step", "parameters": {"steps": steps}})
        if self.editor:
            if len(actions) != 1 or actions[0].action_type != "type_text":
                return []
            action = actions[0]
            action.input_target = None
            action.input_app = "notepad"
            action.launch = {"window": self.editor.window, "editor": self.editor.editor}
            action.requires_permission = True
        return actions


@dataclass(frozen=True)
class LaunchRecovery:
    apps: tuple[str, ...]
    today: bool = False
    missing: bool = False
    routine_source: tuple = ()

    def command(self):
        targets = self.apps + (("Today",) if self.today else ())
        return "Resume launches: " + ", ".join(targets)


def followup_answer(text, number):
    """Bind one explicit reference to the last displayed scalar, only for arithmetic."""
    reference = r"(?:that|it|(?:that|the|this) (?:number|answer|result|figure|value))"
    if not re.search(rf"\b{reference}\b", text):
        return None
    text = normalize_numbers(re.sub(r"^what(?: is|'s) ", "", text.removesuffix(" for me")))
    if match := re.fullmatch(rf"add ({NUMBER}) to {reference}", text):
        expression = f"{number} + {match[1]}"
    elif match := re.fullmatch(rf"subtract ({NUMBER}) from {reference}", text):
        expression = f"{number} - {match[1]}"
    elif match := re.fullmatch(rf"(multiply|divide) {reference} by ({NUMBER})", text):
        symbol = "*" if match[1] == "multiply" else "/"
        expression = f"{number} {symbol} {match[2]}"
    elif match := re.fullmatch(rf"(double|triple|half of|quarter of|{NUMBER}\s*(?:%|percent) of) {reference}", text):
        expression = f"{match[1]} {number}"
    elif match := re.fullmatch(rf"{reference} (plus|minus|times|divided by) ({NUMBER})", text):
        expression = f"{number} {match[1]} {match[2]}"
    else:
        return None
    if not number:
        return "Please repeat the calculation with the number you want to use."
    return answer(expression) or "Please repeat the calculation with shorter numbers."


def app_names(text):
    from executor.system_ops import APP_EXECUTABLE_MAP
    text = re.sub(r"^i (?:need|want) you to (?=open |launch |start )", "", text)
    text = re.sub(r" (?:and also|and then|plus|alongside|together with) ", " and ", text)
    text = re.sub(r",? (?:and|then) (?:open|launch|start|bring up|pull up) ", " and ", text)
    value = re.sub(r"(?:,? please| for me| for us| together| in that order)$", "", text.strip())
    value = re.sub(r"^run (?:the app )?", "open ", value)
    value = re.sub(r"^mind (?:opening|launching|starting) ", "open ", value)
    value = re.sub(r"^(get|bring) (.+) (?:up|open|running)$", r"open \2", value)
    value = re.sub(r"^(?:get|bring(?! up )|fire up|start up|pop open|load) ", "open ", value)
    value = re.sub(r"^(open|launch|start|bring up|pull up) both ", r"\1 ", value)
    value = re.sub(r"\b(?:a blank |a |my )(?=note ?pad|calculator)", "", value)
    prefer_apps = value.endswith(" app") or text.startswith((
        "fire up ", "start up ", "run ", "launch ", "mind launching ", "mind starting "))
    steps = controls(value.removesuffix(" app"), prefer_apps=prefer_apps)
    if steps and len(steps) <= 8 and all(s["action"] == "open_app" for s in steps):
        requested = {}
        for step in steps:
            name = step["parameters"]["app_name"]
            requested.setdefault(APP_EXECUTABLE_MAP[name], name)
        return tuple(requested.values())
    return ()


def work_selection(text):
    """Parse only a list of known apps and an optional Today view."""
    selection = re.sub(r"^(?:just|only) ", "", text).removesuffix(" for now")
    parts = re.split(r", (?:and )?| and ", selection.removeprefix("open "))
    views = {"today", "today's tasks", "my tasks"}
    apps = [part for part in parts if part not in views]
    today = len(apps) != len(parts)
    if not apps:
        return Plan(today=True, work=True)
    if all(apps) and (names := app_names("open " + " and ".join(apps))):
        return Plan(names, today=today, work=True)
    return None


def work_summary(plan):
    return ", ".join(plan.apps + (("Today",) if plan.today else ()))


async def local_math_choice(request, expected):
    """The model chooses a label only. No model-supplied values, targets or commands."""
    import app_access
    from config import config
    from brain.local_llm import generate_local

    if not config.LOCAL_LLM_ENABLED or not app_access.allowed("local_ai"):
        return False
    schema = {"type": "object", "additionalProperties": False, "required": ["operation"],
              "properties": {"operation": {"type": "string", "enum": [expected, "clarify"]}}}
    try:
        reply = await generate_local(request, {
            "response_schema": schema, "response_mime_type": "application/json", "temperature": 0,
            "system_instruction": "Classify the whole request. calculate means answer only. "
            "calculate_notepad means calculate and propose entering the result in Notepad. "
            "Choose clarify for questions about capabilities, conditions, negation or unrelated work."})
        return json.loads(reply.text) == {"operation": expected} and app_access.allowed("local_ai")
    except Exception:
        return False


async def calculation_request(text):
    """Require a complete numeric expression and a fully specified optional destination."""
    split = re.fullmatch(r"(.+?),? (?:and then|then|and) (?:put|enter|write|type|paste) "
                         r"(?:it|that|the (?:answer|result|number)) (?:in|into) note ?pad(?: for me)?", text)
    expression = split[1] if split else text
    wrapper = re.fullmatch(r"(?:help me (?:figure out|solve|work out)|i (?:need|want) (?:the )?"
                           r"(?:answer|result) (?:to|for)|figure out|solve for me) (.+)", expression)
    if not split and not wrapper:
        return None
    question = wrapper[1] if wrapper else expression
    result = answer(question)
    if not result or not re.fullmatch(r"-?\d+(?:\.\d+)?\.", result):
        if split or re.search(r"\d", question):
            return Plan(reply="Please give one calculation and, if needed, ask to put the result in Notepad.")
        return None
    if wrapper:
        expected = "calculate_notepad" if split else "calculate"
        if not await local_math_choice(text, expected):
            return Plan(reply="Please say Calculate followed by the expression. Nothing was opened.")
    if split:
        return Plan(value=result[:-1], reply=f"{result} Put {result[:-1]} into Notepad?")
    return Plan(reply=result)


async def suggest(text, candidates):
    """Local model can only propose a question about explicitly mentioned apps."""
    import app_access
    from config import config
    from brain.local_llm import generate_local
    if not config.LOCAL_LLM_ENABLED or not app_access.allowed("local_ai"):
        return ()
    schema = {"type": "object", "additionalProperties": False, "required": ["apps"],
              "properties": {"apps": {"type": "array", "maxItems": len(candidates),
                                      "items": {"type": "string", "enum": list(candidates)}}}}
    try:
        result = await generate_local(json.dumps({"request": text, "choices": candidates}),
                                      {"response_schema": schema, "response_mime_type": "application/json",
                                       "temperature": 0, "system_instruction":
                                       "Select requested app launches in order. For questions, conditions, "
                                       "negation or other actions return an empty list."})
        data = json.loads(result.text)
        if (isinstance(data, dict) and set(data) == {"apps"} and isinstance(data["apps"], list)
                and tuple(data["apps"]) == candidates):
            return candidates
    except Exception:
        pass
    return ()


class Dialogue:
    """Only the immediately preceding relevant turn can supply a reference."""
    def __init__(self):
        self.clear()

    def clear(self):
        self.expires = 0
        self.number = ""
        self.launched = False
        self.proposal = ()
        self.pending = ""
        self.work = None
        self.remaining: LaunchRecovery | None = None
        self.repeat: RoutineSuggestion | None = None
        self.conditional_app = ""
        self.folder = ""
        self.invoice = None
        self.app_choices = None
        self.screen_choices: tuple[tuple, str, Choices] | None = None
        self.availability = None
        self.editor: EditorReference | None = None

    def remember(self, **fields):
        self.clear()
        self.expires = time.monotonic() + 90
        for key, value in fields.items():
            setattr(self, key, value)

    def routine_followup(self, text, routine, awaiting_time):
        from awareness.reminders import DURATION, parse

        if text in {"cancel", "never mind", "no", "no thanks"}:
            return Plan(reply="Cancelled. Nothing saved or opened.")
        if text in {"save it", "save for later", "save the routine"}:
            return Plan(routine=routine)
        choice = re.fullmatch(r"(?:remind me(?: once)?|(?:set |give me )?(?:a )?one[- ]time reminder)"
                              r"(?: (?:for )?(.+))?", text)
        value = (choice[1] or "") if choice else text
        if choice and (re.search(r"\b(?:to|about)\b", value) or
                       re.search(r"\b(?:days? before|due date)\b", value)):
            return None  # An independent reminder keeps its own label and timing.
        clock = normalize_numbers(value)
        clock = re.sub(r"^(?:at )?(.+?) (today|tomorrow)$", r"\2 at \1", clock)
        clock = re.sub(r"([ap])\.m$", r"\1m", clock)
        match = re.fullmatch(r"(?:(today|tomorrow) )?(?:at )?(\d{1,2}(?::\d{2})? *(?:am|pm)?)", clock)
        relative = re.fullmatch(r"in " + DURATION, value)
        if not choice and not (awaiting_time and (match or relative)):
            return None
        prompt = "What time for one reminder? Try tomorrow at 9 AM or today at 18:30. Nothing will open."
        if match or relative:
            when = value
            if match:
                when = (f"{match[1]} " if match[1] else "") + f"at {match[2]}"
            try:
                parsed = parse(f"remind me {when} to Open apps", time.time())
                if parsed:
                    return Plan(routine=routine, reminder_due=parsed[0])
            except ValueError as exc:
                prompt = str(exc) + " " + prompt
        self.remember(repeat=routine, pending="routine_time")
        return Plan(reply=prompt)

    async def resolve(self, request, body):
        if time.monotonic() >= self.expires:
            self.clear()
        previous = vars(self).copy()
        self.clear()
        if request.mode != "command" or request.speech == "uncertain":
            return None
        text = " ".join(request_body(body).casefold().replace("’", "'").split()).rstrip("!?. ")
        if len(text) <= 200 and (meeting := parse_meeting(text, previous["availability"])):
            return Plan(meeting=meeting)
        if re.match(r"^append\b", text) and "same notepad" in text:
            literal = re.fullmatch(r'append ["“]([^"“”\r\n]{1,300})["”] to (?:the )?same notepad (?:tab|document)[.!?]?',
                                   request_body(body), re.I)
            if not literal or not literal[1].strip():
                return Plan(reply='Try Append "more text" to the same Notepad tab.')
            if not previous["editor"]:
                return Plan(reply="No verified Notepad tab is available. Nothing entered.")
            return Plan(value=literal[1], editor=previous["editor"])
        if previous["app_choices"]:
            if text in {"no", "cancel", "never mind"}:
                return Plan(reply="Cancelled. Nothing opened.")
            if choice := re.fullmatch(r"(?:(?:choose|use) )?(?:number )?(\d{1,2}|one|two|three|four|five)", text):
                query, options = previous["app_choices"]
                words: list[str] = list("zero one two three four five".split())
                number = int(choice[1]) if choice[1].isdigit() else words.index(choice[1])
                if 1 <= number <= len(options):
                    return Plan(launch_query=query, selection=options[number - 1])
                return Plan(reply="Invalid selection. Ask for the installed app again.")
        if requested := re.fullmatch(r"(?:open|launch|start) (?:the )?installed (?:app|application)(?: (.+))?", text):
            name = re.sub(r"^(?:named|called) ", "", requested[1] or "").removesuffix(" please")
            if (not re.fullmatch(r"[\w][\w +#()-]{1,69}", name) or " -" in name
                    or re.search(r"\b(?:and|then|if|unless|without|except|but|not|never|with)\b", name)):
                return Plan(reply="Give one installed app name without arguments. Nothing opened.")
            if names := app_names("open " + name):
                return Plan(names)
            return Plan(launch_query=name)
        if (query := app_query(text)) is not None:
            if not query:
                return Plan(reply="Give a short app name, for example Find installed apps named Studio.")
            return Plan(installed_query=query)
        # Never pass a local search to the general web-search fallback.
        local_search = re.match(
            r"^search (?:(?:my )?(?:downloads|documents|desktop)\b|for files\b|.{1,100}? for files\b)", text)
        if local_search:
            if len(text) <= 512:
                lookup = parse_lookup(text, previous["invoice"])
                if lookup:
                    return Plan(lookup=lookup)
            return Plan(reply="Specify a short phrase and a folder, for example Search Documents for files containing rent.")
        if len(text) > 512 or not text or text.startswith(("chat:", "just talk:", "coding task", "task:")):
            return None
        text = re.sub(r",? please$", "", text)
        if re.match(r"^(?:don't|do not|never|just talk about|i (?:don't|do not) want you to)\b", text):
            from awareness.gmail import reply_request
            if reply_request(text) == ("cancel_send", ""):
                return None
            return Plan(reply="No actions taken.")
        if previous["repeat"]:
            followup = self.routine_followup(text, previous["repeat"], previous["pending"] == "routine_time")
            if followup:
                return followup
        if help_request := re.fullmatch(
                r"(?:how (?:do|can) i|(?:tell me |show me |mind telling me )?how to) (?:open|launch|start|bring up) (.+)", text):
            names = app_names("open " + help_request[1].removesuffix(" myself"))
            if len(names) == 1:
                return Plan(reply="Press the Windows key, type " + names[0].title() + " and press Enter.")
        if re.fullmatch(r"(?:open|launch|start) (?:it|that|them)(?: for me| now)?[.!?]?", text):
            return Plan(reply="Which app should I open?")
        conditional = re.fullmatch(r"(?:only )?(open|start|launch) ([\w ]+?) (?:only )?if (.+) exists", text)
        if conditional and (names := app_names(conditional[1] + " " + conditional[2])) and len(names) == 1:
            self.remember(conditional_app=names[0])
            return Plan(reply=f"Which file should I check before opening {names[0]}? Give a path like Documents/Report.txt.")
        if previous["conditional_app"]:
            name = previous["conditional_app"]
            if change := re.fullmatch(r"(?:actually,? )?use (documents|desktop|downloads)", text):
                self.remember(conditional_app=name, folder=change[1].title())
                return Plan(reply=f"Which file in {self.folder} should I check before opening {name}?")
            path = re.sub(r"^(?:actually,? )?use ", "", body.strip(), flags=re.I).strip('"')
            if previous["folder"] and "/" not in path and "\\" not in path:
                path = previous["folder"] + "/" + path
            if re.fullmatch(r"(?:documents|desktop|downloads)[\\/][\w -]{1,120}\.(?:txt|md|pdf|docx|csv|xlsx)", path, re.I):
                return Plan((name,), condition=path)
            if previous["folder"] and re.match(
                    r"^every (?:morning|evening|day),? (?:i (?:want|need) to )?open ", text):
                return None  # Let the standard routine review handle a new request.
            if "/" in path or "\\" in path:
                return Plan(reply="Please use a supported file directly in Documents, Desktop or Downloads.")
        if (re.match(r"^(?:only )?(?:open|start|launch|pull up|bring up|get) .*\b(?:if|unless|provided|only when)\b", text)
                and not re.match(r"^open notepad (?:and|then) type ", text)):
            return Plan(reply="I can only check whether a named file exists before opening an app.")
        if text == "resume launches" or text.startswith("resume launches:") or text == "skip missing app":
            pending = previous["remaining"]
            if not pending:
                return Plan(reply="No pending launches.")
            if text == "skip missing app":
                if not pending.missing or len(pending.apps) < 2:
                    return Plan(reply="There are no later apps to open.")
                return Plan(pending.apps[1:], today=pending.today, routine_source=pending.routine_source)
            if text not in {"resume launches", pending.command().casefold()}:
                return Plan(reply="Those launches are no longer pending. Ask for the apps again.")
            return Plan(pending.apps, today=pending.today, routine_source=pending.routine_source)
        override = re.fullmatch(
            r"(?:today,? skip|(?:start work|get me ready for work|prepare for work),? (?:without|but skip|except)) (.+)",
            text)
        if override and excludes_execution(override[1]):
            return Plan(reply="Please name only the apps to skip. Nothing opened.")
        if not override and excludes_execution(text):
            return None
        if lookup := parse_lookup(text, previous["invoice"]):
            return Plan(lookup=lookup)
        if text in {"save it", "save for later", "save the routine"}:
            if text != "save it":
                return Plan(reply="Choose a verified launch on Home or ask me to save a routine.")
        edit = re.fullmatch(r"(?:change|set|edit) my work preference(?: to (.+))?", text)
        correction = (re.fullmatch(r"(?:actually,? )?use (.+?) instead", text)
                      if previous["pending"] == "review_work" else None)
        work_commands = {"get me ready for work", "start work", "prepare for work",
                         "show my work preference", "forget my work preference"}
        if text.removesuffix(" for me") in work_commands:
            text = text.removesuffix(" for me")
        editing = previous["pending"] == "edit_work" and text not in work_commands and not override
        if edit or correction or editing:
            selection = edit[1] if edit else correction[1] if correction else text
            if selection in {"cancel", "never mind", "stop"}:
                return Plan(reply="Work preference unchanged.")
            if selection and (draft := work_selection(selection)):
                self.remember(work=draft, pending="review_work")
                return Plan(reply=f"Proposed work preference: {work_summary(draft)}. "
                            "Say Save my work preference or Cancel. Nothing opened.")
            if edit and not selection:
                self.remember(pending="edit_work")
            else:
                return Plan(reply="No changes made. Try Change my work preference to Notepad and Calculator.")
            return Plan(reply="Which apps should I remember? For example, Notepad and today's tasks.")
        if previous["pending"] == "review_work":
            if text in {"cancel", "no", "stop", "never mind"}:
                return Plan(reply="Work preference unchanged.")
            if text in {"yes", "yes please", "go ahead", "save it"}:
                self.remember(work=previous["work"], pending="review_work")
                return Plan(reply="Say Save my work preference to keep these apps, or Cancel.")
        if override or text in work_commands:
            from executor.desktop_data import setting, routines
            if text == "start work" and text in routines():
                return None
            if text == "forget my work preference":
                return Plan(forget_work=True)
            saved = setting("work_apps")
            if isinstance(saved, dict) and isinstance(saved.get("apps"), list):
                from executor.system_ops import APP_EXECUTABLE_MAP
                apps = tuple(saved["apps"])
                if len(apps) > 8 or not all(isinstance(a, str) and a in APP_EXECUTABLE_MAP for a in apps):
                    return Plan(reply="Please forget the invalid work preference and choose apps again.")
                today = saved.get("today") is True
                if text == "show my work preference":
                    return Plan(reply=f"Saved for work: {work_summary(Plan(apps, today=today))}. "
                                "Say Change my work preference to edit it.")
                if override:
                    skip = work_selection(override[1])
                    if not skip:
                        return Plan(reply="I couldn't identify everything to skip. Nothing opened. Try Start work without Calculator.")
                    excluded = {APP_EXECUTABLE_MAP[name] for name in skip.apps}
                    if not excluded.issubset({APP_EXECUTABLE_MAP[name] for name in apps}) or (skip.today and not today):
                        return Plan(reply="That isn't in your work preference. Nothing opened.")
                    apps = tuple(a for a in apps if APP_EXECUTABLE_MAP[a] not in excluded)
                    today = today and not skip.today
                return Plan(apps, today=today, work=True, reply="" if apps else "No apps to open.")
            if override or text == "show my work preference":
                return Plan(reply="No work preference saved.")
            self.remember(pending="work")
            return Plan(reply="What do you want open? For example, Chrome and today’s tasks.")
        if previous["pending"] == "work":
            if chosen := work_selection(text):
                return chosen
        if text in {"remember that for next time", "remember this for next time", "save my work preference"}:
            if previous["work"]:
                return Plan(previous["work"].apps, today=previous["work"].today, save_work=True)
            return Plan(reply="Ask me to get ready for work first, then tell me what to remember.")
        if previous["proposal"] and text in {"yes", "yes please", "open them", "go ahead"}:
            return Plan(previous["proposal"])
        if previous["pending"] == "review_number":
            if text in {"yes", "yes please", "go ahead", "put it in notepad"}:
                return Plan(("notepad",), value=previous["number"])
            if text in {"no", "cancel", "stop", "never mind"}:
                return Plan(reply="Cancelled. Nothing entered.")
        if re.fullmatch(r"(?:put|type|enter|write|paste) (?:that|it|(?:that|the|this) "
                        r"(?:number|answer|result|figure|value)) (?:in|into|on) note ?pad(?: for me)?", text):
            if previous["number"]:
                return Plan(("notepad",), value=previous["number"])
            self.remember(pending="number")
            return Plan(reply="Which number should I put in Notepad?")
        if previous["pending"] == "number":
            number = re.fullmatch(r"(?:actually,? )?(?:use )?(-?\d{1,32}(?:\.\d{1,12})?)(?: instead)?", text)
            if number:
                return Plan(("notepad",), value=number[1])
        if previous["launched"] and text.startswith(("what about ", "how about ")):
            proposal = text.split(" ", 2)[2].removeprefix("opening ")
            apps = app_names("open " + re.sub(r" (?:too|as well)$", "", proposal))
            if apps:
                self.remember(proposal=apps)
                return Plan(reply="Open " + " and ".join(apps) + "?")
        follow = re.fullmatch(r"(?:and|also) (.+?)(?: too| as well)?|(.+?) (?:too|as well)", text)
        if follow:
            target = (follow[1] or follow[2]).removeprefix("add ")
            apps = app_names("open " + target) or app_names(target)
            if apps:
                return Plan(apps) if previous["launched"] else Plan(reply="What would you like me to open?")
        if result := followup_answer(text, previous["number"]) or answer(text):
            if re.fullmatch(r"-?\d+(?:\.\d+)?\.", result):
                self.remember(number=result[:-1])
            return Plan(reply=result)
        if calculation := await calculation_request(text):
            if calculation.value:
                self.remember(number=calculation.value, pending="review_number")
            elif re.fullmatch(r"-?\d+(?:\.\d+)?\.", calculation.reply):
                self.remember(number=calculation.reply[:-1])
            return calculation
        for split in re.finditer(r",? (?:and then|and|then) (?:tell me |calculate |work out )?", text):
            if not (apps := app_names(text[:split.start()])):
                continue
            question = re.sub(r"^what (.+) is$", r"\1", text[split.end():])
            if result := answer(question):
                if re.fullmatch(r"-?\d+(?:\.\d+)?\.", result):
                    self.remember(number=result[:-1])
                return Plan(apps, reply=result)
        if apps := app_names(text):
            return Plan(apps)
        if re.fullmatch(r"i (?:need|want) (.+?)[,.]? (?:bring|pull|get) them both up", text):
            names = re.sub(r"[,.]? (?:bring|pull|get) them both up$", "", text)
            if apps := app_names("open " + names.split(" ", 2)[2]):
                return Plan(apps)
        # Limit model exposure to short, app-related requests with no payload.
        if (len(text) <= 120 and re.fullmatch(
                r"(?:i need|i want|i could (?:really )?use|give me|let's use|bring|pull|get|open up|fire up|load) [a-z ,]+", text)
                and not re.search(r"\b(?:type|write|file|send|save|search|delete|close|if|without|except|not)\b", text)):
            from executor.system_ops import APP_EXECUTABLE_MAP
            aliases = "|".join(re.escape(app) for app in sorted(APP_EXECUTABLE_MAP, key=len, reverse=True))
            candidates = tuple(dict.fromkeys(re.findall(rf"\b(?:{aliases})\b", text.replace("note pad", "notepad"))))
            if not candidates or len(candidates) > 8:
                return None
            if await suggest(text, candidates):
                self.remember(proposal=candidates)
                return Plan(reply="Open " + " and ".join(candidates) + "?")
            return Plan(reply="Which apps should I open? Try “Open Notepad and Calculator”.")
        return None
