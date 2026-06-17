"""
Pipeline d'ingestion : charge les chunks depuis _all_chunks.json,
extrait les métadonnées via LLM et indexe dans ChromaDB.

Usage :
    python scripts/ingest.py                    # ingestion complète
    python scripts/ingest.py --reset            # réinitialise l'index
    python scripts/ingest.py --skip-metadata    # sans extraction LLM (rapide)
    python scripts/ingest.py --doc-id <id>      # un seul document
"""

import sys
import argparse
import json
import time
from pathlib import Path

# Ajouter le répertoire parent au path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.models.schemas import Chunk
from app.services.embedding_service import get_embedding_service
from app.services.vector_store_service import get_vector_store
from app.services.metadata_service import get_metadata_service
from app.utils.logger import get_logger, setup_app_logging
from config.settings import settings
from typing import List
logger = get_logger("scripts.ingest")


def load_chunks(chunks_path: Path) -> List[Chunk]:
    """Charge les chunks depuis un fichier JSON ou un dossier de fichiers JSON."""
    if not chunks_path.exists():
        raise FileNotFoundError(f"Introuvable : {chunks_path}")

    # ── Dossier contenant plusieurs fichiers JSON ────────────────────────────
    if chunks_path.is_dir():
        json_files = sorted(chunks_path.glob("*.json"))
        if not json_files:
            raise FileNotFoundError(f"Aucun fichier .json dans : {chunks_path}")
        
        logger.info(f"Chargement de {len(json_files)} fichiers depuis {chunks_path}")
        all_chunks = []
        for f in json_files:
            with open(f, encoding="utf-8") as fp:
                data = json.load(fp)
            # Supporte : liste de chunks OU {"chunks": [...]}
            items = data if isinstance(data, list) else data.get("chunks", [])
            for c in items:
                if not c.get("doc_id"):
                    c["doc_id"] = c["id"].rsplit("_chunk_", 1)[0]
            all_chunks.extend([Chunk(**c) for c in items])
        return all_chunks

    # ── Fichier JSON unique ──────────────────────────────────────────────────
    with open(chunks_path, encoding="utf-8") as f:
        data = json.load(f)
    items = data if isinstance(data, list) else data.get("chunks", [])
    return [Chunk(**c) for c in items]


def run_ingestion(
    chunks_file: Path,
    reset: bool = False,
    skip_metadata: bool = False,
    target_doc_id: str = None,
) -> None:
    """
    Pipeline complet d'ingestion.

    1. Charger les chunks
    2. Extraire les métadonnées (LLM)
    3. Indexer dans ChromaDB
    """
    start = time.perf_counter()

    # ── Étape 1 : Chargement ──────────────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("ÉTAPE 1 : Chargement des chunks")
    logger.info("=" * 60)

    all_chunks = load_chunks(chunks_file)

    # Filtrer par doc_id si spécifié
    if target_doc_id:
        all_chunks = [c for c in all_chunks if c.doc_id == target_doc_id]
        logger.info(f"Filtré sur {target_doc_id} : {len(all_chunks)} chunks")
        if not all_chunks:
            logger.error(f"Aucun chunk trouvé pour {target_doc_id}")
            return

    # Stats
    doc_ids = set(c.doc_id for c in all_chunks)
    logger.info(f"  Total chunks  : {len(all_chunks)}")
    logger.info(f"  Documents     : {len(doc_ids)}")

    # ── Étape 2 : Extraction des métadonnées ──────────────────────────────────────
    metadata_map = {}
    if not skip_metadata:
        logger.info("=" * 60)
        logger.info("ÉTAPE 2 : Extraction des métadonnées (LLM)")
        logger.info("=" * 60)
        logger.info("  Modèle LLM : " + settings.LLM_MODEL)

        metadata_service = get_metadata_service()
        metadata_map = metadata_service.extract_all(
            chunks=all_chunks,
            force_refresh=reset,
        )
        logger.info(f"  Métadonnées extraites : {len(metadata_map)} documents")

        # Afficher un résumé
        domains = set(m.domaine for m in metadata_map.values() if m.domaine)
        countries = set()
        for m in metadata_map.values():
            countries.update(m.pays)
        bailleurs = set(m.bailleur for m in metadata_map.values() if m.bailleur)

        logger.info(f"  Domaines détectés  : {sorted(domains)}")
        logger.info(f"  Pays détectés      : {len(countries)}")
        logger.info(f"  Bailleurs détectés : {sorted(bailleurs)}")
    else:
        logger.info("ÉTAPE 2 : Extraction des métadonnées IGNORÉE (--skip-metadata)")
        # Charger depuis le cache existant
        metadata_service = get_metadata_service()
        metadata_map = metadata_service.get_all_cached()
        logger.info(f"  Cache chargé : {len(metadata_map)} documents")

    # ── Étape 3 : Vérification du modèle d'embedding ─────────────────────────────
    logger.info("=" * 60)
    logger.info("ÉTAPE 3 : Vérification du service d'embedding")
    logger.info("=" * 60)

    embedding_service = get_embedding_service()
    health = embedding_service.health_check()
    logger.info(f"  Statut  : {health['status']}")
    logger.info(f"  Modèle  : {health.get('model', '?')}")
    logger.info(f"  Dim.    : {health.get('dimension', '?')}")
    logger.info(f"  Device  : {health.get('device', '?')}")

    if health["status"] != "ok":
        logger.error(f"Service d'embedding non disponible: {health}")
        sys.exit(1)

    # ── Étape 4 : Indexation ChromaDB ─────────────────────────────────────────────
    logger.info("=" * 60)
    logger.info("ÉTAPE 4 : Indexation dans ChromaDB")
    logger.info("=" * 60)
    logger.info(f"  Collection : {settings.CHROMA_COLLECTION_NAME}")
    logger.info(f"  Chemin DB  : {settings.VECTOR_DB_PATH}")
    logger.info(f"  Reset      : {reset}")

    vector_store = get_vector_store()
    stats = vector_store.index_chunks(
        chunks=all_chunks,
        metadata_map=metadata_map if metadata_map else None,
        batch_size=64,
        reset=reset,
    )

    # ── Rapport final ─────────────────────────────────────────────────────────────
    elapsed = time.perf_counter() - start
    logger.info("=" * 60)
    logger.info("RÉSULTAT DE L'INGESTION")
    logger.info("=" * 60)
    logger.info(f"  Chunks indexés   : {stats['indexed']}")
    logger.info(f"  Chunks ignorés   : {stats['skipped']} (déjà présents)")
    logger.info(f"  Chunks échoués   : {stats['failed']}")
    logger.info(f"  Durée totale     : {elapsed:.1f}s")
    logger.info(f"  Débit            : {len(all_chunks)/elapsed:.0f} chunks/s")

    # Vérification
    db_stats = vector_store.get_stats()
    logger.info(f"  Total en DB      : {db_stats['total_chunks']} chunks")
    logger.info(f"  Documents en DB  : {db_stats['total_documents']}")

    if stats["failed"] > 0:
        logger.warning(f"  ⚠️  {stats['failed']} chunks n'ont pas pu être indexés")

    logger.info("✅ Ingestion terminée avec succès")


def main():
    parser = argparse.ArgumentParser(
        description="Pipeline d'ingestion Agentic RAG pour TdR"
    )
    parser.add_argument(
        "--chunks-file",
        type=Path,
        default=settings.CHUNKS_FILE,
        help=f"Chemin vers _all_chunks.json (défaut: {settings.CHUNKS_FILE})",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Réinitialise la collection ChromaDB avant indexation",
    )
    parser.add_argument(
        "--skip-metadata",
        action="store_true",
        help="Ne pas extraire les métadonnées via LLM (plus rapide)",
    )
    parser.add_argument(
        "--doc-id",
        type=str,
        default=None,
        help="Traiter uniquement ce document (par doc_id)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )

    args = parser.parse_args()

    setup_app_logging(log_format="text", level=args.log_level)

    run_ingestion(
        chunks_file=args.chunks_file,
        reset=args.reset,
        skip_metadata=args.skip_metadata,
        target_doc_id=args.doc_id,
    )


if __name__ == "__main__":
    main()