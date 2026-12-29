import tempfile
import unittest
from pathlib import Path

from agents.retriever_agent import build_vectorstore, retrieve


class RetrieverTests(unittest.TestCase):
    def test_build_and_query_knowledge_base(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary_directory:
            root = Path(temporary_directory)
            data_dir = root / "data"
            vector_dir = root / "vectordb"
            data_dir.mkdir()
            (data_dir / "emergency_fund.md").write_text(
                "# Emergency Fund\nA healthy emergency fund covers 3 to 6 months of expenses.",
                encoding="utf-8",
            )
            (data_dir / "budgeting.md").write_text(
                "# Budgeting\nTrack essential and discretionary spending every month.",
                encoding="utf-8",
            )

            collection = build_vectorstore(data_dir, vector_dir)
            results = retrieve("How many months of emergency expenses should I keep?", vector_dir, top_k=1)

            self.assertEqual(collection.count(), 2)
            self.assertEqual(results[0]["source"], "emergency_fund.md")
            self.assertIn("3 to 6 months", results[0]["text"])

    def test_rebuild_replaces_stale_documents(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporary_directory:
            root = Path(temporary_directory)
            first_dir = root / "first_data"
            second_dir = root / "second_data"
            vector_dir = root / "vectordb"
            first_dir.mkdir()
            second_dir.mkdir()
            (first_dir / "first.md").write_text("# First\nKeep this document.", encoding="utf-8")
            (second_dir / "second.md").write_text("# Second\nUse this new document.", encoding="utf-8")

            build_vectorstore(first_dir, vector_dir)
            second_collection = build_vectorstore(second_dir, vector_dir)

            got = second_collection.get(include=["metadatas"])
            self.assertEqual(second_collection.count(), 1)
            self.assertEqual(got["metadatas"][0]["source"], "second.md")


if __name__ == "__main__":
    unittest.main()