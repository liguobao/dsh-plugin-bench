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
    landscape = json.loads((root / "plugin_landscape.json").read_text())
    family_by_repo = {r["repo"]: r["content_family"] for r in landscape["records"]}
    for row in read_rows(root / "review/readme-review.jsonl"):
        if row.get("classification_override"):
            classes[row["repo"]] = row["classification_override"]
        if row.get("family_override"):
            family_by_repo[row["repo"]] = row["family_override"]
    native_totals = Counter(
        family_by_repo[r["repo"]] for r in metadata if classes.get(r["repo"]) == "native"
    )
    assert native_totals == summary["families_native"]
    months = {}
    for month in ("2026-08", "2026-09", "2026-10", "2026-11"):
        cohort = [r for r in metadata if r["created"].startswith(month)]
        native = [r for r in cohort if classes.get(r["repo"]) == "native"]
        owners = Counter(r["repo"].split("/")[0] for r in native)
        family_counts = dict(Counter(family_by_repo[r["repo"]] for r in native))
        if month in summary["months_native"]:
            assert len(native) == summary["months_native"][month]["created"]
            assert family_counts == summary["months_native"][month]["families"]
        months[month] = {
            "enumerated": len(cohort),
            "native": len(native),
            "native_families": family_counts,
            "native_owner_accounts": len(owners),
            "native_top_owner_accounts": owners.most_common(10),
            "native_snapshot_anchor_starred": sum(
                r["pushed"] >= summary["anchor"] and r["stars"] >= 1 for r in native
            ),
            "native_created_and_last_pushed_same_utc_day": sum(
                r["created"][:10] == r["pushed"][:10] for r in native
            ),
            "native_snapshot_stars_ge_1": sum(r["stars"] >= 1 for r in native),
            "native_snapshot_stars_ge_10": sum(r["stars"] >= 10 for r in native),
        }
    previous = None
    for values in months.values():
        values["enumerated_mom_pct"] = (
            (values["enumerated"] / previous["enumerated"] - 1) * 100
            if previous else None
        )
        previous = values
    a, b = (months[m] for m in ("2026-10", "2026-11"))
    families = []
    for family, count in summary["families_native"].items():
        counts = {m: values["native_families"].get(family, 0) for m, values in months.items()}
        shares = {m: counts[m] / months[m]["native"] * 100 for m in months}
        x, y = counts["2026-10"], counts["2026-11"]
        families.append({
            "family": family, "snapshot_native": count,
            "created_by_month": counts,
            "share_pct_by_month": shares,
            "oct_created": x, "nov_created": y,
            "count_change_pct": (y / x - 1) * 100 if x else None,
            "oct_share_pct": x / a["native"] * 100,
            "nov_share_pct": y / b["native"] * 100,
            "share_change_pp": (y / b["native"] - x / a["native"]) * 100,
            "snapshot_active_starred": summary["families_active_native"].get(family, 0),
        })
    assert sum(r["snapshot_native"] for r in families) == summary["native"]
    for month, values in months.items():
        assert sum(r["created_by_month"][month] for r in families) == values["native"]
    return {
        "snapshot_date": "2026-12-09",
        "window_utc": ["2026-08-01T00:00:00Z", "2026-12-01T00:00:00Z"],
        "comparison_months": ["2026-10", "2026-11"],
        "release_evidence_window_utc": summary["window_utc"],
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
            for name in ["repos.jsonl", "classification.jsonl", "plugin_landscape.json", "review/readme-review.jsonl", "review/review-summary.json"]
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
