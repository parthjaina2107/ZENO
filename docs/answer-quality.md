# Answer quality and limits

See the [0.4 preview trial](preview-04-verification.md) for a separate set
of 120 typed requests and the limitations of its file cases.

The 0.4 source preview adds local phrasing for politely declining an
invitation without an explanation. It also preserves a shared “Both …”
deadline in short notes with two actions when asked for two bullet points.
Text-only reminder drafts and polite refusals without excuses also support
short English patterns. “Write a reminder to a teammate to submit slides
by noon” produces text only. Use “Remind me” for a scheduled alert.

On 13 December 2026, all 21 remaining misses from the
[120-request evaluation](live-evaluation.md) met the original requirements
in development rechecks. These requests were known during development.
They include nine local answers or saved results and twelve answers assisted
by a local model. The fixes needed multiple iterations. The results below
are regression checks and do not measure first attempts on new questions.

| Earlier case numbers | What changed and what was checked |
| --- | --- |
| 5, 31, 107 | The model suggested a hot plant-based breakfast, gave quantities and steps for a drink, and listed three two-player activities without phones. |
| 17, 19, 112 | It compared stove types in bullets, weighed two transport options and proposed a screen-free evening with times. |
| 20, 45, 110 | Local writing helpers kept a shared deadline, avoided inventing an excuse and preserved urgency in a polite request. |
| 37, 73, 89 | The model returned just the Python loop, declined an invitation without giving a reason and suggested a fictional city name. Code was inspected as text. |
| 40, 53, 75, 93, 117 | Local answers handled simple dictionary order, a Windows shortcut, a riddle and solution, a common credential comparison and stronger words for a phrase. |
| 101, 109, 120 | Short reference notes helped with fresh basil storage, melting ice and cooling at altitude. |
| 96 | ZENO stored an in-app alarm for 07:00 the next day. A separate simulated-clock test checked delivery through the awareness service. |

The language helpers cover a limited set of English forms. Other questions
depend on the configured model. ZENO uses structured responses for some
lists, recipes, riddles, short drafts and code requests. Formatting is no
guarantee that the content is correct. Review recommendations and code
before using them. No tuning of model weights was performed.

## Sources for built-in guidance

- [Google's guide to passkeys](https://developers.google.com/identity/passkeys/) and
  [FIDO Alliance](https://fidoalliance.org/passkeys/) distinguish the credential from the device that holds it.
- [Rutgers Cooperative Extension](https://extension.rutgers.edu/fs1283) describes basil's sensitivity to chilling.
- [USGS water density guide](https://www.usgs.gov/water-science-school/science/water-density) explains the difference between ice and liquid water.
- [National Weather Service](https://www.weather.gov/lmk/inversion) explains cooling in rising air and temperature inversions.
- [US Department of Energy](https://www.energy.gov/articles/making-switch-induction-stoves-or-cooktops) explains how induction heats cookware.

These are short local reference notes. ZENO does not fetch those pages
during conversation. See [live updates](awareness.md#live-weather-and-scores)
for the weather and sports network requests.
