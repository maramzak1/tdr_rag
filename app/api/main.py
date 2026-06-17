"""
Application FastAPI principale — Agentic RAG pour TdR.

Routes :
  GET  /api/v1/health                → statut des services
  POST /api/v1/search                → recherche RAG complète
  GET  /api/v1/documents             → liste des TdR indexés
  GET  /api/v1/documents/{doc_id}    → détail d'un TdR
  GET  /api/v1/filters               → options de filtres disponibles
  POST /api/v1/ingest/trigger        → déclenche une ré-indexation
  GET  /api/v1/ingest/status         → statut de l'indexation
  GET  /api/v1/similar/{doc_id}      → missions similaires
"""

import time
import asyncio
from contextlib import asynccontextmanager
from typing import Optional, List

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.models.schemas import (
    SearchRequest, SearchResponse, HealthResponse,
    IndexingStatus, TDRResult, TDRMetadata, SimilarMission,
)
from app.agents.rag_agent import AgentRAG
from app.services.vector_store_service import get_vector_store
from app.services.metadata_service import get_metadata_service
from app.services.embedding_service import get_embedding_service
from app.services.llm_service import get_llm_service
from app.utils.logger import get_logger, setup_app_logging
from config.settings import settings

logger = get_logger("app.api.main")

# ─── État global de l'indexation ─────────────────────────────────────────────────

_indexing_status = IndexingStatus(
    total_chunks=0,
    indexed_chunks=0,
    failed_chunks=0,
    total_documents=0,
    status="idle",
)

# ─── Lifecycle ───────────────────────────────────────────────────────────────────


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialisation au démarrage."""
    setup_app_logging(log_format=settings.LOG_FORMAT, level=settings.LOG_LEVEL)
    logger.info("🚀 Démarrage du serveur Agentic RAG TdR")
    logger.info(f"   LLM     : {settings.LLM_MODEL}")
    logger.info(f"   Embed   : {settings.EMBEDDING_MODEL}")
    logger.info(f"   ChromaDB: {settings.VECTOR_DB_PATH}")

    # Pré-charger le modèle d'embedding
    try:
        emb = get_embedding_service()
        emb._load_model()
        logger.info("✅ Modèle d'embedding chargé")
    except Exception as e:
        logger.warning(f"⚠️  Modèle d'embedding non chargé : {e}")

    # Synchroniser le statut d'indexation
    try:
        vs = get_vector_store()
        stats = vs.get_stats()
        _indexing_status.indexed_chunks = stats["total_chunks"]
        _indexing_status.total_documents = stats["total_documents"]
        _indexing_status.status = "done" if stats["total_chunks"] > 0 else "idle"
        logger.info(
            f"✅ ChromaDB prêt — {stats['total_chunks']} chunks, "
            f"{stats['total_documents']} documents"
        )
    except Exception as e:
        logger.warning(f"⚠️  ChromaDB non accessible : {e}")

    yield
    logger.info("🛑 Arrêt du serveur")


# ─── Application ─────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Agentic RAG — Termes de Référence",
    description=(
        "API de recherche intelligente pour les Termes de Référence d'appels d'offres. "
        "Utilise Qwen3 + all-MiniLM-L6-v2 + ChromaDB pour une recherche sémantique avancée."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Compression gzip
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Agent singleton
_agent = AgentRAG()


# ─── Middleware de timing ─────────────────────────────────────────────────────────

@app.middleware("http")
async def add_process_time_header(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = (time.perf_counter() - start) * 1000
    response.headers["X-Process-Time-Ms"] = f"{elapsed:.1f}"
    return response


# ─── Routes ──────────────────────────────────────────────────────────────────────

@app.get(
    f"{settings.API_PREFIX}/health",
    response_model=HealthResponse,
    tags=["Système"],
    summary="Health check complet",
)
async def health_check():
    """Vérifie l'état de tous les services (embedding, LLM, ChromaDB)."""
    services = {}

    # Embedding
    try:
        emb_health = get_embedding_service().health_check()
        services["embedding"] = emb_health["status"]
    except Exception as e:
        services["embedding"] = f"error: {e}"

    # LLM (Ollama)
    try:
        llm_health = get_llm_service().health_check()
        services["llm"] = llm_health["status"]
        services["llm_model"] = llm_health.get("model", "?")
        services["ollama"] = "ok" if llm_health["status"] in ("ok", "model_missing") else "error"
    except Exception as e:
        services["llm"] = f"error: {e}"

    # ChromaDB
    try:
        vs_health = get_vector_store().health_check()
        services["chromadb"] = vs_health["status"]
        services["indexed_chunks"] = vs_health.get("chunks", "0")
    except Exception as e:
        services["chromadb"] = f"error: {e}"

    overall = "ok" if all(v in ("ok",) for v in [
        services.get("embedding"), services.get("chromadb")
    ]) else "degraded"

    return HealthResponse(
        status=overall,
        services=services,
        indexed_chunks=_indexing_status.indexed_chunks,
        indexed_documents=_indexing_status.total_documents,
    )


@app.post(
    f"{settings.API_PREFIX}/search",
    response_model=SearchResponse,
    tags=["Recherche"],
    summary="Recherche RAG dans les TdR",
)
async def search(request: SearchRequest):
    """
    Recherche sémantique intelligente dans les Termes de Référence.

    L'agent :
    1. Analyse l'intention de la requête
    2. Enrichit la requête (expansion)
    3. Recherche par similarité vectorielle (multi-requêtes + RRF)
    4. Réordonne les résultats (reranking)
    5. Génère une réponse synthétisée
    6. Propose des missions similaires
    """
    if _indexing_status.indexed_chunks == 0:
        raise HTTPException(
            status_code=503,
            detail=(
                "La base de données n'est pas encore indexée. "
                "Lancez l'ingestion via POST /api/v1/ingest/trigger"
            ),
        )

    try:
        # Exécuter dans un thread pool pour ne pas bloquer l'event loop
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(None, _agent.search, request)
        return response
    except Exception as e:
        logger.error(f"Erreur recherche: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    f"{settings.API_PREFIX}/documents",
    tags=["Documents"],
    summary="Liste des TdR indexés",
)
async def list_documents(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    domaine: Optional[str] = Query(None),
    bailleur: Optional[str] = Query(None),
    pays: Optional[str] = Query(None),
):
    """
    Liste paginée de tous les TdR indexés avec leurs métadonnées.
    Supporte les filtres par domaine, bailleur et pays.
    """
    try:
        metadata_service = get_metadata_service()
        all_metadata = metadata_service.get_all_cached()

        # Filtrage
        filtered = list(all_metadata.values())
        if domaine:
            filtered = [m for m in filtered if m.domaine and domaine.lower() in m.domaine.lower()]
        if bailleur:
            filtered = [m for m in filtered if m.bailleur and bailleur.lower() in m.bailleur.lower()]
        if pays:
            filtered = [m for m in filtered if any(pays.lower() in p.lower() for p in m.pays)]

        # Pagination
        total = len(filtered)
        start = (page - 1) * page_size
        end = start + page_size
        page_data = filtered[start:end]

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "pages": (total + page_size - 1) // page_size,
            "documents": [m.dict() for m in page_data],
        }
    except Exception as e:
        logger.error(f"Erreur liste documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    f"{settings.API_PREFIX}/documents/{{doc_id}}",
    tags=["Documents"],
    summary="Détail d'un TdR",
)
async def get_document(doc_id: str):
    """
    Retourne les métadonnées complètes et les chunks d'un TdR spécifique.
    """
    metadata_service = get_metadata_service()
    meta = metadata_service.get(doc_id)

    if not meta:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' introuvable")

    # Récupérer les chunks
    try:
        vector_store = get_vector_store()
        chunks = vector_store.get_document_chunks(doc_id)
    except Exception:
        chunks = []

    return {
        "metadata": meta.dict(),
        "chunks_count": len(chunks),
        "chunks": chunks[:5],  # 5 premiers chunks en aperçu
    }


@app.get(
    f"{settings.API_PREFIX}/similar/{{doc_id}}",
    response_model=List[SimilarMission],
    tags=["Documents"],
    summary="Missions similaires à un TdR",
)
async def get_similar_missions(
    doc_id: str,
    top_k: int = Query(5, ge=1, le=20),
):
    """
    Retourne les missions les plus similaires au TdR spécifié.
    Utilise la similarité cosine sur les embeddings agrégés du document.
    """
    try:
        vector_store = get_vector_store()
        similar_raw = vector_store.get_similar_documents(doc_id=doc_id, top_k=top_k)

        metadata_service = get_metadata_service()
        result = []
        for s in similar_raw:
            import json as _json
            meta = metadata_service.get(s["doc_id"])
            pays_list = []
            try:
                pays_list = _json.loads(s.get("pays", "[]"))
            except Exception:
                pass

            result.append(SimilarMission(
                doc_id=s["doc_id"],
                title=meta.titre if meta else s.get("titre"),
                similarity_score=s["score"],
                domaine=meta.domaine if meta else s.get("domaine"),
                pays=pays_list or (meta.pays if meta else []),
                bailleur=meta.bailleur if meta else s.get("bailleur"),
            ))
        return result
    except Exception as e:
        logger.error(f"Erreur missions similaires: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get(
    f"{settings.API_PREFIX}/filters",
    tags=["Recherche"],
    summary="Options de filtres disponibles",
)
async def get_filter_options():
    """
    Retourne les valeurs disponibles pour chaque filtre (domaines, pays, bailleurs…).
    Utilisé par le frontend pour alimenter les dropdowns.
    """
    try:
        metadata_service = get_metadata_service()
        return metadata_service.get_filter_options()
    except Exception as e:
        logger.error(f"Erreur options filtres: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post(
    f"{settings.API_PREFIX}/ingest/trigger",
    tags=["Ingestion"],
    summary="Déclenche l'indexation",
)
async def trigger_ingestion(
    background_tasks: BackgroundTasks,
    reset: bool = Query(False, description="Réinitialiser la collection"),
    skip_metadata: bool = Query(False, description="Ignorer l'extraction LLM"),
):
    """
    Déclenche le pipeline d'ingestion en tâche de fond.
    Retourne immédiatement avec le statut de lancement.
    """
    global _indexing_status

    if _indexing_status.status == "running":
        raise HTTPException(status_code=409, detail="Indexation déjà en cours")

    _indexing_status.status = "running"

    def run_pipeline():
        global _indexing_status
        try:
            from datetime import datetime
            import json

            _indexing_status.started_at = datetime.utcnow()

            # Charger les chunks
            chunks_file = settings.CHUNKS_FILE
            if not chunks_file.exists():
                raise FileNotFoundError(f"Fichier {chunks_file} introuvable")

            with open(chunks_file, encoding="utf-8") as f:
                raw_chunks = json.load(f)

            from app.models.schemas import Chunk as ChunkModel
            chunks = []
            for raw in raw_chunks:
                doc_id = raw["id"].rsplit("_chunk_", 1)[0]
                if raw.get("text", "").strip():
                    chunks.append(ChunkModel(
                        id=raw["id"],
                        text=raw.get("text", ""),
                        overlap_text=raw.get("overlap_text", ""),
                        length=raw.get("length", 0),
                        overlap_length=raw.get("overlap_length", 0),
                        sentence_count=raw.get("sentence_count"),
                        has_overlap=raw.get("has_overlap", False),
                        order=raw.get("order", 0),
                        doc_id=doc_id,
                    ))

            _indexing_status.total_chunks = len(chunks)

            # Métadonnées
            metadata_map = {}
            if not skip_metadata:
                metadata_service = get_metadata_service()
                metadata_map = metadata_service.extract_all(chunks, force_refresh=reset)

            # Indexation
            vector_store = get_vector_store()
            stats = vector_store.index_chunks(
                chunks=chunks,
                metadata_map=metadata_map,
                reset=reset,
            )

            _indexing_status.indexed_chunks = stats["indexed"] + stats["skipped"]
            _indexing_status.failed_chunks = stats["failed"]
            _indexing_status.total_documents = len(set(c.doc_id for c in chunks))
            _indexing_status.status = "done"
            _indexing_status.completed_at = datetime.utcnow()

        except Exception as e:
            logger.error(f"Erreur pipeline ingestion: {e}", exc_info=True)
            _indexing_status.status = "error"
            _indexing_status.error = str(e)

    background_tasks.add_task(run_pipeline)

    return {
        "status": "launched",
        "message": "Pipeline d'ingestion démarré en arrière-plan",
        "reset": reset,
        "skip_metadata": skip_metadata,
    }


@app.get(
    f"{settings.API_PREFIX}/ingest/status",
    response_model=IndexingStatus,
    tags=["Ingestion"],
    summary="Statut de l'indexation",
)
async def get_ingestion_status():
    """Retourne le statut courant du pipeline d'ingestion."""
    return _indexing_status


@app.get("/", include_in_schema=False)
async def root():
    return {
        "message": "Agentic RAG — Termes de Référence",
        "docs": "/docs",
        "health": f"{settings.API_PREFIX}/health",
    }