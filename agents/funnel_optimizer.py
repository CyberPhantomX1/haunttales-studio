import re
from .llm_client import call_groq
from .parsers import short_script_lines, count_short_clips, code_after, clean
from .story_writer import extract_topic, fmt_time, SCENE_SECONDS

HOOK_WORD = "\u0930\u0941\u0915\u094b"  # "रुको"

SYSTEM_PROMPT = (
    "You are a short-form viral video director for 'HauntTales' (Kumaoni/Uttarakhand folklore horror). "
    "Your Instagram Short is a TRAILER: it must make viewers go and watch the full YouTube video. "
    "You output the complete clean spoken script FIRST, followed BELOW by vertical 9:16 dark 2D animation prompts "
    "in the exact faceless thick-ink style."
)


def _plan_field(plan_md, label):
    m = re.search(rf"\*\*{label}[^\n]*?:\*\*\s*(.+)", clean(plan_md), re.I)
    return m.group(1).strip() if m else ""


def _key_moments(long_md, payoff):
    """Spoken lines of the opening scenes and the scenes around the payoff."""
    wanted = [1, 2, 3] + [payoff - 1, payoff, payoff + 1]
    lines = []
    for n in sorted({w for w in wanted if w >= 1}):
        a = code_after(long_md, rf"ElevenLabs\s+{n}A\b")
        b = code_after(long_md, rf"ElevenLabs\s+{n}B\b")
        if a or b:
            lines.append(f"Scene {n}: {a} {b}".replace("\n", " "))
    return "\n".join(lines) or "(not available)"


def _problems(md):
    problems = []
    lines = short_script_lines(md)
    if len(lines) < 4:
        problems.append("clean spoken script (5 lines inside one ```text block under '## 1. SHORT VIDEO SCRIPT')")
    elif not lines[0].lstrip().startswith(HOOK_WORD):
        problems.append(f"line 1 must start with '{HOOK_WORD}...' followed immediately by a question")
    if count_short_clips(md) < 6:
        problems.append("6 vertical 9:16 clip prompts")
    if "YOUTUBE TITLES" not in md.upper():
        problems.append("section 3 (caption, pinned comment, YouTube titles)")
    return problems


def optimize_funnel(story_package, analytics_report="", plan_md="", total_scenes=None, minutes=11, config_path="config.json"):
    topic = extract_topic(plan_md) if plan_md else ""
    bridge = _plan_field(plan_md, "Short Bridge")
    logline = _plan_field(plan_md, "Logline")
    payoff_txt = _plan_field(plan_md, "Payoff Scene")
    try:
        payoff = int(re.search(r"\d+", payoff_txt).group())
    except (AttributeError, ValueError):
        payoff = max(4, int(round((total_scenes or 66) * 0.6)))
    payoff_time = fmt_time(payoff * SCENE_SECONDS)

    rules = analytics_report[:800] if analytics_report else "Use curiosity question + local Uttarakhand taboo + comment CTA."

    base_prompt = f"""
Create the SHORT VIDEO PACKAGE (45s Instagram Reel) for this story. The Reel is a trailer: its ONLY job is to make people go watch the full {minutes}-minute YouTube video.

TOPIC: {topic}
LOGLINE: {logline}
TEASED MOMENT (Short Bridge): {bridge}
The long video explains it fully at about {payoff_time} (Scene {payoff}).

=== KEY MOMENTS FROM THE LONG VIDEO (spoken lines) ===
{_key_moments(story_package, payoff)}

=== WINNING HOOK RULES ===
{rules}

FUNNEL RULES (very important):
1. Line 1 (Hook, 0-5s) must start with "{HOOK_WORD}..." and IMMEDIATELY continue with a gripping question about the teased moment.
2. Tease the mystery with 2-3 creepy facts, but NEVER reveal the answer or the payoff.
3. Line 4 (Cliffhanger) must stop right at the most shocking moment, before the reveal. Leave a clear unanswered question in the viewer's mind.
4. Line 5 (CTA) tells viewers the full story / the answer is on the HauntTales YouTube channel (link in bio and pinned comment), and says exactly what they will find there. Natural, not salesy.

Follow this EXACT structure and nothing else:

## 1. SHORT VIDEO SCRIPT (45 SECONDS - CLEAN SPOKEN VOICEOVER)
Inside ONE ```text code block write exactly 5 lines: Hook (0-5s), Setup (5-15s), Suspense (15-30s), Cliffhanger (30-40s), YouTube CTA (40-45s).
Each line = spoken Hindi/Hinglish text ONLY: no timestamps, no labels, no brackets, no quotation marks. About 100-110 words in total.

## 2. SHORT VIDEO VISUAL PROMPTS (VERTICAL 9:16)
Exactly 6 prompts (Clip 1 to Clip 6, 8 seconds each) matching the script, in this format:

**Gemini Short Clip 1 (0-8s)**
```text
Vertical 9:16, dark 2D animation, thick ink outlines, muted desaturated cold blue-grey colours with one warm amber accent, eerie cinematic mood. <Specific Kumaoni/Himalayan action with faceless characters>. <Camera movement>. <Ambient sound only>. No faces, no text, no captions, no letters, no logos, no dialogue. 8 seconds.
```
(then Clip 2 (8-16s), Clip 3 (16-24s), Clip 4 (24-32s), Clip 5 (32-40s), Clip 6 (40-48s))

## 3. INSTAGRAM CAPTION, COMMENT BAIT & YOUTUBE TITLES
- 2-line curiosity caption that mentions the full story is on YouTube + comment question + 10 hashtags
- Pinned comment pushing viewers to the YouTube video (write [YOUTUBE LINK] as placeholder)
- 3 Click-Magnet YouTube Titles for the long video
- 3 Thumbnail text options (max 4 words each)
- First 2 lines of the YouTube description (hook + keywords)
"""

    last_problems = []
    md = ""
    for attempt in range(3):
        prompt = base_prompt
        if last_problems:
            prompt += f"\nIMPORTANT: your previous answer had problems: {', '.join(last_problems)}. Fix them and write everything completely."
        md = call_groq(prompt, system_prompt=SYSTEM_PROMPT, temperature=0.7, max_tokens=4000, config_path=config_path)
        last_problems = _problems(md)
        if not last_problems:
            return md

    # Only the hook word is wrong -> patch it ourselves instead of failing the whole run
    if len(last_problems) == 1 and last_problems[0].startswith("line 1"):
        first = short_script_lines(md)[0]
        return md.replace(first, f"{HOOK_WORD}... {first}", 1)

    raise RuntimeError(f"Short video package incomplete after 3 tries (missing: {', '.join(last_problems)})")