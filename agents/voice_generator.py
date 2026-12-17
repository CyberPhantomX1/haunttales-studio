import json
import os
import time
import requests

from .parsers import elevenlabs_blocks, short_script_lines


def generate_audio_assets(long_video_md, short_video_md, config_path="config.json"):
    """Agent 5. Returns {"generated": bool, "files": [...], "errors": [...], "reason": str}."""
    result = {"generated": False, "files": [], "errors": [], "reason": ""}

    if not os.path.exists(config_path):
        result["reason"] = "config.json not found"
        return result

    with open(config_path, "r", encoding="utf-8") as f:
        cfg = json.load(f)

    api_key = (cfg.get("elevenlabs_api_key") or "").strip()
    voice_id = (cfg.get("elevenlabs_voice_id") or "").strip()
    if not api_key or not voice_id:
        result["reason"] = "elevenlabs_api_key / elevenlabs_voice_id not set in config.json"
        print(f"[Audio] {result['reason']} -> skipping MP3 generation.")
        return result

    jobs = []
    for label, text in elevenlabs_blocks(long_video_md):
        jobs.append((f"outputs/audio/long_scenes/scene_{label}.mp3", text))

    short_lines = short_script_lines(short_video_md)
    if short_lines:
        jobs.append(("outputs/audio/short_reel_voiceover.mp3", " ".join(short_lines)))

    if not jobs:
        result["reason"] = "No ElevenLabs dialogue or short script found in the generated text"
        return result

    os.makedirs("outputs/audio/long_scenes", exist_ok=True)
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {"xi-api-key": api_key, "Content-Type": "application/json", "Accept": "audio/mpeg"}

    for out_path, text in jobs:
        payload = {
            "text": text,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
        }
        saved = False
        for attempt in range(3):
            try:
                res = requests.post(url, json=payload, headers=headers, timeout=60)
            except requests.RequestException as e:
                result["errors"].append(f"{os.path.basename(out_path)}: {e}")
                break
            if res.status_code == 200:
                with open(out_path, "wb") as out_f:
                    out_f.write(res.content)
                result["files"].append(out_path)
                print(f"[Audio] Saved: {out_path}")
                saved = True
                break
            if res.status_code == 429 and attempt < 2:
                time.sleep(6)
                continue
            result["errors"].append(f"{os.path.basename(out_path)}: ElevenLabs {res.status_code} {res.text[:100]}")
            break
        if saved:
            time.sleep(0.5)

    result["generated"] = bool(result["files"])
    if not result["generated"] and not result["reason"]:
        result["reason"] = result["errors"][0] if result["errors"] else "No audio files were created"
    return result
