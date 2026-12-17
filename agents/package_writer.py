import os
from datetime import datetime

from .story_writer import extract_topic


def save_package(pitch, long_md, short_md, custom_topic="", outputs_dir="outputs", seo_md=""):
    """Save the full package with the TOPIC and pitch at the very top. Returns the saved path."""
    os.makedirs(outputs_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    topic = extract_topic(pitch, custom_topic)
    pitch_block = (pitch or "").strip() or f"- **Selected Legend / Topic:** {topic}"

    with open(os.path.join(outputs_dir, "long_video_scenes_latest.md"), "w", encoding="utf-8") as f:
        f.write(long_md)
    with open(os.path.join(outputs_dir, "short_video_latest.md"), "w", encoding="utf-8") as f:
        f.write(short_md)
    if seo_md:
        with open(os.path.join(outputs_dir, "seo_latest.md"), "w", encoding="utf-8") as f:
            f.write(seo_md)

    full_pkg = (
        f"# HAUNTTALES PRODUCTION PACKAGE ({timestamp})\n\n"
        f"## TOPIC: {topic}\n\n"
        f"{pitch_block}\n\n"
        f"---\n\n"
        f"# PART 1: LONG VIDEO (16:9 - SCENE BY SCENE)\n\n{long_md}\n\n"
        f"---\n\n"
        f"# PART 2: SHORT VIDEO (9:16 - SCRIPT + VISUAL PROMPTS)\n\n{short_md}\n"
        + (f"\n---\n\n# PART 3: YOUTUBE & INSTAGRAM SEO (GEMINI)\n\n{seo_md}\n" if seo_md else "")
    )
    path = f"{outputs_dir}/haunttales_package_{timestamp}.md"
    with open(path, "w", encoding="utf-8") as f:
        f.write(full_pkg)
    return path
