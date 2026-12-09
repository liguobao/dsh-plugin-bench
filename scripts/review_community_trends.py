#!/usr/bin/env python3
"""Recompute the December review from immutable census data and explicit judgments.

Offline by default. This does not turn a keyword hit or a downloaded README into
an independent usability test. The review ledger is authored separately.
"""
import argparse
import hashlib
import json
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text().split("\n") if line.strip()]


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audit_dir", type=Path)
    args = parser.parse_args()
    root = args.audit_dir
    out = root / "review"
    judgments = read_jsonl(out / "readme-review.jsonl")
    overrides = {r["repo"]: r for r in judgments}
    metadata = read_jsonl(root / "repos.jsonl")
    classes = {r["repo"]: r["cls"] for r in read_jsonl(root / "classification.jsonl")}
    classes["deepseek-ai/deepseek-harness"] = "core-excluded"
    for r in judgments:
        if r.get("classification_override"):
            classes[r["repo"]] = r["classification_override"]
    anchor = "2026-12-05T14:16:33Z"
    cutoff = (datetime.fromisoformat(anchor.replace("Z", "+00:00")) - timedelta(days=1)).isoformat().replace("+00:00", "Z")
    landscape = json.loads((root / "plugin_landscape.json").read_text())
    families = {r["repo"]: r["content_family"] for r in landscape["records"]}
    original_families = families.copy()
    for r in judgments:
        if r.get("family_override"):
            families[r["repo"]] = r["family_override"]
    active = [r for r in metadata if r["stars"] >= 1 and r["pushed"] >= anchor]
    native = [r for r in metadata if classes.get(r["repo"]) == "native"]
    active_native = [r for r in active if classes.get(r["repo"]) == "native"]
    dist = {r["repo"]: r for r in read_jsonl(root / "dist_check.jsonl")}

    def distribution(rows):
        d = [dist[r["repo"]] for r in rows if r["repo"] in dist]
        packages = {}
        for row in d:
            if row.get("npm_name") and row.get("npm_exists"):
                packages.setdefault(row["npm_name"], []).append(row)
        return {
            "checked": len(d), "release_positive": sum(x["releases"] > 0 for x in d),
            "latest_10_release_asset_downloads": sum(x["rel_downloads"] for x in d),
            "release_positive_zero_assets": sum(x["releases"] > 0 and x["rel_downloads"] == 0 for x in d),
            "npm_positive": sum(bool(x["npm_exists"]) for x in d),
            "npm_named_not_confirmed": sum(bool(x["npm_name"]) and not x["npm_exists"] for x in d),
            "npm_weekly_observed": sum(x.get("npm_weekly") or 0 for x in d),
            "npm_weekly_missing": sum(bool(x["npm_exists"]) and x.get("npm_weekly") is None for x in d),
            "unique_positive_packages": len(packages),
            "unique_packages_with_weekly": sum(any(x.get("npm_weekly") is not None for x in group) for group in packages.values()),
            "weekly_deduplicated_by_name": sum(max(x.get("npm_weekly") or 0 for x in group) for group in packages.values()),
            "package_collisions": {name: [x["repo"] for x in group] for name, group in packages.items() if len(group) > 1},
        }

    def family_counts(rows):
        return dict(Counter(families[r["repo"]] for r in rows).most_common())

    ledger = []
    digest = {line.split()[1]: line for line in (out / "active-digest.txt").read_text().split('\n') if line.strip()}
    for r in sorted(active, key=lambda x: (-x["stars"], x["repo"])):
        n = r["repo"]
        j = overrides.get(n, {})
        ledger.append({
            **r, "classification": classes.get(n, "unclassified"),
            "machine_family": original_families[n], "reviewed_family": families[n],
            "digest_reviewed": True, "readme_review": j.get("readme_review", "digest-only"),
            "review_digest": digest[n],
            "judgment": j.get("judgment", "not-individually-validated"),
            "reason": j.get("reason"),
        })
    (out / "active-reviewed.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in ledger))
    (out / "native-reviewed.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in native))
    high = [r for r in native if r["stars"] >= 10]
    stalled = [r for r in high if r["pushed"] < anchor]
    periods = {}
    for m in ("2026-10", "2026-11"):
        rs = [r for r in native if r["created"].startswith(m)]
        aa = [r for r in rs if r["pushed"] >= anchor and r["stars"] >= 1]
        periods[m] = {"created": len(rs), "snapshot_anchor_starred": len(aa), "families": family_counts(rs)}
    tiers = {}
    for label, low, upper in [("100+",100,10**9),("20–99",20,100),("5–19",5,20),("1–4",1,5),("0",0,1)]:
        rs = [r for r in native if low <= r["stars"] < upper]
        tiers[label] = {"total": len(rs), "anchor": sum(r["pushed"] >= anchor for r in rs)}
    summary = {
        "anchor": anchor, "window_utc": ["2026-10-01T00:00:00Z", "2026-12-01T00:00:00Z"],
        "enumerated": len(metadata), "classification": dict(Counter(classes.get(r["repo"], "unclassified") for r in metadata)),
        "native": len(native), "anchor_all": sum(r["pushed"] >= anchor for r in metadata),
        "active_starred": len(active), "native_anchor": sum(r["pushed"] >= anchor for r in native),
        "native_active_starred": len(active_native), "native_tiers": tiers,
        "native_one_shot": sum(r["created"][:10] == r["pushed"][:10] for r in native),
        "native_languages": Counter(r.get("lang") or "Unknown" for r in native).most_common(8),
        "high_star": {"total": len(high), "active": len(high)-len(stalled), "stalled": len(stalled),
          "stalled_one_shot": sum(r["created"][:10] == r["pushed"][:10] for r in stalled),
          "definite": sum(r["pushed"] < cutoff for r in stalled),
          "borderline": sum(r["pushed"] >= cutoff for r in stalled),
          "top_definite": sorted([r for r in stalled if r["pushed"] < cutoff], key=lambda x:-x["stars"])[:10],
          "top_borderline": sorted([r for r in stalled if r["pushed"] >= cutoff], key=lambda x:-x["stars"])[:3]},
        "families_all": family_counts(metadata), "families_native": family_counts(native),
        "families_active_native": family_counts(active_native),
        "families_head_native": family_counts([r for r in active_native if r["stars"] >= 10]),
        "families_tail_native": family_counts([r for r in active_native if r["stars"] < 10]),
        "family_anchor_native": {f:sum(r["pushed"]>=anchor for r in native if families[r["repo"]]==f) for f in sorted(set(families.values()))},
        "owners_active_native": Counter(r["repo"].split('/')[0] for r in active_native).most_common(10),
        "owner_count_native_active": len({r["repo"].split('/')[0] for r in active_native}),
        "distribution_all": distribution(active), "distribution_native": distribution(active_native),
        "months_native": periods, "reviewed_readmes": len(judgments),
        "readmes_full_read": sum(r["readme_review"] == "full-text" for r in judgments),
        "family_overrides": sum(r.get("family_override") is not None and r["family_override"] != original_families.get(r["repo"]) for r in judgments),
        "classification_overrides": [r for r in judgments if r.get("classification_override")],
        "inputs_sha256": {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ["repos.jsonl","classification.jsonl","dist_check.jsonl","plugin_landscape.json","review/readme-review.jsonl","review/active-digest.txt"]},
    }
    if (out / "npm-weekly-dated.json").exists():
        dated = {r['package']:r for r in json.loads((out/'npm-weekly-dated.json').read_text())}
        checked = {r['repo']:r for r in json.loads((out/'npm-rechecked.json').read_text())}
        def dated_distribution(rows):
            mapping = {}
            for row in rows:
                n = row['repo']
                old = dist.get(n, {})
                check = checked.get(n, {})
                name = check.get('npm_name', old.get('npm_name'))
                published = check.get('registry_http') == 200 if check else old.get('npm_exists')
                if name and published:
                    mapping.setdefault(name, []).append(n)
            known = {n:dated[n] for n in mapping if dated.get(n,{}).get('status') == 'ok'}
            return {
                'period': ['2026-12-02','2026-12-08'],
                'positive_repositories': sum(len(rs) for rs in mapping.values()),
                'unique_packages': len(mapping), 'download_known': len(known),
                'download_unknown': len(mapping)-len(known),
                'observed_downloads': sum(r['downloads'] for r in known.values()),
                'top': [{'package':n,'repos':mapping[n],'downloads':r['downloads']} for n,r in sorted(known.items(),key=lambda x:-x[1]['downloads'])[:10]],
                'repository_attribution': 'package-name links, not all registry repository fields individually verified; collisions are not independent usage',
            }
        summary['dated_npm_all'] = dated_distribution(active)
        summary['dated_npm_native'] = dated_distribution(active_native)
        for filename in ['review/npm-weekly-dated.json','review/npm-rechecked.json']:
            summary['inputs_sha256'][filename] = hashlib.sha256((root/filename).read_bytes()).hexdigest()
    write_json(out / "review-summary.json", summary)
    print(json.dumps({k:v for k,v in summary.items() if k in ["native","native_active_starred","reviewed_readmes","readmes_full_read","family_overrides","distribution_native","months_native"]},ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
