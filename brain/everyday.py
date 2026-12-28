"""Small, deterministic answers for common questions, independent of model access."""
import ast
from datetime import date, datetime, timedelta
from decimal import Decimal, DecimalException, localcontext
import operator
import re

from awareness.reminders import NUMBERS

_SPOKEN = {k: v for k, v in NUMBERS.items() if k not in {"a", "an"}}
_SPOKEN.update({k: 10 * i for i, k in enumerate(("seventy", "eighty", "ninety"), 7)})
_SPOKEN.update({f"{tens} {ones}": a + b for tens, a in list(_SPOKEN.items()) if a in (70, 80, 90)
                for ones, b in _SPOKEN.items() if 0 < b < 10})
_NUMBER_WORDS = re.compile(r"\b(?:" + "|".join(sorted(_SPOKEN, key=len, reverse=True)).replace(" ", "[ -]") + r")\b")


def normalize_numbers(text):
    """Handle common spoken numbers in questions without touching names or dictated text."""
    text = _NUMBER_WORDS.sub(lambda m: str(_SPOKEN[m[0].replace("-", " ")]), text)
    return re.sub(r"\b([1-9]) hundred(?: (?:and )?(\d{1,2}))?\b",
                  lambda m: str(100 * int(m[1]) + int(m[2] or 0)), text)

NUMBER = r"-?(?:\d{1,15}(?:\.\d{1,10})?|\.\d{1,10})"
PREFIX = r"(?:(?:what is|what's|whats|how much is|calculate|compute|work out|tell me|convert)\s+)?"
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
WORDS = {"plus": "+", "minus": "-", "multiplied by": "*", "times": "*", "divided by": "/", "over": "/",
         "x": "*", "×": "*", "÷": "/", "−": "-", "to the power of": "**", "^": "**"}
UNIT_GROUPS = (
    {"mm millimeter millimetre": ".001", "cm centimeter centimetre": ".01", "m meter metre": "1",
     "km kilometer kilometre": "1000", "in inch inches": ".0254", "ft foot feet": ".3048",
     "yd yard": ".9144", "mi mile": "1609.344"},
    {"mg milligram": ".001", "g gram": "1", "kg kilogram kilo": "1000", "lb lbs pound": "453.59237",
     "oz ounce": "28.349523125"},
    {"ml milliliter millilitre": ".001", "l liter litre": "1", "us gallon": "3.785411784"},
    {"sec second s": "1", "min minute": "60", "hour hr": "3600", "day": "86400", "week": "604800"},
    {"c celsius": "1", "f fahrenheit": "1", "k kelvin": "1"},
)
UNITS = {alias: (i, names.split()[0], Decimal(factor))
         for i, group in enumerate(UNIT_GROUPS) for names, factor in group.items()
         for alias in ([names] if names == "us gallon" else names.split())}


def unit(name):
    name = re.sub(r"^(?:degrees?\s+|°\s*)", "", name)
    return UNITS.get(name) or (UNITS.get(name[:-1]) if name.endswith("s") else None)


def display(value):
    if not value.is_finite() or abs(value) >= Decimal("1e24"):
        raise ValueError
    if value and abs(value) < Decimal("1e-8"):
        return format(value.normalize(), ".7g")
    return format(value, ".8f").rstrip("0").rstrip(".") if value else "0"


def conversion(number, source, target):
    a, b = unit(source), unit(target)
    if not a or not b:
        return None
    if a[0] != b[0]:
        return "Those are different kinds of units. Try two lengths, weights, volumes, temperatures or times."
    value = Decimal(number)
    if a[0] == 4:
        if a[1] == "f":
            value = (value - 32) * 5 / 9
        if a[1] == "k":
            value -= Decimal("273.15")
        if value < Decimal("-273.15"):
            return "That temperature is below absolute zero."
        if b[1] == "f":
            value = value * 9 / 5 + 32
        if b[1] == "k":
            value += Decimal("273.15")
    else:
        value = value * a[2] / b[2]
    return f"{number} {source} is {display(value)} {target}."


def expression(text):
    """Only traverse bounded numeric syntax. Never evaluate code or call functions."""
    for word, symbol in WORDS.items():
        text = re.sub(r"\b" + word + r"\b", symbol, text) if word.isalpha() or " " in word else text.replace(word, symbol)
    text = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", text)
    if not re.fullmatch(r"[\d+*/. ()\-]+", text) or not re.search(r"\d", text):
        return None
    if not re.search(r"\d\s*[+\-*/)]", text) or text.count("(") > 12:
        return None

    def visit(node):
        if isinstance(node, ast.Constant):
            token = ast.get_source_segment(text, node)
            if token and re.fullmatch(NUMBER, token):
                return Decimal(token)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            return (-1 if isinstance(node.op, ast.USub) else 1) * visit(node.operand)
        if isinstance(node, ast.BinOp):
            a, b = visit(node.left), visit(node.right)
            if type(node.op) in OPS:
                return OPS[type(node.op)](a, b)
            if isinstance(node.op, ast.Pow) and abs(b) <= 12 and b == int(b):
                return a ** int(b)
        raise ValueError

    tree = ast.parse(text, mode="eval")
    if len(list(ast.walk(tree))) > 75:
        raise ValueError
    return display(visit(tree.body)) + "."


def calendar(text, today):
    for offset, when in ((0, "today"), (1, "tomorrow"), (-1, "yesterday")):
        if text in {f"what day is {when}", f"what day was {when}", f"what day is it {when}",
                    f"what day will it be {when}", f"what's {when}'s date", f"what is {when}'s date",
                    f"what is the date {when}", f"what's the date {when}", f"what date is {when}"} or (
            not offset and text in {"what's today's date", "what is today's date", "today's date", "todays date",
                                    "what day is it", "what is the date", "what's the date", "what date is it",
                                    "tell me today's date", "what day of the week is it", "what day is it today"}):
            return (today + timedelta(days=offset)).strftime("%A, %B %d, %Y.")
    m = re.fullmatch(r"(?:(?:what (?:day|date) (?:will it be|was it|is it|is)) )?(in )?(\d{1,5}) (days?|weeks?)( ago| from (?:today|now))?", text)
    if m and (m[1] or m[4]):
        delta = int(m[2]) * (7 if m[3].startswith("week") else 1)
        return (today + timedelta(days=-delta if m[4] == " ago" else delta)).strftime("%A, %B %d, %Y.")
    m = re.fullmatch(r"how many days (?:until|till|to|since) ([a-z]+) (\d{1,2})(?:st|nd|rd|th)?(?:,? (\d{4}))?", text)
    if m:
        since = " since " in text
        try:
            # Use a leap year to validate the month/day, then find the nearest occurrence.
            base = datetime.strptime(f"{m[1]} {m[2]} 2000", "%B %d %Y").date()
            if m[3]:
                d = base.replace(year=int(m[3]))
            else:
                for offset in range(9):
                    try:
                        d = base.replace(year=today.year + (-offset if since else offset))
                    except ValueError:
                        continue
                    if (d <= today if since else d >= today):
                        break
                else:
                    raise ValueError
        except (ValueError, OverflowError):
            return "Use a valid date with a full month name, like March 15, 2030."
        count = abs((d-today).days)
        return f"{count} {'day' if count == 1 else 'days'} {'since' if d < today or (since and d == today) else 'until'} {d:%B %d, %Y}."


def answer(request, today=None):
    if len(request) > 200:
        return None
    text = " ".join(request.lower().replace("’", "'").split()).rstrip("?! .")
    text = re.sub(r"(?:,? please| for me)$", "", text)
    text = re.sub(r"^what does (.+) (?:come to|equal)$", r"\1", text)
    text = re.sub(r"^(?:can you |could you |please |tell me )+", "", text)
    text = re.sub(r"\bper cent\b", "percent", text)
    text = re.sub(r"(?<![a-z])k[. ]+m\.?(?=\s|$)", "km", text)
    text = re.sub(r"\bkilo[ -]met(er|re)s?\b", "km", text)
    text = re.sub(r",\s+(?=(?:to|into|of|in)\b)", " ", text)
    text = normalize_numbers(text)
    text = re.sub(r"(?<=\d)\s*%\s*(of|off)(?=\s|[-.\d])\s*", r"% \1 ", text)
    result = calendar(text, today or date.today())
    if result:
        return result
    text = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", text)
    text = re.sub("^" + PREFIX, "", text)
    text = re.sub(r"\bhalf (?:a|an) (?=[a-z])", "0.5 ", text)
    try:
        with localcontext() as ctx:
            ctx.prec, ctx.Emax, ctx.Emin = 40, 80, -80
            m = re.fullmatch(rf"({NUMBER})\s*([a-z° ]+?) (?:to|in|into) ([a-z° ]+)", text)
            if m:
                return conversion(*m.groups())
            m = re.fullmatch(rf"how many ([a-z ]+?) (?:are (?:there )?)?in ({NUMBER})\s*([a-z ]+)", text)
            if m:
                return conversion(m[2], m[3], m[1])
            m = re.fullmatch(rf"({NUMBER})\s*(?:%|percent) (of|off|tip on) ({NUMBER})", text)
            if m:
                amount = Decimal(m[3])
                part = amount * Decimal(m[1]) / 100
                if m[2] == "tip on":
                    return f"Tip {display(part)}. Total {display(amount + part)}."
                return display(amount - part if m[2] == "off" else part) + "."
            if m := re.fullmatch(rf"(?:a |1 )?(half|third|quarter) of ({NUMBER})", text):
                divisor = {"half": 2, "third": 3, "quarter": 4}[m[1]]
                return display(Decimal(m[2]) / divisor) + "."
            if m := re.fullmatch(rf"(double|triple) ({NUMBER})", text):
                factor = 2 if m[1] == "double" else 3
                return display(Decimal(m[2]) * factor) + "."
            m = re.fullmatch(rf"(?:split|divide) (?:a bill of )?({NUMBER}) (?:(?:evenly|equally) )?"
                             r"(?:by|among|between|across|into) (\d{1,6})(?: people| ways| parts)?(?: equally| evenly)?", text)
            if m:
                return display(Decimal(m[1]) / int(m[2])) + (" each." if text.startswith("split") else ".")
            text = re.sub(rf"^({NUMBER}) (square|cube)d$", r"\2 of \1", text)
            m = re.fullmatch(rf"(?:the )?(square root|square|cube) of ({NUMBER})", text)
            if m:
                x = Decimal(m[2])
                return display(x.sqrt() if m[1] == "square root" else x ** (2 if m[1] == "square" else 3)) + "."
            m = re.fullmatch(r"(?:the )?(average|mean|sum|total) of (.+)", text)
            if m:
                parts = re.split(r",\s*(?:and )?|\s+and\s+", m[2])
                if len(parts) > 1 and all(re.fullmatch(NUMBER, part) for part in parts):
                    total = sum(map(Decimal, parts))
                    return display(total / len(parts) if m[1] in ("average", "mean") else total) + "."
            return expression(text)
    except (DecimalException, ValueError, SyntaxError, ZeroDivisionError, OverflowError):
        return "I couldn't calculate that. Check the numbers, operators and any division by zero."
