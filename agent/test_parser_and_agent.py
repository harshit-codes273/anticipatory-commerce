"""Unit tests for price ranges, min_price, bare 'shoe'/'shoes', and no-exact-match."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agent import Agent
from evaluate import Tools
from parser import FOOTWEAR_CATEGORIES, SHOE_CATEGORIES, parse_words
from search import load_catalogue


class TestPriceAndFootwear(unittest.TestCase):
    def test_min_price_cues(self):
        for phrase in [
            "white shoe size 10 over 3000",
            "jacket above 2500",
            "shoes more than 2000",
            "kurta at least 1500",
            "jacket 3000 se upar",
            "jeans 2000 se zyada",
        ]:
            f, _ = parse_words(phrase.split())
            self.assertIsNotNone(f["min_price"], msg=phrase)
            self.assertIsNone(f["max_price"], msg=phrase)

    def test_negated_max_price_stays_max(self):
        for phrase in [
            "sandals not more than 700",
            "shoes no more than 2000",
            "jacket not over 3000",
        ]:
            f, _ = parse_words(phrase.split())
            self.assertIsNotNone(f["max_price"], msg=phrase)
            self.assertIsNone(f["min_price"], msg=phrase)

    def test_price_ranges(self):
        f1, _ = parse_words("sneakers between 2000 and 4000".split())
        self.assertEqual(f1["min_price"], 2000)
        self.assertEqual(f1["max_price"], 4000)

        f2, _ = parse_words("sneakers 2000 se 4000 tak".split())
        self.assertEqual(f2["min_price"], 2000)
        self.assertEqual(f2["max_price"], 4000)

    def test_bare_shoe_vs_specific_footwear(self):
        f_bare, _, cands = parse_words("white shoe size 10 over 3000".split(), return_candidates=True)
        self.assertIsNone(f_bare["category"])
        self.assertEqual(cands, SHOE_CATEGORIES)

        f_fw, _, cands_fw = parse_words("black footwear size 10".split(), return_candidates=True)
        self.assertIsNone(f_fw["category"])
        self.assertEqual(cands_fw, FOOTWEAR_CATEGORIES)

        f_run, _, cands_run = parse_words("white running shoes size 10".split(), return_candidates=True)
        self.assertEqual(f_run["category"], "running shoes")
        self.assertEqual(cands_run, ())

        f_cas, _, cands_cas = parse_words("white casual shoes size 10".split(), return_candidates=True)
        self.assertEqual(f_cas["category"], "sneakers")
        self.assertEqual(cands_cas, ())

    def test_demo_bug_white_shoe_over_3000(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-shoe")
        for w in "white shoe size 10 over 3000".split():
            agent.observe(w)
        final_id = agent.finish()
        cat = {p["product_id"]: p for p in load_catalogue()}
        self.assertNotEqual(final_id, "P0067")
        self.assertGreaterEqual(cat[final_id]["price"], 3000)
        self.assertEqual(cat[final_id]["colour"], "white")
        self.assertEqual(cat[final_id]["size"], "10")
        self.assertGreaterEqual(tools.searches, 2)

    def test_no_exact_match_budget_and_never_early_commit(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-nomatch")
        commits = []
        for w in "black Strydo running shoes size 9 under 500".split():
            out = agent.observe(w)
            if out and out.get("commit"):
                commits.append(out["commit"])
        self.assertEqual(commits, [])
        agent.finish()
        self.assertEqual(agent.status, "no exact match")
        self.assertTrue(agent.no_match_reason)
        self.assertGreaterEqual(len(agent.alternatives), 1)
        self.assertLessEqual(len(agent.alternatives), 3)
        for alt in agent.alternatives:
            self.assertEqual(alt["product"]["category"], "running shoes")
            self.assertTrue(any("over budget" in d or "instead of" in d for d in alt["diffs"]))

    def test_no_exact_match_size_marked(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-nosize")
        for w in "green Strydo running shoes size 28 under 6000".split():
            agent.observe(w)
        agent.finish()
        self.assertEqual(agent.status, "no exact match")
        self.assertTrue(agent.alternatives)
        for alt in agent.alternatives:
            self.assertEqual(alt["product"]["category"], "running shoes")
            self.assertTrue(any("different size, may not fit" in d for d in alt["diffs"]))

    def test_shoe_blacke_size_12_under_5k(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-blacke-12")
        for w in "shoe blacke size 12 under 5k".split():
            agent.observe(w)
        agent.finish()
        self.assertEqual(agent.status, "no exact match")
        self.assertIn("size 12 is not available", agent.no_match_reason)
        self.assertIn("6 to 11", agent.no_match_reason)
        self.assertTrue(any(src == "blacke" and dst == "black" for src, dst in agent.typo_fixes))

    def test_shoe_black_under_7k_size_12(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-black-12")
        for w in "shoe black under 7k size 12".split():
            agent.observe(w)
        agent.finish()
        self.assertEqual(agent.status, "no exact match")
        self.assertIn("size 12 is not available", agent.no_match_reason)
        self.assertIn("6 to 11", agent.no_match_reason)
        self.assertLessEqual(tools.searches, agent.max_searches)
        # Nearest size (11) first, and 3 different products
        self.assertEqual(len(agent.alternatives), 3)
        self.assertEqual(agent.alternatives[0]["product"]["size"], "11")
        models = {(a["product"]["title"], a["product"]["brand"]) for a in agent.alternatives}
        self.assertEqual(len(models), 3)

    def test_black_guitar_under_5k(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-guitar")
        commits = []
        for w in "black guitar under 5k".split():
            out = agent.observe(w)
            if out and out.get("commit"):
                commits.append(out["commit"])
        self.assertEqual(commits, [])
        agent.finish()
        self.assertEqual(agent.status, "not understood")
        self.assertIn("guitar", agent.no_match_reason)
        self.assertIn("running shoes", agent.no_match_reason)
        self.assertEqual(agent.alternatives, [])

    def test_unknown_words_and_several_matches(self):
        for text, expected_unk in [
            ("purple hoodie size M", "purple"),
            ("Nike sneakers size 8", "nike"),
            ("waterproof black backpack", "waterproof"),
        ]:
            tools = Tools()
            agent = Agent(tools)
            agent.start("test-unk")
            commits = [o["commit"] for w in text.split() if (o := agent.observe(w)) and o.get("commit")]
            self.assertEqual(commits, [], msg=text)
            agent.finish()
            self.assertEqual(agent.status, "not understood", msg=text)
            self.assertIn(expected_unk, agent.unknown_constraints, msg=text)

        tools = Tools()
        agent = Agent(tools)
        agent.start("test-several")
        for w in "black sneakers".split():
            agent.observe(w)
        agent.finish()
        self.assertEqual(agent.status, "several matches")
        self.assertIn("size", agent.follow_up_question.lower())

    def test_ek_aur_baat_k_shorthand_and_tshirt_forms(self):
        # "ek aur baat" must not set max_price=1
        f_ek, _, _, _, unk_ek = parse_words(
            "mere liye dress small, Mehrin wala, ek aur baat, in navy blue chahiye".split(),
            return_meta=True,
        )
        self.assertIsNone(f_ek["max_price"])
        self.assertEqual(unk_ek, [])

        # "5k" and "1.5k" must parse as 5000 and 1500
        f_5k, _ = parse_words("black sneakers 5k".split())
        self.assertEqual(f_5k["max_price"], 5000)
        f_15k, _ = parse_words("black sneakers 1.5k".split())
        self.assertEqual(f_15k["max_price"], 1500)

        # "t shirt" (including after "M size") and "t-shirt" must parse cleanly
        f_ts1, _, _, _, unk_ts1 = parse_words(
            "looking for Loomsy M size t shirt in green under 500".split(),
            return_meta=True,
        )
        self.assertEqual(f_ts1["category"], "t-shirts")
        self.assertEqual(unk_ts1, [])

        f_ts2, _, _, _, unk_ts2 = parse_words("green t-shirt size M".split(), return_meta=True)
        self.assertEqual(f_ts2["category"], "t-shirts")
        self.assertEqual(unk_ts2, [])

    def test_shoe_black_size_12_no_sandals(self):
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-shoe-12")
        for w in "shoe black size 12".split():
            agent.observe(w)
        agent.finish()
        self.assertEqual(agent.status, "no exact match")
        self.assertIn("size 12 is not available", agent.no_match_reason)
        self.assertIn("6 to 11", agent.no_match_reason)
        self.assertTrue(agent.alternatives)
        for alt in agent.alternatives:
            self.assertNotEqual(alt["product"]["category"], "sandals")
            self.assertTrue(any("different size, may not fit" in d for d in alt["diffs"]))
        self.assertEqual(agent.alternatives[0]["product"]["size"], "11")
        self.assertEqual(agent.alternatives[0]["product"]["colour"], "black")

    def test_general_categories_across_store(self):
        # "pants" -> jeans & track pants
        f_p, _, c_p = parse_words("black pants size 32".split(), return_candidates=True)
        self.assertIsNone(f_p["category"])
        self.assertEqual(c_p, ("jeans", "track pants"))

        # "top" -> shirts, t-shirts (only when clothing, not adjective)
        f_t, _, c_t = parse_words("navy top size M".split(), return_candidates=True)
        self.assertIsNone(f_t["category"])
        self.assertEqual(c_t, ("shirts", "t-shirts"))

        for adj in ("top quality", "top brand", "top rated"):
            f_adj, _, c_adj = parse_words(adj.split(), return_candidates=True)
            self.assertIsNone(f_adj["category"], msg=adj)
            self.assertEqual(c_adj, (), msg=adj)

        f_adj2, _, c_adj2 = parse_words("top quality black sneakers size 8".split(), return_candidates=True)
        self.assertEqual(f_adj2["category"], "sneakers")
        self.assertEqual(c_adj2, ())

        # "bag" -> backpacks
        f_b, _, c_b = parse_words("black bag under 1500".split(), return_candidates=True)
        self.assertEqual(f_b["category"], "backpacks")
        self.assertEqual(c_b, ())

        # Invalid jeans size stays in jeans and shows 28 to 36
        tools = Tools()
        agent = Agent(tools)
        agent.start("test-jeans-40")
        for w in "black jeans size 40".split():
            agent.observe(w)
        agent.finish()
        self.assertEqual(agent.status, "no exact match")
        self.assertIn("28 to 36", agent.no_match_reason)
        for alt in agent.alternatives:
            self.assertEqual(alt["product"]["category"], "jeans")


class TestLiveTypingAndEntailmentGate(unittest.TestCase):
    def _run_ui_words(self, words):
        sys.path.insert(0, str(ROOT / "ui"))
        import server as ui_server

        tools = Tools()
        agent = Agent(tools)
        agent.start("test-ui-live")
        sess = {
            "agent": agent,
            "tools": tools,
            "planned_words": list(words),
            "words": [],
            "committed": None,
            "commit_step": None,
            "prev_filters": {},
            "filter_order": [],
        }
        steps = []
        for i, w in enumerate(words):
            steps.append(ui_server._step_one(sess, w, is_last=(i + 1 == len(words))))
        return steps

    def test_live_funnel_and_exact_one_commit(self):
        words = "I want black Pacevo running shoes size nine under four thousand".split()
        steps = self._run_ui_words(words)

        # Starts at full catalogue, narrows down, and commits at word 8 ("nine") when count == 1
        self.assertEqual(steps[0]["total_count"], 1074)
        self.assertEqual(steps[0]["gate_status"], "WAITING")
        self.assertEqual(steps[2]["filters"]["colour"], "black")
        self.assertGreater(steps[2]["matching_count"], 1)
        self.assertEqual(steps[2]["gate_status"], "WAITING")

        # At word 8 ("nine"), exactly 1 product remains -> COMMIT before sentence ends
        self.assertEqual(steps[7]["matching_count"], 1)
        self.assertEqual(steps[7]["gate_status"], "COMMIT")
        self.assertIsNotNone(steps[7]["committed_product"])
        self.assertEqual(steps[7]["funnel"][0]["count"], 1074)
        self.assertEqual(steps[7]["funnel"][-1]["count"], 1)

    def test_live_correction_invalidates_prior_commit(self):
        # First narrows to 1 product, then a correction changes the constraint
        words = "I want black Pacevo running shoes size nine under 100".split()
        steps = self._run_ui_words(words)
        self.assertEqual(steps[7]["gate_status"], "COMMIT")
        self.assertIsNotNone(steps[7]["committed_product"])

        # After "under 100", 0 products match -> commit is immediately cancelled
        self.assertEqual(steps[-1]["matching_count"], 0)
        self.assertEqual(steps[-1]["gate_status"], "NO_MATCH")
        self.assertIsNone(steps[-1]["committed_product"])

    def test_live_colour_replacement_black_to_white_sneakers(self):
        steps_black = self._run_ui_words("black sneakers".split())
        steps_white = self._run_ui_words("white sneakers".split())
        self.assertEqual(steps_black[-1]["filters"]["colour"], "black")
        self.assertEqual(steps_white[-1]["filters"]["colour"], "white")
        self.assertTrue(all(m["colour"] == "white" for m in steps_white[-1]["matches"]))

    def test_late_constraint_and_zero_matches(self):
        steps = self._run_ui_words(
            "I need floaters in olive budget one thousand size 9 UK and from Strydo".split()
        )
        self.assertEqual(steps[-1]["filters"]["brand"], "Strydo")
        self.assertGreaterEqual(steps[-1]["matching_count"], 1)

        zero_steps = self._run_ui_words("black Strydo running shoes size 9 under 500".split())
        self.assertEqual(zero_steps[-1]["matching_count"], 0)
        self.assertEqual(zero_steps[-1]["gate_status"], "NO_MATCH")
        self.assertIsNone(zero_steps[-1]["committed_product"])

    def test_hinglish_code_mixed_queries(self):
        f1, _, c1 = parse_words("black shoes chahiye".split(), return_candidates=True)
        self.assertEqual(f1["colour"], "black")
        self.assertEqual(c1, ("running shoes", "sneakers"))

        f2, _ = parse_words("under 2000 sneakers".split())
        self.assertEqual(f2["category"], "sneakers")
        self.assertEqual(f2["max_price"], 2000)

        f3, _ = parse_words("red colour ka t-shirt".split())
        self.assertEqual(f3["colour"], "red")
        self.assertEqual(f3["category"], "t-shirts")

        f4, _, c4 = parse_words("size 8 ke shoes".split(), return_candidates=True)
        self.assertEqual(f4["size"], "8")
        self.assertEqual(c4, ("running shoes", "sneakers"))

    def test_only_shop_routes_served(self):
        sys.path.insert(0, str(ROOT / "ui"))
        import server as ui_server

        self.assertIn("/", ui_server.STATIC_FILES)
        self.assertNotIn("/details", ui_server.STATIC_FILES)
        self.assertNotIn("/details.html", ui_server.STATIC_FILES)
        self.assertNotIn("/details.js", ui_server.STATIC_FILES)


if __name__ == "__main__":
    unittest.main()
