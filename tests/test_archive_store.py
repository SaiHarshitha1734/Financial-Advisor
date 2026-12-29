import tempfile
import unittest
from datetime import date
from pathlib import Path

from archive_store import delete_user, load_archive, record_analysis


class ArchiveStoreTests(unittest.TestCase):
	def test_record_and_delete_user_history(self):
		with tempfile.TemporaryDirectory() as directory:
			path = Path(directory) / "archive.json"
			analysis = {
				"goal_name": "Buy a car",
				"report": {
					"financial_score": 89,
					"profile": {"income": 1000},
					"recommendations": ["Save more"],
					"goal_plan": {"status": "On Track"},
				},
			}
			goal = {"id": "goal-1", "name": "Buy a car", "target_amount": 100000, "target_date": date.today().isoformat()}
			record_analysis("Sai", "transactions.csv", 42, analysis, [goal], path)
			stored = load_archive(path)
			self.assertIn("sai", stored["users"])
			self.assertEqual(stored["users"]["sai"]["analyses"][0]["financial_score"], 89)
			self.assertEqual(stored["users"]["sai"]["goals"][0]["history"][0]["event"], "created")
			delete_user("sai", path)
			self.assertNotIn("sai", load_archive(path)["users"])


if __name__ == "__main__":
	unittest.main()
