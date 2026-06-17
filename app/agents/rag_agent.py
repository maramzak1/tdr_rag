"""
Agent RAG principal — orchestre la recherche, l'expansion de requête,
le reranking, le filtrage post-retrieval et la génération de réponse.
"""

import time
import json
from typing import List, Dict, Any, Optional
from collections import defaultdict

from app.models.schemas import (
    SearchRequest, SearchResponse, SearchFilters,
    TDRResult, SimilarMission, ChunkWithScore, AgentAction, AgentState,
    TDRMetadata, ExpertProfile,
)
from app.services.embedding_service import get_embedding_service
from app.services.llm_service import get_llm_service
from app.services.vector_store_service import get_vector_store
from app.services.metadata_service import get_metadata_service
from app.utils.logger import get_logger
from config.settings import settings

logger = get_logger("app.agents.rag_agent")


class AgentRAG:

    def __init__(self):
        self.embedding_service = None
        self.llm_service = None
        self.vector_store = None
        self.metadata_service = None

    def _init_services(self):
        if self.embedding_service is None:
            self.embedding_service = get_embedding_service()
        if self.llm_service is None:
            self.llm_service = get_llm_service()
        if self.vector_store is None:
            self.vector_store = get_vector_store()
        if self.metadata_service is None:
            self.metadata_service = get_metadata_service()

    # ─── Point d'entrée principal ─────────────────────────────────────────────────

    def search(self, request: SearchRequest) -> SearchResponse:
        self._init_services()
        start_time = time.perf_counter()
        state = AgentState(query=request.query)
        trace: List[AgentAction] = []

        logger.info(f"[AGENT] Nouvelle recherche : '{request.query}'")

        # ── Étape 1 : Classification intention (seulement si LLM activé) ─────────
        filters = request.filters
        detected_entities: Dict[str, Any] = {}

        if request.expand_query and settings.QUERY_EXPANSION_ENABLED:
            step_start = time.perf_counter()
            try:
                intent_result = self.llm_service.classify_query_intent(request.query)
                detected_entities = intent_result.get("entities", {})
                trace.append(AgentAction(
                    step=1,
                    action="classify_intent",
                    input={"query": request.query},
                    output=str(intent_result),
                    duration_ms=(time.perf_counter() - step_start) * 1000,
                ))
                # Fusionner filtres LLM uniquement si aucun filtre explicite
                if not request.filters:
                    filters = self._merge_filters(request.filters, detected_entities)
            except Exception as e:
                logger.warning(f"Classification intention échouée: {e}")

        state.metadata_filters = filters

        # ── Étape 2 : Expansion de requête ───────────────────────────────────────
        queries = [request.query]
        if request.expand_query and settings.QUERY_EXPANSION_ENABLED:
            step_start = time.perf_counter()
            try:
                expansion = self.llm_service.expand_query(
                    request.query, n=settings.QUERY_EXPANSION_N
                )
                queries = expansion.get("queries", [request.query])
                state.expanded_queries = queries[1:]
                trace.append(AgentAction(
                    step=2,
                    action="query_expansion",
                    input={"original": request.query},
                    output=f"Requêtes générées: {queries}",
                    duration_ms=(time.perf_counter() - step_start) * 1000,
                ))
                logger.info(f"[AGENT] {len(queries)} requêtes après expansion")
            except Exception as e:
                logger.warning(f"Expansion requête échouée: {e}")
                queries = [request.query]

        # ── Étape 3 : Retrieval multi-requêtes (large filet) ─────────────────────
        step_start = time.perf_counter()
        # On récupère beaucoup plus pour compenser le filtrage post-retrieval
        retrieved_chunks = self._multi_retrieve(
            queries=queries,
            filters=filters,
            top_k=request.top_k * 5,
        )
        state.retrieved_chunks = retrieved_chunks

        trace.append(AgentAction(
            step=3,
            action="retrieval",
            input={"queries": queries, "top_k": request.top_k * 5},
            output=f"{len(retrieved_chunks)} chunks récupérés",
            duration_ms=(time.perf_counter() - step_start) * 1000,
        ))
        logger.info(f"[AGENT] {len(retrieved_chunks)} chunks récupérés")

        # ── Étape 4 : Filtrage post-retrieval par métadonnées ────────────────────
        # Filtre pays, domaine, bailleur sur les métadonnées réelles des documents
        step_start = time.perf_counter()
        retrieved_chunks = self._post_filter(
            chunks=retrieved_chunks,
            filters=filters,
            detected_entities=detected_entities,
        )
        trace.append(AgentAction(
            step=4,
            action="post_filter",
            input={"filters": str(filters), "entities": str(detected_entities)},
            output=f"{len(retrieved_chunks)} chunks après filtrage",
            duration_ms=(time.perf_counter() - step_start) * 1000,
        ))
        logger.info(f"[AGENT] {len(retrieved_chunks)} chunks après filtrage métadonnées")

        # ── Étape 5 : Reranking ──────────────────────────────────────────────────
        if settings.RERANKING_ENABLED and len(retrieved_chunks) > settings.TOP_K_RERANK:
            step_start = time.perf_counter()
            retrieved_chunks = self._rerank(
                request.query, retrieved_chunks, top_k=request.top_k * 2
            )
            trace.append(AgentAction(
                step=5,
                action="reranking",
                input={"top_k": settings.TOP_K_RERANK},
                output=f"{len(retrieved_chunks)} chunks après reranking",
                duration_ms=(time.perf_counter() - step_start) * 1000,
            ))

        # ── Étape 6 : Agrégation par document ────────────────────────────────────
        step_start = time.perf_counter()
        tdr_results = self._aggregate_by_document(retrieved_chunks, request.top_k)
        trace.append(AgentAction(
            step=6,
            action="document_aggregation",
            input={},
            output=f"{len(tdr_results)} TdR trouvés",
            duration_ms=(time.perf_counter() - step_start) * 1000,
        ))

        # ── Étape 7 : Génération de réponse LLM ─────────────────────────────────
        answer = None
        if tdr_results and retrieved_chunks and request.expand_query:
            step_start = time.perf_counter()
            try:
                answer = self.llm_service.generate_rag_answer(
                    query=request.query,
                    context_chunks=[
                        c.chunk.text
                        for c in retrieved_chunks[:settings.MAX_CONTEXT_CHUNKS]
                    ],
                )
                state.final_answer = answer
                trace.append(AgentAction(
                    step=7,
                    action="answer_generation",
                    input={"n_chunks": settings.MAX_CONTEXT_CHUNKS},
                    output=f"Réponse générée ({len(answer)} chars)",
                    duration_ms=(time.perf_counter() - step_start) * 1000,
                ))
            except Exception as e:
                logger.error(f"Génération réponse échouée: {e}")

        # ── Étape 8 : Missions similaires ────────────────────────────────────────
        similar_missions = []
        if request.include_similar and tdr_results:
            step_start = time.perf_counter()
            similar_missions = self._find_similar_missions(tdr_results[0].doc_id, top_k=5)
            trace.append(AgentAction(
                step=8,
                action="similar_missions",
                input={"reference_doc": tdr_results[0].doc_id},
                output=f"{len(similar_missions)} missions similaires",
                duration_ms=(time.perf_counter() - step_start) * 1000,
            ))

        total_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"[AGENT] Terminé en {total_ms:.0f}ms — "
            f"{len(tdr_results)} TdR, {len(similar_missions)} similaires"
        )

        return SearchResponse(
            query=request.query,
            expanded_queries=state.expanded_queries,
            total_results=len(tdr_results),
            results=tdr_results,
            similar_missions=similar_missions,
            answer=answer,
            processing_time_ms=total_ms,
            agent_trace=[a.dict() for a in trace],
        )

    # ─── Filtrage post-retrieval ──────────────────────────────────────────────────

    def _post_filter(
        self,
        chunks: List[ChunkWithScore],
        filters: Optional[SearchFilters],
        detected_entities: Dict[str, Any],
    ) -> List[ChunkWithScore]:
        """
        Filtre les chunks par métadonnées après retrieval.
        Gère le filtrage pays (impossible en ChromaDB car stocké en JSON string)
        et vérifie domaine/bailleur sur les vraies métadonnées.
        """
        if not chunks:
            return chunks

        # Collecter les pays et domaines à filtrer
        pays_filter: List[str] = []
        domaine_filter: Optional[str] = None

        # Depuis les filtres explicites
        if filters:
            if filters.pays:
                pays_filter = [p.lower().strip() for p in filters.pays]
            if filters.domaine:
                domaine_filter = filters.domaine.lower().strip()

        # Depuis les entités détectées par le LLM (si pas de filtre explicite)
        if not pays_filter and detected_entities.get("pays"):
            val = detected_entities["pays"]
            pays_filter = [p.lower().strip() for p in (val if isinstance(val, list) else [val])]

        if not domaine_filter and detected_entities.get("domaine"):
            val = detected_entities["domaine"]
            domaine_filter = (val[0] if isinstance(val, list) else val).lower().strip()

        # Si aucun filtre à appliquer → retourner tout
        if not pays_filter and not domaine_filter:
            return chunks

        # Grouper les chunks par doc_id pour éviter de relire les métadonnées N fois
        doc_ids = list({
            c.chunk.doc_id or c.chunk.id.rsplit("_chunk_", 1)[0]
            for c in chunks
        })

        # Charger les métadonnées de chaque document
        doc_passes: Dict[str, bool] = {}
        for doc_id in doc_ids:
            meta = self.metadata_service.get(doc_id)
            if not meta:
                doc_passes[doc_id] = True  # pas de métadonnées → ne pas filtrer
                continue

            passes = True

            # Filtre pays
            if pays_filter:
                doc_pays = [p.lower().strip() for p in (meta.pays or [])]
                # Le document passe si AU MOINS UN pays correspond
                passes = any(
                    any(fp in dp or dp in fp for dp in doc_pays)
                    for fp in pays_filter
                )

            # Filtre domaine (seulement si le pays passe)
            if passes and domaine_filter:
                doc_domaine = (meta.domaine or "").lower().strip()
                passes = domaine_filter in doc_domaine or doc_domaine in domaine_filter

            doc_passes[doc_id] = passes

        filtered = [
            c for c in chunks
            if doc_passes.get(
                c.chunk.doc_id or c.chunk.id.rsplit("_chunk_", 1)[0],
                True
            )
        ]

        logger.info(
            f"Post-filter pays={pays_filter} domaine={domaine_filter} : "
            f"{len(chunks)} → {len(filtered)} chunks"
        )

        # Si le filtrage est trop strict et retourne 0 → retourner tout sans filtre pays
        if len(filtered) == 0:
            logger.warning("Filtrage trop strict → résultats sans filtre pays")
            return chunks

        return filtered

    # ─── Retrieval ───────────────────────────────────────────────────────────────

    def _multi_retrieve(
        self,
        queries: List[str],
        filters: Optional[SearchFilters],
        top_k: int,
    ) -> List[ChunkWithScore]:
        if len(queries) == 1:
            return self.vector_store.search(
                query=queries[0],
                top_k=top_k,
                filters=filters,
            )
        return self.vector_store.multi_query_search(
            queries=queries,
            top_k=top_k,
            filters=filters,
        )

    # ─── Reranking ───────────────────────────────────────────────────────────────

    def _rerank(
        self,
        query: str,
        chunks: List[ChunkWithScore],
        top_k: int,
    ) -> List[ChunkWithScore]:
        if not chunks:
            return chunks
        try:
            import numpy as np
            query_vec = self.embedding_service.encode_single(query)
            chunk_texts = [c.chunk.text for c in chunks]
            chunk_vecs = self.embedding_service.encode(chunk_texts)
            similarities = np.dot(chunk_vecs, query_vec)

            for i, cws in enumerate(chunks):
                cws.score = 0.7 * float(similarities[i]) + 0.3 * cws.score

            chunks.sort(key=lambda x: x.score, reverse=True)
            for i, c in enumerate(chunks):
                c.rank = i + 1
            return chunks[:top_k]
        except Exception as e:
            logger.warning(f"Reranking échoué: {e}")
            return chunks[:top_k]

    # ─── Agrégation ──────────────────────────────────────────────────────────────

    def _aggregate_by_document(
        self,
        chunks: List[ChunkWithScore],
        top_k: int,
    ) -> List[TDRResult]:
        doc_chunks: Dict[str, List[ChunkWithScore]] = defaultdict(list)
        for chunk in chunks:
            doc_id = chunk.chunk.doc_id or chunk.chunk.id.rsplit("_chunk_", 1)[0]
            chunk.chunk.doc_id = doc_id
            doc_chunks[doc_id].append(chunk)

        weights = [1.0, 0.7, 0.4, 0.3, 0.2]
        doc_scores: Dict[str, float] = {}
        for doc_id, doc_chunk_list in doc_chunks.items():
            sorted_c = sorted(doc_chunk_list, key=lambda x: x.score, reverse=True)
            doc_scores[doc_id] = sum(
                w * c.score for w, c in zip(weights, sorted_c)
            )

        sorted_docs = sorted(
            doc_scores.items(), key=lambda x: x[1], reverse=True
        )[:top_k]

        results = []
        for rank, (doc_id, score) in enumerate(sorted_docs, 1):
            meta = self.metadata_service.get(doc_id)
            relevant_chunks = sorted(
                doc_chunks[doc_id], key=lambda x: x.score, reverse=True
            )[:3]

            results.append(TDRResult(
                doc_id=doc_id,
                title=meta.titre if meta else None,
                score=score,
                rank=rank,
                metadata=meta,
                relevant_chunks=relevant_chunks,
                expert_profiles=meta.profils_experts if meta else [],
                key_competences=meta.competences_cles[:10] if meta else [],
            ))
        return results

    # ─── Missions similaires ─────────────────────────────────────────────────────

    def _find_similar_missions(self, doc_id: str, top_k: int = 5) -> List[SimilarMission]:
        try:
            similar_raw = self.vector_store.get_similar_documents(
                doc_id=doc_id, top_k=top_k
            )
            similar = []
            for s in similar_raw:
                meta = self.metadata_service.get(s["doc_id"])
                pays_list = []
                try:
                    pays_list = json.loads(s.get("pays", "[]"))
                except Exception:
                    pass
                similar.append(SimilarMission(
                    doc_id=s["doc_id"],
                    title=s.get("titre") or (meta.titre if meta else None),
                    similarity_score=s["score"],
                    domaine=s.get("domaine") or (meta.domaine if meta else None),
                    pays=pays_list or (meta.pays if meta else []),
                    bailleur=s.get("bailleur") or (meta.bailleur if meta else None),
                ))
            return similar
        except Exception as e:
            logger.warning(f"Erreur missions similaires: {e}")
            return []

    # ─── Utilitaires ─────────────────────────────────────────────────────────────

    def _merge_filters(
        self,
        explicit_filters: Optional[SearchFilters],
        detected_entities: Dict[str, Any],
    ) -> Optional[SearchFilters]:
        """Fusionne filtres explicites et entités LLM — pays exclus (géré en post-filter)."""
        if not detected_entities and not explicit_filters:
            return None

        base = explicit_filters or SearchFilters()

        # Domaine et bailleur seulement (pas pays — géré en post-filter)
        if not base.domaine and detected_entities.get("domaine"):
            val = detected_entities["domaine"]
            base.domaine = (val[0] if isinstance(val, list) else val).lower().strip()
        if not base.bailleur and detected_entities.get("bailleur"):
            base.bailleur = detected_entities["bailleur"]
        if not base.type_mission and detected_entities.get("type_mission"):
            base.type_mission = detected_entities["type_mission"]
        if not base.langue and detected_entities.get("langue"):
            base.langue = detected_entities["langue"]

        has_filter = any([
            base.domaine, base.bailleur, base.type_mission, base.langue,
        ])
        return base if has_filter else None