import base64
import json
import os

SEO_B64 = "aW1wb3J0IGpzb24KaW1wb3J0IG9zCmltcG9ydCByZXF1ZXN0cwoKCmRlZiBfbG9hZF9jb25maWcoY29uZmlnX3BhdGg9ImNvbmZpZy5qc29uIik6CiAgICBpZiBvcy5wYXRoLmV4aXN0cyhjb25maWdfcGF0aCk6CiAgICAgICAgd2l0aCBvcGVuKGNvbmZpZ19wYXRoLCAiciIsIGVuY29kaW5nPSJ1dGYtOCIpIGFzIGY6CiAgICAgICAgICAgIHJldHVybiBqc29uLmxvYWQoZikKICAgIHJldHVybiB7fQoKCmRlZiBfZ2V0X2dlbWluaV9rZXkoY29uZmlnX3BhdGg9ImNvbmZpZy5qc29uIik6CiAgICBjZmcgPSBfbG9hZF9jb25maWcoY29uZmlnX3BhdGgpCiAgICByZXR1cm4gKAogICAgICAgIG9zLmVudmlyb24uZ2V0KCJHRU1JTklfQVBJX0tFWSIpCiAgICAgICAgb3IgY2ZnLmdldCgiZ2VtaW5pX2FwaV9rZXkiKQogICAgICAgIG9yIGNmZy5nZXQoIkdFTUlOSV9BUElfS0VZIikKICAgICAgICBvciAiIgogICAgKS5zdHJpcCgpCgoKZGVmIGNhbGxfZ2VtaW5pKHByb21wdCwgc3lzdGVtX3Byb21wdCwgYXBpX2tleSwgbW9kZWw9ImdlbWluaS0yLjUtZmxhc2giLCB0ZW1wZXJhdHVyZT0wLjY1LCBtYXhfdG9rZW5zPTIwNDgpOgogICAgdXJsID0gZiJodHRwczovL2dlbmVyYXRpdmVsYW5ndWFnZS5nb29nbGVhcGlzLmNvbS92MWJldGEvbW9kZWxzL3ttb2RlbH06Z2VuZXJhdGVDb250ZW50IgogICAgaGVhZGVycyA9IHsKICAgICAgICAiQ29udGVudC1UeXBlIjogImFwcGxpY2F0aW9uL2pzb24iLAogICAgICAgICJ4LWdvb2ctYXBpLWtleSI6IGFwaV9rZXksCiAgICB9CiAgICBwYXlsb2FkID0gewogICAgICAgICJzeXN0ZW1faW5zdHJ1Y3Rpb24iOiB7InBhcnRzIjogW3sidGV4dCI6IHN5c3RlbV9wcm9tcHR9XX0sCiAgICAgICAgImNvbnRlbnRzIjogW3sicm9sZSI6ICJ1c2VyIiwgInBhcnRzIjogW3sidGV4dCI6IHByb21wdH1dfV0sCiAgICAgICAgImdlbmVyYXRpb25Db25maWciOiB7CiAgICAgICAgICAgICJ0ZW1wZXJhdHVyZSI6IHRlbXBlcmF0dXJlLAogICAgICAgICAgICAibWF4T3V0cHV0VG9rZW5zIjogbWF4X3Rva2VucywKICAgICAgICB9LAogICAgfQogICAgcmVzcCA9IHJlcXVlc3RzLnBvc3QodXJsLCBoZWFkZXJzPWhlYWRlcnMsIGpzb249cGF5bG9hZCwgdGltZW91dD02MCkKICAgIGlmIHJlc3Auc3RhdHVzX2NvZGUgIT0gMjAwOgogICAgICAgIHJhaXNlIFJ1bnRpbWVFcnJvcihmIkdlbWluaSBBUEkgZXJyb3IgKHtyZXNwLnN0YXR1c19jb2RlfSk6IHtyZXNwLnRleHRbOjQwMF19IikKICAgIGRhdGEgPSByZXNwLmpzb24oKQogICAgY2FuZGlkYXRlcyA9IGRhdGEuZ2V0KCJjYW5kaWRhdGVzIikgb3IgW10KICAgIGlmIG5vdCBjYW5kaWRhdGVzOgogICAgICAgIHJhaXNlIFJ1bnRpbWVFcnJvcihmIkdlbWluaSByZXR1cm5lZCBubyBjYW5kaWRhdGVzOiB7c3RyKGRhdGEpWzozMDBdfSIpCiAgICBwYXJ0cyA9IGNhbmRpZGF0ZXNbMF0uZ2V0KCJjb250ZW50Iiwge30pLmdldCgicGFydHMiLCBbXSkKICAgIHJldHVybiAiIi5qb2luKHAuZ2V0KCJ0ZXh0IiwgIiIpIGZvciBwIGluIHBhcnRzKS5zdHJpcCgpCgoKZGVmIGdlbmVyYXRlX3Nlb19wYWNrYWdlKHRvcGljPSIiLCBwbGFuX21kPSIiLCBsb25nX21kPSIiLCBzaG9ydF9tZD0iIiwgYW5hbHl0aWNzX3JlcG9ydD0iIiwgY29uZmlnX3BhdGg9ImNvbmZpZy5qc29uIik6CiAgICAiIiIKICAgIEFnZW50IDUgKEdlbWluaSBTRU8pOiBHZW5lcmF0ZXMgc3RyaWN0bHkgc2VwYXJhdGUgWW91VHViZSBTRU8gKDE2OjkpCiAgICBhbmQgSW5zdGFncmFtIFJlZWxzIFNFTyAoOToxNikgcGFja2FnZXMuCiAgICAiIiIKICAgIGFwaV9rZXkgPSBfZ2V0X2dlbWluaV9rZXkoY29uZmlnX3BhdGgpCiAgICBpZiBub3QgYXBpX2tleToKICAgICAgICByYWlzZSBWYWx1ZUVycm9yKCJNaXNzaW5nICdnZW1pbmlfYXBpX2tleScgaW4gY29uZmlnLmpzb24gKG9yIEdFTUlOSV9BUElfS0VZIGVudiB2YXIpLiIpCgogICAgY2ZnID0gX2xvYWRfY29uZmlnKGNvbmZpZ19wYXRoKQogICAgbW9kZWwgPSAoY2ZnLmdldCgiZ2VtaW5pX21vZGVsIikgb3IgImdlbWluaS0yLjUtZmxhc2giKS5zdHJpcCgpCgogICAgc3lzdGVtX3Byb21wdCA9ICgKICAgICAgICAiWW91IGFyZSBhbiBleHBlcnQgWW91VHViZSBhbmQgSW5zdGFncmFtIFNFTyBzdHJhdGVnaXN0IGZvciAnSGF1bnRUYWxlcycsICIKICAgICAgICAiYSBkYXJrIEt1bWFvbmkgZm9say1ob3Jyb3Igc3Rvcnl0ZWxsaW5nIGNoYW5uZWwgZnJvbSBVdHRhcmFraGFuZCwgSW5kaWEuICIKICAgICAgICAiS2VlcCBZb3VUdWJlIFNFTyAoMTY6OSBsb25nIHZpZGVvKSBhbmQgSW5zdGFncmFtIFJlZWxzIFNFTyAoOToxNiBzaG9ydCB2aWRlbykgc3RyaWN0bHkgc2VwYXJhdGUuICIKICAgICAgICAiVXNlIGNsZWFyLCBhdG1vc3BoZXJpYyBFbmdsaXNoIHdpdGggYXV0aGVudGljIEt1bWFvbmkvVXR0YXJha2hhbmQgZm9sa2xvcmUgdGVybXMgd2hlcmUgcmVsZXZhbnQuICIKICAgICAgICAiU3RheSBmYWl0aGZ1bCB0byB0aGUgcHJvdmlkZWQgc3RvcnkgYW5kIG5ldmVyIGludmVudCBmYWtlIHN0YXRzLiIKICAgICkKCiAgICB1c2VyX3Byb21wdCA9IGYiIiJDcmVhdGUgYSByZWFkeS10by1jb3B5IHB1Ymxpc2hpbmcgJiBTRU8ga2l0IGZvciB0aGlzIEhhdW50VGFsZXMgZXBpc29kZS4KClRPUElDOiB7dG9waWMgb3IgJ0t1bWFvbmkgRm9sa2xvcmUgTGVnZW5kJ30KClNUT1JZIFBMQU4gRVhDRVJQVDoKeyhwbGFuX21kIG9yICcnKVs6MTIwMF19CgpMT05HIFZJREVPIEVYQ0VSUFQgKDE2OjkpOgp7KGxvbmdfbWQgb3IgJycpWzoyMjAwXX0KClNIT1JUIFJFRUwgRVhDRVJQVCAoOToxNik6Cnsoc2hvcnRfbWQgb3IgJycpWzoxNDAwXX0KCldJTk5JTkcgSE9PS1MgLyBBTkFMWVRJQ1MgQ09OVEVYVDoKeyhhbmFseXRpY3NfcmVwb3J0IG9yICcnKVs6MTAwMF19CgpGb3JtYXQgdGhlIG91dHB1dCBjbGVhbmx5IGluIE1hcmtkb3duIHdpdGggVFdPIHN0cmljdGx5IHNlcGFyYXRlIHNlY3Rpb25zOgoKIyMgMS4gWW91VHViZSBTRU8gKDE2OjkgTG9uZyBWaWRlbykKLSAqKjMgSGlnaC1DVFIgVGl0bGUgT3B0aW9ucyoqICh1bmRlciA2NSBjaGFyYWN0ZXJzIGVhY2gsIGN1cmlvc2l0eS1kcml2ZW4sIHNlYXJjaC1mcmllbmRseSkKLSAqKllvdVR1YmUgRGVzY3JpcHRpb24qKiAoc3Ryb25nIDItbGluZSBob29rIGFib3ZlIHRoZSBmb2xkLCBzdG9yeSBwcmVtaXNlLCBLdW1hb24vVXR0YXJha2hhbmQgZm9sa2xvcmUgY29udGV4dCwgc2ltcGxlIGNoYXB0ZXIgdGltZXN0YW1wcyB0ZW1wbGF0ZSwgYW5kIHN1YnNjcmliZSBDVEEpCi0gKipZb3VUdWJlIFNlYXJjaCBUYWdzKiogKDE1LTIwIGNvbW1hLXNlcGFyYXRlZCBrZXl3b3JkIHRhZ3MgaW4gYSBjb3B5YWJsZSBjb2RlIGJsb2NrKQotICoqWW91VHViZSBIYXNodGFncyoqICgzLTUgaGFzaHRhZ3MgZm9yIHRoZSBib3R0b20gb2YgdGhlIGRlc2NyaXB0aW9uKQoKIyMgMi4gSW5zdGFncmFtIFJlZWxzIFNFTyAoOToxNiBTaG9ydCBWaWRlbykKLSAqKlJlZWwgQ2FwdGlvbioqIChwdW5jaHkgb3BlbmluZyBob29rIGxpbmUsIDItMyBhdG1vc3BoZXJpYyBsaW5lcyBjb25uZWN0aW5nIHRvIHRoZSBmdWxsIFlvdVR1YmUgZXBpc29kZSwgYW5kIGEgc2hhcmUvc2F2ZSBDVEEpCi0gKipQaW5uZWQgQ29tbWVudCBJZGVhKiogKDEgZW5nYWdpbmcgcXVlc3Rpb24gdG8gdHJpZ2dlciBjb21tZW50cykKLSAqKkluc3RhZ3JhbSBIYXNodGFncyoqICgxMi0xOCB0YXJnZXRlZCBoYXNodGFncyBpbiBhIGNvcHlhYmxlIGNvZGUgYmxvY2sgbWl4aW5nIEt1bWFvbmkvVXR0YXJha2hhbmQgZm9sa2xvcmUsIGZvbGsgaG9ycm9yLCBhbmQgUmVlbHMgZGlzY292ZXJ5IHRhZ3MpCiIiIgoKICAgIHJldHVybiBjYWxsX2dlbWluaSh1c2VyX3Byb21wdCwgc3lzdGVtX3Byb21wdCwgYXBpX2tleT1hcGlfa2V5LCBtb2RlbD1tb2RlbCkK"

# 1. Write agents/seo_agent.py
os.makedirs("agents", exist_ok=True)
with open(os.path.join("agents", "seo_agent.py"), "wb") as f:
    f.write(base64.b64decode(SEO_B64))
print("[1/4] Created agents/seo_agent.py")

# 2. Ensure gemini_api_key placeholder exists in config.json
if os.path.exists("config.json"):
    with open("config.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)
    if "gemini_api_key" not in cfg:
        cfg["gemini_api_key"] = ""
        cfg["gemini_model"] = "gemini-2.5-flash"
        with open("config.json", "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        print("[2/4] Added 'gemini_api_key' field to config.json (paste your key there!)")
    else:
        print("[2/4] config.json already has 'gemini_api_key'")

# 3. Patch agents/package_writer.py to also save seo_md
pw_path = os.path.join("agents", "package_writer.py")
if os.path.exists(pw_path):
    with open(pw_path, "r", encoding="utf-8") as f:
        pw = f.read()
    if "seo_md" not in pw:
        pw = pw.replace(
            'def save_package(pitch, long_md, short_md, custom_topic="", outputs_dir="outputs"):',
            'def save_package(pitch, long_md, short_md, custom_topic="", outputs_dir="outputs", seo_md=""):'
        )
        old_short = '    with open(os.path.join(outputs_dir, "short_video_latest.md"), "w", encoding="utf-8") as f:\n        f.write(short_md)'
        new_short = (
            '    with open(os.path.join(outputs_dir, "short_video_latest.md"), "w", encoding="utf-8") as f:\n'
            '        f.write(short_md)\n'
            '    if seo_md:\n'
            '        with open(os.path.join(outputs_dir, "seo_latest.md"), "w", encoding="utf-8") as f:\n'
            '            f.write(seo_md)'
        )
        pw = pw.replace(old_short, new_short)
        old_pkg = '        f"# PART 2: SHORT VIDEO (9:16 - SCRIPT + VISUAL PROMPTS)\\n\\n{short_md}\\n"\n    )'
        new_pkg = (
            '        f"# PART 2: SHORT VIDEO (9:16 - SCRIPT + VISUAL PROMPTS)\\n\\n{short_md}\\n"\n'
            '        + (f"\\n---\\n\\n# PART 3: YOUTUBE & INSTAGRAM SEO (GEMINI)\\n\\n{seo_md}\\n" if seo_md else "")\n'
            '    )'
        )
        pw = pw.replace(old_pkg, new_pkg)
        with open(pw_path, "w", encoding="utf-8") as f:
            f.write(pw)
        print("[3/4] Patched agents/package_writer.py to include SEO package")
    else:
        print("[3/4] agents/package_writer.py already supports seo_md")

# 4. Patch app.py to add /api/agent/seo and include seo_md in /api/agent/save
if os.path.exists("app.py"):
    with open("app.py", "r", encoding="utf-8") as f:
        app_code = f.read()
    if "/api/agent/seo" not in app_code:
        app_code = app_code.replace(
            "from agents.package_writer import save_package",
            "from agents.package_writer import save_package\nfrom agents.seo_agent import generate_seo_package"
        )
        seo_route = (
            '@app.route("/api/agent/seo", methods=["POST"])\n'
            'def agent_seo():\n'
            '    """Agent 5 (Gemini): Separate YouTube SEO and Instagram Reels SEO package."""\n'
            '    data = _body()\n'
            '    try:\n'
            '        report_txt = _read_text("data/analytics_report.txt", "")\n'
            '        seo_md = generate_seo_package(\n'
            '            topic=(data.get("topic") or "").strip(),\n'
            '            plan_md=data.get("plan_md") or "",\n'
            '            long_md=data.get("long_md") or "",\n'
            '            short_md=data.get("short_md") or "",\n'
            '            analytics_report=report_txt,\n'
            '        )\n'
            '        return jsonify({"status": "ok", "seo_md": seo_md})\n'
            '    except Exception as e:\n'
            '        return _error(e)\n\n\n'
            '@app.route("/api/agent/save", methods=["POST"])'
        )
        app_code = app_code.replace('@app.route("/api/agent/save", methods=["POST"])', seo_route)
        app_code = app_code.replace(
            '            custom_topic=(data.get("topic") or "").strip(),\n        )',
            '            custom_topic=(data.get("topic") or "").strip(),\n            seo_md=data.get("seo_md") or "",\n        )'
        )
        with open("app.py", "w", encoding="utf-8") as f:
            f.write(app_code)
        print("[4/4] Patched app.py with /api/agent/seo and updated /api/agent/save")
    else:
        print("[4/4] app.py already has /api/agent/seo")

print("\nDone! Paste your Gemini API key in config.json -> 'gemini_api_key' and restart python app.py.")
