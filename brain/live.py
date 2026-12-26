"""Explicit, read-only current conditions and scoreboards. No model-generated scores."""
import asyncio
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import math
import re
from xml.etree import ElementTree

import httpx

import app_access

GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"
CRICKET = "https://static.cricinfo.com/rss/livescores.xml"
BOARD = "https://site.api.espn.com/apis/site/v2/sports/"
LEAGUES = {
    "nba": "basketball/nba", "wnba": "basketball/wnba", "nfl": "football/nfl",
    "nhl": "hockey/nhl", "mlb": "baseball/mlb", "premier league": "soccer/eng.1",
    "la liga": "soccer/esp.1", "champions league": "soccer/uefa.champions",
    "bundesliga": "soccer/ger.1", "serie a": "soccer/ita.1", "mls": "soccer/usa.1",
}
CONDITIONS = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "fog", 48: "icy fog",
    51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle",
    57: "heavy freezing drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "heavy freezing rain", 71: "light snow", 73: "snow",
    75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers",
    82: "heavy showers", 85: "snow showers", 86: "heavy snow showers",
    95: "thunderstorms", 96: "thunderstorms with hail", 99: "heavy thunderstorms with hail",
}
LEAGUE_RE = re.compile(r"\b(" + "|".join([*LEAGUES, "epl", "cricket"]) + r")\b")
WHEN = re.compile(r"\b(?:today|tomorrow|right now|currently|now|at the moment|this evening)\b")


def request(text):
    """Accept a narrow question, never a search payload, draft, conditional or quotation."""
    value = " ".join(text.lower().replace("’", "'").split()).strip(" .?!")
    if len(value) > 160 or re.search(r"\b(?:and|then|unless|if|don't|never|instead|except|without|not)\b", value):
        return None
    value = re.sub(r"^(?:(?:can|could|would) you |please )+", "", re.sub(r",? please$", "", value))
    value = re.sub(r"^(?:tell me|give me|show me|show|check|find|get|what(?:'s| is| are)|how(?:'s| is)) ", "", value)
    value = re.sub(r"^(?:the|a|an) ", "", value)
    weather = re.match(
        r"^(?:(?:current|local|live|today's|tomorrow's|today|tomorrow) )?"
        r"(?:(?:weather|temperature|forecast|humidity|wind speed|chance of rain|rain forecast)\b|"
        r"(?:will it rain|is it raining|how (?:hot|cold|warm) is it|do i need an umbrella)\b)", value)
    if weather:
        day = 1 if "tomorrow" in value else 0
        daily = bool(day or re.search(r"\b(?:today|forecast|umbrella|chance of rain|will it rain)\b", value))
        fahrenheit = bool(re.search(r"\b(?:in )?fahrenheit$", value))
        tail = value[weather.end():]
        if re.search(r"\b(?:yesterday|last|next|weekend|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", tail):
            return "weather", ("unsupported_date", False, 0, False)
        location = re.sub(r"\s+(?:in )?(?:fahrenheit|celsius)$", "", tail)
        location = WHEN.sub("", location).strip()
        location = re.sub(r"^(?:forecast|update|report|like)\b", "", location).strip()
        location = re.sub(r"^(?:in|for|at|of)\s+", "", location).strip()
        if (not location or location in {"me", "my location", "here", "near me", "outside", "my city"}
                or not re.fullmatch(r"[^\W\d_][^\d_/\n:;!?@]{0,69}", location)
                or any(not (ch.isalpha() or ch in " .,'-") for ch in location)
                or len(location.split()) > 6 or re.search(r"\b(?:password|secret|key|email|send|open|my|address|account|call|message|from|near|file|private|token|code|is|was|means|can|should)\b", location)):
            location = ""
        return "weather", (location, daily, day, fahrenheit)
    league = LEAGUE_RE.search(value)
    if (not league or not re.search(r"\b(?:scores?|scoreboard|updates?|results?|fixtures?|games?|matches|playing)\b", value)
            or re.match(r"^(?:explain|write|draft|search|type|why|when|what if|how to|remember|open|read|who won|save|create|remind|watch|stop|follow|track|list)\b", value)):
        return None
    if len(LEAGUE_RE.findall(value)) > 1:
        return "sports", ("", "")
    key = league[0] if league[0] != "epl" else "premier league"
    team = LEAGUE_RE.sub("", value)
    team = re.sub(r"\b(?:scores?|scoreboard|updates?|results?|fixtures?|games?|match|matches|live|latest|"
                  r"current|today's|today|tonight|for|of|in|on|the|right now|now|please|playing|is|what|are|who|"
                  r"how|going|any)\b", "", team)
    return "sports", (key, " ".join(team.split()).strip(" ,-:"))


async def read(client, url, params=None):
    async with client.stream("GET", url, params=params) as response:
        response.raise_for_status()
        buf = bytearray()
        async for chunk in response.aiter_bytes():
            buf.extend(chunk)
            if len(buf) > 2_000_000:
                raise ValueError("Unexpected feed size")
        return bytes(buf)


def number(value, minimum=-150, maximum=500):
    if type(value) not in (float, int) or not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Invalid number")
    return value


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 180:
        raise ValueError("Invalid name")
    return " ".join(value.split())


async def weather(client, location, daily, day, fahrenheit):
    city, _, region = location.partition(",")
    results = json.loads(await read(client, GEOCODE, {"name": city.strip(), "count": 10, "language": "en"}))
    places = results.get("results", [])
    if region:
        places = [p for p in places if region.strip() in
                  [str(p.get(k, "")).casefold() for k in ("country", "country_code", "admin1")]]
    if not places:
        return "I couldn't find that city. Try the city name followed by a comma and the country."
    place = next((p for p in places if p["name"].casefold() == city.strip()), places[0])
    name = label(place["name"]) + ", " + label(place["country"])
    if not app_access.allowed("weather"):
        return app_access.denial("weather")
    data = json.loads(await read(client, FORECAST, {
        "latitude": number(place["latitude"], -90, 90), "longitude": number(place["longitude"], -180, 180),
        "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code",
        "forecast_days": 2, "timezone": "auto", "temperature_unit": "fahrenheit" if fahrenheit else "celsius",
    }))
    unit = "°F" if fahrenheit else "°C"
    tz = timezone(timedelta(seconds=number(data["utc_offset_seconds"], -43200, 50400)))
    now = datetime.now(tz)
    current = data["current"]
    stamp = datetime.fromisoformat(current["time"]).replace(tzinfo=tz)
    if abs((now - stamp).total_seconds()) > 5400:
        raise ValueError("Stale weather")
    portions = [name]
    if not day:
        temp = number(current["temperature_2m"])
        humidity = number(current["relative_humidity_2m"], 0, 100)
        wind = number(current["wind_speed_10m"], 0)
        portions.append(f"{stamp:%d %b %H:%M} local time, {CONDITIONS[current['weather_code']]}, "
                        f"{temp:g}{unit}, humidity {humidity:g}%, wind {wind:g} km/h")
    if daily:
        days = data["daily"]
        when = now.date() + timedelta(days=day)
        idx = days["time"].index(when.isoformat())
        high = number(days["temperature_2m_max"][idx])
        low = number(days["temperature_2m_min"][idx])
        rain = number(days["precipitation_probability_max"][idx], 0, 100)
        portions.append(f"{when:%A %d %b}, {CONDITIONS[days['weather_code'][idx]]}, "
                        f"low {low:g}{unit}, high {high:g}{unit}, precipitation chance up to {rain:g}%")
    return ". ".join(portions) + ". Source Open-Meteo."


def matches(team, names):
    if not team:
        return True
    return any(re.search(r"(?<!\w)" + re.escape(team) + r"(?!\w)", n.casefold()) for n in names)


def cricket(raw, team):
    if b"<!" in raw or b"\x00" in raw:
        raise ValueError("Unexpected XML declaration")
    channel = ElementTree.fromstring(raw).find("channel")
    if channel is None or not (published := channel.findtext("pubDate")):
        raise ValueError("Missing cricket feed date")
    stamp = parsedate_to_datetime(published)
    if abs((datetime.now(timezone.utc) - stamp).total_seconds()) > 1800:
        raise ValueError("Stale cricket feed")
    rows = []
    for item in channel.findall("item"):
        title = label(item.findtext("title"))
        sides = title.split(" v ")
        if len(sides) != 2:
            continue
        names = [re.split(r"\s+\d+/", side)[0].strip(" *").casefold() for side in sides]
        if not matches(team, names):
            continue
        score = bool(re.search(r"\b\d+/\d+\b", title))
        info = title if score else title + " (no score posted)"
        rows.append((team not in names, not score, info))
    shown = [item[2] for item in sorted(rows, key=lambda item: item[:2])[:4]]
    result = ". ".join(shown) or "No matching match is listed in the current cricket feed"
    return f"{result}. ESPNcricinfo, {stamp.astimezone(timezone.utc):%d %b %H:%M} UTC."


async def sports(client, league, team):
    if league == "cricket":
        return cricket(await read(client, CRICKET), team)
    payload = json.loads(await read(client, BOARD + LEAGUES[league] + "/scoreboard"))
    rows = []
    now = datetime.now(timezone.utc)
    for event in payload["events"]:
        match = event["competitions"][0]
        teams = match["competitors"]
        if len(teams) != 2:
            continue
        names = [label(t["team"]["displayName"]) for t in teams]
        if not matches(team, names + [str(t["team"].get("abbreviation", "")) for t in teams]):
            continue
        status = event["status"]["type"]
        state = status["state"]
        start = datetime.fromisoformat(event["date"].replace("Z", "+00:00"))
        if abs((start - now).total_seconds()) > 48*3600:
            continue
        detail = label(status["shortDetail"])
        if state == "pre" or status.get("name") in {"STATUS_POSTPONED", "STATUS_CANCELED"}:
            entry = f"{names[0]} vs {names[1]} ({detail})"
        elif state in ("in", "post"):
            values = [str(t["score"]) for t in teams]
            if not all(re.fullmatch(r"\d{1,3}", s) for s in values):
                continue
            entry = f"{names[0]} {values[0]}, {names[1]} {values[1]} ({detail})"
        else:
            continue
        rows.append((state, entry))
    rows.sort(key=lambda x: ["in", "post", "pre"].index(x[0]))
    result = ". ".join(entry for _, entry in rows[:4]) or "No matching game is listed on this scoreboard"
    if len(rows) > 4:
        result += f". Showing 4 of {len(rows)} games"
    return f"{league.upper()} — {result}. ESPN, checked {now:%d %b %H:%M} UTC."


async def lookup(text):
    query = request(text)
    if not query:
        return None
    feature, args = query
    if not app_access.allowed(feature):
        return app_access.denial(feature)
    if args[0] == "unsupported_date":
        return "I can check current weather or a daily forecast for today or tomorrow."
    if not args[0]:
        return ("Which city should I check? Try “Weather in Delhi”." if feature == "weather"
                else "Ask for one league at a time, such as NBA scores.")
    try:
        async with asyncio.timeout(12), httpx.AsyncClient(timeout=7, trust_env=False, follow_redirects=False) as client:
            answer = await (weather if feature == "weather" else sports)(client, *args)
        if feature == "weather" and "umbrella" in text.lower():
            probability = re.search(r"precipitation chance up to ([\d.]+)%", answer)
            if probability:
                advice = ("I'd take an umbrella. " if float(probability[1]) >= 40
                          else "You probably won't need an umbrella. ")
                answer = advice + answer
        return answer if app_access.allowed(feature) else app_access.denial(feature)
    except (httpx.HTTPError, TimeoutError, ValueError, KeyError, IndexError, TypeError, AttributeError,
            OverflowError, ElementTree.ParseError):
        return f"I couldn't verify the latest {feature} update. Please try again shortly."
