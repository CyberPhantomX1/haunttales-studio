"""Desk 01 / Stage 1 - Data collection from the Instagram Graph API + Whisper."""
import json
import logging
import os
import tempfile
from datetime import datetime

import requests

log = logging.getLogger(__name__)

DATA_PATH = os.path.join("data", "latest_metrics.json")
GRAPH_URL = "https://graph.facebook.com/v21.0"
MAX_PAGES = 10
MAX_NEW_TRANSCRIPTS = 10          # per run, newest posts first
MAX_VIDEO_BYTES = 24 * 1024 * 1024  # Groq upload limit is ~25 MB

# Tried in order; first set the API accepts wins.
METRIC_SETS = [
    "views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time",
    "views,reach,saved,shares,total_interactions",
    "reach,saved,shares,total_interactions",
]


class InsightsFetcherAgent:
    def __init__(self, config_path="config.json"):
        self.config = self._load_config(config_path)
        self.ig_id = str(self.config.get("instagram_business_id", "")).strip()
        self.token = str(self.config.get("instagram_access_token", "")).strip()
        self.groq_key = str(self.config.get("groq_api_key", "")).strip()
        self.whisper_language = self.config.get("whisper_language")  # e.g. "hi"; None = auto
        self.base_url = GRAPH_URL

    # ---------- helpers ----------
    @staticmethod
    def _load_config(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError) as exc:
            log.error("Could not load %s: %s", path, exc)
            return {}

    def _scrub(self, text):
        """Never leak the access token into logs or API responses."""
        text = str(text)
        return text.replace(self.token, "***") if self.token else text

    def _get_json(self, url, params=None):
        try:
            res = requests.get(url, params=params, timeout=20)
        except requests.RequestException as exc:
            raise RuntimeError(f"Meta API request failed: {self._scrub(exc)}") from None
        if res.status_code != 200:
            raise RuntimeError(f"Meta API Error ({res.status_code}): {self._scrub(res.text)[:300]}")
        return res.json()

    @staticmethod
    def _load_previous():
        try:
            with open(DATA_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    @staticmethod
    def _save(payload):
        os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
        tmp = DATA_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        os.replace(tmp, DATA_PATH)  # atomic: readers never see a half-written file

    @staticmethod
    def _degraded(previous, errors, status="stale"):
        if previous.get("posts"):
            return {**previous, "status": status, "errors": errors}
        return {
            "fetched_at": datetime.now().isoformat(),
            "total_posts": 0,
            "posts": [],
            "status": "error" if status == "stale" else status,
            "errors": errors,
        }

    # ---------- Graph API ----------
    def _fetch_media_list(self):
        url = f"{self.base_url}/{self.ig_id}/media"
        params = {
            "fields": "id,caption,media_type,media_product_type,media_url,"
                      "like_count,comments_count,timestamp,permalink",
            "limit": 50,
            "access_token": self.token,
        }
        posts = []
        for _ in range(MAX_PAGES):
            data = self._get_json(url, params)
            posts.extend(data.get("data", []))
            url = data.get("paging", {}).get("next")
            params = None
            if not url:
                break
        return posts

    def _fetch_media_insights(self, media_id):
        url = f"{self.base_url}/{media_id}/insights"
        for metrics in METRIC_SETS:
            try:
                res = requests.get(
                    url, params={"metric": metrics, "access_token": self.token}, timeout=15
                )
            except requests.RequestException:
                continue
            if res.status_code != 200:
                continue
            parsed = {}
            for item in res.json().get("data", []):
                values = item.get("values", [])
                if values:
                    parsed[item.get("name")] = values[0].get("value", 0)
            return parsed
        return {}

    # ---------- Whisper ----------
    def _transcribe_video(self, media_url):
        if not media_url or not self.groq_key:
            return ""
        tmp_path = None
        try:
            with requests.get(media_url, stream=True, timeout=30) as vid:
                if vid.status_code != 200:
                    return ""
                size = 0
                with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
                    tmp_path = tmp.name
                    for chunk in vid.iter_content(1 << 20):
                        size += len(chunk)
                        if size > MAX_VIDEO_BYTES:
                            log.warning("Video too large for Whisper, skipping")
                            return ""
                        tmp.write(chunk)

            data = {"model": "whisper-large-v3-turbo", "response_format": "text"}
            if self.whisper_language:
                data["language"] = self.whisper_language
            with open(tmp_path, "rb") as audio:
                res = requests.post(
                    "https://api.groq.com/openai/v1/audio/transcriptions",
                    headers={"Authorization": f"Bearer {self.groq_key}"},
                    files={"file": ("reel.mp4", audio, "video/mp4")},
                    data=data,
                    timeout=60,
                )
            return res.text.strip() if res.status_code == 200 else ""
        except Exception as exc:  # network/disk issues must not kill the sync
            log.warning("Transcription failed: %s", exc)
            return ""
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)

    # ---------- main ----------
    def fetch_all_reels(self):
        previous = self._load_previous()
        cached = {
            p["id"]: p["transcript"]
            for p in previous.get("posts", [])
            if p.get("id") and p.get("transcript")
        }

        if not self.ig_id or not self.token:
            return self._degraded(previous, ["Missing Instagram credentials in config.json"])

        try:
            raw_posts = self._fetch_media_list()
        except RuntimeError as exc:
            return self._degraded(previous, [str(exc)])

        if not raw_posts:
            return self._degraded(previous, ["Instagram returned no posts"], status="empty")

        errors, structured = [], []
        budget = MAX_NEW_TRANSCRIPTS
        for idx, post in enumerate(raw_posts, 1):
            try:
                media_id = post.get("id")
                media_type = post.get("media_type", "")
                product_type = post.get("media_product_type", "")
                caption = post.get("caption") or ""
                first_line = caption.split("\n")[0].strip() if caption else "[No Caption]"
                metrics = self._fetch_media_insights(media_id)

                if media_id in cached:
                    transcript = cached[media_id]
                elif media_type == "VIDEO" and post.get("media_url") and self.groq_key and budget > 0:
                    budget -= 1
                    log.info("Transcribing %s/%s", idx, len(raw_posts))
                    transcript = self._transcribe_video(post["media_url"])
                else:
                    transcript = ""

                structured.append({
                    "id": media_id,
                    "media_type": product_type or media_type,
                    "timestamp": post.get("timestamp"),
                    "permalink": post.get("permalink"),
                    "hook_line": first_line,
                    "transcript": transcript,
                    "full_caption": caption,
                    "likes": post.get("like_count", 0),
                    "comments": post.get("comments_count", 0),
                    "views": metrics.get("views", 0),
                    "reach": metrics.get("reach", 0),
                    "saved": metrics.get("saved", 0),
                    "shares": metrics.get("shares", 0),
                    "total_interactions": metrics.get("total_interactions", 0),
                    "avg_watch_time_ms": metrics.get("ig_reels_avg_watch_time"),
                })
            except Exception as exc:
                errors.append(f"post {post.get('id')}: {self._scrub(exc)}")

        payload = {
            "fetched_at": datetime.now().isoformat(),
            "total_posts": len(structured),
            "posts": structured,
            "status": "partial" if errors else "ok",
            "errors": errors,
        }
        try:
            self._save(payload)
        except OSError as exc:
            payload["errors"].append(f"Could not save cache: {exc}")
        return payload


def fetch_recent_reels(config_path="config.json"):
    return InsightsFetcherAgent(config_path=config_path).fetch_all_reels()