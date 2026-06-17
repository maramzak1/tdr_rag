"""
Configuration centrale du système Agentic RAG TdR.
Toutes les valeurs sont surchargeable via variables d'environnement ou fichier .env
"""

from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings
from pydantic import Field


# ─── Répertoires de base ─────────────────────────────────────────────────────────

BASE_DIR = Path(__file__).resolve().parent.parent   # racine du projet
DATA_DIR = BASE_DIR / "data"
CACHE_DIR = BASE_DIR / "cache"
LOGS_DIR  = BASE_DIR / "logs"


class Settings(BaseSettings):
    """
    Paramètres de configuration du système RAG TdR.

    Priorité (du plus fort au plus faible) :
      1. Variables d'environnement
      2. Fichier .env
      3. Valeurs par défaut ci-dessous
    """

    # ── Application ──────────────────────────────────────────────────────────────
    APP_NAME:    str = "Agentic RAG TdR"
    APP_VERSION: str = "1.0.0"
    DEBUG:       bool = False
    API_PREFIX:  str = "/api/v1"

    # CORS — liste séparée par des virgules dans .env
    # ex: CORS_ORIGINS=http://localhost:3000,http://localhost:5173
    CORS_ORIGINS: List[str] = Field(
        default=["http://localhost:3000", "http://localhost:5173", "http://localhost:8080"],
    )

    # ── Logging ──────────────────────────────────────────────────────────────────
    LOG_LEVEL:  str = "INFO"    # DEBUG | INFO | WARNING | ERROR | CRITICAL
    LOG_FORMAT: str = "text"    # "text" (dev coloré) | "json" (production)

    # ── LLM — Ollama ─────────────────────────────────────────────────────────────
    # Variables .env supportées (compatibilité avec noms alternatifs) :
    #   OLLAMA_BASE_URL ou OLLAMA_HOST
    #   LLM_MODEL       ou OLLAMA_MODEL
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    LLM_MODEL: str = "llama3.2:3b"
    LLM_TEMPERATURE: float = 0.1
    LLM_MAX_TOKENS:  int   = 2048
    LLM_TIMEOUT:     int   = 600  # secondes

    # Alias .env tolérés (lus mais non utilisés directement dans le code)
    ollama_host:  Optional[str] = Field(default=None, exclude=True)
    ollama_model: Optional[str] = Field(default=None, exclude=True)
    llm_provider: Optional[str] = Field(default=None, exclude=True)

    # ── LLM — OpenAI (optionnel) ─────────────────────────────────────────────────
    OPENAI_API_KEY: Optional[str] = None
    openai_model:   Optional[str] = Field(default=None, exclude=True)

    # ── Embedding ────────────────────────────────────────────────────────────────
    EMBEDDING_MODEL:      str = "sentence-transformers/all-MiniLM-L6-v2"
    EMBEDDING_DIMENSION:  int = 384
    EMBEDDING_BATCH_SIZE: int = 64

    # ── Vector store — ChromaDB ──────────────────────────────────────────────────
    VECTOR_DB_PATH:        Path = DATA_DIR / "chroma_db"
    CHROMA_COLLECTION_NAME: str = "tdr_chunks"

    # Alias .env tolérés pour Qdrant (si migration future)
    qdrant_host: Optional[str] = Field(default=None, exclude=True)
    qdrant_port: Optional[int] = Field(default=None, exclude=True)

    # ── Fichiers de données ──────────────────────────────────────────────────────
    CHUNKS_FILE:         Path = DATA_DIR / "chunks"              # dossier de chunks
    METADATA_DIR:        Path = DATA_DIR / "metadata"            # métadonnées pré-extraites
    METADATA_CACHE_FILE: Path = CACHE_DIR / "metadata_cache.json"

    # ── Recherche & RAG ──────────────────────────────────────────────────────────
    TOP_K_RETRIEVAL:       int   = 20      # chunks récupérés avant reranking
    TOP_K_RERANK:          int   = 10      # chunks conservés après reranking
    SIMILARITY_THRESHOLD:  float = 0.30    # score cosine minimum
    MAX_CONTEXT_CHUNKS:    int   = 5       # chunks injectés dans le prompt LLM

    QUERY_EXPANSION_ENABLED: bool = True
    QUERY_EXPANSION_N:       int  = 3      # nombre de reformulations

    RERANKING_ENABLED: bool = True

    # ── Chunking ─────────────────────────────────────────────────────────────────
    CHUNK_SIZE:    int = 512    # tokens approximatifs
    CHUNK_OVERLAP: int = 64

    class Config:
        env_file         = ".env"
        env_file_encoding = "utf-8"
        case_sensitive   = False   # OLLAMA_BASE_URL == ollama_base_url
        extra            = "ignore"  # ← tolère les clés inconnues dans .env


# ─── Singleton ───────────────────────────────────────────────────────────────────

settings = Settings()


# ─── Création des répertoires au démarrage ───────────────────────────────────────

def _ensure_dirs() -> None:
    for d in (DATA_DIR, CACHE_DIR, LOGS_DIR, settings.VECTOR_DB_PATH,
              settings.METADATA_DIR, settings.CHUNKS_FILE):
        # CHUNKS_FILE et METADATA_DIR sont des dossiers
        d.mkdir(parents=True, exist_ok=True)

_ensure_dirs()