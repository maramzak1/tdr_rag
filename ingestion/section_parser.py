"""
Parsing structurel des TdR — règles strictes.

Objectifs :
- éviter faux titres : fragments, téléphones, abréviations, phrases
- détecter vrais titres : numérotation hiérarchique, titres courts, mots-clés TdR
- produire level + page_start + page_end
"""

import json
import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# CÉSURES
# ─────────────────────────────────────────────────────────────

_HYPH_ANY = re.compile(r"([A-Za-zÀ-ÿ0-9]{1,})-\s*\n\s*([A-Za-zÀ-ÿ0-9]{1,})", re.UNICODE)

_COMPOUND_PREFIXES = {
    "non", "anti", "semi", "auto", "co", "pré", "post", "ré",
    "sous", "sur", "inter", "intra", "extra", "trans", "multi",
}
ACRONYM_ONLY_RE = re.compile(r"^[A-Z]{2,10}$")
TABLE_TOTAL_RE = re.compile(r"^(TOTAL|SOUS[-\s]?TOTAL|MONTANT)$", re.I)

BAD_SINGLE_WORD_HEADINGS = {
    "mission",
    "durée",
    "budget",
    "total",
    "profil",
    "contexte",
}

FOOTNOTE_LIKE_RE = re.compile(
    r"^\d+\s+(menée|men[ée]e|réalisée|realisee|conduite|appuyée|appuyee)\s+par\b",
    re.I,
)


def _fix_hyphenated_words(text: str) -> str:
    def repl(m: re.Match) -> str:
        left, right = m.group(1), m.group(2)
        full = f"{left}-{right}".lower()

        # Codes/acronymes : RN5-RN19, VSF-B, F-B
        if (
            len(left) <= 3
            or len(right) <= 3
            or re.search(r"\d", left)
            or re.search(r"\d", right)
            or left.isupper()
            or right.isupper()
        ):
            return f"{left}-{right}"

        if left.lower() in _COMPOUND_PREFIXES:
            return f"{left}-{right}"

        return f"{left}{right}"

    return _HYPH_ANY.sub(repl, text)


# ─────────────────────────────────────────────────────────────
# PATTERNS
# ─────────────────────────────────────────────────────────────

NUMBERED = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(.+)", re.UNICODE)
HIER_NUMBERED = re.compile(r"^\d+(?:\.\d+)*\.?\s+[A-ZÀ-Ÿ]", re.UNICODE)
ROMAN = re.compile(r"^(?:[IVXLCDM]{1,6})\.?\s+[A-ZÀ-Ÿ]", re.I)
ALLCAPS = re.compile(r"^[A-ZÀÂÄÉÈÊËÎÏÔÙÛÜÇ0-9\s\-/()'’]{3,100}$", re.UNICODE)
BOLD_OCR = re.compile(r"^\*{1,2}(.+?)\*{1,2}\s*$")
COLON_TITLE = re.compile(r"^(.{5,80})\s*:\s*$")

_TOC_PATTERN = re.compile(r"\.{4,}\s*\d{1,3}$|_{4,}\s*\d{1,3}$|\s{5,}\d{1,3}\s*$")
_PHONE_PATTERN = re.compile(r"(?:\+\d{1,3}[\s\-]?)?\(?\d{1,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{2,4}[\s\-]?\d{0,4}")
_EMAIL_PATTERN = re.compile(r"[\w.\-]+@[\w.\-]+\.\w{2,}", re.I)
_ADDRESS_PATTERN = re.compile(
    r"\b(?:B\.?P\.?\s*\d|boîte\s+postale|rue\s+|avenue\s+|boulevard\s+|"
    r"quartier\s+|lot\s+\d|cedex\b|adresse|téléphone|telephone|tel\.?)",
    re.I,
)

_UNBALANCED_CLOSING_PAREN = re.compile(r"^[^()]*\)")
_SINGLE_LETTER_ENUM = re.compile(r"^[A-Z]\.\s+")
_LOWER_ALPHA_ENUM = re.compile(r"^[a-z]\)\s+")

_VERB_PHRASE_RE = re.compile(
    r"\b("
    r"est|sont|sera|seront|était|étaient|aura|auront|"
    r"doit|doivent|devra|devront|peut|peuvent|pourra|pourront|"
    r"va|vont|vise|visent|permet|permettent|comprend|comprennent|"
    r"organisera|organiseront|remis|remise|conduit|conduira|"
    r"inclut|incluent|dispose|disposent|représente|représentent|"
    r"assure|assurent|constitue|constituent|sera remis"
    r")\b",
    re.I,
)


KEYWORDS_SECTIONS = {
    # FR
    "termes de référence", "contexte", "justification", "objectifs",
    "objectif général", "objectif spécifique", "résultats attendus",
    "résultats", "livrables", "méthodologie", "approche méthodologique",
    "durée", "calendrier", "budget", "financement", "profil",
    "profil du consultant", "compétences", "expertise", "expérience requise",
    "qualifications requises", "qualification", "qualifications", "mission",
    "tâches", "activités", "évaluation", "supervision", "critères",
    "sélection", "critères de sélection", "présentation", "description",
    "périmètre", "zone d'intervention", "présentation du projet",
    "description du projet", "mandat", "prestations", "documents à fournir",
    "dossier de candidature", "soumission", "modalités de soumission",
    "conditions de participation", "introduction", "cadre de la mission",
    "cadre institutionnel", "partenaires", "bénéficiaires",
    "livrables attendus", "plan de travail", "chronogramme",
    "annexe", "annexes", "modalités", "offre technique", "offre financière",

    # EN
    "terms of reference", "background", "scope", "deliverables",
    "methodology", "timeline", "qualifications", "requirements",
    "selection", "criteria", "introduction", "context", "objectives",
    "key tasks", "key activities", "reporting", "coordination",
    "expected outputs", "duration", "payment", "submission",
    "evaluation criteria", "team composition", "staffing",

    # DE
    "hintergrund", "ziele", "aufgaben", "lieferungen", "qualifikationen",
    "methodik", "zeitplan", "budget", "einleitung", "kontext",
    "anforderungen", "bewerbung", "auswahl",
}

ABBREV_TABLE_LINES = {
    "objectif spécifique",
    "objectif global",
    "résultat attendu",
    "résultats attendus",
    "cadre logique",
    "termes de référence",
}


NOISE_PATTERNS = [
    re.compile(r"^[_\-=\.\*\|•·▪◦\s]{3,}$"),
    re.compile(r"^\d+\s*$"),
    re.compile(r"^[Pp]age\s*\d+"),
    re.compile(r"^\s*[\|\.]\s*$"),
    re.compile(r"^[\d\s\.\-,/]{1,12}$"),
]


# ─────────────────────────────────────────────────────────────
# OUTILS
# ─────────────────────────────────────────────────────────────

def _word_count(s: str) -> int:
    return len(re.findall(r"\b[\wÀ-ÿ'-]+\b", s))


def is_noise_line(line: str) -> bool:
    s = line.strip()

    if not s or len(s) < 2:
        return True

    for pat in NOISE_PATTERNS:
        if pat.match(s):
            return True

    if _TOC_PATTERN.search(s):
        return True

    if _EMAIL_PATTERN.search(s):
        return True

    if _PHONE_PATTERN.fullmatch(s.replace(" ", "").replace("-", "")):
        return True

    if _PHONE_PATTERN.search(s) and len(s) < 60:
        return True

    if _ADDRESS_PATTERN.search(s) and len(s) < 100:
        return True

    return False


def _looks_like_sentence(s: str) -> bool:
    if _VERB_PHRASE_RE.search(s):
        return True

    if len(s) > 60 and re.search(r"[,;]", s):
        return True

    if re.match(r"^(A son|À son|Ce|Cette|Ces|Le|La|Les|Un|Une|Il|Elle|Ils|Elles)\b", s):
        if _VERB_PHRASE_RE.search(s):
            return True

    return False


def _is_abbrev_table_line(s: str, page_num: Optional[int]) -> bool:
    normalized = s.lower().strip(" :.")
    if page_num is not None and page_num <= 3 and normalized in ABBREV_TABLE_LINES:
        return True
    return False


def looks_like_heading(line: str, page_num: Optional[int] = None) -> bool:
    s = line.strip()
        # Acronymes seuls : CIDE, PPIPEM, MSFEDS = pas des titres
    if ACRONYM_ONLY_RE.fullmatch(s):
        return False

    # TOTAL / MONTANT = lignes de tableau
    if TABLE_TOTAL_RE.fullmatch(s):
        return False

    # Notes de bas de page : "3 Menée par Handicap International..."
    if FOOTNOTE_LIKE_RE.match(s):
        return False

    # Mots uniques trop ambigus
    if s.lower().strip(":. ") in BAD_SINGLE_WORD_HEADINGS:
        # On accepte seulement s'ils sont numérotés explicitement
        if not re.match(r"^\d+(?:\.\d+)*\.?\s+", s):
            return False
    if not s:
        return False

    if len(s) < 3 or len(s) > 120:
        return False

    if is_noise_line(s):
        return False

    if _TOC_PATTERN.search(s):
        return False

    if _UNBALANCED_CLOSING_PAREN.search(s):
        return False

    # Rejette "A. Ce rapport..." / "B. Ce rapport..."
    if _SINGLE_LETTER_ENUM.match(s):
        return False

    # Rejette "a) ..." comme titre
    if _LOWER_ALPHA_ENUM.match(s):
        return False

    # Rejette fragments courts terminés par point : "partenaires."
    if s.endswith(".") and len(s) < 80:
        if not re.search(r"\b(etc|p\.ex|e\.g|i\.e|cf|vs|al|n°)\.$", s, re.I):
            return False

    if _is_abbrev_table_line(s, page_num):
        return False

    if _looks_like_sentence(s):
        return False

    if not re.match(r"^[A-ZÀ-Ÿ0-9IVXLCDM]", s):
        return False

    lower = s.lower().rstrip(":. ")

    # 1. Numérotation hiérarchique : 1. / 1.1 / 1.1.1
    if HIER_NUMBERED.match(s):
        return True

    # 2. Romain : I. / II.
    if ROMAN.match(s):
        return True

    # 3. ALLCAPS court
    if ALLCAPS.match(s):
        wc = _word_count(s)
        if 1 <= wc <= 10 and not re.search(r"\d{4,}", s):
            return True

    # 4. Gras OCR
    if BOLD_OCR.match(s):
        return True

    # 5. Titre avec deux-points
    m_colon = COLON_TITLE.match(s)
    if m_colon:
        candidate = m_colon.group(1).lower().strip()
        if any(kw in candidate for kw in KEYWORDS_SECTIONS):
            return True

    # 6. Mot-clé exact
    if lower in KEYWORDS_SECTIONS:
        return True

    # 7. Commence par mot-clé
    for kw in KEYWORDS_SECTIONS:
        if lower.startswith(kw + " ") or lower.startswith(kw + ":"):
            return True

    # 8. Title Case court avec mot-clé
    wc = _word_count(s)
    if 1 <= wc <= 8:
        title_like = sum(1 for w in s.split() if w[:1].isupper()) >= max(1, wc // 2)
        if title_like:
            bad_fragments = [
                "méthodologie proposée",
                "compétences suivants",
                "bénéficiaires et autres parties prenantes",
                "pour plusieurs objectifs",
                "pour leur description détaillée",
            ]
            if any(b in lower for b in bad_fragments):
                return False

            if any(kw in lower for kw in KEYWORDS_SECTIONS):
                return True

    return False


def extract_level(line: str, current_section: Optional["Section"] = None) -> int:
    s = line.strip()

    m = re.match(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?", s)
    if m:
        if m.group(3):
            return 3
        if m.group(2):
            return 2

        if current_section:
            parent = current_section.title.lower()
            if any(k in parent for k in ["modalités de soumission", "soumission", "adresses", "contacts"]):
                return min(current_section.level + 1, 3)

        return 1

    if ROMAN.match(s):
        return 1

    if ALLCAPS.match(s):
        return 1

    return 2


# ─────────────────────────────────────────────────────────────
# SECTION
# ─────────────────────────────────────────────────────────────

class Section:
    def __init__(self, title: str, level: int, page: int) -> None:
        self.title = title.strip()
        self.level = level
        self.page_start = page
        self.page_end = page
        self.content_lines: list[str] = []

    @property
    def content(self) -> str:
        return "\n".join(self.content_lines).strip()

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "level": self.level,
            "page_start": self.page_start,
            "page_end": self.page_end,
            "content": self.content,
        }


# ─────────────────────────────────────────────────────────────
# PARSING
# ─────────────────────────────────────────────────────────────

def parse_document(extracted: dict) -> dict:
    filename = extracted.get("filename", "unknown")

    if extracted.get("is_tdr") is False:
        logger.info(f"[SKIP] Non-TdR: {filename}")
        return {
            "filename": filename,
            "language": extracted.get("language", "unknown"),
            "num_pages": extracted.get("num_pages", 0),
            "is_tdr": False,
            "skipped": True,
            "sections": [],
            "total_sections": 0,
        }

    sections: list[Section] = []
    current: Optional[Section] = None

    for page_data in extracted.get("pages", []):
        page_num = page_data.get("page_num", 1)
        page_text = _fix_hyphenated_words(page_data.get("text", ""))
        lines = page_text.splitlines()

        for line in lines:
            if is_noise_line(line):
                continue

            if looks_like_heading(line, page_num=page_num):
                if current and current.content:
                    current.page_end = page_num
                    sections.append(current)

                level = extract_level(line, current)
                current = Section(line.strip(), level, page_num)
            else:
                if current is None:
                    current = Section("[Préambule]", 0, page_num)

                stripped = line.strip()
                if stripped:
                    current.content_lines.append(stripped)
                    current.page_end = page_num

    if current and current.content:
        sections.append(current)

    # Corrige page_end avec la page de la section suivante
    for i in range(len(sections) - 1):
        sections[i].page_end = max(sections[i].page_start, sections[i + 1].page_start)

    return {
        "filename": filename,
        "language": extracted.get("language", "unknown"),
        "num_pages": extracted.get("num_pages", 0),
        "is_tdr": True,
        "skipped": False,
        "sections": [s.to_dict() for s in sections],
        "total_sections": len(sections),
    }


def batch_parse(
    extracted_dir: "Path | str",
    output_dir: "Path | str",
    force: bool = False,
    skip_non_tdr: bool = True,
) -> dict:
    extracted_dir = Path(extracted_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    json_files = sorted(
        p for p in extracted_dir.glob("*.json")
        if not p.name.startswith("_")
    )

    logger.info(f"Parsing de {len(json_files)} documents")

    parsed_count = 0
    skipped_count = 0

    for json_path in json_files:
        out_path = output_dir / json_path.name

        if out_path.exists() and not force:
            with open(out_path, encoding="utf-8") as f:
                existing = json.load(f)

            if existing.get("skipped"):
                skipped_count += 1
            else:
                parsed_count += 1
            continue

        with open(json_path, encoding="utf-8") as f:
            data = json.load(f)

        parsed = parse_document(data)

        if parsed.get("skipped") and skip_non_tdr:
            skipped_count += 1
            continue

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(parsed, f, ensure_ascii=False, indent=2)

        if parsed.get("skipped"):
            skipped_count += 1
        else:
            parsed_count += 1
            logger.info(f"[OK] {parsed['total_sections']:2d} sections: {json_path.name}")

    return {
        "total": len(json_files),
        "parsed_tdr": parsed_count,
        "skipped_non_tdr": skipped_count,
    }


# ─────────────────────────────────────────────────────────────
# TESTS
# ─────────────────────────────────────────────────────────────

def _run_tests() -> None:
    assert looks_like_heading("1. CONTEXTE ET JUSTIFICATION")
    assert looks_like_heading("1.1 GENERALITES")
    assert looks_like_heading("3.1 ORIENTATIONS METHODOLOGIQUES")
    assert looks_like_heading("METHODOLOGIE")
    assert looks_like_heading("Livrables attendus")

    assert not looks_like_heading("partenaires.")
    assert not looks_like_heading("pour leur description détaillée) :")
    assert not looks_like_heading("Objectif Spécifique", page_num=3)
    assert not looks_like_heading("B. Ce rapport sera remis au commanditaire.")
    assert not looks_like_heading("A son démarrage, la mission organisera une réunion.")
    assert not looks_like_heading("T +32 (0) 539 09 89")
    assert not looks_like_heading("évaluation va en effet conduire à plusieurs constats.")

    fixed = _fix_hyphenated_words("VSF-\nB travaille avec RN5-\nRN19.")
    assert "VSF-B" in fixed
    assert "RN5-RN19" in fixed

    print("Tous les tests section_parser passent.")


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)

    if "--test" in sys.argv:
        _run_tests()
    else:
        batch_parse("data/extracted", "data/parsed", force="--force" in sys.argv)