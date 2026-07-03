"""Embedding, deduplication, and link suggestion via ChromaDB."""

from __future__ import annotations

import math
from typing import Any, cast

import chromadb

from okf_ingestion.llm.client import OMLXClient
from okf_ingestion.models import ConceptCandidate, LinkCandidate
from okf_ingestion.settings import Settings


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two vectors."""
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class Embedder:
    """Store embeddings and suggest links."""

    def __init__(self, settings: Settings, client: OMLXClient) -> None:
        """Initialize Chroma persistent client."""
        self.settings = settings
        self.client = client
        self._chroma = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self._collection = self._chroma.get_or_create_collection(
            name="okf_concepts",
            metadata={"hnsw:space": "cosine"},
        )

    async def embed_concepts(self, concepts: list[ConceptCandidate]) -> list[ConceptCandidate]:
        """Embed concepts, flag duplicates, and suggest links."""
        if not concepts:
            return concepts

        vectors: list[list[float]] = []
        for concept in concepts:
            text = f"{concept.title}\n{concept.description}\n{concept.body[:4000]}"
            vectors.append(await self.client.embed(text))

        existing = self._collection.get(include=["embeddings", "metadatas", "documents"])
        existing_ids: list[str] = list(existing.get("ids") or [])
        raw_embeddings = existing.get("embeddings")
        existing_embeddings: list[list[float]] = []
        if raw_embeddings is not None:
            existing_embeddings = [list(map(float, emb)) for emb in raw_embeddings]
        raw_meta = existing.get("metadatas") or []
        existing_meta: list[dict[str, Any]] = [
            dict(meta) for meta in raw_meta if isinstance(meta, dict)
        ]

        updated: list[ConceptCandidate] = []
        for concept, vector in zip(concepts, vectors, strict=True):
            duplicate = False
            links: list[LinkCandidate] = []
            for slug, embedding, meta in zip(
                existing_ids, existing_embeddings, existing_meta, strict=False
            ):
                similarity = cosine_similarity(vector, embedding)
                if similarity > 0.92:
                    duplicate = True
                    concept.extension_fields["duplicate_of"] = slug
                elif similarity > 0.75:
                    links.append(
                        LinkCandidate(
                            from_slug=concept.slug,
                            to_slug=slug,
                            similarity=similarity,
                            reason=str(meta.get("title", slug)),
                        )
                    )
            concept.links.extend(links)
            if duplicate:
                concept.extension_fields["review_status_note"] = "near_duplicate"
            updated.append(concept)

        self._collection.upsert(
            ids=[concept.slug for concept in concepts],
            embeddings=cast(Any, vectors),
            documents=[concept.body[:8000] for concept in concepts],
            metadatas=[
                {
                    "title": concept.title,
                    "type": concept.type,
                    "checksum": concept.source_ref.checksum,
                }
                for concept in concepts
            ],
        )
        return updated
