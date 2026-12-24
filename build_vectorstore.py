"""Build the persistent local Chroma knowledge base."""

from pathlib import Path

from agents.retriever_agent import build_vectorstore


ROOT = Path(__file__).resolve().parent


if __name__ == "__main__":
	collection = build_vectorstore(ROOT / "data", ROOT / "vectordb")
	print(f"Indexed {collection.count()} knowledge chunks in '{collection.name}'.")
