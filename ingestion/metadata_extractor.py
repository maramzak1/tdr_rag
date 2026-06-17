"""
Extraction de métadonnées TdR — 100% règles regex, sans LLM — v6.

Corrections v6 :
  - extract_competences() : liste blanche normalisée (plus de fragments bruités)
  - extract_profils()     : map de normalisation (plus de doublons ni troncatures)
  - document_id           : identifiant stable du document
  - _detect_bailleur()    : priorité DGD + word boundary (fix "oms")
  - _detect_domaine()     : scoring par fréquence + élevage/évaluation
  - extract_duration()    : "environ 45 jours"
  - extract_budget()      : format européen 13.872.901,26 €
  - _detect_date_limite() : date textuelle prioritaire
  - _detect_region()      : Afrique Ouest / Grands Lacs / Belgique
"""

import json
import logging
import re
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# DICTIONNAIRES
# ─────────────────────────────────────────────────────────────

DOMAINES = {
    "élevage": ["élevage", "santé animale", "pastoralisme", "vétérinaire",
                "bétail", "cheptel", "élevage familial", "production animale",
                "filière lait", "filière viande", "zootechnie", "agro-pastoral"],
    "sécurité alimentaire": ["sécurité alimentaire", "souveraineté alimentaire",
                "chaîne de valeur", "chaînes de valeur", "agroécologie"],
    "développement rural": ["développement rural", "développement local",
                "ménages vulnérables", "moyens d'existence", "résilience rurale",
                "réduction de la pauvreté", "croissance inclusive"],
    "évaluation": ["évaluation finale", "évaluation à mi-parcours", "évaluation externe",
                "capitalisation", "mesure d'impact", "étude d'impact",
                "évaluation de programme", "évaluation de projet"],
    "santé": ["santé publique", "médical", "hôpital", "nutrition",
                "épidémio", "vaccin", "santé maternelle", "vih", "paludisme"],
    "éducation": ["école", "université", "enseignement scolaire",
                "alphabétisation", "pédagogie", "curricula", "programme scolaire"],
    "agriculture": ["agriculture", "agro", "semences", "irrigation",
                "cultures vivrières", "filière agricole", "agroforesterie"],
    "eau": ["eau potable", "assainissement", "hydraulique", "wash",
                "hygiène", "réseau d'eau", "forage", "latrines"],
    "infrastructure": ["infrastructure", "route", "bâtiment", "construction",
                "génie civil", "pont", "routier", "corridor routier", "travaux publics",
                "audit de sécurité routière", "réhabilitation", "voirie"],
    "numérique": ["numérique", "digital", "informatique", "système d'information",
                "e-gouvernement", "fintech", "logiciel", "plateforme",
                "développement web", "cybersécurité"],
    "environnement": ["environnement", "climat", "biodiversité", "forêt", "carbone",
                "adaptation climatique", "écosystème", "gestion des déchets", "redd+"],
    "gouvernance": ["gouvernance", "juridique", "réforme institutionnelle",
                "décentralisation", "état de droit", "parlement", "administration publique",
                "transparence", "lutte contre la corruption"],
    "finance": ["microfinance", "inclusion financière", "système bancaire",
                "marché financier", "épargne crédit", "financement rural",
                "transfert d'argent", "bancarisation"],
    "genre": ["droits des femmes", "égalité de genre",
                "violences basées sur le genre", "autonomisation des femmes",
                "protection de l'enfant"],
    "humanitaire": ["humanitaire", "urgence", "réfugié", "déplacé interne",
                "secours d'urgence", "protection civile", "nexus"],
}

BAILLEURS = [
    "direction générale coopération au développement",
    "coopération belge", "dgd", "enabel",
    "vétérinaires sans frontières", "vsf-b", "vsf belgique",
    "banque mondiale", "world bank", "weltbankgruppe", "ibrd",
    "banque africaine de développement", "bad",
    "agence française de développement", "afd",
    "union européenne", "commission européenne",
    "fonds monétaire international", "fmi",
    "pnud", "undp", "unicef", "unfpa", "unhcr", "fao",
    "onudi", "unido", "pam", "wfp",
    "oms", "who", "giz", "kfw", "usaid", "jica", "koica", "sida",
    "dfid", "fcdo", "millennium challenge corporation", "mcc",
    "coopération suisse", "sdc", "fonds vert", "green climate fund", "gcf",
    "fida", "ifad", "fonds mondial", "global fund", "gavi",
]

PAYS_AFRIQUE = [
    "sénégal", "mali", "niger", "burkina faso", "côte d'ivoire", "ghana", "nigeria",
    "cameroun", "congo", "rdc", "rd congo", "kenya", "éthiopie", "tanzanie", "mozambique",
    "madagascar", "maroc", "algérie", "tunisie", "libye", "mauritanie", "guinée",
    "togo", "bénin", "sierra leone", "liberia", "gambie", "guinée-bissau", "tchad",
    "soudan", "ouganda", "rwanda", "burundi", "zambie", "zimbabwe", "angola",
    "djibouti", "comores", "cap-vert", "érythrée", "somalie",
]

PAYS_AUTRES = [
    "haïti", "vietnam", "cambodge", "laos", "myanmar", "bangladesh", "népal",
    "pakistan", "afghanistan", "syrie", "yémen", "irak", "jordanie", "liban",
    "bolivia", "pérou", "colombie", "honduras", "guatemala",
    "belgique", "bruxelles",
]

PAYS_VARIANTES = {
    "dschibuti": "Djibouti", "djibuti": "Djibouti",
    "ethiopia": "Éthiopie", "senegal": "Sénégal",
    "cote d'ivoire": "Côte d'Ivoire",
    "rd congo": "RD Congo", "rdc": "RD Congo",
}

TOUS_PAYS = PAYS_AFRIQUE + PAYS_AUTRES

REGIONS = {
    "Afrique de l'Ouest": ["afrique de l'ouest", "mali", "niger", "burkina",
                           "sénégal", "bénin", "togo", "côte d'ivoire"],
    "Afrique Centrale":   ["afrique centrale", "rd congo", "rdc", "tchad", "cameroun"],
    "Grands Lacs":        ["grands lacs", "rwanda", "burundi", "ouganda", "tanzanie"],
    "Afrique de l'Est":   ["afrique de l'est", "kenya", "éthiopie", "somalie"],
    "Maghreb":            ["maghreb", "maroc", "algérie", "tunisie", "libye"],
    "Belgique":           ["belgique", "bruxelles"],
}

MOIS = (r"janvier|février|mars|avril|mai|juin|juillet|août|"
        r"septembre|octobre|novembre|décembre")

# ─────────────────────────────────────────────────────────────
# COMPÉTENCES — liste blanche normalisée
# ─────────────────────────────────────────────────────────────

COMPETENCES_CANON: dict[str, list[str]] = {
    "gestion de projet":      ["gestion de projet", "gestion de projets", "cycle de projet", "gestion du cycle"],
    "suivi-évaluation":       ["suivi-évaluation", "suivi évaluation", "suivi et évaluation", "m&e", "monitoring"],
    "gestion axée résultats": ["gestion axée", "axée sur les résultats", "results-based"],
    "analyse de données":     ["analyse de données", "analyse statistique", "traitement de données"],
    "collecte de données":    ["collecte de données", "collecte de l'information"],
    "rédaction de rapports":  ["rédaction de rapport", "rédaction de rapports", "report writing"],
    "approche genre":         ["approche genre", "intégration du genre", "gender"],
    "facilitation":           ["facilitation", "animation d'atelier", "animation de groupe"],
    "analyse financière":     ["analyse financière", "audit financier", "gestion financière"],
    "planification stratégique": ["planification stratégique", "plan stratégique"],
    "évaluation de programme":["évaluation de programme", "évaluation de projet", "évaluation externe"],
    "sécurité alimentaire":   ["sécurité alimentaire", "souveraineté alimentaire"],
    "santé animale":          ["santé animale", "élevage", "vétérinaire", "zootechnie"],
    "développement rural":    ["développement rural", "développement local"],
    "sensibilisation":        ["sensibilisation", "mobilisation communautaire"],
    "français":               ["français", "langue française", "francophone"],
    "anglais":                ["anglais", "english", "langue anglaise", "anglophone"],
    "espagnol":               ["espagnol", "spanish", "hispanophone"],
    "microsoft office":       ["microsoft office", "ms office", "excel", "word"],
    "sig / cartographie":     ["arcgis", "qgis", "cartographie", "géomatique"],
    "statistiques":           ["stata", "spss", "r statistical", "analyse quantitative"],
}

# ─────────────────────────────────────────────────────────────
# PROFILS — map de normalisation
# ─────────────────────────────────────────────────────────────

_PROFIL_CANON: dict[str, str] = {
    r"chef\s+de\s+(?:mission|projet|équipe|file)": "chef de mission",
    r"consultant[e]?\s+(?:senior|principal|international)": "consultant senior",
    r"consultant[e]?\s+(?:national|junior|individuel)": "consultant",
    r"expert[e]?\s+(?:senior|principal|international)": "expert senior",
    r"expert[e]?\s+(?:national|junior)": "expert",
    r"assistant[e]?\s+technique": "assistant technique",
    r"assistant[e]?\s+de\s+recherche": "assistant de recherche",
    r"coordinateur(?:rice)?": "coordinateur",
    r"ingénieur[e]?": "ingénieur",
    r"évaluateur|évaluatrice": "évaluateur",
    r"économiste": "économiste",
    r"sociologue": "sociologue",
    r"agronome": "agronome",
    r"juriste": "juriste",
    r"vétérinaire": "vétérinaire",
    r"auditeur": "auditeur",
    r"chargé[e]?\s+de\s+mission": "chargé de mission",
    r"responsable\s+(?:technique|financier|administratif)": "responsable",
    r"directeur\s+(?:de\s+projet|national|technique)": "directeur de projet",
    r"spécialiste\s+en\s+\w+": "spécialiste",
}

# ─────────────────────────────────────────────────────────────
# REGEX STRUCTURÉES
# ─────────────────────────────────────────────────────────────

OBJECTIF_RE = re.compile(
    r"objectif\s+(?:général|principal|de\s+la\s+mission|du\s+projet)[^:]*?:\s*([^\n]{10,400})"
    r"|l['\u2019]objectif\s+(?:est|principal)\s+(?:de\s+)?([^\n]{10,300})",
    re.IGNORECASE,
)

TITRE_RE = re.compile(
    r"(?:objet|betreff|sujet|intitul[eé])\s*:\s*\n?([^\n]{10,200})",
    re.IGNORECASE,
)

# ─────────────────────────────────────────────────────────────
# FONCTIONS INTERNES
# ─────────────────────────────────────────────────────────────

def _make_document_id(filename: str) -> str:
    stem = filename
    for ext in (".pdf", ".PDF", ".docx", ".doc"):
        if stem.endswith(ext):
            stem = stem[:-len(ext)]
            break
    return stem


def _detect_domaine(text: str) -> str:
    text_l = text.lower()
    scores: dict[str, float] = {}
    for dom, keywords in DOMAINES.items():
        score = 0.0
        for k in keywords:
            n = text_l.count(k)
            if n:
                score += n * max(1, len(k.split()))
        scores[dom] = score
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "autre"


def _detect_bailleur(text: str) -> Optional[str]:
    text_l = text.lower()
    if re.search(r'\bdgd\b', text_l) or "coopération au développement" in text_l:
        return "DGD"
    for b in sorted(BAILLEURS, key=len, reverse=True):
        if re.search(r'\b' + re.escape(b) + r'\b', text_l):
            return b.upper() if len(b) <= 5 else b.title()
    return None


def _detect_pays(text: str) -> list[str]:
    text_l = text.lower()
    found: list[str] = []
    for variant, normalized in PAYS_VARIANTES.items():
        if re.search(r'\b' + re.escape(variant) + r'\b', text_l) and normalized not in found:
            found.append(normalized)
    for pays in TOUS_PAYS:
        normalized = PAYS_VARIANTES.get(pays, pays.title())
        if re.search(r'\b' + re.escape(pays) + r'\b', text_l) and normalized not in found:
            found.append(normalized)
    return list(dict.fromkeys(found))


def _detect_region(text: str) -> list[str]:
    text_l = text.lower()
    return [region for region, kws in REGIONS.items() if any(k in text_l for k in kws)]


def extract_profils(text: str) -> list[str]:
    text_l = text.lower()
    found: list[str] = []
    for pattern, canon in _PROFIL_CANON.items():
        if re.search(pattern, text_l) and canon not in found:
            found.append(canon)
    return found[:10]


def extract_competences(text: str) -> list[str]:
    text_l = text.lower()
    found: list[str] = []
    for canon, variantes in COMPETENCES_CANON.items():
        if any(v in text_l for v in variantes) and canon not in found:
            found.append(canon)
    return found[:12]


def extract_duration(text: str) -> Optional[str]:
    try:
        m = re.search(r"(?:durée|d['’]environ|environ)\s*(?:de\s*)?(\d{1,3})\s*"
                      r"(jours?\s+ouvrables?|jours?|semaines?|mois|ans?|années?)",
                      text, re.IGNORECASE)
        if m:
            return f"{m.group(1)} {m.group(2)}".strip()[:80]
        m = re.search(r"(\d{1,3})\s*(jours?\s+ouvrables?|jours?|semaines?|mois)\b",
                      text, re.IGNORECASE)
        if m:
            return f"{m.group(1)} {m.group(2)}".strip()[:80]
        return None
    except Exception as e:
        logger.warning(f"extract_duration error: {e}")
        return None


def extract_budget(text: str) -> Optional[str]:
    try:
        m = re.search(r"(\d{1,3}(?:\.\d{3})+(?:,\d{2})?)\s*€", text)
        if m:
            return f"{m.group(1)} €"
        m = re.search(r"(\d{1,3}(?:,\d{3})+(?:\.\d{2})?)\s*(?:€|\$|USD|EUR)", text)
        if m:
            return m.group(0).strip()
        m = re.search(r"(\d[\d\s]{3,}\d)\s*(€|\$|USD|EUR|FCFA|XOF|CHF|GBP)",
                      text, re.IGNORECASE)
        if m and "%" not in m.group(0):
            return re.sub(r"\s+", " ", m.group(0).strip())
        return None
    except Exception as e:
        logger.warning(f"extract_budget error: {e}")
        return None


def _detect_date_limite(text: str) -> Optional[str]:
    try:
        m = re.search(rf"(\d{{1,2}}\s+(?:{MOIS})\s+\d{{4}}"
                      rf"(?:\s*[àa]\s*\d{{1,2}}\s*h\s*\d{{0,2}})?)",
                      text, re.IGNORECASE)
        if m:
            return re.sub(r"\s+", " ", m.group(1).strip())
        m = re.search(r"\b(\d{1,2}[\/\.\-]\d{1,2}[\/\.\-]\d{4})\b", text)
        if m:
            return m.group(1)
        return None
    except Exception as e:
        logger.warning(f"_detect_date_limite error: {e}")
        return None


def _detect_livrables(text: str) -> list[str]:
    try:
        match = re.search(r"livrables?\s*:?\s*\n((?:[\s\S]{0,800}))", text, re.IGNORECASE)
        if match:
            bloc = match.group(1)
            items = re.findall(r"^[\s\-•*\d.]+(.{10,120})", bloc, re.MULTILINE)
            return [item.strip() for item in items[:10]]
        return []
    except Exception as e:
        logger.warning(f"_detect_livrables error: {e}")
        return []


def _detect_intitule(parsed_doc: dict) -> str:
    sections = parsed_doc.get("sections", [])
    filename = (parsed_doc.get("filename", "")
                .replace(".pdf", "").replace(".PDF", "")
                .replace("_", " ").replace("-", " "))
    for s in sections[:3]:
        title = s.get("title", "").strip()
        if title and title != "[Préambule]" and len(title) > 10:
            return title
    full_text = " ".join(s.get("content", "") for s in sections[:2])
    m = TITRE_RE.search(full_text)
    if m:
        candidate = re.sub(r"\s+", " ", m.group(1).strip())
        if len(candidate) > 10:
            return candidate[:150]
    return filename


def _extract_regex(pattern: re.Pattern, text: str) -> Optional[str]:
    try:
        m = pattern.search(text)
        if m:
            for g in m.groups():
                if g and g.strip():
                    return g.strip()[:200]
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────
# EXTRACTION PRINCIPALE
# ─────────────────────────────────────────────────────────────

def extract_metadata(parsed_doc: dict, use_ollama: bool = False) -> dict:
    if parsed_doc.get("is_tdr") is False:
        return {"error": "Non-TdR", "skipped": True}

    sections = parsed_doc.get("sections", [])
    full_text = " ".join(f"{s.get('title', '')} {s.get('content', '')}" for s in sections)

    return {
        "document_id":     _make_document_id(parsed_doc.get("filename", "")),
        "intitule":        _detect_intitule(parsed_doc),
        "domaine":         _detect_domaine(full_text),
        "bailleur":        _detect_bailleur(full_text),
        "pays":            _detect_pays(full_text),
        "region":          _detect_region(full_text),
        "profils":         extract_profils(full_text),
        "competences":     extract_competences(full_text),
        "objectif":        _extract_regex(OBJECTIF_RE, full_text) or "",
        "livrables":       _detect_livrables(full_text),
        "duree":           extract_duration(full_text),
        "budget":          extract_budget(full_text),
        "date_limite":     _detect_date_limite(full_text),
        "langue_document": parsed_doc.get("language", "unknown"),
        "filename":        parsed_doc.get("filename", ""),
        "num_pages":       parsed_doc.get("num_pages", 0),
        "_method":         "rules_v6",
    }


# ─────────────────────────────────────────────────────────────
# BATCH
# ─────────────────────────────────────────────────────────────

def batch_extract_metadata(parsed_dir, output_dir, use_ollama=False, force=False) -> None:
    parsed_dir = Path(parsed_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    files = sorted(f for f in parsed_dir.glob("*.json") if not f.name.startswith("_"))
    logger.info(f"Métadonnées : {len(files)} fichiers (règles v6)")

    for i, path in enumerate(files, 1):
        out_path = output_dir / path.name
        if out_path.exists() and not force:
            continue
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        if doc.get("skipped"):
            continue
        meta = extract_metadata(doc)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        logger.info(
            f"[{i}] {meta.get('domaine', '?'):20s} | "
            f"bailleur={meta.get('bailleur') or '—':15s} | "
            f"duree={meta.get('duree') or '—':12s} | "
            f"budget={meta.get('budget') or '—':18s} | "
            f"{meta.get('intitule', '')[:35]}"
        )


# ─────────────────────────────────────────────────────────────
# TESTS
# ─────────────────────────────────────────────────────────────

def _run_tests() -> None:
    assert extract_duration("durée d'environ 45 jours") == "45 jours"
    assert extract_duration("La mission durera 6 mois.") == "6 mois"
    assert extract_budget("budget global de 13.872.901,26 €") == "13.872.901,26 €"
    assert extract_budget("150 000 USD") is not None
    assert extract_budget("30% de la note") is None
    assert _detect_date_limite("remise le 15 novembre 2019 à 17h00") == "15 novembre 2019 à 17h00"
    assert _detect_bailleur("programme subsidié par la DGD") == "DGD"

    c = extract_competences("maîtrise des langues suivantes : français et anglais. "
                            "Expérience en suivi-évaluation et santé animale.")
    assert "français" in c and "anglais" in c and "suivi-évaluation" in c, c
    assert "langues suivantes" not in c, c

    p = extract_profils("Un évaluateur senior. L'ÉVALUATEUR remettra. "
                        "Un assistant technique et un responsable financier.")
    assert p.count("évaluateur") == 1, p
    assert "responsable" in p and "assistant technique" in p, p
    assert not any("de l" in x for x in p), p

    assert _make_document_id("2019-TdR-Evaluation-Programme-VSF_DGD.pdf") \
           == "2019-TdR-Evaluation-Programme-VSF_DGD"

    r = _detect_region("zones Mali Niger Rwanda Burundi Belgique")
    assert "Afrique de l'Ouest" in r and "Grands Lacs" in r and "Belgique" in r, r

    print("Tous les tests passent.")


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)
    if "--test" in sys.argv:
        _run_tests()
    else:
        batch_extract_metadata("data/parsed", "data/metadata", force="--force" in sys.argv)