"""
Extraction PDF avec OCR Tesseract et correction des mots coupés — v4.

Corrections v4 :
  - correct_text() : applique fix_hyphen_eol IMMÉDIATEMENT après OCR/extraction
  - extract_title() : cherche la ligne la plus descriptive (pas juste la première)
    en utilisant les patterns TITRE_RE + heuristiques de longueur
  - clean_ocr_text() : nettoie retours à la ligne excessifs ET lignes isolées courtes
  - _fix_hyphenated_words : renommé fix_hyphen_eol pour rester compatible avec v3,
    mais regex rendue plus agressive (4 types de césures)
"""

import os
import re
import json
import logging
from pathlib import Path
from typing import Optional

try:
    import fitz
    from PIL import Image
    import pytesseract
    _PDF_DEPS = True
except ImportError:
    _PDF_DEPS = False
    fitz = None  # type: ignore

try:
    from langdetect import detect, LangDetectException
    _LANGDETECT = True
except ImportError:
    _LANGDETECT = False

try:
    from .tdr_classifier import classify_document
except ImportError:
    try:
        from tdr_classifier import classify_document
    except ImportError:
        def classify_document(text: str, filename: str = "", *a, **kw) -> dict:  # type: ignore
            return {"is_tdr": True, "confidence": 0.5, "score": 5.0, "reason": "fallback"}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

TEXT_THRESHOLD = 80  # chars en dessous desquels une page est considérée scannée

# ─────────────────────────────────────────────────────────────
# CORRECTION DES MOTS COUPÉS — 4 types de césures (v4 : plus agressif)
# ─────────────────────────────────────────────────────────────

# Type 1 : tiret strict en fin de ligne
#   "comm-\nencer"  →  "commencer"
HYPHEN_EOL_STRICT = re.compile(
    r"([A-Za-zÀ-ÿ]{2,})-\n([A-Za-zÀ-ÿ]{2,})",
    re.UNICODE,
)

# Type 2 : tiret + espaces + saut de ligne
#   "comm- \n  encer"  →  "commencer"
HYPHEN_EOL_SPACED = re.compile(
    r"([A-Za-zÀ-ÿ]{2,})-[ \t]+\n[ \t]*([A-Za-zÀ-ÿ]{2,})",
    re.UNICODE,
)

# Type 3 : tiret + double saut de ligne (paragraphe cassé par l'OCR)
#   "RN5-\n\nRN19"  →  "RN5-RN19"  (route, pas de fusion)
#   "détail-\n\nlement"  →  "détaillement"
HYPHEN_DOUBLE_NL = re.compile(
    r"([A-Za-zÀ-ÿ]{2,})-\n\n([A-Za-zÀ-ÿ]{2,})",
    re.UNICODE,
)

# Type 4 : tiret + saut + whitespace + saut
#   "ac-\n  \ncompagner"  →  "accompagner"
HYPHEN_WHITESPACE_NL = re.compile(
    r"([A-Za-zÀ-ÿ]{2,})-\n[ \t]*\n([A-Za-zÀ-ÿ]{2,})",
    re.UNICODE,
)

# Type 7 — NOUVEAU : token alphanumérique CODE + tiret + saut de ligne
#   "RN5-\nRN19"  →  "RN5-RN19"   (code route : chiffres)
#   "VSF-\nTERMES"  →  "VSF-TERMES" (acronyme : tout majuscules)
#   NE matche PAS les mots normaux ("com-\nprend" reste pour STRICT/SPACED)
HYPHEN_ALPHANUM = re.compile(
    # Au moins un des deux fragments doit contenir un chiffre OU être tout en majuscules
    r"([A-Z0-9]{2,})-\s*\n\s*([A-Z0-9]{2,})"
    r"|"
    r"([A-Za-zÀ-ÿ0-9]{2,}\d[A-Za-zÀ-ÿ0-9]*)-\s*\n\s*([A-Za-zÀ-ÿ0-9]{2,})"
    r"|"
    r"([A-Za-zÀ-ÿ0-9]{2,})-\s*\n\s*([A-Za-zÀ-ÿ0-9]{2,}\d[A-Za-zÀ-ÿ0-9]*)",
    re.UNICODE,
)

# Type 5 : lettre minuscule collée après saut de ligne (sans tiret)
#   "situa\ntion"  →  "situation"  (utilisé seulement si fragment court < 4 chars)
LETTER_AFTER_NEWLINE = re.compile(
    r"\b([A-Za-zÀ-ÿ]{1,3})\n([a-zà-ÿ]{2,})\b",
    re.UNICODE,
)

# Type 6 : double espace intra-mot artefact OCR  "comm  encer" → "commencer"
DOUBLE_SPACE_SHORT = re.compile(
    r"\b([A-Za-zÀ-ÿ]{1,4})  ([a-zà-ÿ]{2,})\b",
    re.UNICODE,
)

# Mots composés légitimes (préservés)
COMPOSED_WORDS: set[str] = {
    "sous-traitant", "sous-traitance", "sous-traiter", "sous-secteur",
    "sous-région", "sous-composante", "sous-programme", "sous-projet",
    "co-responsable", "co-financement", "co-partenariat", "co-porteur",
    "co-implémentation", "co-gestion", "co-animateur",
    "pré-évaluation", "post-évaluation", "ré-évaluation", "mi-parcours",
    "anti-corruption", "non-respect", "non-gouvernemental", "non-profit",
    "semi-structuré", "semi-directif", "auto-évaluation", "auto-suffisance",
    "socio-économique", "socio-culturel", "agro-pastoral", "agro-alimentaire",
    "hydro-agricole", "hydro-géologique", "chef-lieu", "vis-à-vis",
    "capacity-building", "decision-making", "gender-sensitive",
    "result-based", "outcome-based",
}

ALWAYS_COMPOSED_PREFIXES: set[str] = {
    "non", "anti", "semi", "auto", "co", "pré", "post", "ré",
    "sous", "sur", "inter", "intra", "extra", "trans", "multi",
}

NOISE_PATTERNS = [
    re.compile(r"^[_\-=\.\*\|•·▪◦\s]{3,}$"),
    re.compile(r"^\d+\s*$"),
    re.compile(r"^[Pp]age\s*\d+"),
    re.compile(r"^\s*[\|\.]\s*$"),
]

# Pattern pour trouver le titre le plus descriptif dans l'en-tête
_TITLE_SEARCH_RE = re.compile(
    r"(?:objet|betreff|sujet|intitul[eé]|re\s*:|r[eé]f[eé]rence\s*:?)\s*:?\s*\n?([^\n]{15,200})",
    re.IGNORECASE,
)

# ─────────────────────────────────────────────────────────────
# FONCTIONS DE CORRECTION
# ─────────────────────────────────────────────────────────────

def _is_likely_compound(left: str, right: str) -> bool:
    full = f"{left}-{right}".lower()
    if full in COMPOSED_WORDS:
        return True
    if left.lower() in ALWAYS_COMPOSED_PREFIXES:
        return True
    return False


def fix_hyphen_eol(text: str) -> tuple[str, int]:
    corrections = 0
    # RÈGLES AGRESSIVES DEMANDÉES
    patterns = [
        r'(\w{2,})-\s*\n\s*(\w{2,})',      # RN5-\nRN19, VSF-\nTERMES
        r'(\w{2,})-\n\n(\w{2,})',
        r'(\w{2,})-\s+\n\s*(\w{2,})',
    ]
    for pat in patterns:
        def _repl(m):
            nonlocal corrections
            left, right = m.group(1), m.group(2)
            # Préserve les mots composés légitimes
            if f"{left}-{right}".lower() in COMPOSED_WORDS or left.lower() in ALWAYS_COMPOSED_PREFIXES:
                return f"{left}-{right}"
            # Pour les codes alphanum (RN5-RN19) → garde le tiret
            if re.search(r'\d', left) or re.search(r'\d', right):
                corrections += 1
                return f"{left}-{right}"
            # Sinon fusionne
            corrections += 1
            return f"{left}{right}"
        text = re.sub(pat, _repl, text, flags=re.UNICODE)
    return text, corrections

    def _replace_alphanum(m: re.Match) -> str:
        """Type 7 : tokens alphanumériques (codes, acronymes) — toujours préserver le tiret."""
        nonlocal corrections
        corrections += 1
        # Récupérer les deux groupes non-None (3 alternatives de 2 groupes chacune)
        groups = [g for g in m.groups() if g is not None]
        left, right = groups[0], groups[1]
        return f"{left}-{right}"

    # Type 7 en PREMIER : tokens alphanumériques ("RN5-\nRN19", "VSF-\nTERMES")
    text = HYPHEN_ALPHANUM.sub(_replace_alphanum, text)
    text = HYPHEN_WHITESPACE_NL.sub(_replace, text)
    text = HYPHEN_DOUBLE_NL.sub(_replace, text)
    text = HYPHEN_EOL_SPACED.sub(_replace, text)
    text = HYPHEN_EOL_STRICT.sub(_replace, text)
    return text, corrections


def fix_letter_after_newline(text: str) -> tuple[str, int]:
    """
    Type 5 : fragment court (≤ 3 chars) + saut + minuscule → espace.
    Plus conservateur que v3 : on met un espace, pas de concaténation directe.
    """
    corrections = 0

    def _replace(m: re.Match) -> str:
        nonlocal corrections
        corrections += 1
        return f"{m.group(1)} {m.group(2)}"

    text = LETTER_AFTER_NEWLINE.sub(_replace, text)
    return text, corrections


def fix_double_space(text: str) -> tuple[str, int]:
    """Type 6 : double espace entre deux fragments courts (artefact OCR)."""
    corrections = 0

    def _replace(m: re.Match) -> str:
        nonlocal corrections
        corrections += 1
        return f"{m.group(1)}{m.group(2)}"

    text = DOUBLE_SPACE_SHORT.sub(_replace, text)
    return text, corrections


def clean_noise(text: str) -> str:
    """Supprime les lignes de bruit (séparateurs, numéros de page seuls)."""
    lines = text.splitlines()
    cleaned = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            cleaned.append("")
            continue
        if any(p.match(stripped) for p in NOISE_PATTERNS):
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def clean_ocr_text(text: str) -> str:
    """
    Nettoie les retours à la ligne excessifs et les lignes isolées très courtes.

    Améliorations v4 :
      - Fusion des sauts de ligne triples+ en double saut (paragraphes)
      - Suppression des lignes isolées ≤ 2 chars (artefacts OCR)
      - Normalisation des espaces multiples
    """
    # 1. Normaliser les fins de ligne Windows
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # 2. Supprimer les lignes isolées très courtes (artefacts OCR : "l", "I", "|")
    lines = text.splitlines()
    cleaned_lines = []
    for i, line in enumerate(lines):
        stripped = line.strip()
        # Garder les lignes vides (structure de paragraphe)
        if not stripped:
            cleaned_lines.append("")
            continue
        # Supprimer les lignes-artefact de 1-2 chars sauf si ce sont des nombres
        if len(stripped) <= 2 and not stripped.isdigit():
            continue
        cleaned_lines.append(line)
    text = "\n".join(cleaned_lines)
    # 3. Fusionner les sauts triples+ en double saut
    text = re.sub(r"\n{3,}", "\n\n", text)
    # 4. Espaces multiples sur une même ligne
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def correct_text(text: str) -> tuple[str, dict]:
    """
    Applique TOUTES les corrections dans l'ordre, retourne stats.

    ORDRE CRITIQUE :
      1. fix_hyphen_eol        (le plus impactant, doit être PREMIER)
      2. fix_letter_after_newline
      3. fix_double_space
      4. clean_ocr_text
      5. clean_noise
    """
    # CRITIQUE v4 : appliquer fix_hyphen_eol EN PREMIER, avant tout nettoyage
    text, c1 = fix_hyphen_eol(text)
    text, c2 = fix_letter_after_newline(text)
    text, c3 = fix_double_space(text)
    text      = clean_ocr_text(text)
    text      = clean_noise(text)
    return text, {
        "hyphen_eol":     c1,
        "letter_newline": c2,
        "double_space":   c3,
        "total":          c1 + c2 + c3,
    }


# ─────────────────────────────────────────────────────────────
# EXTRACTION DU TITRE
# ─────────────────────────────────────────────────────────────

def extract_title(pages: list[dict], filename: str = "") -> str:
    """
    Extrait le titre le plus descriptif du document.

    Stratégie v4 (priorités) :
      1. Pattern "Objet:", "Betreff:", "Sujet:", "Intitulé:" dans les 2 premières pages.
      2. Ligne la plus longue parmi les 10 premières lignes non-vides (heuristique).
      3. Fallback : nom du fichier normalisé.

    On évite de prendre la première ligne, qui est souvent un en-tête générique
    (nom de l'organisation, date, numéro de référence…).
    """
    # Texte des 2 premières pages
    header_text = ""
    for p in pages[:2]:
        header_text += p.get("text", "") + "\n"

    # Stratégie 1 : Pattern "Objet:" etc.
    m = _TITLE_SEARCH_RE.search(header_text)
    if m:
        candidate = re.sub(r"\s+", " ", m.group(1).strip())
        if 15 <= len(candidate) <= 200:
            return candidate[:150]

    # Stratégie 2 : ligne la plus descriptive parmi les 10 premières non-vides
    lines = [l.strip() for l in header_text.splitlines() if l.strip()]
    # Filtrer les lignes qui ressemblent à des numéros, dates, ou codes
    candidates = [
        l for l in lines[:20]
        if (
            len(l) >= 20
            and not re.match(r"^[\d\s\-/\.]+$", l)
            and not re.match(r"^\d{2}[\./-]\d{2}[\./-]\d{4}", l)
            and not re.match(r"^(page|ref|n°|bp|tel|email|www)", l, re.IGNORECASE)
        )
    ]
    if candidates:
        # Choisir la ligne la plus longue (souvent la plus descriptive)
        best = max(candidates, key=len)
        return best[:150]

    # Stratégie 3 : nom de fichier normalisé
    return (
        Path(filename).stem
        .replace("_", " ")
        .replace("-", " ")
        .strip()
    )


# ─────────────────────────────────────────────────────────────
# DÉTECTION DE LANGUE
# ─────────────────────────────────────────────────────────────

def detect_language(text: str) -> str:
    """Détecte la langue du texte. Retourne 'fr', 'en', 'de', 'ar' ou 'other'."""
    if not _LANGDETECT:
        return "unknown"
    try:
        sample = text.strip()
        if len(sample) < 50:
            return "unknown"
        lang = detect(sample[:3000])
        return lang if lang in ("fr", "en", "de", "ar") else "other"
    except Exception:
        return "unknown"


# ─────────────────────────────────────────────────────────────
# EXTRACTION PDF
# ─────────────────────────────────────────────────────────────

def is_page_scanned(page: "fitz.Page") -> bool:  # type: ignore[name-defined]
    return len(page.get_text("text").strip()) < TEXT_THRESHOLD


def ocr_page(page: "fitz.Page", dpi: int = 300) -> str:  # type: ignore[name-defined]
    """OCR d'une page via Tesseract. Multilingue : FR + EN + DE."""
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    config = "--oem 3 --psm 6"
    try:
        return pytesseract.image_to_string(img, lang="fra+eng+deu", config=config)
    except Exception:
        return pytesseract.image_to_string(img, lang="fra+eng", config=config)


def extract_pdf(
    pdf_path: "Path | str",
    ocr_fallback: bool = True,
) -> dict:
    """
    Extrait le texte d'un PDF page par page.

    Les corrections (césures, bruit OCR) sont appliquées immédiatement
    après l'extraction de chaque page, AVANT tout autre traitement.
    """
    if not _PDF_DEPS:
        return {
            "filename": Path(pdf_path).name,
            "error":    "Dépendances PDF manquantes (fitz, PIL, pytesseract)",
            "is_tdr":   False,
        }

    pdf_path = Path(pdf_path)
    result: dict = {
        "filename":             pdf_path.name,
        "path":                 str(pdf_path),
        "num_pages":            0,
        "language":             "unknown",
        "ocr_used":             False,
        "is_tdr":               None,
        "tdr_classification":   {},
        "pages":                [],
        "corrections_applied":  {},
        "title":                "",
    }

    try:
        try:
            doc = fitz.open(str(pdf_path))
        except Exception as open_err:
            logger.warning(f"[SKIP] PDF illisible {pdf_path.name}: {open_err}")
            result["error"]  = f"PDF illisible: {open_err}"
            result["is_tdr"] = False
            result["tdr_classification"] = {
                "is_tdr": False, "confidence": 0.99,
                "score": -99.0, "reason": "Fichier PDF corrompu ou invalide",
            }
            return result

        result["num_pages"] = doc.page_count
        all_text:          list[str] = []
        total_corrections: dict      = {
            "hyphen_eol": 0, "letter_newline": 0, "double_space": 0, "total": 0,
        }

        for page_num in range(doc.page_count):
            page = doc[page_num]

            if is_page_scanned(page):
                if ocr_fallback:
                    raw_text = ocr_page(page)
                    result["ocr_used"] = True
                else:
                    raw_text = ""
            else:
                raw_text = page.get_text("text")

            # CRITIQUE v4 : correct_text() applique fix_hyphen_eol EN PREMIER
            corrected, stats = correct_text(raw_text)

            for k in total_corrections:
                total_corrections[k] += stats.get(k, 0)

            result["pages"].append({
                "page_num":    page_num + 1,
                "text":        corrected,
                "ocr":         result["ocr_used"],
                "corrections": stats,
            })
            all_text.append(corrected)

        doc.close()
        result["corrections_applied"] = total_corrections

        # Extraction du titre AVANT la classification
        result["title"] = extract_title(result["pages"], pdf_path.name)

        full_text        = "\n".join(all_text)
        result["language"] = detect_language(full_text)

        classification           = classify_document(full_text, pdf_path.name)
        result["is_tdr"]         = classification["is_tdr"]
        result["tdr_classification"] = classification

        tag = "[TdR]   " if classification["is_tdr"] else "[non-TdR]"
        logger.info(
            f"{tag} score={classification['score']:5.1f} "
            f"conf={classification['confidence']:.2f} "
            f"corrections={total_corrections['total']} "
            f"| {pdf_path.name}"
        )

    except Exception as e:
        logger.error(f"Erreur {pdf_path.name}: {e}", exc_info=True)
        result["error"]  = str(e)
        result["is_tdr"] = False

    return result


# ─────────────────────────────────────────────────────────────
# BATCH
# ─────────────────────────────────────────────────────────────

def batch_extract(
    input_dir:  "Path | str",
    output_dir: "Path | str",
    force:      bool = False,
    use_llm_classifier: bool = False,
) -> dict:
    """Extrait tous les PDFs d'un répertoire et sauvegarde les JSONs."""
    input_dir  = Path(input_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    pdfs = sorted(f for f in input_dir.iterdir() if f.suffix.lower() == ".pdf")
    logger.info(f"Traitement de {len(pdfs)} PDFs depuis {input_dir}")

    results:       list[dict] = []
    tdr_files:     list[dict] = []
    non_tdr_files: list[dict] = []
    errors:        list[str]  = []

    for i, pdf_path in enumerate(pdfs, 1):
        out_path = output_dir / f"{pdf_path.stem}.json"

        if out_path.exists() and not force:
            logger.info(f"[{i}/{len(pdfs)}] Déjà extrait : {pdf_path.name}")
            with open(out_path, encoding="utf-8") as f:
                result = json.load(f)
        else:
            logger.info(f"[{i}/{len(pdfs)}] Extraction : {pdf_path.name}")
            result = extract_pdf(pdf_path)
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

        results.append(result)

        if result.get("error"):
            errors.append(result["filename"])
        elif result.get("is_tdr"):
            tdr_files.append({
                "name":       result["filename"],
                "confidence": result["tdr_classification"].get("confidence"),
                "score":      result["tdr_classification"].get("score"),
                "language":   result.get("language"),
                "title":      result.get("title", ""),
            })
        else:
            non_tdr_files.append({
                "name":   result["filename"],
                "reason": result["tdr_classification"].get("reason", ""),
            })

    total_corrections = sum(
        r.get("corrections_applied", {}).get("total", 0) for r in results
    )

    summary = {
        "total":             len(pdfs),
        "tdr_count":         len(tdr_files),
        "non_tdr_count":     len(non_tdr_files),
        "error_count":       len(errors),
        "tdr_files":         tdr_files,
        "non_tdr_files":     non_tdr_files,
        "errors":            errors,
        "ocr_used_count":    sum(1 for r in results if r.get("ocr_used")),
        "total_corrections": total_corrections,
    }

    with open(output_dir / "_classification_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    logger.info("=" * 60)
    logger.info(
        f"RÉSUMÉ : {summary['tdr_count']} TdR | "
        f"{summary['non_tdr_count']} Non-TdR | "
        f"{summary['error_count']} erreurs | "
        f"{total_corrections} mots-coupés corrigés"
    )
    logger.info("=" * 60)
    return summary


# ─────────────────────────────────────────────────────────────
# TESTS UNITAIRES
# ─────────────────────────────────────────────────────────────

def _run_tests() -> None:
    """Tests rapides : python pdf_extractor.py --test"""

    # T1 : césure type 1 (strict)
    t1, c1 = fix_hyphen_eol("La mission com-\nprend la réalisation d'un audit.")
    assert "com-\n" not in t1,  f"T1 FAIL: {t1!r}"
    assert c1 >= 1,             f"T1 FAIL: aucune correction comptée"

    # T2 : mot composé préservé
    t2, _ = fix_hyphen_eol("un accord de sous-\ntraitance a été signé.")
    assert "sous-traitance" in t2, f"T2 FAIL: {t2!r}"

    # T3 : césure double saut de ligne (type 3)
    t3, c3 = fix_hyphen_eol("détail-\n\nlement de la méthode.")
    assert "détail-\n\n" not in t3, f"T3 FAIL: {t3!r}"
    assert c3 >= 1,                 f"T3 FAIL: aucune correction"

    # T4 : extract_title — doit trouver la ligne "Objet:" et non la première ligne
    pages_mock = [
        {
            "text": (
                "Consulting, Sécurité routière\n"
                "09.04.2021\n"
                "Betreff: Construction du corridor routier sud (RN1-RN5-RN19)\n"
                "Autre ligne."
            )
        }
    ]
    title = extract_title(pages_mock, "test.pdf")
    assert "corridor" in title.lower() or "construction" in title.lower(), \
        f"T4 FAIL: titre incorrect → {title!r}"

    # T5 : clean_ocr_text — suppression retours excessifs et artefacts 1 char
    raw = "Bonjour\n\n\n\nMonde\nl\nTest valide."
    cleaned = clean_ocr_text(raw)
    assert "\n\n\n" not in cleaned,  f"T5a FAIL: {cleaned!r}"
    # La ligne "l" (artefact) doit être supprimée
    assert "\nl\n" not in cleaned,   f"T5b FAIL: {cleaned!r}"

    print("Tous les tests passent.")


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        _run_tests()
    else:
        input_dir  = sys.argv[1] if len(sys.argv) > 1 else "data/raw"
        output_dir = sys.argv[2] if len(sys.argv) > 2 else "data/extracted"
        force      = "--force" in sys.argv
        batch_extract(input_dir, output_dir, force=force)