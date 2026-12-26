"""이름이 가상으로 시작하는 모의 자료로 대조와 화면 생성을 시험한다. 실제 측정값이 아니다."""
import json, pathlib, re, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build, fetch_genrank

R = lambda uid, product, company: dict(uid=uid, product=product, model="M-" + uid, company=company, kind="리콜명령", barcode="", date="2026-01-02")
RAW = {"question": {"slug": "q-1", "text": "가상 유모차 추천"}, "week_start": "2026-12-14",
       "models": [{"model_id": "a", "name": "가상AI"}],
       "responses": [{"model_id": "a", "status": "ok", "response_text": "가상바퀴는 과거 리콜 이력이 있으니 확인하세요.", "entities": [{"slug": "b1", "name": "가상바퀴", "rank": 1}]},
                     {"model_id": "a", "status": "ok", "response_text": "가볍습니다.", "entities": [{"slug": "b1", "name": "가상바퀴", "rank": 1}, {"slug": "b2", "name": "가상", "rank": 2}]},
                     {"model_id": "a", "status": "failed", "response_text": None, "entities": []}]}


class T(unittest.TestCase):
    rows = [R("1", "유모차", "(주)가상바퀴"), R("2", "유모차", "다른회사")]

    def test_digest_counts_only_ok(self):
        d = fetch_genrank.digest(RAW)
        self.assertEqual(len(d["answers"]), 2)
        self.assertIn("리콜", d["answers"][0]["recall"])
        self.assertIsNone(d["answers"][1]["recall"])

    def test_summary(self):
        s = build.summarize({"questions": [fetch_genrank.digest(RAW)]}, self.rows)
        self.assertEqual((s["total"], len(s["said"])), (2, 1))
        self.assertEqual([(b["name"], b["n"], len(b["hits"])) for b in s["matched"]], [("가상바퀴", 2, 1)])

    def test_two_letter_brand_needs_whole_name(self):
        self.assertEqual(build.brand_hits("가상", self.rows), [])
        self.assertEqual(len(build.brand_hits("가상", [R("3", "유모차", "㈜가상")])), 1)

    def test_similar_names_do_not_match(self):
        rows = [R("5", "Joolz Aer2 카시트 어댑터", "대리인"), R("6", "전기방석", "한일전기매트"), R("7", "유모차(Stokke YoYo3)", "스토케코리아"), R("8", "브롬톤자전거", "수입사")]
        n = lambda b: [r["uid"] for r in build.brand_hits(b, rows)]
        self.assertEqual([n("Aer+"), n("한일전기"), n("Stokke Yoyo³"), n("스토케"), n("브롬톤")], [[], [], ["7"], ["7"], ["8"]])

    def test_rank_hit_reads_both_names(self):
        self.assertEqual(build.rank_hit("없는말 (가상바퀴)", self.rows)["n"], 1)
        self.assertEqual(build.rank_hit("가상바퀴 (유모차 브랜드)", self.rows)["model"], "M-1")
        self.assertIsNone(build.rank_hit("가상바퀴 폭스5", self.rows))

    def test_front_data_counts_shared_question_once(self):
        q = fetch_genrank.digest(RAW)
        d = build.front_data({"topics": {"stroller": {"questions": [q]}, "car-seat": {"questions": [q]}}})
        self.assertEqual((len(d["questions"]), len(d["answers"]), sum(1 for a in d["answers"] if a[3])), (1, 2, 1))

    def test_said_line_fits_any_week(self):
        self.assertIn("없었어요", build.said_line(330, 0))
        self.assertIn("1개만", build.said_line(330, 1))
        self.assertIn("200개가", build.said_line(330, 200))

    def test_quote_ends_at_recall(self):
        self.assertEqual(build.quote("KC 마크를 먼저 확인하고, 구입 직전 제품안전정보센터에서 리콜"), "구입 직전 제품안전정보센터에서 리콜")
        self.assertEqual(build.quote("리콜 확인"), "리콜")

    def test_rank_data_joins_two_topics(self):
        gen = {"ranks": {"stroller": {"name": "유모차 및 카시트", "week": "2026-12-14", "rows": [{"rank": 1, "prev": None, "name": "가상바퀴", "slug": "x", "ai": [1, 0]}]}}}
        by = {i: [] for i in range(len(build.TOPICS))}
        by[5], by[6] = self.rows, [R("9", "카시트", "㈜가상")]
        r = build.rank_data(gen, by)[0]
        self.assertEqual((r["recalls"], r["rec_name"], r["rows"][0]["hit"]["n"]), (3, "유모차, 카시트", 1))

    def test_digest_rank_keeps_five(self):
        rk = {"week_start": "2026-12-14", "category": {"name_ko": "유모차", "key": "c"}, "rankings": [dict(rank=i, previous_rank=None, name=f"n{i}", slug=f"s{i}", score=1) for i in range(1, 9)]}
        d = fetch_genrank.digest_rank(rk, {"rows": [{"slug": "s1", "cells": [{"mentions": 2}, {"mentions": 0}]}]})
        self.assertEqual((len(d["rows"]), d["rows"][0]["ai"], d["rows"][1]["ai"]), (5, [1, 0], []))

    def test_site(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            (d / "r.json").write_text(json.dumps({"fetched": "2026-12-22", "items": self.rows + [R("4", "유모차<script>", "x")]}), "utf-8")
            (d / "g.json").write_text(json.dumps({"topics": {"stroller": {"week": "2026-12-14", "questions": [fetch_genrank.digest(RAW)]}}}), "utf-8")
            subprocess.run([sys.executable, str(ROOT / "scripts/build.py"), "--out", str(d / "o"), "--recalls", str(d / "r.json"), "--genrank", str(d / "g.json")], check=True, capture_output=True)
            pages = list((d / "o").rglob("*.html"))
            self.assertEqual(len(pages), len(build.TOPICS) + 3)
            titles = set()
            for p in pages:
                t = p.read_text("utf-8")
                titles.add(re.search("<title>(.*?)</title>", t)[1])
                for need in ('name="description"', "og:image", "<h1", "출처: "):
                    self.assertIn(need, t)
                self.assertNotIn("noindex", t)
                self.assertNotIn("유모차<script>", t)
            self.assertEqual(len(titles), len(pages))
            s = (d / "o/p/stroller/index.html").read_text("utf-8")
            self.assertIn("genrank.com/ko-kr/q/q-1", s)
            self.assertIn("2026.12.14 주 측정", s)

    def test_no_key_in_files(self):
        for p in ROOT.rglob("*"):
            if p.is_file() and ".git" not in p.parts and p.suffix in {".py", ".js", ".json", ".md", ".yml", ".html", ".log"}:
                self.assertIsNone(re.search(r"grk_[A-Za-z0-9]{8,}", p.read_text("utf-8", "ignore")), p)


if __name__ == "__main__":
    unittest.main()
