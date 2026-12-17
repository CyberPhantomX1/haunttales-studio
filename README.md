# HauntTales Studio — Multi-Agent Media & Content Pipeline

HauntTales Studio is a local web-based multi-agent workflow pipeline (`Python` + `Flask`) built to streamline content research, Instagram performance analysis, script drafting, funnel planning, and SEO packaging for long-form (`16:9`) and short-form (`9:16`) media workflows, including folklore and storytelling series.

## Overview
Instead of running disjointed prompts or manual steps across tools, the studio organizes content creation and analytics into specialized desks accessible through a local browser interface (`http://127.0.0.1:5000`) and CLI entry points (`app.py`, `main.py`).

## Project Structure & Modules
* **Web & Orchestration Entry Points**
  * `app.py` — Runs the local Flask studio server and serves the web interface and API routes.
  * `main.py` — Command-line / core pipeline execution entry point.
  * `templates/index.html` — Frontend studio UI for triggering desks, viewing activity logs, and inspecting saved outputs.
* **Agent & Pipeline Modules (`agents/`)**
  * `agents/insights_fetcher.py` — Fetches and syncs Instagram Reels insights and metrics.
  * `agents/hook_analyst.py` — Analyzes hook patterns and performance signals from synced media data.
  * `agents/research_agent.py` — Supports topic/story research prior to drafting.
  * `agents/story_writer.py` — Generates narrative plans and scene-by-scene scripts.
  * `agents/funnel_optimizer.py` — Structures short-form Reel hooks/scripts and funnel flow toward long-form content.
  * `agents/voice_generator.py` — Handles voice/audio generation workflow steps.
  * `agents/seo_agent.py` — Produces SEO metadata and tags for generated packages.
  * `agents/package_writer.py` — Formats and writes structured output packages.
  * `agents/parsers.py` — Parses and normalizes structured outputs/responses across pipeline stages.
  * `agents/llm_client.py` — Manages LLM client requests across configured providers.
* **Data, Configuration & Outputs**
  * `config.json` — Stores provider and integration configuration keys (keep real secrets out of version control).
  * `data/` — Holds synced metrics, strategy data, and analytics reports (`latest_metrics.json`, `latest_strategy.json`, `analytics_report.txt`).
  * `outputs/` — Stores generated markdown packages (`haunttales_package_*.md`, `long_video_scenes_latest.md`, `short_video_latest.md`, `seo_latest.md`).
  * `python install_gemini_seo.py` — Helper script for setting up Gemini SEO dependencies.

## Workflow
1. **Insights & Hook Analysis:** Sync Instagram Reels metrics/data and analyze hook effectiveness.
2. **Research & Script Generation:** Draft story plans, long-form scene breakdowns, and short-form scripts.
3. **Funnel & Voice Steps:** Prepare short-to-long-form funnel assets and voice generation steps.
4. **SEO & Archiving:** Generate SEO metadata and save markdown outputs under `outputs/` along with updated state under `data/`.

## Setup & Running Locally
1. **Clone the repository**
   ```bash
   git clone [https://github.com/CyberPhantomX1/haunttales-studio.git](https://github.com/CyberPhantomX1/haunttales-studio.git)
   cd haunttales-studio
