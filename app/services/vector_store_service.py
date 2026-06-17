"""
Service de stockage vectoriel basé sur ChromaDB.
Gère l'indexation, la recherche par similarité et les filtres metadata.
"""

import json
import time
import uuid
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple

import numpy as np

from app.models.schemas import Chunk, ChunkWithScore, SearchFilters, TDRMetadata
from app.services.embedding_service import get_embedding_service
from app.utils.logger import get_logger, TimedLogger
from config.settings import settings

logger = get_logger("app.services.vector_store")


class VectorStoreService:

    def __init__(
        self,
        db_path: Path = settings.VECTOR_DB_PATH,
        collection_name: str = settings.CHROMA_COLLECTION_NAME,
    ):
        self.db_path = db_path
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._embedding_service = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
            self.db_path.mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(
                path=str(self.db_path),
                settings=ChromaSettings(
                    anonymized_telemetry=False,
                    allow_reset=True,
                ),
            )
            logger.info(f"ChromaDB initialisé → {self.db_path}")
            return self._client
        except ImportError:
            raise ImportError("chromadb non installé. Exécuter : pip install chromadb")

    def _get_collection(self):
        if self._collection is not None:
            return self._collection
        client = self._get_client()
        try:
            self._collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={
                    "hnsw:space": "cosine",
                    "description": "TdR chunks avec métadonnées structurées",
                },
            )
            count = self._collection.count()
            logger.info(f"Collection '{self.collection_name}' prête — {count} chunks indexés")
            return self._collection
        except Exception as e:
            logger.error(f"Erreur création collection: {e}")
            raise

    @property
    def embedding_service(self):
        if self._embedding_service is None:
            self._embedding_service = get_embedding_service()
        return self._embedding_service

    # ─── Indexation ──────────────────────────────────────────────────────────────

    def index_chunks(
        self,
        chunks: List[Chunk],
        metadata_map: Optional[Dict[str, TDRMetadata]] = None,
        batch_size: int = 100,
        reset: bool = False,
    ) -> Dict[str, int]:
        if reset:
            logger.warning("Reset de la collection ChromaDB")
            client = self._get_client()
            try:
                client.delete_collection(self.collection_name)
                self._collection = None
            except Exception:
                pass

        collection = self._get_collection()
        stats = {"indexed": 0, "failed": 0, "skipped": 0}

        existing_ids = set()
        if not reset:
            try:
                existing = collection.get(include=[])
                existing_ids = set(existing["ids"])
                logger.info(f"{len(existing_ids)} chunks déjà indexés")
            except Exception:
                pass

        new_chunks = [c for c in chunks if c.id not in existing_ids]
        stats["skipped"] = len(chunks) - len(new_chunks)

        if not new_chunks:
            logger.info("Tous les chunks sont déjà indexés")
            return stats

        logger.info(f"Indexation de {len(new_chunks)} nouveaux chunks en batches de {batch_size}")

        for batch_start in range(0, len(new_chunks), batch_size):
            batch = new_chunks[batch_start: batch_start + batch_size]
            try:
                texts = [
                    chunk.text + (" " + chunk.overlap_text if chunk.overlap_text else "")
                    for chunk in batch
                ]
                embeddings = self.embedding_service.encode(texts)
                ids = [c.id for c in batch]
                documents = [c.text for c in batch]
                metadatas = [
                    self._build_chroma_metadata(c, metadata_map)
                    for c in batch
                ]
                collection.upsert(
                    ids=ids,
                    embeddings=embeddings.tolist(),
                    documents=documents,
                    metadatas=metadatas,
                )
                stats["indexed"] += len(batch)
                progress = (batch_start + len(batch)) / len(new_chunks) * 100
                logger.info(
                    f"Batch {batch_start//batch_size + 1} — "
                    f"{stats['indexed']}/{len(new_chunks)} ({progress:.0f}%)"
                )
            except Exception as e:
                logger.error(f"Erreur batch {batch_start}: {e}")
                stats["failed"] += len(batch)

        logger.info(
            f"Indexation terminée : {stats['indexed']} indexés, "
            f"{stats['failed']} échoués, {stats['skipped']} ignorés"
        )
        return stats

    def _build_chroma_metadata(
        self,
        chunk: Chunk,
        metadata_map: Optional[Dict[str, TDRMetadata]] = None,
    ) -> Dict[str, Any]:
        """Construit les métadonnées Chroma (valeurs scalaires uniquement)."""
        doc_id = chunk.doc_id or chunk.id.rsplit("_chunk_", 1)[0]
        meta: Dict[str, Any] = {
            "doc_id": doc_id,
            "chunk_order": chunk.order,
            "chunk_length": chunk.length,
        }

        if metadata_map and doc_id in metadata_map:
            tdr_meta = metadata_map[doc_id]
            # Normaliser domaine et bailleur en minuscules pour filtrage cohérent
            meta.update({
                "titre": tdr_meta.titre or "",
                "domaine": (tdr_meta.domaine or "").lower().strip(),
                "secteur": tdr_meta.secteur or "",
                "bailleur": (tdr_meta.bailleur or "").lower().strip(),
                "commanditaire": tdr_meta.commanditaire or "",
                "type_mission": tdr_meta.type_mission or "",
                "langue": tdr_meta.langue or "",
                "duree_mission": tdr_meta.duree_mission or "",
                "budget_indicatif": tdr_meta.budget_indicatif or "",
                "date_debut": tdr_meta.date_debut or "",
                "date_fin": tdr_meta.date_fin or "",
                # Stocker pays/regions comme JSON string
                "pays": json.dumps(
                    [p.lower().strip() for p in (tdr_meta.pays or [])],
                    ensure_ascii=False
                ),
                "regions": json.dumps(tdr_meta.regions or [], ensure_ascii=False),
                "competences_cles": json.dumps(
                    tdr_meta.competences_cles or [], ensure_ascii=False
                ),
                "livrables": json.dumps(tdr_meta.livrables or [], ensure_ascii=False),
            })

        return meta

    # ─── Recherche ───────────────────────────────────────────────────────────────

    def search(
        self,
        query: str,
        top_k: int = settings.TOP_K_RETRIEVAL,
        filters: Optional[SearchFilters] = None,
        score_threshold: float = settings.SIMILARITY_THRESHOLD,
    ) -> List[ChunkWithScore]:
        collection = self._get_collection()
        query_embedding = self.embedding_service.encode_single(query)
        where = self._build_chroma_filters(filters)

        with TimedLogger(logger, f"Search ChromaDB top_k={top_k}"):
            try:
                query_params: Dict[str, Any] = {
                    "query_embeddings": [query_embedding.tolist()],
                    "n_results": min(top_k, collection.count() or top_k),
                    "include": ["documents", "metadatas", "distances"],
                }
                if where:
                    query_params["where"] = where

                results = collection.query(**query_params)
            except Exception as e:
                logger.error(f"Erreur recherche ChromaDB: {e}")
                # Retry sans filtres si erreur de filtre
                try:
                    logger.warning("Retry sans filtres metadata")
                    results = collection.query(
                        query_embeddings=[query_embedding.tolist()],
                        n_results=min(top_k, collection.count() or top_k),
                        include=["documents", "metadatas", "distances"],
                    )
                except Exception as e2:
                    logger.error(f"Retry aussi échoué: {e2}")
                    return []

        chunks_with_scores = []
        ids = results["ids"][0]
        documents = results["documents"][0]
        metadatas = results["metadatas"][0]
        distances = results["distances"][0]

        for i, (chunk_id, doc, meta, dist) in enumerate(
            zip(ids, documents, metadatas, distances)
        ):
            similarity = 1.0 - (dist / 2.0)
            if similarity < (1.0 - score_threshold):
                continue

            chunk = Chunk(
                id=chunk_id,
                text=doc,
                length=len(doc),
                doc_id=meta.get("doc_id", chunk_id.rsplit("_chunk_", 1)[0]),
                order=meta.get("chunk_order", 0),
            )
            chunks_with_scores.append(
                ChunkWithScore(chunk=chunk, score=similarity, rank=i + 1)
            )

        return chunks_with_scores

    def multi_query_search(
        self,
        queries: List[str],
        top_k: int = settings.TOP_K_RETRIEVAL,
        filters: Optional[SearchFilters] = None,
    ) -> List[ChunkWithScore]:
        """Recherche multi-requêtes avec fusion RRF."""
        all_results: Dict[str, Dict[str, Any]] = {}
        k = 60

        for q_idx, query in enumerate(queries):
            results = self.search(query, top_k=top_k, filters=filters)
            for rank, item in enumerate(results):
                chunk_id = item.chunk.id
                if chunk_id not in all_results:
                    all_results[chunk_id] = {
                        "chunk_with_score": item,
                        "rrf_score": 0.0,
                        "max_score": 0.0,
                    }
                all_results[chunk_id]["rrf_score"] += 1.0 / (k + rank + 1)
                all_results[chunk_id]["max_score"] = max(
                    all_results[chunk_id]["max_score"], item.score
                )

        merged = []
        for chunk_id, data in all_results.items():
            item = data["chunk_with_score"]
            item.score = data["rrf_score"] * 10 + data["max_score"] * 0.1
            merged.append(item)

        merged.sort(key=lambda x: x.score, reverse=True)
        for i, item in enumerate(merged):
            item.rank = i + 1

        return merged[:top_k]

    def get_document_chunks(self, doc_id: str) -> List[Dict[str, Any]]:
        collection = self._get_collection()
        try:
            results = collection.get(
                where={"doc_id": {"$eq": doc_id}},
                include=["documents", "metadatas"],
            )
            chunks = []
            for chunk_id, doc, meta in zip(
                results["ids"], results["documents"], results["metadatas"]
            ):
                chunks.append({
                    "id": chunk_id,
                    "text": doc,
                    "metadata": meta,
                    "order": meta.get("chunk_order", 0),
                })
            return sorted(chunks, key=lambda x: x["order"])
        except Exception as e:
            logger.error(f"Erreur récupération chunks doc {doc_id}: {e}")
            return []

    def get_all_document_ids(self) -> List[str]:
        collection = self._get_collection()
        try:
            results = collection.get(include=["metadatas"])
            doc_ids = list({
                meta.get("doc_id", "")
                for meta in results["metadatas"]
                if meta.get("doc_id")
            })
            return sorted(doc_ids)
        except Exception as e:
            logger.error(f"Erreur récupération doc IDs: {e}")
            return []

    def get_similar_documents(
        self,
        doc_id: str,
        top_k: int = 5,
        exclude_same_doc: bool = True,
    ) -> List[Dict[str, Any]]:
        collection = self._get_collection()
        try:
            results = collection.get(
                where={"doc_id": {"$eq": doc_id}},
                include=["embeddings", "metadatas"],
            )
        except Exception as e:
            logger.error(f"Erreur récupération embeddings doc {doc_id}: {e}")
            return []

        if results["embeddings"] is None or len(results["embeddings"]) == 0:
            return []

        embeddings = np.array(results["embeddings"])
        centroid = embeddings.mean(axis=0)
        norm = np.linalg.norm(centroid)
        if norm > 0:
            centroid = centroid / norm

        try:
            similar = collection.query(
                query_embeddings=[centroid.tolist()],
                n_results=min(top_k * 3, collection.count()),
                include=["metadatas", "distances"],
            )
        except Exception as e:
            logger.error(f"Erreur recherche similaires: {e}")
            return []

        doc_scores: Dict[str, Dict[str, Any]] = {}
        for meta, dist in zip(similar["metadatas"][0], similar["distances"][0]):
            d_id = meta.get("doc_id", "")
            if exclude_same_doc and d_id == doc_id:
                continue
            if not d_id:
                continue
            sim_score = 1.0 - (dist / 2.0)
            if d_id not in doc_scores or doc_scores[d_id]["score"] < sim_score:
                doc_scores[d_id] = {
                    "doc_id": d_id,
                    "score": sim_score,
                    "titre": meta.get("titre", ""),
                    "domaine": meta.get("domaine", ""),
                    "pays": meta.get("pays", "[]"),
                    "bailleur": meta.get("bailleur", ""),
                }

        sorted_docs = sorted(doc_scores.values(), key=lambda x: x["score"], reverse=True)
        return sorted_docs[:top_k]

    # ─── Filtres ChromaDB ────────────────────────────────────────────────────────

    def _build_chroma_filters(
        self, filters: Optional[SearchFilters]
    ) -> Optional[Dict[str, Any]]:
        """
        Convertit SearchFilters en format where ChromaDB.
        ChromaDB supporte : $eq, $ne, $gt, $gte, $lt, $lte, $in, $nin
        PAS de $contains sur les strings.
        """
        if not filters:
            return None

        conditions = []

        # Domaine — comparaison exacte en minuscules
        if filters.domaine:
            conditions.append({
                "domaine": {"$eq": filters.domaine.lower().strip()}
            })

        # Bailleur — comparaison exacte en minuscules
        if filters.bailleur:
            conditions.append({
                "bailleur": {"$eq": filters.bailleur.lower().strip()}
            })

        # Type de mission — comparaison exacte
        if filters.type_mission:
            conditions.append({
                "type_mission": {"$eq": filters.type_mission}
            })

        # Langue
        if filters.langue:
            conditions.append({
                "langue": {"$eq": filters.langue}
            })

        # Pays — les pays sont stockés en JSON string
        # On ne peut pas filtrer directement → on ignore ce filtre au niveau ChromaDB
        # et on filtre en post-processing dans le RAG agent
        # (ChromaDB ne supporte pas $contains sur strings)

        if not conditions:
            return None

        if len(conditions) == 1:
            return conditions[0]

        return {"$and": conditions}

    # ─── Stats & Health ──────────────────────────────────────────────────────────

    def get_stats(self) -> Dict[str, Any]:
        collection = self._get_collection()
        total = collection.count()
        doc_ids = self.get_all_document_ids()
        return {
            "total_chunks": total,
            "total_documents": len(doc_ids),
            "collection_name": self.collection_name,
            "db_path": str(self.db_path),
        }

    def health_check(self) -> Dict[str, str]:
        try:
            collection = self._get_collection()
            count = collection.count()
            return {
                "status": "ok",
                "chunks": str(count),
                "collection": self.collection_name,
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}


# ─── Singleton ───────────────────────────────────────────────────────────────────

_vector_store: Optional[VectorStoreService] = None


def get_vector_store() -> VectorStoreService:
    global _vector_store
    if _vector_store is None:
        _vector_store = VectorStoreService()
    return _vector_store