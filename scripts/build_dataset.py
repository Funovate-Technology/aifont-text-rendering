#!/usr/bin/env python3
"""
build_dataset.py — export the AIFont generation ledger into the public dataset files.

Reads the production ledger (gen_attempts + gen_reviews) and writes:
  data/generations.jsonl   one record per successful generation (schema: SCHEMA.md)
  data/generations.csv     the same, flattened, without the prompt text
  data/prompts.jsonl       one record per distinct prompt (prompt_hash -> text)
  data/summary.json        accuracy by model x language (first attempts only)
and refreshes the numbers between the <!-- stats --> markers in README.md.

Run from the AIFont workspace (needs ssh access to the production host):
  python3 scripts/build_dataset.py

The ledger is the source of truth; this repo is a snapshot of it. Rules:
  - Only successful generations (ok = 1). Failed API calls have no image.
  - The latest review of each image wins (reviews are append-only; a re-review supersedes).
  - Premium styles (ai_fonts.tier = 2) keep their prompt hash but not the prompt text:
    on aifont.ai the premium part of those prompts is shown only after unlocking.
  - Images are linked, not shipped. image_url points at the archived original.
  - Native review (aifont.ai/native-review): every submitted result is added as a review under the reviewer's chosen credit.
    Which verdict wins is decided in one place, native_verdict(): merge_native_review.py uses the same function.
  - Second reading: the images in RECHECK_BATCHES are "pending" until a second native speaker submits, then the second call decides.
  - Reviewer notes mixed into the ledger's "rendered" column go to rendered_note; rendered_text keeps only what the image says.
  - An image a native speaker marked wrong without an error type gets it from scripts/error_types_fill.csv. New gaps are printed.
    Submitted results are also written to audits/<batch>/results.csv.
"""
import collections
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
AUDITS = ROOT / "audits"
FILL = ROOT / "scripts" / "error_types_fill.csv"
HOST = "jacktu@43.130.47.235"
SSH = ["ssh", "-p", "8322", "-o", "ConnectTimeout=15", "-o", "ControlPath=none", "-o", "ControlMaster=no", HOST]
DB = "cd /app/project/aifont-prod && P=$(cat .dbpass) && docker exec -i -e MYSQL_PWD=$P mysql-8.0.45 mysql --default-character-set=utf8mb4 -uaifont aifont_prod -N -B --raw"

PURPOSE = {1: "published", 2: "language_test", 3: "word_check", 4: "pilot", 5: "control"}
KIND = {1: "first", 2: "retry", 3: "extra_sample"}
VERDICT = {1: "correct", 2: "incorrect", 3: "unsure"}
LANG = {"en": "English", "de": "German", "es": "Spanish", "pt": "Portuguese", "zh": "Chinese (Simplified)",
        "zh-hant": "Chinese (Traditional)", "ja": "Japanese", "ar": "Arabic"}
# Submitted native review results (latest submission of each reviewer's claim on a batch)
NATIVE_SQL = """SELECT JSON_OBJECT('batch', b.code, 'seq', i.seq, 'attempt_id', i.attempt_id, 'verdict', r.verdict,
        'reviewer_id', r.reviewer_id, 'native', rv.is_native, 'credit_mode', rv.credit_mode, 'credit', rv.credit_name, 'submit_round', r.submit_round,
        'reviewed_at', DATE_FORMAT(r.answer_time, '%Y-%m-%dT%H:%i:%sZ'))
      FROM audit_results r JOIN audit_claims c ON c.id = r.claim_id AND c.deleted = 0 AND c.status = 2
      JOIN audit_batch_items i ON i.id = r.item_id JOIN audit_batches b ON b.id = r.batch_id JOIN audit_reviewers rv ON rv.id = r.reviewer_id
      WHERE r.deleted = 0 AND r.submit_round = c.submit_round ORDER BY b.code, r.reviewer_id, i.seq;"""
RECHECK_BATCHES = {"AR-057"}   # batches where a second native speaker re-reads images that already have a native verdict
AI_REVIEWERS = {"皮皮虾", "claude"}   # the ledger's names for the AI assistant that reviewed before the human pass
MAINTAINERS = {"Jack"}                # AIFont maintainers; contributors added later appear under their own handle


def query(sql):
    """Run SQL on the server and return rows of JSON. Built server-side: the link to the host is slow."""
    p = subprocess.run(SSH + [DB], input=sql, capture_output=True, text=True, timeout=1800)
    if p.returncode:
        raise RuntimeError(p.stderr.strip())
    # A field with a line break in it splits one JSON row across several output lines: join until the row parses.
    rows, buf = [], ""
    for line in p.stdout.split("\n"):
        if not line.strip():
            continue
        buf = buf + ("\\n" if buf else "") + line
        try:
            rows.append(json.loads(buf))
            buf = ""
        except json.JSONDecodeError:
            pass
    if buf:
        raise RuntimeError(f"unparsed output left over: {buf[:200]}")
    return rows


def reviews_sql(ids=None):
    """The ledger's reviews, oldest first; of the given records only, when ids is set."""
    only = f" AND r.attempt_id IN ({','.join(str(int(i)) for i in sorted(ids))})" if ids else ""
    return """SELECT JSON_OBJECT('attempt_id', r.attempt_id, 'verdict', r.verdict, 'error_types', r.error_types,
        'rendered', r.rendered, 'observations', r.observations, 'zoomed', r.zoomed, 'reviewer', r.reviewer, 'native', r.is_native, 'detail', r.detail,
        'reviewed_at', DATE_FORMAT(r.review_time, '%Y-%m-%dT%H:%i:%sZ'))
      FROM gen_reviews r WHERE r.deleted = 0""" + only + " ORDER BY r.id;"


def fetch():
    attempts = query("""SELECT JSON_OBJECT('id', a.id, 'style', a.font_id, 'purpose', a.purpose, 'language', a.locale, 'text', a.word,
        'prompt_hash', a.prompt_hash, 'kind', a.attempt_kind, 'sample', a.sample, 'model', a.model_name, 'model_id', a.model_id,
        'resolution', a.resolution, 'quality', a.render_quality, 'ratio', a.ratio, 'gallery_id', a.fv_generation_id,
        'image_url', a.archive_url, 'generated_at', DATE_FORMAT(a.gen_time, '%Y-%m-%dT%H:%i:%sZ'),
        'tier', f.tier, 'live', f.status)
      FROM gen_attempts a LEFT JOIN ai_fonts f ON f.font_id = a.font_id AND f.deleted = 0
      WHERE a.deleted = 0 AND a.ok = 1 ORDER BY a.id;""")
    reviews = query(reviews_sql())
    prompts = query("""SELECT JSON_OBJECT('prompt_hash', prompt_hash, 'prompt', MIN(prompt_sent))
      FROM gen_attempts WHERE deleted = 0 AND ok = 1 GROUP BY prompt_hash;""")
    native = query(NATIVE_SQL)
    by_attempt = collections.defaultdict(list)
    for r in reviews:
        by_attempt[r["attempt_id"]].append(r)   # oldest first; the last one is the ledger's current conclusion
    by_native = collections.defaultdict(list)
    for n in native:
        n["name"] = credit(n)
        by_native[n["attempt_id"]].append(n)
    return attempts, by_attempt, {p["prompt_hash"]: p["prompt"] for p in prompts}, native, by_native


AUDIT_VERDICT = {1: "correct", 2: "incorrect", 3: "unsure"}   # native review answers: right / wrong / not sure


def credit(n):
    """Credit a native reviewer chose when signing: 1 real name, 2 pen name, 3 anonymous."""
    if n["credit_mode"] in (1, 2) and n["credit"]:
        return n["credit"]
    return f"anonymous-{n['batch'].lower()}"


def as_list(v):
    return json.loads(v) if isinstance(v, str) else (v or [])


def is_clerical(r):
    """A bookkeeping row: it copies an earlier review to fix a website display flag, and nobody looked at the image again. Not a review."""
    return "代办" in r["reviewer"]


def who(r):
    """Public label of a reviewer. Native-speaker confirmations were logged under the AI assistant's name; they came from a maintainer."""
    if r["reviewer"] in AI_REVIEWERS:
        return "maintainer" if r["native"] else "ai"
    return "maintainer" if r["reviewer"] in MAINTAINERS else r["reviewer"]


def text_verdict(r):
    spelling = [t for t in as_list(r["error_types"]) if t != "effect_drift"]
    return "correct" if r["verdict"] == 2 and not spelling else VERDICT.get(r["verdict"])


def opinions(rs):
    """Each reviewer's latest call on the text. The ledger records a dispute as 'unsure' and keeps both sides in its notes;
    here the two sides are the AI's last call before the human pass and the human's own call."""
    last = {}
    for r in rs or []:
        if not is_clerical(r):
            last[who(r)] = r
    out = []
    for name, r in last.items():
        v = text_verdict(r)
        if v == "unsure" and "有争议" in (r.get("detail") or ""):
            v = "incorrect" if "Jack 判写错了" in r["detail"] else "correct"   # the human side of a dispute
        out.append({"reviewer": name, "text_verdict": v, "native_speaker": bool(r["native"]), "zoomed": bool(r["zoomed"]),
                    "reviewed_at": r["reviewed_at"]})
    return out


def recheck_ids():
    """Records waiting for, or settled by, a second native reading: the image lists of RECHECK_BATCHES."""
    ids = set()
    for batch in RECHECK_BATCHES:
        with open(AUDITS / batch / "items.csv", encoding="utf-8", newline="") as f:
            ids |= {int(r["record_id"]) for r in csv.DictReader(f)}
    return ids


def error_type_fills():
    with open(FILL, encoding="utf-8", newline="") as f:
        return {int(r["record_id"]): r["error_types"].split(";") for r in csv.DictReader(f)}


RECHECK_IDS = recheck_ids()
ERROR_TYPE_FILLS = error_type_fills()


def native_verdict(ns, recheck):
    """The verdict native review gives an image, or None when the ledger's own verdict stands. The only place this is decided.

    ns: submitted native review rows for the image (drafts never reach here, NATIVE_SQL takes submitted claims only).
    Normal images: native speakers who are sure, and agree, decide. Unsure, or a split, leaves the ledger's verdict.
    Second-reading images (recheck): the second speaker's clear call decides, whatever the first one said; their unsure makes it unsure;
    nothing submitted yet is pending. The first reviewer taking the second batch too does not count as a second reading.
    """
    ns = [n for n in ns if n["native"]]
    if not recheck:
        clear = {AUDIT_VERDICT[n["verdict"]] for n in ns if n["verdict"] in (1, 2)}
        return clear.pop() if len(clear) == 1 else None

    def person(n):
        return n.get("reviewer_id") or n["name"]
    first = {person(n) for n in ns if n["batch"] not in RECHECK_BATCHES}
    second = {AUDIT_VERDICT[n["verdict"]] for n in ns
              if n["batch"] in RECHECK_BATCHES and person(n) not in first and n["verdict"] in AUDIT_VERDICT}
    if not second:
        return "pending"
    clear = second - {"unsure"}
    return clear.pop() if len(clear) == 1 else "unsure"


# The ledger's "rendered" column is where the reviewer typed what the image says, often with a comment in Chinese around it.
HAN = re.compile(r"[\u3400-\u9fff]")
CJK_TEXT = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
NOTE_PAREN = re.compile(r"（[^（）]*）")
NOTE_INLINE = re.compile(r"（[^（）]*旁[^（）]*）|）[^\s+＋（）/]")
NOTE_SUFFIX = re.compile(r"\s*(?:一类|类|状|形)的?(?:长串|乱码|乱字|长串乱字)?$")
NOTE_SEAL = re.compile(r"\s*[+＋]\s*红印.*$")
# Chinese comment phrases, for targets that are Chinese or Japanese themselves (Han characters alone prove nothing there)
NOTE_WORDS = re.compile(r"认不出|读不出|写成|乱码|乱假名|整段|整页|一串|首次核图|见上一条|第一行|第二行|末尾|卡片上|带竖杠|竖笔|反写|拐杖|似|异写|符号")


def split_rendered(text, target):
    """Split a ledger "rendered" value into (what the image says, reviewer's note). The note keeps the whole original wording.
    When the comment can't be separated from the reading, or what is left is just the target word, the reading is None."""
    if not text:
        return None, None
    cjk_target = bool(CJK_TEXT.search(target or ""))
    noted = bool(NOTE_PAREN.search(text) or (NOTE_WORDS.search(text) or NOTE_SEAL.search(text) if cjk_target else HAN.search(text)))
    if cjk_target and not HAN.search(target) and text.endswith("状"):
        noted = True
    if not noted:
        return text, None
    if NOTE_INLINE.search(text):   # the comment stands in for, or sits inside, the letters: no clean reading left without it
        return None, text
    left = NOTE_PAREN.sub("", NOTE_SEAL.sub("", text)).strip()
    if not cjk_target or not HAN.search(target):
        left = NOTE_SUFFIX.sub("", left).strip()
    dirty = NOTE_WORDS.search(left) if cjk_target else HAN.search(left)
    return (None if dirty or not left or left == target else left), text


def record(a, rs, ns=()):
    return apply_native(ledger_record(a, rs), ns)


def apply_native(rec, ns):
    """rec: a record carrying the ledger's own verdict and reviews; ns: every submitted native review row for it."""
    for n in ns:
        rec["reviews"].append({"reviewer": n["name"], "text_verdict": AUDIT_VERDICT.get(n["verdict"]), "native_speaker": bool(n["native"]),
                               "zoomed": False, "reviewed_at": n["reviewed_at"], "batch": n["batch"]})
        rec["human_reviewed"] = True
    v = native_verdict(ns, rec["id"] in RECHECK_IDS)
    if v:
        rec["text_verdict"] = v
        rec["disputed"] = False
        if v != "incorrect":   # nothing is claimed wrong (or not yet), so no error is described
            rec["error_types"], rec["rendered_text"], rec["rendered_note"] = [], None, None
    if rec["text_verdict"] == "incorrect" and not rec["error_types"]:
        rec["error_types"] = list(ERROR_TYPE_FILLS.get(rec["id"], []))
    return rec


def ledger_judgement(rs, target):
    """The part of a record that comes from the ledger's reviews, before native review."""
    r = rs[-1] if rs else None
    rendered, note = split_rendered(r["rendered"], target) if r else (None, None)
    return {
        # effect_drift alone (look off, spelling right) is recorded as a failed image in the ledger but the text is correct
        "text_verdict": text_verdict(r) if r else None,
        "error_types": [t for t in as_list(r["error_types"]) if t != "effect_drift"] if r else [],
        "rendered_text": rendered,
        "rendered_note": note,
        "effect_drift": "effect_drift" in as_list(r["error_types"]) if r else False,
        "observations": as_list(r["observations"]) if r else [],
        "reviews": opinions(rs),
        "disputed": bool(r) and text_verdict(r) == "unsure" and "有争议" in (r.get("detail") or ""),
        "human_reviewed": any(who(x) != "ai" for x in rs or [] if not is_clerical(x)),
    }


def ledger_record(a, rs):
    return {
        "id": a["id"],
        "style": a["style"],
        "style_url": f"https://aifont.ai/fonts/{a['style']}" if a["live"] == 1 else None,
        "language": a["language"],
        "target_text": a["text"],
        "prompt_hash": a["prompt_hash"],
        "model": a["model"],
        "model_id": a["model_id"],
        "resolution": a["resolution"],
        "quality": a["quality"],
        "aspect_ratio": a["ratio"],
        "generated_at": a["generated_at"],
        "purpose": PURPOSE.get(a["purpose"]),
        "attempt": KIND.get(a["kind"]),
        "image_url": a["image_url"],
        "gallery_id": a["gallery_id"],
        **ledger_judgement(rs, a["text"]),
    }


def counted(recs):
    """The images accuracy is counted on: first attempts, published styles, current prompt version (retries and extra samples skew toward correct)."""
    # Same prompt for every model: per style and language, only the prompt version in use now (the latest one).
    # New styles are drafted on one model first, so earlier versions would give that model extra rows.
    current = {}
    for x in recs:
        if x["purpose"] == "published":
            current[(x["style"], x["language"])] = x["prompt_hash"]   # records are in id order, so the last one wins
    return [x for x in recs if x["attempt"] == "first" and x["purpose"] == "published" and x["text_verdict"]
            and x["prompt_hash"] == current[(x["style"], x["language"])]]


def score(c):
    """c: Counter of text_verdict. Unsure and pending stay out of accuracy; low / high count every pending image as wrong / right."""
    n, p = c["correct"] + c["incorrect"], c["pending"]
    return {"correct": c["correct"], "incorrect": c["incorrect"], "unsure": c["unsure"], "pending": p,
            "accuracy": round(c["correct"] / n, 4) if n else None,
            "accuracy_low": round(c["correct"] / (n + p), 4) if n + p else None,
            "accuracy_high": round((c["correct"] + p) / (n + p), 4) if n + p else None}


def summary(recs):
    """Accuracy of the text by model and prompt language."""
    cell = collections.defaultdict(collections.Counter)
    for x in counted(recs):
        cell[(x["model"], x["language"])][x["text_verdict"]] += 1
    return [{"model": m, "language": l, "first_attempts": sum(c.values()), **score(c)} for (m, l), c in sorted(cell.items())]


MODELS = ["GPT Image", "Nano Banana", "Grok Imagine", "Seedream", "Qwen-Image"]


def pending_table(recs):
    """Images waiting for a second native reader, per model, over all images whose target text is in Arabic script. Empty when none is pending."""
    cell = collections.defaultdict(collections.Counter)
    for x in counted(recs):
        if re.search(r"[\u0600-\u06ff]", x["target_text"] or ""):
            cell[x["model"]][x["text_verdict"]] += 1
    waiting = sum(1 for x in recs if x["text_verdict"] == "pending")
    if not waiting:
        return ""

    def pct(v):
        return f"{100 * v:.1f}%"
    body = ""
    for m in MODELS:
        c, sc = cell[m], score(cell[m])
        n = c["correct"] + c["incorrect"]
        if n:
            body += f"| {m} | {c['pending']} | {c['correct']}/{n} ({pct(sc['accuracy'])}) | {pct(sc['accuracy_low'])} – {pct(sc['accuracy_high'])} |\n"
    return (f"\n{waiting} images are `pending`: a second native Arabic speaker is reading them, and they are left out above until then. "
            "What that could change, over every image with Arabic text, whatever language its prompt is in:\n\n"
            "| Model | Pending in the count | Correct / judged without them | If all pending are wrong – all right |\n|---|---:|---:|---:|\n" + body)


def readme_table(rows, recs):
    langs = [l for l in LANG if any(r["language"] == l for r in rows)]
    by = {(r["model"], r["language"]): r for r in rows}
    head = "| Language | " + " | ".join(MODELS) + " |\n|---|" + "---:|" * len(MODELS) + "\n"
    body = ""
    for l in langs:
        cells = []
        for m in MODELS:
            r = by.get((m, l))
            cells.append(f"{r['correct']}/{r['correct'] + r['incorrect']}" if r and r["correct"] + r["incorrect"] else "–")
        body += f"| {LANG[l]} | " + " | ".join(cells) + " |\n"
    human = sum(1 for x in recs if x["human_reviewed"])
    disputed = sum(1 for x in recs if x["disputed"])
    pending = sum(1 for x in recs if x["text_verdict"] == "pending")
    judged = sum(1 for x in recs if x["text_verdict"] and x["text_verdict"] != "pending")
    return (f"```\n{len(recs):>6,}   images\n{judged:>6,}   with a text verdict (AI reviewer or person)\n{len({x['style'] for x in recs}):>6,}   lettering styles\n"
            f"{len({x['language'] for x in recs}):>6,}   languages\n{len({x['model'] for x in recs}):>6,}   image models\n"
            f"{human:>6,}   also reviewed by a person\n{disputed:>6,}   disputed, waiting for a native speaker\n"
            + (f"{pending:>6,}   pending, waiting for a second native speaker\n" if pending else "")
            + "```\n\nCorrect / judged. First attempts with the current prompt of each published style, so every model got the same prompts:\n\n"
            + head + body + pending_table(recs))


def main():
    attempts, reviews, prompts, native, by_native = fetch()
    recs = [record(a, reviews.get(a["id"]), by_native.get(a["id"], ())) for a in attempts]
    write_audit_results(native)
    premium = {a["prompt_hash"] for a in attempts if a["tier"] == 2}
    write_outputs(recs, prompts, premium)


def write_audit_results(native):
    for batch in sorted({n["batch"] for n in native}):
        with open(AUDITS / batch / "results.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["seq", "record_id", "reviewer", "native_speaker", "text_verdict", "submitted_at"])
            for n in native:
                if n["batch"] == batch:
                    w.writerow([n["seq"], n["attempt_id"], n["name"], bool(n["native"]), AUDIT_VERDICT.get(n["verdict"]), n["reviewed_at"]])


def write_outputs(recs, prompts, premium):
    """prompts: prompt_hash -> text, or None to keep data/prompts.jsonl as it is."""
    DATA.mkdir(exist_ok=True)
    (DATA / "generations.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs), encoding="utf-8")
    with open(DATA / "generations.csv", "w", newline="", encoding="utf-8") as f:
        flat = [{**{k: v for k, v in r.items() if k != "reviews"},
                 "error_types": ";".join(r["error_types"]), "observations": ";".join(r["observations"]),
                 "reviews": ";".join(f"{o['reviewer']}:{o['text_verdict']}" + (":native" if o["native_speaker"] else "") for o in r["reviews"])}
                for r in recs]
        w = csv.DictWriter(f, fieldnames=list(flat[0]))
        w.writeheader()
        w.writerows(flat)
    used = {r["prompt_hash"] for r in recs}
    if prompts is not None:
        (DATA / "prompts.jsonl").write_text("".join(
        json.dumps({"prompt_hash": h, "prompt": None if h in premium else prompts[h], "withheld": h in premium}, ensure_ascii=False) + "\n"
            for h in sorted(used)), encoding="utf-8")
    rows = summary(recs)
    (DATA / "summary.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    readme = re.sub(r"<!-- stats -->.*?<!-- /stats -->", lambda _: "<!-- stats -->\n" + readme_table(rows, recs) + "<!-- /stats -->", readme, flags=re.S)
    (ROOT / "README.md").write_text(readme, encoding="utf-8")
    human = sum(1 for x in recs if x["human_reviewed"])
    disputed = sum(1 for x in recs if x["disputed"])
    pending = sum(1 for x in recs if x["text_verdict"] == "pending")
    print(f"✅ {len(recs)} records, {len(used)} prompts, {human} reviewed by a person, {disputed} disputed, {pending} pending a second native reading")
    gaps = [x["id"] for x in recs if x["text_verdict"] == "incorrect" and not x["error_types"]]
    if gaps:
        print(f"⚠️ {len(gaps)} incorrect records have no error type; look at the images and add them to {FILL.relative_to(ROOT)}: {gaps}")


if __name__ == "__main__":
    main()
