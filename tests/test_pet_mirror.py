import unittest

from pet_mirror import Context, PetMirror, Result


class PetMirrorTests(unittest.TestCase):
    def test_input_is_preserved_verbatim(self):
        pm = PetMirror()
        out = pm.PET_MIRROR("삼천분 사생하는가")
        self.assertEqual(out["input"].raw_text, "삼천분 사생하는가")
        self.assertEqual(out["decision"], "ask")
        self.assertEqual(out["input"].raw_text, pm.traces[-1].input_raw)

    def test_low_confidence_asks_and_does_not_execute(self):
        calls = []
        pm = PetMirror(executor=lambda a: calls.append(a) or Result(True))
        out = pm.PET_MIRROR("알 수 없는 발화")
        self.assertEqual(out["decision"], "ask")
        self.assertIsNone(out["result"])
        self.assertEqual(calls, [])

    def test_user_term_mid_confidence_needs_context_check(self):
        pm = PetMirror()
        ctx = Context(user_terms={"거울": "미러"})
        out = pm.PET_MIRROR("거울 실행", ctx)
        self.assertEqual(out["decision"], "context_check")
        self.assertIsNone(out["result"])

    def test_learning_from_correction_changes_next_decision(self):
        pm = PetMirror()
        pm.learn_from_correction("삼천분 사생하는가", "3시 40분 사용하는가")
        out = pm.PET_MIRROR("삼천분 사생하는가")
        self.assertEqual(out["chosen"].text, "3시 40분 사용하는가")
        self.assertEqual(out["decision"], "confirmed")

    def test_learning_hits_increase_on_repeat(self):
        pm = PetMirror()
        pm.learn_from_correction("a", "b")
        l = pm.learn_from_correction("a", "b")
        self.assertEqual(l.hits, 2)

    def test_every_run_writes_a_trace(self):
        pm = PetMirror()
        pm.PET_MIRROR("x")
        pm.PET_MIRROR("y")
        self.assertEqual(len(pm.traces), 2)
        self.assertEqual(pm.traces[0].input_raw, "x")


if __name__ == "__main__":
    unittest.main()
