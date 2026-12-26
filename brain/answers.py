"""Formatting and grounding for direct, tool-free questions."""
import re
from secrets import choice

# Short offline writing aids for common intensifiers.
STRONG_WORDS = {
    "tired": ("exhausted", "worn out", "drained", "weary"),
    "angry": ("furious", "enraged", "livid", "incensed"),
    "cold": ("freezing", "icy", "frigid", "bitterly cold"),
    "hot": ("scorching", "sweltering", "blazing", "boiling hot"),
    "hungry": ("famished", "ravenous", "starving", "extremely hungry"),
    "happy": ("delighted", "thrilled", "overjoyed", "elated"),
    "sad": ("heartbroken", "deeply unhappy", "miserable", "despondent"),
    "fast": ("rapid", "swift", "lightning-fast", "speedy"),
    "important": ("crucial", "vital", "essential", "critical"),
}
RIDDLES = (
    ("I get shorter while I give you light. What am I?", "A burning candle."),
    ("I have a spine and many leaves, yet I am neither animal nor tree. What am I?", "A book."),
    ("Pull me apart to get a little closer to the sky. My steps fold together. What am I?", "A folding ladder."),
)

# Review sources and limitations in docs/answer-quality.md.
NOTES = (
    (r"passkeys?", "A passkey is a credential based on a key pair scoped to a site. A device or "
     "credential manager signs a challenge with the private key. The site verifies with the public "
     "key. A password is a shared secret. Distinguish a credential from its storage."),
    (r"basil", "Fresh cut basil is sensitive to chilling. Keep stems in water away from direct sun "
     "at cool room temperature for a few days, changing water daily. Avoid an ordinary cold fridge."),
    (r"ice|freez(?:e|ing)", "At ordinary pressure ice has an open crystal lattice. Melting absorbs "
     "heat and lets water molecules move past one another and pack closer together on average. "
     "Liquid water is denser than ice near the melting point. Volume decreases. Mass stays constant."),
    (r"altitudes?|elevation|mountain(?:s|tops)?", "In the lower atmosphere, pressure decreases with "
     "height. Rising air expands, doing work and cooling. Sunlight warms the ground which heats air "
     "from below. Temperature inversions are possible."),
    (r"induction", "Induction cooktops use a magnetic field to heat compatible pans directly. "
     "Gas burners heat cookware with an open flame. Both offer adjustable heat, both lose some energy, "
     "and induction generally wastes less. Gas accepts a wider range of cookware."),
)


def direct_question(text):
    """Called after local tools. Keep follow-up, action and account requests on their normal routes."""
    return bool(re.match(
        r"^(?:why (?:is|are|do|does)|what (?:happens|does|causes|makes|is the difference)|"
        r"what(?:'s| is) the (?:difference|capital|meaning|opposite|plural|past tense)|"
        r"which (?:country|planet|animal|word|city)|who (?:wrote|painted|invented)|"
        r"how (?:do|does|can|would) (?:i|you|a|an|the)|explain|compare|define|translate|"
        r"tell me a (?:joke|riddle|story)|give me .{0,30}(?:alternatives|synonyms|names|examples)|"
        r"help me (?:plan|organize)|rewrite|summarize|write .{0,32}(?:bullet points|poem|haiku)|"
        r"what(?:'s| is) a (?:polite|good|simple|quick|nice|better) way)\b", text, re.I)
        and not re.search(r"\b(?:my screen|my files?|my inbox|my email|my reminders|my updates|"
                          r"open|launch|save|send|delete|rename|run|install|click|type|shut down|"
                          r"restart|set a timer|remind me|search the web)\b", text, re.I))


def local_answer(text):
    value = text.strip().rstrip(" .?!")
    reminder = re.fullmatch(r"(?:write|draft) a (?:polite |short )?reminder (?:to|for) "
                            r"(?:my |a |the )?(?:team|teammate|colleague|classmate|friend) to "
                            r"([^.!?\n]{1,140})", value, re.I)
    if reminder and not re.search(r"\b(?:and|then|also|without|include|mention)\b", reminder[1], re.I):
        return f"Please remember to {reminder[1]}. Thank you!"
    decline = re.fullmatch(r"(?:give me|write|draft) a polite refusal for "
                           r"([^.!?\n]{1,80}) without (?:excuses|giving a reason)", value, re.I)
    if decline:
        return f"Thank you for asking. I’m afraid I’ll have to decline {decline[1]}."
    if re.fullmatch(r"(?:what(?:'s| is) a polite way to|how (?:do|can) i politely) decline "
                    r"(?:an |the )?invitation without (?:giving (?:a|any) reason|explaining why)", value, re.I):
        return "Thank you for inviting me. I’m sorry I can’t make it, and I hope you have a lovely time."
    synonyms = re.fullmatch(
        r'(?:give me |suggest |list )?(one|two|three|four|[1-4]) (?:alternatives? to|synonyms? for) '
        r'["“\x27]?very ([a-z]+)["”\x27]?', value, re.I)
    if synonyms and synonyms[2].lower() in STRONG_WORDS:
        count = synonyms[1].lower()
        n = int(count) if count.isdecimal() else ["one", "two", "three", "four"].index(count) + 1
        return "\n".join("- " + item for item in STRONG_WORDS[synonyms[2].lower()][:n])
    if re.fullmatch(r"(?:give|tell) me a (?:short )?riddle (?:with|and (?:put|show|give|include)) "
                    r"(?:the |its )?(?:answer|solution)(?: below| underneath| on the next line)?", value, re.I):
        return "\n".join(choice(RIDDLES))
    if re.fullmatch(r"(?:what(?:'s| is) the difference between|compare) (?:a )?"
                    r"(?:passwords? (?:and|with) (?:a )?passkeys?|passkeys? (?:and|with) (?:a )?passwords?)",
                    value, re.I):
        return ("A password is a shared secret you enter to sign in. A passkey uses a key pair for "
                "a particular site. Your device or credential manager signs a challenge with the "
                "private key, and the site checks the signature with the public key.")
    polite = re.fullmatch(
        r'(?:rewrite|rephrase) ["“]((?:tell|show|give|help|let|call|bring|send|pass|wait|check|look|share|return) '
        r'[^.!?;"”\n]{1,90})[.!]?["”] (?:so it sounds|to (?:be|sound)|in a) (?:more )?'
        r'(?:polite|respectful|courteous)(?: way)?', value, re.I)
    if polite:
        return f"Could you please {polite[1][0].lower()}{polite[1][1:]}?"
    apology = re.fullmatch(r"(?:write|draft|compose) (?:a |an )?(?:one|1)[- ]sentence apology "
                           r"for ([a-z]+ing [^.!?\n]{1,65})(?:[.!?] (?:text only|just the text))?", value, re.I)
    if apology and not re.search(r"\b(?:and|also|include|mention|with|but|without|add)\b", apology[1], re.I):
        return f"I'm sorry for {apology[1]}."
    # A short extractive summary avoids dropping a qualifier shared by several actions.
    summary = re.fullmatch(r"(?:(?:write|give me) (?:two|2) bullet points summarizing (?:this|the) note|"
                           r"summari[sz]e (?:this|the) note in (?:two|2) bullet points):\s+"
                           r"([^.!?\n]{1,100})\.\s+([^.!?\n]{1,100})\.\s+(Both [^.!?\n]{1,80})\.?", text, re.I)
    if summary:
        return f"- {summary[1]}.\n- {summary[2]}. {summary[3]}."
    order = re.fullmatch(r"(?:which|what) (?:word )?(?:comes|goes) first "
                         r"(?:in (?:the )?dictionary|in alphabetical order|alphabetically)"
                         r"[:,]? ([a-z]+) (?:or|and) ([a-z]+)", value, re.I)
    if order:
        a, b = sorted(order.groups(), key=str.casefold)
        if a.casefold() == b.casefold():
            return "They are the same word when case is ignored."
        return f"{a} comes before {b} in alphabetical order."
    words = re.fullmatch(r"sort (?:these |the )?(?:words )?(?:alphabetically|in alphabetical order)"
                         r"[:,] ([a-z]+(?:, *[a-z]+){1,49})", value, re.I)
    if words:
        return ", ".join(sorted(map(str.strip, words[1].split(",")), key=str.casefold))
    edit = re.fullmatch(r"(?:how (?:do|can|would) i |what(?:'s| is) the (?:keyboard )?shortcut (?:for|to) )"
                        r"(undo|redo|cut|copy|paste|select all)(?: an? (?:edit|change|selection))?"
                        r" (?:in|on) (?:most )?windows(?: apps| applications)?", value, re.I)
    if edit:
        key = {"undo": "Z", "redo": "Y", "copy": "C", "paste": "V", "cut": "X", "select all": "A"}
        return f"Use Ctrl+{key[edit[1].lower()]} in most Windows editors. Shortcuts can vary by app."
    return None


def guidance(text):
    """Supplement the assistant policy with just the material relevant to this turn."""
    hints = ["Answer directly. Give the requested content, without an introduction or follow-up. "
             "Do not invent facts, excuses, reasons or deadlines. Respect exclusions. "
             "Be concise and use the user's language."]
    for pattern, note in NOTES:
        if re.search(r"\b(?:" + pattern + r")\b", text, re.I):
            hints.append("Use only if relevant. " + note)
    if re.search(r"\b(?:whether|decide|choose|versus|compare|vs)\b", text, re.I):
        hints.append("Compare both options on practical trade-offs without inventing costs or distances. "
                     "Give a conditional recommendation if choosing. No questions.")
    if re.search(r"\b(?:plan|itinerary|schedule)\b", text, re.I):
        hints.append("Give an ordered, usable schedule with time blocks and specific activities.")
    if re.search(r"\b(?:rewrite|rephrase)\b", text, re.I):
        hints.append("Return only the rewritten text. Preserve meaning, urgency, people and times.")
    if re.search(r"\b(?:summari[sz]\w*|summary)\b", text, re.I):
        hints.append("Preserve names, actions, tense and deadlines exactly. Keep any shared deadline.")
    if re.search(r"\b(?:no reason|without (?:giving )?(?:a )?reason)\b", text, re.I):
        hints.append("Express appreciation and decline directly. Omit explanations, circumstances and excuses.")
    if re.search(r"\b(?:suggest|recommend|brainstorm)\b", text, re.I):
        hints.append("Offer specific original suggestions immediately. Do not restate the question.")
    return " ".join(hints)


def constraints(text):
    """Reinforce explicit constraints next to the question for small instruction models."""
    rules = []
    if re.search(r"\b(?:hot|warm)\b", text, re.I) and re.search(
            r"\b(?:meal|breakfast|lunch|dinner|dish|snack|food)\b", text, re.I):
        rules.append("Give one cooked dish served hot. Describe how to cook it. Exclude all forbidden ingredients.")
    if re.search(r"\b(?:choose|whether|decide)\b", text, re.I) and re.search(r"\bor\b", text, re.I):
        rules.append("Write a paragraph explaining one advantage and one drawback of each option. "
                     "Conclude when to pick each. Use no invented figures or questions.")
    if re.search(r"\b(?:games|activities)\b", text, re.I):
        rules.append("Choose familiar, low-risk activities for the specified group. Respect equipment limits.")
    if re.search(r"\b(?:lemonade|limeade)\b", text, re.I):
        rules.append("For a basic citrus drink, squeeze fresh fruit, dilute 1 part juice with 5 parts "
                     "cold water, sweeten to taste. Omit salt unless requested.")
    if re.search(r"\b(?:altitudes?|elevation|mountain(?:s|tops)?)\b", text, re.I):
        rules.append("If explaining cooling, explain only how falling pressure lets rising air expand, "
                     "do work and cool. Keep that explanation to two sentences.")
    return " ".join(rules)


def structure(text):
    """Return ordered field names with instructions, or None for an ordinary reply."""
    if re.search(r"\b(?:code only|only (?:the )?code|just (?:the )?code)\b", text, re.I):
        return ["code"], "Give only source code with indentation, no Markdown or explanation."
    if re.search(r"\briddle\b", text, re.I) and re.search(r"\b(?:answer|solution)\b", text, re.I):
        return ["riddle", "answer"], "Supply the complete riddle followed by its correct solution."
    if re.match(r"^rewrite\b", text, re.I):
        return ["rewritten_text"], "Rephrase in the requested tone without changing the urgency."
    if re.search(r"\b(?:make|prepare) (?:\w+ade|juice|coffee|tea|bread|soup|pasta|sauce|cake|pizza|jam) from scratch\b", text, re.I):
        return ["ingredients", "directions"], "If preparing food or drink give amounts and complete preparation steps."
    count = re.search(r"\b(one|two|three|four|five|six|seven|eight|nine|ten|[1-9]|10)[ -]"
                      r"(?:(?:short|quick|simple|indoor|easy|creative|different|brief|low-cost) )*"
                      r"(bullets?|bulleted points?|alternatives|synonyms|ideas|suggestions|"
                      r"names|examples|options|games|tips|ways|reasons|steps|activities)\b", text, re.I)
    if count:
        number = count[1].lower()
        words: list[str] = list("one two three four five six seven eight nine ten".split())
        n = int(number) if number.isdigit() else words.index(number) + 1
        return [f"item_{i+1}" for i in range(n)], (
            f"Give exactly {n} distinct entries, one per field, without numbering. "
            "For synonyms or alternatives, preserve meaning, tone and intensity.")
    return None
