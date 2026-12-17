"""Desk 01 / Stages 2-3 - Research + Next-Episode Strategy.

Stage A (deterministic): what the numbers say about hooks, pacing, transcripts.
Stage B (LLM): research framing + strategy, constrained by authenticity rules.
If the LLM is unavailable, a rule-based strategy is returned instead.

Public API (used by app.py):
    analyze_hooks(metrics=None, research_md=None, llm=None)  -> str   (text report)
    run_desk01(metrics=None, research_md=None, llm=None)     -> (dict, str)
    build_strategy(...)                                      -> dict
"""
import json
import logging
import os
import re
import statistics
from datetime import datetime

log = logging.getLogger(__name__)

METRICS_PATH = os.path.join("data", "latest_metrics.json")
STRATEGY_PATH = os.path.join("data", "latest_strategy.json")
REPORT_PATH = os.path.join("data", "analytics_report.txt")

# Plain substring keywords (Python's \b is unreliable with Devanagari).
HOOK_PATTERNS = {
    "question": ["?", "क्या", "कैसे", "क्यों", "कौन", "why ", "what ", "how ", "who "],
    "true_story_claim": ["सच्ची", "असली", "हकीकत", "true story", "real story", "actually happened"],
    "direct_address_warning": ["मत ", "कभी न", "अगर तुम", "अगर आप", "सुन", "don't", "never", "if you"],
    "time_place_anchor": ["रात", "अमावस", "गाँव", "गांव", "जंगल", "नौला", "मंदिर", "पहाड़",
                          "night", "village", "forest", "temple"],
    "local_identity": ["कुमाऊँ", "कुमाऊं", "उत्तराखंड", "अल्मोड़ा", "पिथौरागढ़", "नैनीताल",
                       "बागेश्वर", "चंपावत", "kumaon", "uttarakhand", "almora", "pithoragarh"],
    "has_number": [],  # handled via regex below
}

SYSTEM_PROMPT = """You are the research and strategy lead for HauntTales, a dark folklore and
mystery channel on Kumaoni and Uttarakhand stories (Instagram Reels + YouTube long-form).

STRICT AUTHENTICITY RULES
1. Your own memory is NOT a source. Mark a claim "documented" only if it is backed by a lead in
   RESEARCH_LEADS; cite that lead's title. Otherwise classify it as oral_folklore or unverified_lead.
2. Keep three categories apart: documented (real places, history, events), oral_folklore
   (local legends, retold by communities, not historically verified) and unverified_leads.
3. Never invent names, dates, places, quotes, case files or sources. If unsure, say so.
4. Paraphrase leads. Do not copy their wording.
5. Every topic recommendation needs verification notes saying what to check and where.
6. Never present folklore as fact. Suggested script framing must say "लोककथा के अनुसार" or similar.
7. Leads of type "ai_research" were written by another AI agent. They are NOT primary sources:
   cap confidence at "medium" and always add a verification note for claims drawn from them.
Return ONLY valid JSON matching the requested schema."""

SCHEMA_HINT = {
    "research": {
        "documented": [{"claim": "", "basis_lead_title": "", "confidence": "high|medium|low"}],
        "oral_folklore": [{"legend": "", "region_or_community": "", "notes": ""}],
        "unverified_leads": [{"lead": "", "why_unverified": ""}],
        "verification_notes": [""],
    },
    "strategy": {
        "hook": {"style": "", "opening_angle": "", "sample_hooks_hi": [""], "avoid": [""]},
        "structure": {"beats": [""], "pacing_notes": "", "tension_build": ""},
        "youtube_longform": {"format": "", "target_minutes": 0, "chapters": [""], "retention_devices": [""]},
        "reel_funnel": {"concept": "", "cliffhanger_point": "", "cta_to_youtube": "", "caption_hook": ""},
        "topic_recommendations": [{"topic": "", "angle": "", "kind": "documented|folklore",
                                   "why_it_fits_the_data": "", "verification_needed": ""}],
    },
}


# ---------------- Stage A: performance analysis ----------------
def _is_video(p):
    return str(p.get("media_type", "")).upper() in {"REELS", "VIDEO", "REEL"}


def _score(p):
    """Weighted engagement per reach: shares and saves matter most."""
    reach = max(p.get("reach") or p.get("views") or 0, 1)
    weighted = (p.get("shares", 0) * 3 + p.get("saved", 0) * 2
                + p.get("comments", 0) + p.get("likes", 0) * 0.5)
    return weighted / reach


def _hook_text(p):
    transcript = (p.get("transcript") or "").strip()
    if transcript:
        return " ".join(transcript.split()[:25])  # roughly the first 3-5 seconds
    return p.get("hook_line", "")


def _tags(text):
    low = text.lower()
    tags = {name for name, kws in HOOK_PATTERNS.items() if kws and any(k in low for k in kws)}
    if re.search(r"\d", text):
        tags.add("has_number")
    return tags


def compute_performance_insights(posts, top_frac=0.3):
    reels = [p for p in posts if _is_video(p)]
    if len(reels) < 6:
        return {"sufficient_data": False, "reel_count": len(reels),
                "note": "Need at least 6 Reels for a meaningful comparison."}

    ranked = sorted(reels, key=_score, reverse=True)
    k = max(2, int(len(ranked) * top_frac))
    top, bottom = ranked[:k], ranked[-k:]

    def rate(group, tag):
        return sum(tag in _tags(_hook_text(p)) for p in group) / len(group)

    pattern_lift = sorted(
        ({"pattern": t, "top_rate": round(rate(top, t), 2), "bottom_rate": round(rate(bottom, t), 2),
          "lift": round(rate(top, t) - rate(bottom, t), 2)} for t in HOOK_PATTERNS),
        key=lambda d: d["lift"], reverse=True,
    )

    def words(group):
        return [len(p["transcript"].split()) for p in group if p.get("transcript")]

    def opening_len(group):
        return [len(_hook_text(p).split()) for p in group]

    def med(xs):
        return statistics.median(xs) if xs else None

    def brief(p):
        return {"hook": _hook_text(p)[:160], "views": p.get("views", 0), "shares": p.get("shares", 0),
                "saved": p.get("saved", 0), "score": round(_score(p), 4), "permalink": p.get("permalink")}

    return {
        "sufficient_data": True,
        "reel_count": len(reels),
        "transcript_coverage": round(sum(bool(p.get("transcript")) for p in reels) / len(reels), 2),
        "retention_metric_available": any(p.get("avg_watch_time_ms") for p in reels),
        "pattern_lift": pattern_lift,
        "pacing": {
            "median_words_top": med(words(top)), "median_words_bottom": med(words(bottom)),
            "median_opening_words_top": med(opening_len(top)),
            "median_opening_words_bottom": med(opening_len(bottom)),
        },
        "top_reels": [brief(p) for p in top[:5]],
        "bottom_reels": [brief(p) for p in bottom[:5]],
        "top_transcript_excerpts": [p["transcript"][:500] for p in top[:3] if p.get("transcript")],
    }


# ---------------- Stage B: LLM ----------------
def make_default_llm(config_path="config.json"):
    """Uses the same Groq client as the other agents (agents/llm_client.py)."""
    from .llm_client import call_groq

    def call(system, user):
        return call_groq(user, system_prompt=system, temperature=0.4,
                         max_tokens=3500, config_path=config_path)
    return call


def _parse_json(text):
    text = re.sub(r"^```(?:json)?|```$", "", (text or "").strip(), flags=re.M).strip()
    try:
        return json.loads(text)
    except ValueError:
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start:end + 1])
        raise


def _build_prompt(insights, leads):
    return (
        "PERFORMANCE_DATA (from our own Reels):\n"
        + json.dumps(insights, ensure_ascii=False, indent=1)
        + "\n\nRESEARCH_LEADS (only allowed source for 'documented' claims; may be empty):\n"
        + json.dumps(leads or [], ensure_ascii=False, indent=1)
        + "\n\nTask: (1) explain what drives shares/saves/retention for us (hook patterns, opening"
          " lines, pacing, emotional triggers, story formats), grounded only in PERFORMANCE_DATA;"
          " (2) classify the research leads by authenticity; (3) produce the Next-Episode Strategy"
          " for the scriptwriter and SEO agents. Hooks must be Hindi (Devanagari)."
          "\nReturn JSON with exactly this shape:\n"
        + json.dumps(SCHEMA_HINT, ensure_ascii=False)
    )


def _enforce_authenticity(result, leads):
    """Code-level guard: don't trust the model to follow the rules."""
    lead_titles = {str(l.get("title", "")).strip().lower() for l in (leads or [])}
    research = result.setdefault("research", {})
    for claim in research.get("documented", []):
        if str(claim.get("basis_lead_title", "")).strip().lower() not in lead_titles:
            claim["downgraded"] = True
            claim["confidence"] = "low"
            research.setdefault("unverified_leads", []).append(
                {"lead": claim.get("claim", ""), "why_unverified": "No matching research lead supplied"})
    research["documented"] = [c for c in research.get("documented", []) if not c.get("downgraded")]
    for topic in result.setdefault("strategy", {}).get("topic_recommendations", []):
        topic.setdefault("verification_needed", "Verify with a primary or local source before scripting.")
    research.setdefault("verification_notes", []).append(
        "Folklore must be framed as folklore in the script; verify place names with a local source.")
    if leads and all(l.get("type") == "ai_research" for l in leads):
        for claim in research.get("documented", []):
            if claim.get("confidence") == "high":
                claim["confidence"] = "medium"
    return result


def _rule_based_strategy(insights):
    top = [d["pattern"] for d in insights.get("pattern_lift", []) if d["lift"] > 0][:2]
    return {
        "research": {"documented": [], "oral_folklore": [], "unverified_leads": [],
                     "verification_notes": ["LLM unavailable: no story research performed."]},
        "strategy": {
            "hook": {"style": ", ".join(top) or "Not enough data", "opening_angle": "",
                     "sample_hooks_hi": [], "avoid": []},
            "structure": {"beats": [], "pacing_notes": json.dumps(insights.get("pacing", {})),
                          "tension_build": ""},
            "youtube_longform": {}, "reel_funnel": {}, "topic_recommendations": [],
        },
    }


def _load_cached_strategy():
    try:
        with open(STRATEGY_PATH, "r", encoding="utf-8") as f:
            cached = json.load(f)
        return cached if cached.get("llm_used") and cached.get("strategy") else None
    except (OSError, ValueError):
        return None


def build_strategy(metrics=None, research_leads=None, llm=None, config_path="config.json", use_llm=True):
    """Never raises; always returns a dict with insights + research + strategy.
    use_llm=False: refresh the numbers only and reuse the last LLM strategy (no tokens spent)."""
    out = {"generated_at": datetime.now().isoformat(), "llm_used": False, "errors": []}
    try:
        if metrics is None:
            with open(METRICS_PATH, "r", encoding="utf-8") as f:
                metrics = json.load(f)
        insights = compute_performance_insights(metrics.get("posts", []))
    except (OSError, ValueError) as exc:
        out.update(insights={"sufficient_data": False, "note": "No metrics available"},
                   research={}, strategy={})
        out["errors"].append(f"Could not load metrics: {exc}")
        return out
    out["insights"] = insights

    if not insights.get("sufficient_data"):
        out.update(research={}, strategy={})
        return out

    if not use_llm:
        cached = _load_cached_strategy()
        if cached:
            out.update(research=cached.get("research", {}), strategy=cached.get("strategy", {}),
                       llm_used=True, strategy_generated_at=cached.get("generated_at"))
            return out
        llm = None
    elif llm is None:
        llm = make_default_llm(config_path)

    result = None
    if llm:
        try:
            result = _enforce_authenticity(
                _parse_json(llm(SYSTEM_PROMPT, _build_prompt(insights, research_leads))), research_leads)
            out["llm_used"] = True
        except Exception as exc:
            out["errors"].append(f"LLM step failed: {exc}")
    if result is None:
        result = _rule_based_strategy(insights)

    out["research"], out["strategy"] = result.get("research", {}), result.get("strategy", {})
    if out["llm_used"]:  # never overwrite a good saved strategy with a rule-based one
        try:
            os.makedirs("data", exist_ok=True)
            with open(STRATEGY_PATH, "w", encoding="utf-8") as f:
                json.dump(out, f, indent=2, ensure_ascii=False)
        except OSError as exc:
            out["errors"].append(f"Could not save strategy: {exc}")
    return out


# ---------------- Report rendering + app.py entry points ----------------
def _leads_from_research(research_md):
    text = (research_md or "").strip()
    if not text:
        return []
    return [{"title": "Research agent report", "type": "ai_research",
             "note": "Generated by the Gemini research agent; verify before scripting.",
             "excerpt": text[:6000]}]


def _section(title, items):
    items = [str(i) for i in items if i]
    return ["", title] + [f"  - {i}" for i in items] if items else []


def render_report(r):
    """Plain-text report: this is what the other agents read from analytics_report.txt."""
    ins, res, st = r.get("insights", {}), r.get("research", {}), r.get("strategy", {})
    out = ["HAUNTTALES DESK 01 - ANALYTICS & NEXT-EPISODE STRATEGY",
           f"Generated: {r.get('generated_at', '')}  (LLM used: {r.get('llm_used')})"]

    if r.get("strategy_generated_at"):
        out.append(f"Strategy generated at: {r['strategy_generated_at']} (saved copy; refresh via /api/analytics/strategy)")

    if not ins.get("sufficient_data"):
        out.append(f"\nPerformance analysis: {ins.get('note', 'not enough data yet')}")
    else:
        out.append(f"\nReels analysed: {ins['reel_count']} | transcript coverage: "
                   f"{int(ins['transcript_coverage'] * 100)}% | retention metric: "
                   f"{'yes' if ins['retention_metric_available'] else 'no (using shares/saves proxy)'}")
        out += _section("Hook patterns (top vs bottom Reels):",
                        [f"{d['pattern']}: {d['top_rate']:.0%} vs {d['bottom_rate']:.0%}"
                         for d in ins["pattern_lift"][:4]])
        out += _section("Best hooks:", [f"{t['hook']} (views {t['views']}, shares {t['shares']}, saves {t['saved']})"
                                        for t in ins["top_reels"][:3]])
        out += _section("Weakest hooks:", [f"{t['hook']} (views {t['views']})" for t in ins["bottom_reels"][:3]])
        out.append(f"\nPacing: {json.dumps(ins['pacing'], ensure_ascii=False)}")

    hook, struct = st.get("hook", {}), st.get("structure", {})
    yt, funnel = st.get("youtube_longform", {}), st.get("reel_funnel", {})
    out += _section("NEXT-EPISODE HOOK:", [f"Style: {hook.get('style')}", f"Opening angle: {hook.get('opening_angle')}"]
                    + [f"Sample: {h}" for h in hook.get("sample_hooks_hi", [])]
                    + [f"Avoid: {a}" for a in hook.get("avoid", [])])
    out += _section("STORY STRUCTURE:", [f"Pacing: {struct.get('pacing_notes')}",
                                         f"Tension: {struct.get('tension_build')}"] + struct.get("beats", []))
    out += _section("YOUTUBE LONG-FORM:", [f"Format: {yt.get('format')}", f"Target minutes: {yt.get('target_minutes')}"]
                    + yt.get("chapters", []) + yt.get("retention_devices", []))
    out += _section("INSTAGRAM REEL FUNNEL:", [f"Concept: {funnel.get('concept')}",
                                               f"Cliffhanger: {funnel.get('cliffhanger_point')}",
                                               f"CTA to YouTube: {funnel.get('cta_to_youtube')}",
                                               f"Caption hook: {funnel.get('caption_hook')}"])
    out += _section("TOPIC RECOMMENDATIONS:",
                    [f"[{t.get('kind')}] {t.get('topic')} - {t.get('angle')} | verify: {t.get('verification_needed')}"
                     for t in st.get("topic_recommendations", [])])
    out += _section("AUTHENTICITY - DOCUMENTED:",
                    [f"{c.get('claim')} ({c.get('confidence')})" for c in res.get("documented", [])])
    out += _section("AUTHENTICITY - ORAL FOLKLORE (frame as folklore):",
                    [f"{c.get('legend')} - {c.get('region_or_community')}" for c in res.get("oral_folklore", [])])
    out += _section("AUTHENTICITY - UNVERIFIED:",
                    [f"{c.get('lead')} - {c.get('why_unverified')}" for c in res.get("unverified_leads", [])])
    out += _section("VERIFICATION NOTES:", res.get("verification_notes", []))
    out += _section("WARNINGS:", r.get("errors", []))
    return "\n".join(out)


def run_desk01(metrics=None, research_md=None, llm=None, config_path="config.json", use_llm=True):
    """Returns (full_result_dict, report_text) and writes data/analytics_report.txt."""
    result = build_strategy(metrics, _leads_from_research(research_md), llm, config_path, use_llm)
    report = render_report(result)
    try:
        os.makedirs("data", exist_ok=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(report)
    except OSError as exc:
        log.error("Could not write %s: %s", REPORT_PATH, exc)
    return result, report


def analyze_hooks(metrics=None, research_md=None, llm=None, config_path="config.json"):
    """Used by /api/analytics/sync: refreshes the numbers, spends NO LLM tokens, returns the text report."""
    return run_desk01(metrics, research_md, llm, config_path, use_llm=False)[1]