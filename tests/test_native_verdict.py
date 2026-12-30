"""How native review decides a verdict. Run: python3 -m unittest discover tests   (no network, no database)"""
import copy
import itertools
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_dataset as b
import merge_native_review as m

V = {"correct": 1, "incorrect": 2, "unsure": 3}
RECHECK_ID = sorted(b.RECHECK_IDS)[0]
NORMAL_ID = max(b.RECHECK_IDS) + 1
assert NORMAL_ID not in b.RECHECK_IDS


def row(verdict, batch="AR-002", who=1, native=1):
    return {"batch": batch, "verdict": V[verdict], "native": native, "reviewer_id": who, "name": f"reader-{who}",
            "reviewed_at": f"2026-12-{who:02d}T00:00:00Z", "attempt_id": 0, "seq": 1}


def second(verdict, who=2, **k):
    return row(verdict, "AR-057", who, **k)


def ledger(verdict, errors=(), rendered=""):
    return [{"attempt_id": 0, "verdict": {"correct": 1, "incorrect": 2, "unsure": 3}[verdict], "error_types": list(errors), "rendered": rendered,
             "observations": [], "zoomed": 1, "reviewer": "claude", "native": 0, "detail": "", "reviewed_at": "2026-11-01T00:00:00Z"}]


def attempt(i):
    return {"id": i, "style": "x-font", "live": 1, "language": "ar", "text": "ليل", "prompt_hash": "h", "model": "Seedream", "model_id": "s",
            "resolution": "2k", "quality": "", "ratio": "1:1", "generated_at": "2026-11-01T00:00:00Z", "purpose": 1, "kind": 1,
            "image_url": "u", "gallery_id": 1, "tier": 1}


class SecondReading(unittest.TestCase):
    def test_list_is_the_99(self):
        self.assertEqual(len(b.RECHECK_IDS), 99)

    def test_second_clear_call_wins_over_any_first(self):
        for first, sec in itertools.product(V, ("correct", "incorrect")):
            with self.subTest(first=first, second=sec):
                self.assertEqual(b.native_verdict([row(first), second(sec)], True), sec)
                self.assertEqual(b.native_verdict([second(sec), row(first)], True), sec)   # row order does not matter

    def test_second_unsure_is_unsure(self):
        for first in V:
            self.assertEqual(b.native_verdict([row(first), second("unsure")], True), "unsure")

    def test_not_submitted_is_pending(self):
        for first in V:
            self.assertEqual(b.native_verdict([row(first)], True), "pending")
        self.assertEqual(b.native_verdict([], True), "pending")

    def test_answer_left_blank_is_pending(self):
        self.assertEqual(b.native_verdict([row("correct"), {**second("correct"), "verdict": 0}], True), "pending")

    def test_same_person_or_non_native_is_not_a_second_reading(self):
        self.assertEqual(b.native_verdict([row("correct"), second("correct", who=1)], True), "pending")
        self.assertEqual(b.native_verdict([row("correct"), second("incorrect", native=0)], True), "pending")

    def test_several_second_readers(self):
        self.assertEqual(b.native_verdict([row("correct"), second("incorrect"), second("incorrect", who=3)], True), "incorrect")
        self.assertEqual(b.native_verdict([row("correct"), second("incorrect"), second("unsure", who=3)], True), "incorrect")
        self.assertEqual(b.native_verdict([row("correct"), second("incorrect"), second("correct", who=3)], True), "unsure")

    def test_drafts_and_reopened_claims_are_not_exported(self):
        self.assertIn("FROM audit_results", b.NATIVE_SQL)
        self.assertNotIn("audit_drafts", b.NATIVE_SQL)
        self.assertIn("c.status = 2", b.NATIVE_SQL)
        self.assertIn("r.submit_round = c.submit_round", b.NATIVE_SQL)

    def test_record_keeps_both_calls(self):
        r = b.record(attempt(RECHECK_ID), ledger("incorrect", ["extra_letter"], "لنيل"), [row("correct"), second("incorrect")])
        self.assertEqual([(o["text_verdict"], o.get("batch")) for o in r["reviews"]],
                         [("incorrect", None), ("correct", "AR-002"), ("incorrect", "AR-057")])
        self.assertEqual((r["text_verdict"], r["error_types"], r["rendered_text"]), ("incorrect", ["extra_letter"], "لنيل"))

    def test_pending_record_claims_no_error(self):
        r = b.record(attempt(RECHECK_ID), ledger("incorrect", ["extra_letter"], "لنيل"), [row("incorrect")])
        self.assertEqual((r["text_verdict"], r["error_types"], r["rendered_text"], r["disputed"]), ("pending", [], None, False))
        self.assertEqual(len(r["reviews"]), 2)


class NormalImages(unittest.TestCase):
    """Everything outside the 99 behaves as in v1.2.0."""

    def test_agreeing_clear_calls_decide(self):
        self.assertEqual(b.native_verdict([row("correct")], False), "correct")
        self.assertEqual(b.native_verdict([row("incorrect"), row("incorrect", who=3)], False), "incorrect")
        self.assertEqual(b.native_verdict([row("correct"), row("unsure", who=3)], False), "correct")

    def test_split_unsure_or_none_leaves_the_ledger(self):
        self.assertIsNone(b.native_verdict([row("correct"), row("incorrect", who=3)], False))
        self.assertIsNone(b.native_verdict([row("unsure")], False))
        self.assertIsNone(b.native_verdict([], False))
        self.assertIsNone(b.native_verdict([row("correct", native=0)], False))
        r = b.record(attempt(NORMAL_ID), ledger("incorrect", ["extra_letter"]), [row("correct"), row("incorrect", who=3)])
        self.assertEqual((r["text_verdict"], r["error_types"]), ("incorrect", ["extra_letter"]))


class ScriptsAgree(unittest.TestCase):
    """merge_native_review.py starting from a snapshot ends where build_dataset.py ends starting from the ledger."""

    def test_every_combination(self):
        calls = [None, *V]
        for i, led, first, sec, third in itertools.product((RECHECK_ID, NORMAL_ID), V, calls, calls, calls):
            old = [row(first)] if first else []
            new = [f(v, who=w) for f, v, w in ((second, sec, 2), (row, third, 3)) if v]
            lr = ledger(led, ["extra_letter"] if led == "incorrect" else [], "لنيل（近似）" if led == "incorrect" else "")
            snapshot = b.record(attempt(i), lr, old)
            before = copy.deepcopy(snapshot)
            want = b.record(attempt(i), lr, old + new)
            with self.subTest(id=i, ledger=led, first=first, second=sec, third=third):
                if i in m.to_rebuild([snapshot], {i: old + new}):
                    got = m.rebuild(snapshot, lr, old + new)
                else:
                    got = snapshot
                self.assertEqual(got, want)
                self.assertEqual(snapshot, before)


class Counting(unittest.TestCase):
    def test_pending_stays_out_and_gives_a_range(self):
        s = b.score({"correct": 6, "incorrect": 2, "unsure": 1, "pending": 2})
        self.assertEqual((s["accuracy"], s["accuracy_low"], s["accuracy_high"]), (0.75, 0.6, 0.8))

    def test_no_pending_no_range(self):
        s = b.score({"correct": 3, "incorrect": 1, "unsure": 0, "pending": 0})
        self.assertEqual({s["accuracy"], s["accuracy_low"], s["accuracy_high"]}, {0.75})


class RenderedText(unittest.TestCase):
    def test_split(self):
        for text, target, want in [
            ("", "ليل", (None, None)),
            ("لنيل", "ليل", ("لنيل", None)),
            ("كغك（ع 上方多一颗饼干点）", "كعك", ("كغك", "كغك（ع 上方多一颗饼干点）")),
            ("سنلاخ 状", "سلام", ("سنلاخ", "سنلاخ 状")),
            ("نمرمر 一类", "نمر", ("نمرمر", "نمرمر 一类")),
            ("صلب（上点使它像 ن）", "صلب", (None, "صلب（上点使它像 ن）")),     # what is left is the target itself
            ("كعك + 第二行 لسنبح", "كعك", (None, "كعك + 第二行 لسنبح")),
            ("见上一条", "ليل", (None, "见上一条")),
            ("爱O兰", "爱尔兰", ("爱O兰", None)),                              # Chinese on the image is not a note
            ("“时之勇者” / 时之勇者", "时之勇者", ("“时之勇者” / 时之勇者", None)),
            ("認不出來", "星", ("認不出來", None)),
            ("冉川（山写成框+中竖穿三横）", "山川", ("冉川", "冉川（山写成框+中竖穿三横）")),
            ("认不出（两字都是三叉头）", "山川", (None, "认不出（两字都是三叉头）")),
            ("ひま□つ状", "ひみつ", ("ひま□つ", "ひま□つ状")),
            ("老字（飠旁 + 贝）", "老字号", (None, "老字（飠旁 + 贝）")),
            ("時の勇者 / （剑）も者", "時の勇者", (None, "時の勇者 / （剑）も者")),
            ("そらいろ）", "そらいろ", ("そらいろ）", None)),
        ]:
            with self.subTest(text=text):
                self.assertEqual(b.split_rendered(text, target), want)


if __name__ == "__main__":
    unittest.main()
