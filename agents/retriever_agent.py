"""Build and query the local Chroma knowledge base."""

import re
import hashlib
from pathlib import Path
from typing import Iterable

import chromadb
from chromadb.errors import NotFoundError


COLLECTION_NAME = "personal_finance_knowledge"
EMBEDDING_DIMENSION = 256


def embed_text(text: str) -> list[float]:
	"""Create a deterministic, dependency-free normalized token embedding."""
	vector = [0.0] * EMBEDDING_DIMENSION
	tokens = re.findall(r"[a-z0-9]+", text.lower())
	for token in tokens:
		digest = hashlib.sha256(token.encode("utf-8")).digest()
		index = int.from_bytes(digest[:4], "big") % EMBEDDING_DIMENSION
		vector[index] += 1.0
	magnitude = sum(value * value for value in vector) ** 0.5
	return [value / magnitude for value in vector] if magnitude else vector


def chunk_markdown(text: str, chunk_size: int = 900, overlap: int = 120) -> list[str]:
	if chunk_size <= overlap:
		raise ValueError("chunk_size must be greater than overlap")
	words = text.split()
	chunks = []
	start = 0
	while start < len(words):
		end = min(start + chunk_size, len(words))
		chunks.append(" ".join(words[start:end]))
		if end == len(words):
			break
		start = end - overlap
	return chunks


def load_knowledge_documents(data_dir: str | Path) -> list[dict]:
	documents = []
	for path in sorted(Path(data_dir).glob("*.md")):
		for chunk_number, chunk in enumerate(chunk_markdown(path.read_text(encoding="utf-8"))):
			documents.append(
				{
					"id": f"{path.stem}-{chunk_number}",
					"text": chunk,
					"source": path.name,
				}
			)
	if not documents:
		raise ValueError(f"No Markdown knowledge documents found in {data_dir}")
	return documents


def build_vectorstore(data_dir: str | Path, persist_dir: str | Path):
	documents = load_knowledge_documents(data_dir)
	client = chromadb.PersistentClient(path=str(persist_dir))
	try:
		client.delete_collection(name=COLLECTION_NAME)
	except (ValueError, NotFoundError):
		pass
	collection = client.get_or_create_collection(
		name=COLLECTION_NAME,
		metadata={"hnsw:space": "cosine"},
	)
	collection.upsert(
		ids=[document["id"] for document in documents],
		documents=[document["text"] for document in documents],
		metadatas=[{"source": document["source"]} for document in documents],
		embeddings=[embed_text(document["text"]) for document in documents],
	)
	return collection


def retrieve(query: str, persist_dir: str | Path, top_k: int = 3) -> list[dict]:
	if not query.strip():
		raise ValueError("query must not be empty")
	if top_k <= 0:
		raise ValueError("top_k must be positive")
	client = chromadb.PersistentClient(path=str(persist_dir))
	collection = client.get_collection(COLLECTION_NAME)
	result = collection.query(
		query_embeddings=[embed_text(query)],
		n_results=top_k,
		include=["documents", "metadatas", "distances"],
	)
	return [
		{"text": text, "source": metadata["source"], "distance": distance}
		for text, metadata, distance in zip(
			result["documents"][0], result["metadatas"][0], result["distances"][0]
		)
	]
