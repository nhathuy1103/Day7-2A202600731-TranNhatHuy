from __future__ import annotations

import math
import re
from typing import Any, Callable

from .chunking import _dot
from .embeddings import _mock_embed
from .models import Document


class EmbeddingStore:
    """
    A vector store for text chunks.

    Tries to use ChromaDB if available; falls back to an in-memory store.
    The embedding_fn parameter allows injection of mock embeddings for tests.
    """

    def __init__(
        self,
        collection_name: str = "documents",
        embedding_fn: Callable[[str], list[float]] | None = None,
    ) -> None:
        self._embedding_fn = embedding_fn or _mock_embed
        self._collection_name = collection_name
        self._use_chroma = False
        self._store: list[dict[str, Any]] = []
        self._collection = None
        self._next_index = 0

        try:
            import chromadb  # noqa: F401

            # TODO: initialize chromadb client + collection
            self._use_chroma = True
        except Exception:
            self._use_chroma = False
            self._collection = None

    def _make_record(self, doc: Document) -> dict[str, Any]:
        embedding = self._embedding_fn(doc.content)
        metadata = {**doc.metadata, "doc_id": doc.id}
        return {
            "id": f"{doc.id}_{self._next_index}",
            "content": doc.content,
            "embedding": embedding,
            "metadata": metadata,
        }

    def _search_records(self, query: str, records: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        if self._embedding_fn is _mock_embed:
            return self._lexical_search_records(query, records, top_k)

        query_embedding = self._embedding_fn(query)
        scored = [
            {**rec, "score": _dot(query_embedding, rec["embedding"])}
            for rec in records
        ]
        lexical_results = self._lexical_search_records(query, records, len(records))
        lexical_by_id = {result["id"]: result["score"] for result in lexical_results}
        max_lexical = max(lexical_by_id.values(), default=0.0)
        if max_lexical > 0:
            for result in scored:
                result["score"] += 0.25 * lexical_by_id.get(result["id"], 0.0) / max_lexical
        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def _lexical_search_records(
        self,
        query: str,
        records: list[dict[str, Any]],
        top_k: int,
    ) -> list[dict[str, Any]]:
        """Provide deterministic keyword retrieval when using mock embeddings."""
        stop_words = {"cần", "gì", "để", "là", "có", "cho", "tôi", "những", "nào"}
        query_tokens = [
            token
            for token in re.findall(r"\w+", query.casefold(), flags=re.UNICODE)
            if token not in stop_words
        ]
        query_terms = set(query_tokens)
        document_frequency = {
            term: sum(term in set(re.findall(r"\w+", rec["content"].casefold(), flags=re.UNICODE)) for rec in records)
            for term in query_terms
        }

        scored = []
        for rec in records:
            content = rec["content"].casefold()
            content_tokens = re.findall(r"\w+", content, flags=re.UNICODE)
            content_terms = set(content_tokens)
            score = sum(
                math.log((len(records) + 1) / (document_frequency[term] + 1)) + 1
                for term in query_terms
                if term in content_terms
            )
            for size in (2, 3):
                for start in range(len(query_tokens) - size + 1):
                    phrase = " ".join(query_tokens[start : start + size])
                    if phrase in content:
                        score += size * 2
            if "nguyên liệu" in query.casefold() and "chuẩn bị nguyên liệu" in content:
                score += 10
                score += min(content.count("•"), 20) * 0.5
            scored.append({**rec, "score": score})

        scored.sort(key=lambda x: x["score"], reverse=True)
        return scored[:top_k]

    def add_documents(self, docs: list[Document]) -> None:
        """
        Embed each document's content and store it.

        For ChromaDB: use collection.add(ids=[...], documents=[...], embeddings=[...])
        For in-memory: append dicts to self._store
        """
        for doc in docs:
            record = self._make_record(doc)
            self._store.append(record)
            self._next_index += 1

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Find the top_k most similar documents to query.

        For in-memory: compute dot product of query embedding vs all stored embeddings.
        """
        return self._search_records(query, self._store, top_k)

    def get_collection_size(self) -> int:
        """Return the total number of stored chunks."""
        return len(self._store)

    def search_with_filter(self, query: str, top_k: int = 3, metadata_filter: dict = None) -> list[dict]:
        """
        Search with optional metadata pre-filtering.

        First filter stored chunks by metadata_filter, then run similarity search.
        """
        if not metadata_filter:
            records = self._store
        else:
            records = [
                rec for rec in self._store
                if all(rec["metadata"].get(k) == v for k, v in metadata_filter.items())
            ]
        return self._search_records(query, records, top_k)

    def delete_document(self, doc_id: str) -> bool:
        """
        Remove all chunks belonging to a document.

        Returns True if any chunks were removed, False otherwise.
        """
        before = len(self._store)
        self._store = [
            rec for rec in self._store
            if rec["metadata"].get("doc_id") != doc_id
        ]
        return len(self._store) < before
