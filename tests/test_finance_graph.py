import tempfile
import unittest
from pathlib import Path

from agents.retriever_agent import build_vectorstore
from graphs.finance_graph import finance_graph


ROOT = Path(__file__).resolve().parents[1]


class FinanceGraphTests(unittest.TestCase):
    def test_graph_runs_full_workflow(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary_directory:
            vector_path = Path(temporary_directory) / "vectordb"
            build_vectorstore(ROOT / "data", vector_path)
            result = finance_graph.invoke(
                {
                    "csv_path": str(ROOT / "transactions.csv"),
                    "vector_db_path": str(vector_path),
                    "goal_name": "Buy a car",
                    "target_amount": 1_000_000,
                    "timeline_months": 36,
                    "query": "How much emergency fund should I keep?",
                }
            )

            self.assertEqual(result["profile"]["income"], 634000.0)
            self.assertEqual(result["goal_plan"]["required_savings"], 27778)
            self.assertEqual(result["report"]["sources"][0], "emergency_fund.md")
            self.assertIn("financial_score", result["report"])


if __name__ == "__main__":
    unittest.main()