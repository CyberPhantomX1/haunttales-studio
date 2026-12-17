import os
from agents.insights_fetcher import fetch_recent_reels
from agents.hook_analyst import analyze_hooks
from agents.story_writer import suggest_topics, generate_story_package, DEFAULT_MINUTES
from agents.funnel_optimizer import optimize_funnel
from agents.package_writer import save_package


def run_analytics_loop():
    print("\n[Agent 1] Fetching ALL Instagram Reels insights...")
    metrics_data = fetch_recent_reels()
    print(f"[Agent 1] Fetched {metrics_data['total_posts']} total posts -> saved to data/latest_metrics.json")

    print("[Agent 2] Analyzing all hooks & script performance with Groq AI...")
    report = analyze_hooks(metrics_data)

    print("\n" + "=" * 55)
    print(report)
    print("=" * 55)
    print("Report saved to data/analytics_report.txt")


def run_creation_loop():
    if not os.path.exists("data/analytics_report.txt"):
        print("\n[Info] No analytics report found yet. Running Analytics Loop first so AI can suggest better topics...")
        run_analytics_loop()

    shown = []
    topic = ""
    print("\n[Agent 3] Kaunsa topic banana hai?")
    while not topic:
        entry = input("Apna topic likho (ya 's' dabao = AI se 5 topic suggest): ").strip()
        if entry.lower() == "s":
            ideas = suggest_topics(rejected_topics=shown)
            for i, t in enumerate(ideas, 1):
                print(f"  {i}. {t['title']}  -  {t['hook']}")
                shown.append(t["title"])
            pick = input("Number chuno (ya Enter = aur topic dikhao): ").strip()
            if pick.isdigit() and 1 <= int(pick) <= len(ideas):
                topic = ideas[int(pick) - 1]["title"]
        elif entry:
            topic = entry

    mins = input(f"Long video kitne minute ki ho? (10-12, Enter = {DEFAULT_MINUTES}): ").strip()
    minutes = int(mins) if mins.isdigit() else DEFAULT_MINUTES

    print(f"\n[Locked] Topic: {topic} | {minutes} min. Ab Agent 3 aur Agent 4 apne aap poora kaam karenge...")
    plan, long_video_package = generate_story_package(topic, minutes)

    analytics_report = ""
    if os.path.exists("data/analytics_report.txt"):
        with open("data/analytics_report.txt", "r", encoding="utf-8") as f:
            analytics_report = f.read()

    print("[Agent 4] Writing Instagram Short (trailer for the YouTube video) + 9:16 prompts...")
    short_video_package = optimize_funnel(
        long_video_package,
        analytics_report=analytics_report,
        plan_md=plan["plan_md"],
        total_scenes=plan["total_scenes"],
        minutes=plan["minutes"],
    )

    output_file = save_package(plan["plan_md"], long_video_package, short_video_package, topic)

    print("\n" + "=" * 55)
    print("ALL DONE! READY FOR VIDEO GENERATION:")
    print(f"1. Full Package: {output_file}")
    print("2. Long Video (YouTube, scene by scene): outputs/long_video_scenes_latest.md")
    print("3. Short Video (Instagram, 45s + 9:16 prompts): outputs/short_video_latest.md")
    print("=" * 55)


def main():
    while True:
        print("\n=== HAUNTTALES HANDS-FREE AUTOMATION SYSTEM ===")
        print("1. Run Analytics Loop (Fetch ALL IG Insights & Analyze Hooks)")
        print("2. Choose Topic & Auto-Generate Everything (Long + Short)")
        print("3. Exit")

        choice = input("Select option (1/2/3): ").strip()

        if choice == "1":
            try:
                run_analytics_loop()
            except Exception as e:
                print(f"\n[Error in Analytics Pipeline]: {e}")

        elif choice == "2":
            try:
                run_creation_loop()
            except Exception as e:
                print(f"\n[Error in Creation Pipeline]: {e}")

        elif choice == "3":
            print("Exiting. Happy haunting!")
            break
        else:
            print("Invalid choice. Please enter 1, 2, or 3.")


if __name__ == "__main__":
    main()