#!/usr/bin/env python3
"""
merge_native_review.py — add submitted native review results to the current snapshot, without re-exporting the ledger.

build_dataset.py re-exports everything from the ledger, which also pulls in images generated after the last release.
This script only touches what native review changed:
  - reads data/generations.jsonl as it is,
  - finds the records whose submitted native reviews (aifont.ai/native-review) differ from what the snapshot holds,
    plus the records waiting for a second native reading,
  - rebuilds those from the ledger's reviews and all their native reviews, with the same functions build_dataset.py uses
    (apply_native -> native_verdict), so both scripts always reach the same verdict,
  - writes audits/<batch>/results.csv and recomputes data/generations.csv, data/summary.json and the README numbers.

Run from the AIFont workspace (needs ssh access to the production host):
  python3 scripts/merge_native_review.py
"""
import collections
import json

import build_dataset as b


def native_key(reviews):
    return sorted((o["reviewer"], o["batch"], o["text_verdict"] or "", o["reviewed_at"]) for o in reviews if o.get("batch"))


def to_rebuild(recs, by_native):
    """Ids whose native reviews changed since the snapshot, and every second-reading record."""
    out = set()
    for r in recs:
        now = sorted((n["name"], n["batch"], b.AUDIT_VERDICT.get(n["verdict"]) or "", n["reviewed_at"]) for n in by_native.get(r["id"], ()))
        if r["id"] in b.RECHECK_IDS or now != native_key(r["reviews"]):
            out.add(r["id"])
    return out


def rebuild(rec, ledger_reviews, ns):
    """The record as build_dataset.record() would make it now, keeping the snapshot's own generation fields."""
    return b.apply_native({**rec, **b.ledger_judgement(ledger_reviews, rec["target_text"])}, ns)


def main():
    native = b.query(b.NATIVE_SQL)
    for n in native:
        n["name"] = b.credit(n)
    recs = [json.loads(line) for line in (b.DATA / "generations.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    if any("rendered_note" not in r for r in recs):
        raise SystemExit("this snapshot predates v1.3.0 (no rendered_note field): run build_dataset.py instead")
    ids = {r["id"] for r in recs}
    missing = [n for n in native if n["attempt_id"] not in ids]
    if missing:
        raise SystemExit(f"{len(missing)} native review results point at records not in this snapshot")
    by_native = collections.defaultdict(list)
    for n in native:
        by_native[n["attempt_id"]].append(n)
    todo = to_rebuild(recs, by_native)
    ledger = collections.defaultdict(list)
    if todo:
        for r in b.query(b.reviews_sql(todo)):
            ledger[r["attempt_id"]].append(r)
    changed = 0
    for i, r in enumerate(recs):
        if r["id"] in todo:
            recs[i] = rebuild(r, ledger[r["id"]], by_native.get(r["id"], ()))
            changed += recs[i]["text_verdict"] != r["text_verdict"]
    b.write_audit_results(native)
    b.write_outputs(recs, None, set())
    print(f"   {len(native)} native review results on file, {len(todo)} records rebuilt, {changed} text verdicts changed")


if __name__ == "__main__":
    main()
