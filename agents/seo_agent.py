import json
import os
import time
import requests


def _load_config(config_path="config.json"):
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _get_gemini_key(config_path="config.json"):
    cfg = _load_config(config_path)
    return (
        os.environ.get("GEMINI_API_KEY")
        or cfg.get("gemini_api_key")
        or cfg.get("GEMINI_API_KEY")
        or ""
    ).strip()


def call_gemini(prompt, system_prompt, api_key, model="gemini-3.5-flash-lite", temperature=0.65, max_tokens=2048):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }

    last_err = ""
    for attempt in range(4):
        resp = requests.post(url, headers=headers, json=payload, timeout=60)
        if resp.status_code == 200:
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError(f"Gemini returned no candidates: {str(data)[:300]}")
            parts = candidates[0].get("content", {}).get("parts", [])
            return "".join(p.get("text", "") for p in parts).strip()

        last_err = f"Gemini API error ({resp.status_code}): {resp.text[:400]}"
        if resp.status_code in (429, 500, 502, 503, 504) and attempt < 3:
            wait = 5 * (attempt + 1)
            print(f"[Gemini Retry] {resp.status_code} high demand — retrying in {wait}s...")
            time.sleep(wait)
            continue
        raise RuntimeError(last_err)

    raise RuntimeError(last_err)


def generate_seo_package(topic="", plan_md="", long_md="", short_md="", analytics_report="", config_path="config.json"):
    """
    Agent 5 (Gemini SEO): Generates strictly separate YouTube SEO (16:9)
    and Instagram Reels SEO (9:16) packages.
    """
    api_key = _get_gemini_key(config_path)
    if not api_key:
        raise ValueError("Missing 'gemini_api_key' in config.json (or GEMINI_API_KEY env var).")

    cfg = _load_config(config_path)
    model = (cfg.get("gemini_model") or "gemini-3.5-flash-lite").strip()

    system_prompt = (
        "You are an expert YouTube and Instagram SEO strategist for 'HauntTales', "
        "a dark Kumaoni folk-horror storytelling channel from Uttarakhand, India. "
        "Keep YouTube SEO (16:9 long video) and Instagram Reels SEO (9:16 short video) strictly separate. "
        "Use clear, atmospheric English with authentic Kumaoni/Uttarakhand folklore terms where relevant. "
        "Stay faithful to the provided story and never invent fake stats."
    )

    user_prompt = f"""Create a ready-to-copy publishing & SEO kit for this HauntTales episode.

TOPIC: {topic or 'Kumaoni Folklore Legend'}

STORY PLAN EXCERPT:
{(plan_md or '')[:1200]}

LONG VIDEO EXCERPT (16:9):
{(long_md or '')[:2200]}

SHORT REEL EXCERPT (9:16):
{(short_md or '')[:1400]}

WINNING HOOKS / ANALYTICS CONTEXT:
{(analytics_report or '')[:1000]}

Format the output cleanly in Markdown with TWO strictly separate sections:

## 1. YouTube SEO (16:9 Long Video)
- **3 High-CTR Title Options** (under 65 characters each, curiosity-driven, search-friendly)
- **YouTube Description** (strong 2-line hook above the fold, story premise, Kumaon/Uttarakhand folklore context, simple chapter timestamps template, and subscribe CTA)
- **YouTube Search Tags** (15-20 comma-separated keyword tags in a copyable code block)
- **YouTube Hashtags** (3-5 hashtags for the bottom of the description)

## 2. Instagram Reels SEO (9:16 Short Video)
- **Reel Caption** (punchy opening hook line, 2-3 atmospheric lines connecting to the full YouTube episode, and a share/save CTA)
- **Pinned Comment Idea** (1 engaging question to trigger comments)
- **Instagram Hashtags** (12-18 targeted hashtags in a copyable code block mixing Kumaoni/Uttarakhand folklore, folk horror, and Reels discovery tags)
"""

    return call_gemini(user_prompt, system_prompt, api_key=api_key, model=model)