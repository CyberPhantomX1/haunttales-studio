import json
import re
import time
import requests

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_SYSTEM = "You are an expert horror content strategist and Kumaoni folklore storyteller."


def _retry_wait(text, default=20):
    """Read 'try again in 7.5s' style hints from Groq errors."""
    m = re.search(r"try again in\s+([0-9.]+)\s*(ms|s|m)\b", text or "", re.I)
    if not m:
        return default
    value = float(m.group(1))
    unit = m.group(2).lower()
    secs = value / 1000 if unit == "ms" else value * 60 if unit == "m" else value
    return min(max(secs + 1, 2), 65)


def call_groq(prompt, system_prompt=DEFAULT_SYSTEM, temperature=0.7, max_tokens=1600, config_path="config.json"):
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    api_key = config.get("groq_api_key", "").strip()
    primary_model = config.get("groq_model", "openai/gpt-oss-120b").strip()
    effort = config.get("groq_reasoning_effort", "low")
    models = list(dict.fromkeys([primary_model, "openai/gpt-oss-120b", "openai/gpt-oss-20b"]))

    if not api_key:
        raise ValueError("Missing 'groq_api_key' in config.json")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    last_error = ""
    use_reasoning = True
    tokens = max_tokens

    for attempt in range(4):
        wait = 0
        for model in models:
            payload = {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "temperature": temperature,
                "max_tokens": tokens,
            }
            # gpt-oss models "think" first and thinking tokens eat max_tokens -> that cut scripts in half.
            if use_reasoning and "gpt-oss" in model:
                payload["reasoning_effort"] = effort

            try:
                resp = requests.post(GROQ_URL, headers=headers, json=payload, timeout=120)
            except requests.RequestException as e:
                last_error = f"Network error on {model}: {e}"
                wait = max(wait, 5)
                continue

            if resp.status_code == 200:
                choice = resp.json()["choices"][0]
                text = ((choice.get("message") or {}).get("content") or "").strip()
                if choice.get("finish_reason") == "length" or not text:
                    last_error = f"Output cut or empty on {model} (max_tokens={tokens})"
                    tokens = min(int(tokens * 1.6), 8000)
                    continue
                return text

            last_error = f"Groq API Error ({resp.status_code}) on {model}: {resp.text[:300]}"
            if resp.status_code == 400 and "reasoning" in resp.text.lower() and use_reasoning:
                use_reasoning = False
                continue
            if resp.status_code in (413, 429, 500, 502, 503):
                wait = max(wait, _retry_wait(resp.text))
                continue
            raise RuntimeError(last_error)

        if attempt < 3 and wait:
            print(f"[Rate-Limit Guard] Waiting {wait:.0f}s before retrying Groq...")
            time.sleep(wait)

    raise RuntimeError(last_error or "Groq call failed")
