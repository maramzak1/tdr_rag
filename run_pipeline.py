#!/usr/bin/env python3
"""
Orchestrateur pipeline Agentic RAG TdR — sans LLM, règles uniquement.
Version corrigée v3 — import batch_chunk + cohérence complète
"""

import argparse
import logging
import sys
import time
from pathlib import Path

# ─────────────────────────────────────────────────────────────
# UTF-8 WINDOWS
# ─────────────────────────────────────────────────────────────
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

# ─────────────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("pipeline.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# CHEMINS — CRÉATION AUTOMATIQUE DES DOSSIERS
# ─────────────────────────────────────────────────────────────
BASE_DIR      = Path(__file__).parent.resolve()
RAW_DIR       = BASE_DIR / "data/raw"
EXTRACTED_DIR = BASE_DIR / "data/extracted"
PARSED_DIR    = BASE_DIR / "data/parsed"
METADATA_DIR  = BASE_DIR / "data/metadata"
CHUNKS_DIR    = BASE_DIR / "data/chunks"

# CRÉER LES DOSSIERS SI INEXISTANTS
for d in [RAW_DIR, EXTRACTED_DIR, PARSED_DIR, METADATA_DIR, CHUNKS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# ─────────────────────────────────────────────────────────────
# SYS.PATH — UNE SEULE FOIS AU DÉBUT
# ─────────────────────────────────────────────────────────────
sys.path.insert(0, str(BASE_DIR / "ingestion"))
sys.path.insert(0, str(BASE_DIR / "chunking"))
sys.path.insert(0, str(BASE_DIR / "indexing"))


def _banner(title: str):
    logger.info("=" * 60)
    logger.info(title)
    logger.info("=" * 60)


# ─────────────────────────────────────────────────────────────
# ÉTAPE 1 — EXTRACTION + CLASSIFICATION
# ─────────────────────────────────────────────────────────────
def step_extract(force: bool = False) -> dict:
    _banner("ETAPE 1 : EXTRACTION + CLASSIFICATION (règles)")
    from ingestion.pdf_extractor import batch_extract

    if not any(RAW_DIR.glob("*.pdf")):
        logger.warning(f"Aucun PDF dans {RAW_DIR}")
        return {"tdr_count": 0, "non_tdr_count": 0, "total_corrections": 0}

    summary = batch_extract(RAW_DIR, EXTRACTED_DIR, force=force)
    
    if summary.get("error_count", 0) > 0:
        logger.error(f"{summary['error_count']} PDFs en échec lors de l'extraction")
    
    logger.info(
        f"[OK] {summary['tdr_count']} TdR | "
        f"{summary['non_tdr_count']} Non-TdR | "
        f"{summary['total_corrections']} mots corrigés"
    )
    return summary


# ─────────────────────────────────────────────────────────────
# ÉTAPE 2 — PARSING STRUCTUREL
# ─────────────────────────────────────────────────────────────
def step_parse(force: bool = False) -> dict:
    _banner("ETAPE 2 : PARSING STRUCTUREL")
    from ingestion.section_parser import batch_parse

    extracted_files = list(EXTRACTED_DIR.glob("*.json"))
    if not extracted_files:
        logger.warning("Aucun fichier extrait trouvé — skip parse")
        return {"parsed_tdr": 0, "skipped_non_tdr": 0}

    summary = batch_parse(EXTRACTED_DIR, PARSED_DIR, force=force, skip_non_tdr=True)
    logger.info(f"[OK] {summary['parsed_tdr']} documents parsés")
    return summary


# ─────────────────────────────────────────────────────────────
# ÉTAPE 3 — MÉTADONNÉES (règles, sans LLM)
# ─────────────────────────────────────────────────────────────
def step_metadata(force: bool = False) -> dict:
    _banner("ETAPE 3 : METADONNEES (règles)")
    from ingestion.metadata_extractor import batch_extract_metadata

    parsed_files = list(PARSED_DIR.glob("*.json"))
    if not parsed_files:
        logger.warning("Aucun fichier parsé trouvé — skip metadata")
        return {"metadata_count": 0}

    batch_extract_metadata(PARSED_DIR, METADATA_DIR, use_ollama=False, force=force)
    metadata_count = len(list(METADATA_DIR.glob("*.json")))
    logger.info(f"[OK] {metadata_count} métadonnées extraites")
    return {"metadata_count": metadata_count}


# ─────────────────────────────────────────────────────────────
# ÉTAPE 4 — CHUNKING
# ─────────────────────────────────────────────────────────────
def step_chunk(force: bool = False) -> dict:
    _banner("ETAPE 4 : CHUNKING")
    # ✅ FIX: importer batch_chunk au lieu de smart_chunk
    from chunking.chunk_documents import batch_chunk

    parsed_files = list(PARSED_DIR.glob("*.json"))
    if not parsed_files:
        logger.warning("Aucun fichier parsé trouvé — skip chunk")
        return {"total_chunks": 0, "avg_chunk_length": 0}

    summary = batch_chunk(PARSED_DIR, METADATA_DIR, CHUNKS_DIR, force=force)
    logger.info(
        f"[OK] {summary['total_chunks']} chunks "
        f"(moy. {summary['avg_chunk_length']:.0f} chars)"
    )
    return summary


# ─────────────────────────────────────────────────────────────
# ÉTAPE 5 — INDEXATION QDRANT
# ─────────────────────────────────────────────────────────────
def step_index(recreate: bool = False) -> dict:
    _banner("ETAPE 5 : INDEXATION QDRANT")
    from indexing.indexer import embed_and_index

    chunks_path = CHUNKS_DIR / "_all_chunks.json"
    if not chunks_path.exists():
        logger.error(f"Fichier de chunks introuvable : {chunks_path}")
        return {"indexed": 0, "error": "chunks_file_missing"}

    # Vérifier connexion Qdrant avant d'indexer
    try:
        from qdrant_client import QdrantClient
        client = QdrantClient(host="127.0.0.1", port=6333, timeout=5)
        client.get_collections()
        logger.info("✅ Connexion Qdrant OK")
    except Exception as e:
        logger.error(f"Qdrant inaccessible : {e}")
        return {"indexed": 0, "error": "qdrant_unreachable"}

    # PORT COHÉRENT : 6333 (standard Qdrant)
    embed_and_index(chunks_path, recreate=recreate, host="127.0.0.1", port=6333)
    
    chunks_count = len(list(CHUNKS_DIR.glob("chunk_*.json")))  # ✅ FIX: glob pattern
    logger.info(f"[OK] Indexation terminée ({chunks_count} fichiers de chunks)")
    return {"indexed": chunks_count}


# ─────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(
        description="Pipeline TdR RAG — sans LLM, règles uniquement"
    )
    parser.add_argument(
        "--steps",
        nargs="+",
        choices=["extract", "parse", "metadata", "chunk", "index"],
        default=["extract", "parse", "metadata", "chunk", "index"],
        help="Étapes à exécuter (défaut : toutes)",
    )
    parser.add_argument("--force",    action="store_true", help="Retraite tous les fichiers")
    parser.add_argument("--recreate", action="store_true", help="Recrée l'index Qdrant")
    parser.add_argument("--stop-on-error", action="store_true", help="Arrêt au premier échec")
    args = parser.parse_args()

    t0 = time.time()
    logger.info(f"Démarrage du pipeline — étapes : {args.steps}")
    _banner(f"FORCE={args.force} | RECREATE={args.recreate} | STOP_ON_ERROR={args.stop_on_error}")

    results = {}
    errors = []

    steps_map = {
        "extract":  lambda: step_extract(force=args.force),
        "parse":    lambda: step_parse(force=args.force),
        "metadata": lambda: step_metadata(force=args.force),
        "chunk":    lambda: step_chunk(force=args.force),
        "index":    lambda: step_index(recreate=args.recreate),
    }

    for step_name in args.steps:
        try:
            result = steps_map[step_name]()
            results[step_name] = result
            if result.get("error"):
                errors.append(f"{step_name}: {result['error']}")
                if args.stop_on_error:
                    logger.error(f"Arrêt sur erreur à l'étape {step_name}")
                    break
        except Exception as e:
            logger.error(f"Échec étape {step_name}: {e}", exc_info=True)
            errors.append(f"{step_name}: {str(e)}")
            if args.stop_on_error:
                break

    elapsed = time.time() - t0
    
    # ─────────────────────────────────────────────────────────────
    # RÉSUMÉ FINAL
    # ─────────────────────────────────────────────────────────────
    _banner("RÉSUMÉ DU PIPELINE")
    logger.info(f"⏱️  Temps total : {elapsed:.1f}s")
    logger.info(f"📊 Étapes exécutées : {len(results)}/{len(args.steps)}")
    
    if errors:
        logger.warning(f"⚠️  Erreurs : {len(errors)}")
        for err in errors:
            logger.warning(f"  → {err}")
    else:
        logger.info("✅ Aucune erreur")
    
    # Stats clés
    logger.info("\n📈 STATISTIQUES:")
    if "extract" in results:
        logger.info(f"  TdR extraits : {results['extract'].get('tdr_count', 0)}")
    if "parse" in results:
        logger.info(f"  Documents parsés : {results['parse'].get('parsed_tdr', 0)}")
    if "metadata" in results:
        logger.info(f"  Métadonnées créées : {results['metadata'].get('metadata_count', 0)}")
    if "chunk" in results:
        logger.info(f"  Chunks créés : {results['chunk'].get('total_chunks', 0)}")
    if "index" in results and not results['index'].get("error"):
        logger.info(f"  Chunks indexés : {results['index'].get('indexed', 0)}")
    
    _banner(f"[FIN] Pipeline terminé en {elapsed:.1f}s")
    
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())