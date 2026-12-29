import unittest

from agents.advisor_agent import build_advisor_prompt, generate_advice


class AdvisorTests(unittest.TestCase):
    def test_generates_grounded_deterministic_advice(self):
        profile = {"income": 80000, "savings_rate": 15}
        risks = [{"risk": "High Shopping Spend", "explanation": "Shopping is high."}]
        goal_plan = {"gap": 5000}
        documents = [{"source": "budgeting_basics.md", "text": "Track spending."}]

        result = generate_advice(profile, risks, goal_plan, {}, documents)

        self.assertEqual(result["financial_score"], 60)
        self.assertEqual(len(result["recommendations"]), 3)
        self.assertEqual(result["sources"], ["budgeting_basics.md"])
        prompt = build_advisor_prompt(
            profile,
            risks,
            goal_plan,
            documents,
            category_totals={"Shopping": 12000},
            transactions=[
                {
                    "date": "2026-08-01",
                    "description": "Amazon",
                    "amount": -12000,
                    "type": "Debit",
                    "category": "Shopping",
                }
            ],
            question="How much did I spend shopping?",
        )
        self.assertIn("Financial profile", prompt)
        self.assertIn("Amazon", prompt)
        self.assertIn("How much did I spend shopping?", prompt)


if __name__ == "__main__":
    unittest.main()