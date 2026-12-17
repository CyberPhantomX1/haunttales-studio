import json
import os
from flask import Flask, render_template, request, jsonify

from agents.insights_fetcher import fetch_recent_reels
from agents.hook_analyst import analyze_hooks, run_desk01
from agents.story_writer import (
    suggest_topics,
    generate_plan,
    generate_scene_batch,
    generate_story_package,
    extract_topic,
    BATCH_SIZE,
)
from agents.funnel_optimizer import optimize_funnel
from agents.package_writer import save_package
from agents.seo_agent import generate_seo_package

try:
    from agents.video_assembler import build_video
except ImportError:
    build_video = None

app = Flask(__name__)


def _read_json(path, default):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def _read_text(path, default=""):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    return default


def _body():
    return request.get_json(silent=True) or {}


def _error(e, code=500):
    return jsonify({"status": "error", "message": str(e)}), code


@app.route("/")
def index():
    return render_template("index.html")


# ------------------------------------------------------------ Desk 01 (Data -> Research -> Strategy)
@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    metrics = _read_json("data/latest_metrics.json", {"total_posts": 0, "fetched_at": "", "posts": []})
    report = _read_text("data/analytics_report.txt", "")
    strategy = _read_json("data/latest_strategy.json", {})
    return jsonify({"metrics": metrics, "report": report, "strategy": strategy})


@app.route("/api/analytics/sync", methods=["POST"])
def sync_analytics():
    try:
        metrics = fetch_recent_reels()
        # Fetcher never raises: "error" means the fetch failed AND no cached data exists.
        if metrics.get("status") == "error":
            return _error("; ".join(metrics.get("errors", [])) or "Instagram sync failed", 502)
        report = analyze_hooks(metrics)
        return jsonify({
            "status": "ok",
            "metrics": metrics,
            "report": report,
            "data_status": metrics.get("status"),
            "warnings": metrics.get("errors", []),
        })
    except Exception as e:
        return _error(e)


@app.route("/api/analytics/strategy", methods=["POST"])
def analytics_strategy():
    """Desk 01 full run: performance analysis + Next-Episode Strategy.
    Optional body: {"research_md": "..."} (your own research notes)."""
    data = _body()
    research_md = data.get("research_md") or ""
    try:
        result, report = run_desk01(research_md=research_md)
        return jsonify({"status": "ok", "strategy": result, "report": report})
    except Exception as e:
        return _error(e)


# ------------------------------------------------------------ Agent 3 (Topics, Plan, Scenes)
@app.route("/api/agent/topics", methods=["POST"])
def agent_topics():
    """Agent 3: 5 topic ideas to choose from."""
    data = _body()
    try:
        topics = suggest_topics(rejected_topics=data.get("rejected_topics", []))
        return jsonify({"status": "ok", "topics": topics})
    except Exception as e:
        return _error(e)


@app.route("/api/agent/plan", methods=["POST"])
def agent_plan():
    """Agent 3, step 1: story plan for the chosen topic."""
    data = _body()
    topic = (data.get("topic") or "").strip()
    if not topic:
        return _error("topic is required", 400)
    try:
        plan = generate_plan(topic, data.get("minutes"))
        return jsonify({"status": "ok", **plan})
    except Exception as e:
        return _error(e)


@app.route("/api/agent/story", methods=["POST"])
def agent_story():
    """Agent 3, step 2: writes 4 scenes per call."""
    data = _body()
    try:
        total = int(data.get("total_scenes") or 0)
        batch = int(data.get("batch") or 1)
        if total < 1:
            return _error("total_scenes is required (from /api/agent/plan)", 400)
        total_batches = -(-total // BATCH_SIZE)
        if batch < 1 or batch > total_batches:
            return _error(f"batch must be 1..{total_batches}", 400)
        start = (batch - 1) * BATCH_SIZE + 1
        end = min(start + BATCH_SIZE - 1, total)
        scenes_md = generate_scene_batch(
            plan_md=data.get("plan_md") or "",
            topic=(data.get("topic") or "").strip(),
            previous_md=data.get("previous_md") or "",
            start=start,
            end=end,
            total=total,
        )
        return jsonify({
            "status": "ok",
            "batch": batch,
            "total_batches": total_batches,
            "scene_range": [start, end],
            "scenes_md": scenes_md,
            "done": batch >= total_batches,
        })
    except Exception as e:
        return _error(e)


# ------------------------------------------------------------ Agent 4 (Instagram Short)
@app.route("/api/agent/short", methods=["POST"])
def agent_short():
    """Agent 4: 45s Instagram Short + 9:16 prompts + YouTube titles."""
    data = _body()
    long_md = data.get("long_md") or ""
    if not long_md.strip():
        return _error("long_md is empty - run Agent 3 first", 400)
    try:
        report_txt = _read_text("data/analytics_report.txt", "")
        short_md = optimize_funnel(
            long_md,
            analytics_report=report_txt,
            plan_md=data.get("plan_md") or "",
            total_scenes=data.get("total_scenes"),
            minutes=data.get("minutes") or 11,
        )
        return jsonify({"status": "ok", "short_md": short_md})
    except Exception as e:
        return _error(e)


# ------------------------------------------------------------ Agent 5 (Gemini SEO)
@app.route("/api/agent/seo", methods=["POST"])
def agent_seo():
    """Agent 5 (Gemini): Separate YouTube SEO and Instagram Reels SEO package."""
    data = _body()
    try:
        report_txt = _read_text("data/analytics_report.txt", "")
        seo_md = generate_seo_package(
            topic=(data.get("topic") or "").strip(),
            plan_md=data.get("plan_md") or "",
            long_md=data.get("long_md") or "",
            short_md=data.get("short_md") or "",
            analytics_report=report_txt,
        )
        return jsonify({"status": "ok", "seo_md": seo_md})
    except Exception as e:
        return _error(e)


# ------------------------------------------------------------ Save Package
@app.route("/api/agent/save", methods=["POST"])
def agent_save():
    data = _body()
    try:
        path = save_package(
            pitch=data.get("plan_md") or "",
            long_md=data.get("long_md") or "",
            short_md=data.get("short_md") or "",
            custom_topic=(data.get("topic") or "").strip(),
            seo_md=data.get("seo_md") or "",
        )
        return jsonify({"status": "ok", "saved_path": path})
    except Exception as e:
        return _error(e)


# ------------------------------------------------------------ One-shot Generate
@app.route("/api/generate", methods=["POST"])
def generate_all():
    data = _body()
    topic = (data.get("topic") or "").strip()
    if not topic:
        return _error("topic is required", 400)
    try:
        plan, long_md = generate_story_package(topic, data.get("minutes"))
        report_txt = _read_text("data/analytics_report.txt", "")
        short_md = optimize_funnel(
            long_md, analytics_report=report_txt, plan_md=plan["plan_md"],
            total_scenes=plan["total_scenes"], minutes=plan["minutes"],
        )
        seo_md = generate_seo_package(
            topic=topic, plan_md=plan["plan_md"], long_md=long_md,
            short_md=short_md, analytics_report=report_txt,
        )
        out_path = save_package(plan["plan_md"], long_md, short_md, topic, seo_md=seo_md)
        return jsonify({
            "status": "ok",
            "saved_path": out_path,
            "plan": plan["plan_md"],
            "long_video": long_md,
            "short_video": short_md,
            "seo_package": seo_md,
        })
    except Exception as e:
        return _error(e)


# ------------------------------------------------------------ Archive
@app.route("/api/packages", methods=["GET"])
def list_packages():
    if not os.path.exists("outputs"):
        return jsonify({"files": []})
    files = sorted([f for f in os.listdir("outputs") if f.endswith(".md")], reverse=True)
    return jsonify({"files": files})


@app.route("/api/packages/<filename>", methods=["GET"])
def get_package(filename):
    safe_name = os.path.basename(filename)
    path = os.path.join("outputs", safe_name)
    if not os.path.exists(path):
        return jsonify({"status": "error", "message": "File not found"}), 404
    return jsonify({"status": "ok", "filename": safe_name, "content": _read_text(path)})


# ------------------------------------------------------------ Video Assembler (Tool 2)
@app.route("/api/render-video", methods=["POST"])
def render_video_route():
    if build_video is None:
        return jsonify({
            "status": "error",
            "message": "agents/video_assembler.py not found. Run install_video_assembler.py first."
        }), 400

    data = _body()
    aspect_ratio = (data.get("aspect_ratio") or "9:16").strip()
    if aspect_ratio not in ("9:16", "16:9"):
        aspect_ratio = "9:16"

    images_dir = (data.get("images_dir") or "inputs/images").strip()
    voiceover_path = (data.get("voiceover_path") or "inputs/voiceover.mp3").strip()
    bgm_path = (data.get("bgm_path") or "inputs/bgm.mp3").strip()

    try:
        video_path = build_video(
            images_dir=images_dir,
            voiceover_path=voiceover_path,
            bgm_path=bgm_path if os.path.exists(bgm_path) else None,
            aspect_ratio=aspect_ratio,
        )
        return jsonify({"status": "ok", "video_path": video_path, "aspect_ratio": aspect_ratio})
    except Exception as e:
        return _error(e)


if __name__ == "__main__":
    os.makedirs("templates", exist_ok=True)
    print("HauntTales Custom Studio running at http://127.0.0.1:5000")
    app.run(host="127.0.0.1", port=5000, debug=False)