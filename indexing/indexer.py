"""
Indexation Qdrant — embedding + upsert + helpers de recherche.
Modèle : paraphrase-multilingual-MiniLM-L12-v2 (dim=384)
"""

import json
import logging
import os
import uuid
from pathlib import Path
from typing import Optional

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PayloadSchemaType,
    PointStruct, Filter, FieldCondition, MatchValue, MatchAny,
    SearchRequest, HasIdCondition,
)
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────
COLLECTION_NAME = "tdr_collections"
VECTOR_SIZE     = 384
DISTANCE        = Distance.COSINE
MODEL_NAME      = "paraphrase-multilingual-MiniLM-L12-v2"
BATCH_SIZE      = 128

PAYLOAD_INDEXES: dict[str, PayloadSchemaType] = {
    "domaine":         PayloadSchemaType.KEYWORD,
    "bailleur":        PayloadSchemaType.KEYWORD,
    "pays":            PayloadSchemaType.KEYWORD,
    "region":          PayloadSchemaType.KEYWORD,
    "competences":     PayloadSchemaType.KEYWORD,
    "profils":         PayloadSchemaType.KEYWORD,
    "langue_document": PayloadSchemaType.KEYWORD,
    "document_id":     PayloadSchemaType.KEYWORD,
    "section":         PayloadSchemaType.KEYWORD,
}

# ─────────────────────────────────────────────────────────────
# CLIENTS
# ─────────────────────────────────────────────────────────────

def get_qdrant_client(host: str = None, port: int = 6333) -> QdrantClient:
    host = host or os.getenv("QDRANT_HOST", "localhost")
    return QdrantClient(host=host, port=port, timeout=30)


def get_embedder(model_name: str = MODEL_NAME) -> SentenceTransformer:
    logger.info(f"Chargement modèle : {model_name}")
    return SentenceTransformer(model_name)


# ─────────────────────────────────────────────────────────────
# SETUP COLLECTION
# ─────────────────────────────────────────────────────────────

def setup_collection(client: QdrantClient, recreate: bool = False):
    existing = [c.name for c in client.get_collections().collections]

    if COLLECTION_NAME in existing:
        if recreate:
            logger.info(f"Suppression collection existante : {COLLECTION_NAME}")
            client.delete_collection(COLLECTION_NAME)
        else:
            logger.info(f"Collection '{COLLECTION_NAME}' déjà existante — skip création")
            return

    logger.info(f"Création collection '{COLLECTION_NAME}'")
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=DISTANCE),
    )

    for field, schema_type in PAYLOAD_INDEXES.items():
        client.create_payload_index(
            collection_name=COLLECTION_NAME,
            field_name=field,
            field_schema=schema_type,
        )
    logger.info(f"Index payload créés : {list(PAYLOAD_INDEXES.keys())}")


# ─────────────────────────────────────────────────────────────
# EMBED + UPSERT
# ─────────────────────────────────────────────────────────────

def _chunk_to_payload(chunk: dict) -> dict:
    """Aplatit le chunk en payload Qdrant (tous les champs au top level)."""
    meta = chunk.get("metadata", {})
    payload = {
        # Texte
        "text":             chunk.get("text", ""),
        "section":          chunk.get("section", chunk.get("section_title", "")),
        "section_path":     chunk.get("section_path", ""),
        "chunk_index":      chunk.get("chunk_index", 0),
        "chunk_id":         chunk.get("chunk_id", ""),
        # Identifiants
        "document_id":      chunk.get("document_id") or meta.get("document_id", ""),
        "filename":         chunk.get("filename") or meta.get("filename", ""),
        # Métadonnées document
        "intitule":         meta.get("intitule", chunk.get("intitule", "")),
        "domaine":          meta.get("domaine", chunk.get("domaine", "")),
        "bailleur":         meta.get("bailleur", chunk.get("bailleur", "")),
        "pays":             meta.get("pays", chunk.get("pays", [])),
        "region":           meta.get("region", chunk.get("region", "")),
        "competences":      meta.get("competences", chunk.get("competences", [])),
        "profils":          meta.get("profils", chunk.get("profils", [])),
        "langue_document":  meta.get("langue_document", chunk.get("langue_document", "fr")),
        "duree":            meta.get("duree", chunk.get("duree", "")),
        "budget":           meta.get("budget", chunk.get("budget", None)),
        "date_limite":      meta.get("date_limite", chunk.get("date_limite", "")),
        "objectif":         meta.get("objectif", chunk.get("objectif", "")),
        "livrables":        meta.get("livrables", chunk.get("livrables", [])),
    }
    # Normaliser les listes
    for key in ("pays", "competences", "profils", "livrables"):
        if isinstance(payload[key], str):
            payload[key] = [payload[key]] if payload[key] else []
        elif payload[key] is None:
            payload[key] = []
    return payload


def embed_and_index(
    chunks_path: Path | str,
    recreate: bool = False,
    host: str = None,
    port: int = 6333,
):
    chunks_path = Path(chunks_path)
    logger.info(f"Lecture chunks : {chunks_path}")
    with open(chunks_path, encoding="utf-8") as f:
        chunks = json.load(f)

    logger.info(f"{len(chunks)} chunks à indexer")

    client  = get_qdrant_client(host, port)
    embedder = get_embedder()

    setup_collection(client, recreate=recreate)

    # Embed par batch
    texts = [c.get("text", "") for c in chunks]
    logger.info(f"Embedding {len(texts)} textes (batch={BATCH_SIZE})…")

    all_vectors = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i: i + BATCH_SIZE]
        vecs  = embedder.encode(batch, show_progress_bar=False, normalize_embeddings=True)
        all_vectors.extend(vecs.tolist())
        logger.info(f"  Batch {i//BATCH_SIZE + 1}/{(len(texts)-1)//BATCH_SIZE + 1} — {i+len(batch)}/{len(texts)}")

    # Upsert par batch
    logger.info("Indexation dans Qdrant…")
    points = []
    for chunk, vector in zip(chunks, all_vectors):
        chunk_id = chunk.get("chunk_id", str(uuid.uuid4()))
        # Utilise un UUID déterministe depuis chunk_id string
        try:
            point_id = str(uuid.UUID(chunk_id))
        except (ValueError, AttributeError):
            point_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, chunk_id))

        points.append(PointStruct(
            id=point_id,
            vector=vector,
            payload=_chunk_to_payload(chunk),
        ))

    for i in range(0, len(points), BATCH_SIZE):
        batch = points[i: i + BATCH_SIZE]
        client.upsert(collection_name=COLLECTION_NAME, points=batch)

    info = client.get_collection(COLLECTION_NAME)
    logger.info(f"✅ Indexation terminée — {info.points_count} points dans Qdrant")


# ─────────────────────────────────────────────────────────────
# RECHERCHE
# ─────────────────────────────────────────────────────────────

def _build_filter(filters: dict) -> Optional[Filter]:
    """Construit un filtre Qdrant depuis un dict frontend."""
    if not filters:
        return None

    must = []

    for key in ("domaine", "bailleur", "region", "langue_document"):
        val = filters.get(key)
        if val:
            must.append(FieldCondition(key=key, match=MatchValue(value=val)))

    for key in ("pays", "competences", "profils"):
        val = filters.get(key)
        if val:
            vals = [val] if isinstance(val, str) else val
            must.append(FieldCondition(key=key, match=MatchAny(any=vals)))

    if filters.get("document_id"):
        must.append(FieldCondition(
            key="document_id",
            match=MatchValue(value=filters["document_id"]),
        ))

    return Filter(must=must) if must else None


def search(
    query: str,
    client: QdrantClient,
    embedder: SentenceTransformer,
    limit: int = 10,
    filters: dict = None,
    score_threshold: float = 0.3,
) -> list[dict]:
    vec = embedder.encode([query], normalize_embeddings=True)[0].tolist()
    flt = _build_filter(filters or {})

    results = client.search(
        collection_name=COLLECTION_NAME,
        query_vector=vec,
        limit=limit,
        query_filter=flt,
        score_threshold=score_threshold,
        with_payload=True,
    )
    return [{"score": r.score, "id": str(r.id), "payload": r.payload} for r in results]


def search_similar_docs(
    document_id: str,
    client: QdrantClient,
    embedder: SentenceTransformer,
    limit: int = 5,
) -> list[dict]:
    """Trouve les TdR similaires à un document donné (avg vector)."""
    results = client.scroll(
        collection_name=COLLECTION_NAME,
        scroll_filter=Filter(must=[
            FieldCondition(key="document_id", match=MatchValue(value=document_id))
        ]),
        limit=50,
        with_vectors=True,
    )
    points = results[0]
    if not points:
        return []

    import numpy as np
    vectors = np.array([p.vector for p in points])
    avg_vec = vectors.mean(axis=0).tolist()

    # Exclure le document lui-même
    similar = client.search(
        collection_name=COLLECTION_NAME,
        query_vector=avg_vec,
        limit=limit + 10,
        query_filter=Filter(
            must_not=[FieldCondition(key="document_id", match=MatchValue(value=document_id))]
        ),
        with_payload=True,
    )

    # Dédupliquer par document_id
    seen = set()
    out  = []
    for r in similar:
        did = r.payload.get("document_id", "")
        if did and did not in seen:
            seen.add(did)
            out.append({"score": r.score, "id": str(r.id), "payload": r.payload})
        if len(out) >= limit:
            break
    return out


def get_all_filter_values(client: QdrantClient) -> dict:
    """Récupère toutes les valeurs distinctes pour les filtres UI."""
    from collections import defaultdict
    values: dict[str, set] = defaultdict(set)

    offset = None
    while True:
        results, next_offset = client.scroll(
            collection_name=COLLECTION_NAME,
            limit=200,
            offset=offset,
            with_payload=["domaine", "bailleur", "pays", "region",
                          "competences", "profils", "langue_document"],
            with_vectors=False,
        )
        for point in results:
            p = point.payload
            for k in ("domaine", "bailleur", "region", "langue_document"):
                v = p.get(k)
                if v:
                    values[k].add(v)
            for k in ("pays", "competences", "profils"):
                lst = p.get(k, [])
                if isinstance(lst, list):
                    values[k].update(lst)
                elif lst:
                    values[k].add(lst)

        if next_offset is None:
            break
        offset = next_offset

    return {k: sorted(v) for k, v in values.items()}


# ─────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse, sys
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    parser = argparse.ArgumentParser()
    parser.add_argument("chunks_file", nargs="?", default="data/chunks/_all_chunks.json")
    parser.add_argument("--recreate", action="store_true")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=6333)
    args = parser.parse_args()

    embed_and_index(args.chunks_file, recreate=args.recreate, host=args.host, port=args.port)