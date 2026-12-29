import unittest
from pathlib import Path

from agents.expense_categorizer import categorize_transactions, summarize_categories
from agents.financial_profile import build_financial_profile
from agents.goal_planner import plan_goal
from agents.risk_detector import detect_risks
from agents.transaction_parser import parse_transactions


ROOT = Path(__file__).resolve().parents[1]


class FinancialCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        transactions = parse_transactions(ROOT / "transactions.csv")
        cls.categorized = categorize_transactions(transactions)
        cls.categories = summarize_categories(cls.categorized)
        cls.profile = build_financial_profile(cls.categorized)

    def test_parser_reads_three_months_of_transactions(self):
        self.assertEqual(len(self.categorized), 133)
        self.assertEqual(self.categorized[0]["description"], "Salary")

    def test_profile_uses_credit_and_debit_signs(self):
        self.assertEqual(self.profile["income"], 634000.0)
        self.assertEqual(self.profile["expenses"], 355826.0)
        self.assertEqual(self.profile["savings"], 278174.0)
        self.assertAlmostEqual(self.profile["savings_rate"], 43.88)

    def test_categories_and_risks_are_explainable(self):
        self.assertEqual(self.categories["Shopping"], 61480.0)
        risks = detect_risks(self.profile, self.categories)
        self.assertEqual([risk["risk"] for risk in risks], ["Subscription Creep"])

    def test_goal_plan_reports_monthly_gap(self):
        result = plan_goal(1_000_000, 36, self.profile["savings"] / 3)
        self.assertEqual(result["required_savings"], 27778)
        self.assertEqual(result["gap"], 0)
        self.assertEqual(result["status"], "On Track")


if __name__ == "__main__":
    unittest.main()