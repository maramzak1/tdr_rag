#!/usr/bin/env python3
"""
test_pipeline.py
----------------
Tests unitaires et d'intégration pour chaque étape du pipeline.
Lance avec : python test_pipeline.py
"""

import json
import sys
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

# Ajouter les modules au path
sys.path.insert(0, str(Path(__file__).parent / "ingestion"))
sys.path.insert(0, str(Path(__file__).parent / "chunking"))
sys.path.insert(0, str(Path(__file__).parent / "indexing"))

PASS = "✅"
FAIL = "❌"
WARN = "⚠️ "


def test_extraction():
    """Test : Extraction PDF (texte + OCR)."""
    print("\n" + "=" * 55)
    print("TEST 1 : EXTRACTION PDF")
    print("=" * 55)

    from pdf_extractor import extract_pdf, detect_language

    raw_dir = Path("data/raw")
    if not raw_dir.exists():
        print(f"{FAIL} data/raw introuvable — avez-vous extrait le 7z ?")
        return False

    pdfs = sorted(raw_dir.glob("*.pdf"))[:3] + sorted(raw_dir.glob("*.PDF"))[:1]
    all_ok = True

    for pdf_path in pdfs[:4]:
        result = extract_pdf(pdf_path)
        num_pages = result.get("num_pages", 0)
        lang = result.get("language", "?")
        ocr = result.get("ocr_used", False)
        has_text = any(len(p.get("text", "").strip()) > 50 for p in result.get("pages", []))

        status = PASS if has_text and num_pages > 0 else FAIL
        if not has_text:
            all_ok = False

        print(f"  {status} {pdf_path.name[:45]:45s} | {num_pages:3d}p | lang={lang:4s} | ocr={ocr}")

    return all_ok


def test_section_parser():
    """Test : Détection des titres de sections."""
    print("\n" + "=" * 55)
    print("TEST 2 : PARSING SECTIONS")
    print("=" * 55)

    from section_parser import _looks_like_heading, is_noise_line, parse_document
    from pdf_extractor import extract_pdf

    # ── Tests unitaires _looks_like_heading ──
    should_detect = [
        "1. Contexte et justification",
        "2.1 Objectifs spécifiques",
        "I. PRÉSENTATION DU PROJET",
        "CONTEXTE ET JUSTIFICATION",
        "Profils recherchés :",
        "Livrables",
        "8. NÉGOCIATION",
        "Intitulé du projet",
        "Compétences requises",
        "A. Contexte général",
        "III. OBJECTIFS DE LA MISSION",
        "ENSEIGNEMENTS",
    ]

    should_not_detect = [
        "Le projet vise à améliorer les conditions de vie",
        "Page 3",
        ".......................",
        "1",
        "—————————",
        "www.example.org",
        "a",
        "Tel : +33 1 23 45 67 89",
    ]

    print("  → Titres qui DOIVENT être détectés :")
    detect_ok = 0
    for line in should_detect:
        detected = _looks_like_heading(line)
        status = PASS if detected else FAIL
        print(f"    {status} {line[:55]}")
        if detected:
            detect_ok += 1

    print(f"  Détectés : {detect_ok}/{len(should_detect)}")

    print("\n  → Lignes qui NE DOIVENT PAS être détectées :")
    reject_ok = 0
    for line in should_not_detect:
        detected = _looks_like_heading(line)
        status = PASS if not detected else FAIL
        print(f"    {status} {line[:55]}")
        if not detected:
            reject_ok += 1

    print(f"  Rejetés correctement : {reject_ok}/{len(should_not_detect)}")

    # ── Test sur vrai TdR ──
    print("\n  → Test sur TdR réel :")
    raw_dir = Path("data/raw")
    test_files = [
        "20180528_TdR-Assistance-tech_Alternative-CareVF.PDF",
        "TDR Accompagnement ESCT DEC 2025.pdf",
    ]
    for fname in test_files:
        fpath = raw_dir / fname
        if not fpath.exists():
            continue
        extracted = extract_pdf(fpath)
        parsed = parse_document(extracted)
        n = parsed["total_sections"]
        status = PASS if n >= 5 else WARN
        print(f"    {status} {fname[:50]:50s} | {n} sections")

    precision = detect_ok / len(should_detect) * 100
    recall = reject_ok / len(should_not_detect) * 100
    return precision >= 70 and recall >= 70


def test_chunking():
    """Test : Chunking sémantique."""
    print("\n" + "=" * 55)
    print("TEST 3 : CHUNKING")
    print("=" * 55)

    from pdf_extractor import extract_pdf
    from section_parser import parse_document
    from chunk_documents import chunk_document, _approx_tokens, _is_noise_chunk, MAX_TOKENS

    pdf_path = Path("data/raw/2019-TdR-Evaluation-Programme-VSF_DGD.pdf")
    if not pdf_path.exists():
        print(f"  {WARN} Fichier de test manquant, test ignoré")
        return True

    extracted = extract_pdf(pdf_path)
    parsed = parse_document(extracted)
    meta = {
        "intitule": "Test", "domaine": "développement",
        "bailleur": "DGD", "pays": ["Mali"], "region": "Afrique subsaharienne",
        "profils": ["Expert senior"], "competences": ["évaluation"],
        "objectif": "Évaluation à mi-parcours", "livrables": ["Rapport final"],
        "langue_document": "fr", "duree": "3 mois", "budget": None,
    }

    chunks = chunk_document(parsed, meta)
    tokens = [c["token_estimate"] for c in chunks]

    all_ok = True

    # Vérifier que tous les chunks respectent MAX_TOKENS
    over_limit = [c for c in chunks if c["token_estimate"] > MAX_TOKENS * 1.2]
    status = PASS if not over_limit else WARN
    print(f"  {status} Chunks dans la limite ({MAX_TOKENS} tokens) : {len(chunks) - len(over_limit)}/{len(chunks)}")
    if over_limit:
        print(f"    {WARN} {len(over_limit)} chunks dépassent légèrement la limite")

    # Vérifier les métadonnées
    has_meta = all(c.get("domaine") and c.get("filename") for c in chunks)
    status = PASS if has_meta else FAIL
    print(f"  {status} Métadonnées présentes dans tous les chunks")
    if not has_meta:
        all_ok = False

    # Vérifier IDs uniques
    ids = [c["chunk_id"] for c in chunks]
    unique_ids = len(set(ids)) == len(ids)
    status = PASS if unique_ids else FAIL
    print(f"  {status} IDs de chunks uniques : {len(set(ids))}/{len(chunks)}")
    if not unique_ids:
        all_ok = False

    avg_tokens = sum(tokens) / len(tokens) if tokens else 0
    print(f"  {PASS} Stats : {len(chunks)} chunks | avg={avg_tokens:.0f} tokens | min={min(tokens)} | max={max(tokens)}")

    return all_ok


def test_noise_filter():
    """Test : Filtrage du bruit."""
    print("\n" + "=" * 55)
    print("TEST 4 : FILTRAGE BRUIT")
    print("=" * 55)

    from section_parser import is_noise_line

    noise_lines = [
        "Page 3",
        "....",
        "1",
        "",
        "  \n  ",
        "—————————————————",
        "|",
        "iv",
    ]

    content_lines = [
        "Le projet vise à renforcer les capacités institutionnelles",
        "1. Contexte et justification du projet",
        "Les livrables attendus sont les suivants :",
        "Expert senior avec 10 ans d'expérience en développement",
    ]

    noise_ok = sum(1 for l in noise_lines if is_noise_line(l))
    content_ok = sum(1 for l in content_lines if not is_noise_line(l))

    print(f"  {PASS if noise_ok == len(noise_lines) else FAIL} Bruit filtré : {noise_ok}/{len(noise_lines)}")
    print(f"  {PASS if content_ok == len(content_lines) else FAIL} Contenu conservé : {content_ok}/{len(content_lines)}")

    return noise_ok >= len(noise_lines) * 0.8 and content_ok == len(content_lines)


def test_qdrant_connection():
    """Test : Connexion Qdrant (optionnel)."""
    print("\n" + "=" * 55)
    print("TEST 5 : CONNEXION QDRANT (optionnel)")
    print("=" * 55)

    try:
        from qdrant_client import QdrantClient
        client = QdrantClient(host="localhost", port=6333, timeout=3, check_compatibility=False)
        collections = client.get_collections()
        print(f"  {PASS} Qdrant accessible | collections : {[c.name for c in collections.collections]}")
        return True
    except Exception as e:
        print(f"  {WARN} Qdrant non accessible (normal si pas lancé via Docker) : {e}")
        return None  # Pas un échec bloquant


if __name__ == "__main__":
    print("🧪 TESTS PIPELINE AGENTIC RAG TdR")
    print("=" * 55)

    results = {}
    results["extraction"] = test_extraction()
    results["section_parser"] = test_section_parser()
    results["chunking"] = test_chunking()
    results["noise_filter"] = test_noise_filter()
    results["qdrant"] = test_qdrant_connection()

    print("\n" + "=" * 55)
    print("RÉSUMÉ")
    print("=" * 55)
    for name, ok in results.items():
        if ok is None:
            status = WARN + " (optionnel)"
        elif ok:
            status = PASS
        else:
            status = FAIL
        print(f"  {status} {name}")

    blocking_failures = [k for k, v in results.items() if v is False]
    if blocking_failures:
        print(f"\n{FAIL} Échecs bloquants : {blocking_failures}")
        sys.exit(1)
    else:
        print(f"\n{PASS} Tous les tests critiques passent !")