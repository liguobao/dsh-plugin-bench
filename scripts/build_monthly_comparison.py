#!/usr/bin/env python3
"""Compare creation cohorts in the fixed December census, without inferring retention."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def read_rows(path):
    return [json.loads(line) for line in path.read_text().split("\n") if line.strip()]


def build(root):
    summary = json.loads((root / "review/review-summary.json").read_text())
    metadata = read_rows(root / "repos.jsonl")
    classes = {r["repo"]: r["cls"] for r in read_rows(root / "classification.jsonl")}
    classes["deepseek-ai/deepseek-harness"] = "core-excluded"
    for row in read_rows(root / "review/readme-review.jsonl"):
        if row.get("classification_override"):
            classes[row["repo"]] = row["classification_override"]
    months = {}
    for month in ("2026-10", "2026-11"):
        cohort = [r for r in metadata if r["created"].startswith(month)]
        native = [r for r in cohort if classes.get(r["repo"]) == "native"]
        owners = Counter(r["repo"].split("/")[0] for r in native)
        assert len(native) == summary["months_native"][month]["created"]
        months[month] = {
            "enumerated": len(cohort),
            "native": len(native),
            "native_owner_accounts": len(owners),
            "native_top_owner_accounts": owners.most_common(10),
            "native_created_and_last_pushed_same_utc_day": sum(
                r["created"][:10] == r["pushed"][:10] for r in native
            ),
            "native_snapshot_stars_ge_1": sum(r["stars"] >= 1 for r in native),
            "native_snapshot_stars_ge_10": sum(r["stars"] >= 10 for r in native),
        }
    a, b = (summary["months_native"][m] for m in months)
    families = []
    for family, count in summary["families_native"].items():
        x, y = a["families"].get(family, 0), b["families"].get(family, 0)
        families.append({
            "family": family, "snapshot_native": count,
            "oct_created": x, "nov_created": y,
            "count_change_pct": (y / x - 1) * 100 if x else None,
            "oct_share_pct": x / a["created"] * 100,
            "nov_share_pct": y / b["created"] * 100,
            "share_change_pp": (y / b["created"] - x / a["created"]) * 100,
            "snapshot_active_starred": summary["families_active_native"].get(family, 0),
        })
    assert sum(r["snapshot_native"] for r in families) == summary["native"]
    assert sum(r["oct_created"] for r in families) == a["created"]
    assert sum(r["nov_created"] for r in families) == b["created"]
    return {
        "snapshot_date": "2026-12-09",
        "window_utc": summary["window_utc"],
        "interpretation": {
            "cohorts": "Repositories present in this census, grouped by UTC creation month; not historical net additions.",
            "families": "Current machine classification plus 41 recorded corrections; not a full semantic review or historical feature taxonomy.",
            "owners": "Distinct owner accounts within each creation cohort, not new developers or verified unique people.",
            "activity": "December anchor and star observations are current filters, not cohort retention or usability.",
            "engineering": "Generic build/test/verify vocabulary over-merges this category; do not interpret as precise demand share.",
        },
        "months": months,
        "families": families,
        "inputs_sha256": {
            name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in ["repos.jsonl", "classification.jsonl", "review/readme-review.jsonl", "review/review-summary.json"]
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_dir", type=Path)
    args = parser.parse_args()
    data = build(args.audit_dir)
    target = args.audit_dir / "review/monthly-comparison.json"
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"output": str(target), "months": data["months"]}, ensure_ascii=False, indent=2))
