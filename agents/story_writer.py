import json
import math
import os
import re

import requests

from .llm_client import call_groq
from .parsers import clean, code_after

# ---- Long video settings (YouTube: 10-12 minutes) ----
SCENE_SECONDS = 10          # every scene = two 5-second dialogue lines (A, B) + two 8-second visuals
MIN_MINUTES = 10
MAX_MINUTES = 12
DEFAULT_MINUTES = 11
BATCH_SIZE = 4              # scenes written per AI call
RECAP_SCENES = 12           # how many previous scenes the AI re-reads for continuity

ACT_WEIGHTS = [14, 18, 18, 20, 18, 12]
ACT_NAMES = [
    "Hook & Setup (cold open + the place and its rules)",
    "The Legend's Origin (who/what it is, how it began)",
    "First Signs (strange events, warnings ignored)",
    "Rising Fear (haunting escalates, villagers realise it is real)",
    "Climax (confrontation / Jagar ritual at its most intense)",
    "Aftermath & Outro (cost of the taboo, lesson, closing line + CTA)",
]

STYLE_PREFIX = (
    "Horizontal 16:9, dark 2D animation, thick ink outlines, muted desaturated cold blue-grey colours "
    "with one warm amber accent, cinematic folk-horror mood."
)
STYLE_SUFFIX = "No faces, no text, no captions, no letters, no logos, no dialogue. 8 seconds."

# Visual prompt blocks used for the Gemini/Veo prompts
STYLE_BLOCK = (
    "2D + illustration, hand-drawn Indian folklore documentary animation, detailed Kumaoni Himalayan environment, "
    "thick dark ink outlines, muted colours, subtle paper texture, cinematic lighting, smooth animation, 16:9 widescreen."
)
IMPORTANT_BLOCK = (
    "Suggest fear and tragedy through atmosphere and symbols, no graphic violence or gore. "
    "No photorealism, no 3D, no anime, no text, no subtitles, no watermark. Duration: 8 seconds."
)

SYSTEM_PROMPT = (
    "You are a production scriptwriter & video prompt director for 'HauntTales' (Kumaoni/Uttarakhand folklore horror). "
    "Maintain strict cultural accuracy: Airi is the forest/hunting deity, Aanchari are mountain forest fairies/spirits, "
    "Jeetu Bagdwal is the tragic flute-playing shepherd legend, Jagar is the traditional spirit-awakening ritual, "
    "and Loola Baan / Tawal Baan are distinct folklore entities. Never invent fake village names or fake rituals. "
    "Spoken lines are short, natural Hindi/Hinglish a storyteller would really say."
)


# ---------------------------------------------------------------- Sizing helpers
def clamp_minutes(m):
    try:
        m = int(float(m))
    except (TypeError, ValueError):
        m = DEFAULT_MINUTES
    return max(MIN_MINUTES, min(MAX_MINUTES, m))


def scenes_for_minutes(minutes):
    return int(round(clamp_minutes(minutes) * 60 / SCENE_SECONDS))


def batch_count(total):
    return int(math.ceil(total / BATCH_SIZE))


def act_ranges(total):
    """Split `total` scenes into 6 acts -> [(start, end), ...]"""
    s = sum(ACT_WEIGHTS)
    ranges, start, cum = [], 1, 0
    for i, w in enumerate(ACT_WEIGHTS):
        cum += w
        end = total if i == len(ACT_WEIGHTS) - 1 else max(start, int(round(total * cum / s)))
        ranges.append((start, end))
        start = end + 1
    return ranges


def payoff_scene(total):
    return max(4, int(round(total * 0.6)))


def fmt_time(sec):
    return f"{sec // 60:02d}:{sec % 60:02d}"


def _load_context():
    analytics_report = ""
    covered_hooks = []

    if os.path.exists("data/analytics_report.txt"):
        with open("data/analytics_report.txt", "r", encoding="utf-8") as f:
            analytics_report = f.read()[:1200]

    if os.path.exists("data/latest_metrics.json"):
        with open("data/latest_metrics.json", "r", encoding="utf-8") as f:
            raw_metrics = json.load(f)
            covered_hooks = [
                f"- {p.get('hook_line', '')}"
                for p in raw_metrics.get("posts", [])
                if p.get("hook_line")
            ]

    covered_list_text = "\n".join(covered_hooks) if covered_hooks else "None"
    return analytics_report, covered_list_text


# ---------------------------------------------------------------- Topic suggestions
def _parse_topics(raw):
    t = clean(raw)
    a, b = t.find("["), t.rfind("]")
    if a == -1 or b == -1:
        return []
    try:
        data = json.loads(t[a:b + 1])
    except ValueError:
        return []
    out = []
    for item in data:
        if isinstance(item, dict) and str(item.get("title", "")).strip():
            out.append({
                "title": str(item["title"]).strip(),
                "hook": str(item.get("hook", "")).strip(),
                "why": str(item.get("why", "")).strip(),
            })
    return out


def _groq_search(prompt, config_path="config.json"):
    """GPT-OSS on Groq with built-in browser_search. Returns (text, [source names])."""
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    key = cfg.get("groq_api_key", "").strip()
    if not key:
        raise ValueError("Missing 'groq_api_key' in config.json")
    model = cfg.get("groq_search_model", "openai/gpt-oss-120b")
    resp = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={
            "model": model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.5,
            "max_tokens": 4000,
            "reasoning_effort": cfg.get("groq_reasoning_effort", "low"),
            "tools": [{"type": "browser_search"}],
            "tool_choice": "required",
        },
        timeout=180,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Groq search error ({resp.status_code}): {resp.text[:200]}")
    msg = resp.json()["choices"][0]["message"]
    text = (msg.get("content") or "").strip()

    tools = msg.get("executed_tools") or []
    sources = []
    for tool in tools:
        for r in (tool.get("search_results") or {}).get("results") or []:
            name = (r.get("title") or r.get("url") or "").strip()
            if name and name not in sources:
                sources.append(name)
    if not sources and tools:  # fall back to site names found anywhere in the tool output
        blob = json.dumps(tools, ensure_ascii=False)
        for dom in re.findall(r"https?://([^/\s\"\\]+)", blob):
            if dom not in sources:
                sources.append(dom)
    return text, sources


def suggest_topics(rejected_topics=None, config_path="config.json"):
    """5 topics found on the web (Groq compound + web search), each with real sources."""
    _, covered = _load_context()
    rejected = ", ".join(rejected_topics) if rejected_topics else "None"
    prompt = f"""
Search the web for REAL Kumaoni / Uttarakhand folklore, deities, temples, rituals or documented local legends
that suit a 10-12 minute horror-style YouTube video.
Only include topics you actually found in search results. If you cannot find a source, do not include it.
Do NOT repeat these already covered hooks:
{covered}
Do NOT suggest these rejected topics: {rejected}

Return ONLY a JSON array (no markdown) of exactly 5 objects with keys:
"title" (name in Hindi + English in brackets), "hook" (1 line Hindi curiosity hook; for folklore say "कहा जाता है...",
never as proven fact), "why" (max 12 words).
"""
    plain = prompt + (
        "\nNOTE: you cannot browse right now. Only list very well-known, widely documented topics "
        "(major deities, famous temples, famous legends). Never invent names, places or events."
    )
    for _ in range(3):
        try:
            text, sources = _groq_search(prompt, config_path)
        except Exception as exc:  # search unavailable -> plain Groq, clearly labelled
            print(f"[Agent 3] Web search unavailable ({exc}); using plain Groq.")
            text = call_groq(plain, system_prompt=SYSTEM_PROMPT, temperature=0.4,
                             max_tokens=1500, config_path=config_path)
            sources = []
        topics = _parse_topics(text)
        if len(topics) >= 3:
            tag = f"Sources: {', '.join(sources[:3])}" if sources else "UNVERIFIED - check before scripting"
            for t in topics:
                t["why"] = f"{t['why']} | {tag}"
            return topics[:5]
    raise RuntimeError("Could not get topics. Try again.")


def extract_topic(plan_or_pitch, custom_topic=""):
    """Topic name from a plan/pitch, so every package clearly says what the topic is."""
    m = re.search(r"Selected Legend\s*/\s*Topic\s*:?\s*\**\s*(.+)", clean(plan_or_pitch), re.I)
    if m:
        return m.group(1).strip().strip("*").strip()
    if (custom_topic or "").strip():
        return custom_topic.strip()
    first = clean(plan_or_pitch).strip().split("\n")[0].strip()
    return first.lstrip("-*# ").strip() or "Not specified"


# ---------------------------------------------------------------- Story plan
def _plan_problems(md, total):
    problems = []
    if "short bridge" not in md.lower():
        problems.append("Short Bridge")
    for i in range(1, len(ACT_WEIGHTS) + 1):
        if not re.search(rf"ACT\s+{i}\b", md, re.I):
            problems.append(f"ACT {i}")
    return problems


def generate_plan(topic, minutes=DEFAULT_MINUTES, config_path="config.json"):
    """Agent 3, step 1: the story plan for the whole long video + the bridge the Short will tease."""
    topic = (topic or "").strip()
    if not topic:
        raise ValueError("Topic is empty")
    minutes = clamp_minutes(minutes)
    total = scenes_for_minutes(minutes)
    ranges = act_ranges(total)
    payoff = payoff_scene(total)
    analytics_report, covered = _load_context()

    act_template = "\n\n".join(
        f"### ACT {i + 1} (Scenes {a}-{b}): {ACT_NAMES[i]}\n- <5-6 concrete story beats in order, each one line>"
        for i, (a, b) in enumerate(ranges)
    )

    prompt = f"""
Create the STORY PLAN for a {minutes}-minute YouTube folk-horror video ({total} scenes x {SCENE_SECONDS} seconds).
It will also be teased by a 45-second Instagram Short whose only job is to make viewers watch this long video.

TOPIC (chosen by the creator, do NOT change it): {topic}

=== ALREADY COVERED REELS (find a fresh angle, do not repeat) ===
{covered}

=== WINNING HOOK RULES ===
{analytics_report if analytics_report else "Curiosity question + local Uttarakhand taboo + comment CTA."}

Rules:
- Stick to authentic folklore. No invented village names or rituals.
- Scene 1 must open with the most shocking moment (the "Short Bridge"), then the story goes back to the beginning.
- The Short Bridge moment is fully explained/paid off in Scene {payoff} (about {fmt_time(payoff * SCENE_SECONDS)} into the video).
- Place 3 retention loops (open questions the viewer wants answered) at different scenes.

Output EXACTLY in this format and nothing else:
- **Selected Legend / Topic:** {topic}
- **Logline:** <1-2 lines>
- **Authentic Names & Terms:** <deities, rituals, places to use>
- **Short Bridge (teased moment):** <the one shocking unresolved moment the Short teases but never resolves>
- **Payoff Scene:** {payoff}
- **Retention Loops:** <scene numbers + the open question at each>

{act_template}
"""

    last = []
    for _ in range(3):
        p = prompt
        if last:
            p += f"\nIMPORTANT: previous answer was missing: {', '.join(last)}. Write the complete plan."
        plan = call_groq(p, system_prompt=SYSTEM_PROMPT, temperature=0.7, max_tokens=3800, config_path=config_path)
        last = _plan_problems(plan, total)
        if not last:
            plan = clean(plan).strip()
            if "Selected Legend" not in plan:
                plan = f"- **Selected Legend / Topic:** {topic}\n" + plan
            plan = re.sub(r"(\*\*Payoff Scene:\*\*).*", rf"\1 {payoff}", plan)
            return {
                "plan_md": plan,
                "total_scenes": total,
                "minutes": minutes,
                "batch_size": BATCH_SIZE,
                "total_batches": batch_count(total),
                "payoff_scene": payoff,
            }
    raise RuntimeError(f"Story plan incomplete after 3 tries (missing: {', '.join(last)})")


# ---------------------------------------------------------------- Scenes
_KEYS = r"(?:A|B|VOICE_A|VOICE_B|CHAR|VIS_A|CAM_A|VIS_B|CAM_B|MOOD)"


def _parse_scenes(raw):
    """{scene_no: {'A':..., 'B':..., 'VOICE_A':..., 'VOICE_B':..., 'VIS_A':..., 'VIS_B':...}}"""
    t = clean(raw)
    scenes = {}
    for m in re.finditer(r"\[SCENE\s+(\d+)\]\s*(.*?)(?=\n[ \t]*\[SCENE\s+\d+\]|\Z)", t, re.S | re.I):
        n = int(m.group(1))
        fields = {}
        pattern = rf"^[ \t]*\**({_KEYS})\**[ \t]*:\**[ \t]*(.*?)(?=^[ \t]*\**{_KEYS}\**[ \t]*:|\Z)"
        for km in re.finditer(pattern, m.group(2), re.S | re.M):
            val = " ".join(km.group(2).split()).strip().strip("`").strip().strip("\"\u201c\u201d").strip()
            fields[km.group(1).upper()] = val
        scenes.setdefault(n, fields)
    return scenes


def _scene_ok(n, f):
    for k in ("A", "B", "VOICE_A", "VOICE_B", "CHAR", "VIS_A", "CAM_A", "VIS_B", "CAM_B", "MOOD"):
        v = f.get(k, "")
        if not v or "<" in v or ">" in v:
            return False
    if len(f["A"].split()) < 4 or len(f["B"].split()) < 4:
        return False
    if len(f["VIS_A"].split()) < 10 or len(f["VIS_B"].split()) < 10:
        return False
    if n == 1 and "\u0930\u0941\u0915\u094b" in (f["A"] + f["B"]):   # no "रुको" in the long-video hook
        return False
    return True


def _visual_prompt(f, key, topic):
    """Full Gemini/Veo prompt for clip A or B of a scene."""
    parts = [
        f"Create a cinematic 2D + illustration animated folklore documentary scene inspired by the traditional "
        f"Uttarakhand legend of {topic}.",
        "",
    ]
    chars = f.get("CHAR", "").strip()
    if chars and chars.upper() not in ("NONE", "N/A", "-"):
        parts += [
            "CHARACTER CONSISTENCY:",
            f"Use exactly the same {chars} as in the previous scenes. "
            "Maintain identical facial features, hairstyle, traditional Pahadi clothing and props.",
            "",
        ]
    parts += [
        "SCENE:", f[f"VIS_{key}"], "",
        "CAMERA:", f[f"CAM_{key}"], "",
        "MOOD:", f["MOOD"], "",
        "STYLE:", STYLE_BLOCK, "",
        "IMPORTANT:", IMPORTANT_BLOCK,
    ]
    return "\n".join(parts)


def _compose_scene(n, f, topic=""):
    t0, t1 = (n - 1) * SCENE_SECONDS, n * SCENE_SECONDS
    return f"""### SCENE {n}
*\u23f1 {fmt_time(t0)} - {fmt_time(t1)}*

**ElevenLabs {n}A (0-5 sec)**
```text
{f['A']}
```

**ElevenLabs {n}B (5-10 sec)**
```text
{f['B']}
```

Voice: {n}A *{f['VOICE_A']}*. {n}B *{f['VOICE_B']}*.

**Gemini {n}A**
```text
{_visual_prompt(f, 'A', topic)}
```

**Gemini {n}B**
```text
{_visual_prompt(f, 'B', topic)}
```"""


def _recap(previous_md, upto_scene, last=RECAP_SCENES):
    """Spoken lines of the last few scenes (the AI must continue from here)."""
    if not clean(previous_md).strip():
        return "None (this is the opening of the video)"
    lines = []
    for n in range(max(1, upto_scene - last), upto_scene):
        a = code_after(previous_md, rf"ElevenLabs\s+{n}A\b")
        b = code_after(previous_md, rf"ElevenLabs\s+{n}B\b")
        if a or b:
            lines.append(f"Scene {n}: {a} {b}".replace("\n", " "))
    return "\n".join(lines) or "None"


def _scene_prompt(plan_md, topic, previous_md, need, start, total):
    first = need[0]
    pct = int(round(first / total * 100))
    extra = []
    if 1 in need:
        extra.append("- Scene 1: CHAR must be NONE (no earlier scenes exist).")
        extra.append(
            "- Scene 1 is the COLD OPEN: start straight inside the most shocking moment from the plan's 'Short Bridge' "
            "(no greeting). Do NOT use the word \u0930\u0941\u0915\u094b anywhere in Scene 1. Scene 2 then takes the viewer back to the beginning of the story."
        )
    if total in need:
        extra.append(
            f"- Scene {total} is the FINAL scene: a calm eerie closing line, then a comment-question for viewers, "
            "ask them to subscribe, and tease the next legend. This is the only scene allowed to end the story."
        )
    else:
        extra.append(f"- Do NOT wrap up or end the story before Scene {total}. Follow the plan's act that these scenes fall in.")
    extra.append("- If a retention loop from the plan falls in these scenes, plant that open question in the dialogue.")

    template = "\n\n".join(
        f"[SCENE {n}]\n"
        f"A: <spoken Hindi/Hinglish for 0-5s, 12-16 words>\n"
        f"B: <spoken Hindi/Hinglish for 5-10s, 12-16 words>\n"
        f"VOICE_A: <delivery note, 3-6 words>\n"
        f"VOICE_B: <delivery note, 3-6 words>\n"
        f"CHAR: <recurring characters that ALREADY appeared in earlier scenes and appear here, with their look, "
        f"e.g. 'Jeetu Bagdwal with his bamboo flute'; or NONE>\n"
        f"VIS_A: <3-4 sentences, one clear 8-second moment: setting, what the characters do, facial expression, light, atmosphere>\n"
        f"CAM_A: <camera movement and shot types, 1 sentence>\n"
        f"VIS_B: <3-4 sentences, the next 8-second moment matching the 5-10s dialogue>\n"
        f"CAM_B: <camera movement and shot types, 1 sentence>\n"
        f"MOOD: <emotional mood of the scene, one short line>"
        for n in need
    )

    return f"""
TOPIC: {topic}

=== STORY PLAN (follow it) ===
{plan_md}

=== LAST SCENES SO FAR (continue seamlessly, never repeat these lines) ===
{_recap(previous_md, first)}

=== YOUR JOB ===
Write {', '.join(f'SCENE {n}' for n in need)} of {total} (we are about {pct}% into the video).
{chr(10).join(extra)}
- Spoken lines: natural Hindi/Hinglish, 12-16 words each, no brackets, no stage directions, no scene numbers.
- VIS lines: write like a film director. Describe setting, character action, facial expressions, light and atmosphere. Do not write style words, 'no text' or durations (added automatically). Keep recurring characters' look the same as earlier scenes. Suggest fear and tragedy through atmosphere and symbols, not gore.

Use EXACTLY this format for each scene, replace every <...>, output nothing else:

{template}
"""


def generate_scene_batch(plan_md="", topic="", previous_md="", start=1, end=4, total=66, config_path="config.json"):
    """Agent 3, step 2 (repeated): write scenes start..end. Re-asks only for scenes that are missing/incomplete."""
    nums = list(range(start, end + 1))
    done = {}
    for _ in range(3):
        need = [n for n in nums if n not in done]
        if not need:
            break
        prompt = _scene_prompt(plan_md, topic or extract_topic(plan_md), previous_md, need, start, total)
        raw = call_groq(
            prompt,
            system_prompt=SYSTEM_PROMPT,
            temperature=0.75,
            max_tokens=1500 + 800 * len(need),
            config_path=config_path,
        )
        for n, fields in _parse_scenes(raw).items():
            if n in need and _scene_ok(n, fields):
                done[n] = fields

    missing = [n for n in nums if n not in done]
    if missing:
        raise RuntimeError(f"Scenes {missing} stayed incomplete after 3 tries")
    topic_name = topic or extract_topic(plan_md)
    return "\n\n".join(_compose_scene(n, done[n], topic_name) for n in nums)


def generate_story_package(topic, minutes=DEFAULT_MINUTES, config_path="config.json", progress=None):
    """Whole long video in one go (used by main.py / old route). Returns (plan_dict, long_md)."""
    plan = generate_plan(topic, minutes, config_path=config_path)
    total = plan["total_scenes"]
    md = ""
    for start in range(1, total + 1, BATCH_SIZE):
        end = min(start + BATCH_SIZE - 1, total)
        if progress:
            progress(start, end, total)
        print(f"[Agent 3] Writing Scenes {start}-{end} of {total}...")
        chunk = generate_scene_batch(
            plan_md=plan["plan_md"], topic=topic, previous_md=md,
            start=start, end=end, total=total, config_path=config_path,
        )
        md = f"{md}\n\n{chunk}".strip()

    os.makedirs("outputs", exist_ok=True)
    with open("outputs/long_video_scenes_latest.md", "w", encoding="utf-8") as f:
        f.write(md)
    print(f"[Agent 3] Long video ({total} scenes) saved to outputs/long_video_scenes_latest.md")
    return plan, md