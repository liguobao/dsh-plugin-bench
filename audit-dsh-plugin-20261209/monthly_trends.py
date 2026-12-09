"""Compare creation cohorts using the existing dsh-plugin-bench audit results."""
import json
from collections import Counter
from pathlib import Path

SNAPSHOT = Path(__file__).resolve().parent


def read_json(name):
    return json.loads((SNAPSHOT / name).read_text(encoding="utf-8"))


def main():
    with (SNAPSHOT / "repos.jsonl").open(encoding="utf-8") as source:
        metadata = {row["repo"]: row for row in map(json.loads, source)}
    landscape = read_json("plugin_landscape.json")["records"]
    productive = {row["repo"]: row for row in read_json("productivity_analysis.json")["all"]}
    anchor = read_json("audit_summary.json")["snapshot"]["anchor"]
    result = {"anchor": anchor, "months": {}}
    for month in ("2026-10", "2026-11"):
        cohort = [row for row in landscape if metadata[row["repo"]]["created"].startswith(month)]
        native = [row for row in cohort if row["classification"] == "native"]
        active = [row for row in cohort if row["active_starred"]]
        tools = [productive[row["repo"]] for row in cohort if row["repo"] in productive]
        result["months"][month] = {
            "enumerated": len(cohort),
            "classification": Counter(row["classification"] for row in cohort),
            "content_families": Counter(row["content_family"] for row in cohort),
            "native": len(native),
            "native_active": sum(row["pushed"] >= anchor for row in native),
            "active_starred": len(active),
            "native_active_starred": sum(row["classification"] == "native" for row in active),
            "productive_candidates": len(tools),
            "productivity_categories": Counter(row["category"] for row in tools),
            "with_release": sum(row["has_release"] for row in tools),
            "npm_published": sum(row["npm_published"] for row in tools),
            "with_either_channel": sum(row["has_release"] or row["npm_published"] for row in tools),
        }
    print(json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
