import unittest

from src.ask_inquiry import build_confirmed_inquiry
from src.question_intake import check_proposal, interpret_question

class TestQuestionIntake(unittest.TestCase):
    def test_preserves_question_and_proposed_direction(self):
        question = "Could T30 be affected by P30?"

        # Stands in for LLama so this test checks our python code, not the model.
        def fake_model(received):
            self.assertEqual(received, question)
            return {"action": "inquiry", "source": "P30", "target": "T30"}
        
        proposal = interpret_question(question, ask = fake_model)
        inquiry = build_confirmed_inquiry(question, proposal)

        # Keeps the user's wording and the roles in the confirmed proposal.
        self.assertEqual(inquiry["question"], question)
        self.assertEqual(inquiry["candidate_source"]["symbol"], "P30")
        self.assertEqual(inquiry["target"]["symbol"], "T30")

        # Recording a question should not produce a causal finding.
        self.assertEqual(inquiry["analysis"]["status"], "not_evaluated")
        self.assertIsNone(inquiry["analysis"]["effect_estimate"])

    def test_builder_preserves_reversed_roles(self):
        question = "Could P30 be affected by T30?"
        proposal = {"action": "inquiry", "source": "T30", "target": "P30"}

        # Supplies the reverse direction to catch a builder that always uses the original prototype's defaults.
        inquiry = build_confirmed_inquiry(question, proposal)

        self.assertEqual(inquiry["candidate_source"]["symbol"], "T30")
        self.assertEqual(inquiry["target"]["symbol"], "P30")

    def test_blank_question_does_not_call_model(self):
        def model_that_must_not_run(question):
            self.fail("A blank question should not be sent to the model.")

        # Spaces alone should be rejected before the model is called.
        with self.assertRaises(ValueError):
            interpret_question("   ", ask = model_that_must_not_run)
        
    def test_rejects_invalid_proposals(self):
        # Each example breaks a different rule in check_proposal().
        invalid_cases = [
            ("missing target", {"action": "inquiry", "source": "P30"}),
            ("unknown action", {"actioon": "predict", "source": "", "target": ""}),
            ("unknown sensor", {"action": "inquiry", "source": "XYZ", "target": "T30"}),
            ("same sensor twice", {"action": "inquiry", "source": "P30", "target": "P30"}),
            ("clarify with a role", {"action": "clarify", "source": "P30", "target": ""})
        ]

        for label, proposal in invalid_cases:
            # Shows which example failed without writing five separate methods.
            with self.subTest(case = label):
                with self.assertRaises(ValueError):
                    check_proposal(proposal)

    def test_non_inquiry_actions_cannot_build_a_record(self):
        for action in ("clarify", "unsupported"):
            with self.subTest(action = action):
                proposal = {"action": action, "source": "", "target": ""}

                self.assertEqual(check_proposal(proposal), proposal)

                with self.assertRaises(ValueError):
                    build_confirmed_inquiry("Are P30 and T30 related?", proposal)

if __name__ == "__main__":
    unittest.main()