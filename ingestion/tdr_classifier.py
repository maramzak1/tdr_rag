"""
Classification TdR — scoring multi-couches, sans LLM — v3.

Corrections v3 :
  - Blacklist contenu élargie (slides, specs techniques, guides, règlements)
  - "TDR" dans nom fichier ≠ signal (peut être Time-Domain Reflectometry, etc.)
  - Signaux faibles réduits (moins de faux positifs institutionnels)
  - Seuil relevé : 3.0 minimum pour TdR possible
  - Exige AU MOINS 1 signal fort ou très fort pour valider
"""

import re
import logging

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# BLACKLIST NOMS FICHIERS
# ─────────────────────────────────────────────────────────────

NON_TDR_FILENAME_PATTERNS = [
    re.compile(r"turbo[\s_-]?deli", re.IGNORECASE),
    re.compile(r"rotisserie", re.IGNORECASE),
    re.compile(r"restaurant|brasserie|cafe", re.IGNORECASE),
    re.compile(r"menu[\s_-]?(du[\s_-])?jour", re.IGNORECASE),
    re.compile(r"catalogue|brochure", re.IGNORECASE),
    re.compile(r"datasheet|fiche[\s_-]?tech", re.IGNORECASE),
    re.compile(r"progress[\s_-]?report", re.IGNORECASE),
    re.compile(r"annual[\s_-]?report", re.IGNORECASE),
    re.compile(r"rapport[\s_-]?annuel", re.IGNORECASE),
    re.compile(r"user[\s_-]?manual", re.IGNORECASE),
    re.compile(r"manuel[\s_-]?utilisateur", re.IGNORECASE),
    re.compile(r"facture|invoice|devis", re.IGNORECASE),
    re.compile(r"bon[\s_-]?de[\s_-]?commande", re.IGNORECASE),
    # NOUVEAU v3
    re.compile(r"slides?|presentation|seminar|webinar", re.IGNORECASE),
    re.compile(r"plan[\s_-]?de[\s_-]?montage", re.IGNORECASE),
    re.compile(r"flyer|poster", re.IGNORECASE),
    re.compile(r"design[\s_-]?changes?", re.IGNORECASE),
]

# ─────────────────────────────────────────────────────────────
# SIGNAUX POSITIFS
# ─────────────────────────────────────────────────────────────

# Poids 4 : quasi-certains
TDR_VERY_STRONG = [
    re.compile(r"termes?\s+de\s+r[ée]f[ée]rence", re.IGNORECASE),
    re.compile(r"appel\s+[àa]\s+manifestation\s+d.int[eé]r[eê]t", re.IGNORECASE),
    re.compile(r"appel\s+d['\u2019]offres", re.IGNORECASE),
    re.compile(r"cahier\s+des\s+charges", re.IGNORECASE),
    re.compile(r"terms?\s+of\s+reference", re.IGNORECASE),
    re.compile(r"request\s+for\s+proposal", re.IGNORECASE),
    re.compile(r"leistungsbeschreibung", re.IGNORECASE),  # DE
    re.compile(r"aufgabenbeschreibung", re.IGNORECASE),   # DE
]

# Poids 2.5 : forts — spécifiques au recrutement de consultant
TDR_STRONG = [
    re.compile(r"profil\s+(recherch[ée]|du\s+consultant|requis)", re.IGNORECASE),
    re.compile(r"comp[ée]tences?\s+requises?", re.IGNORECASE),
    re.compile(r"livrables?\s+(attendus?|requis?)", re.IGNORECASE),
    re.compile(r"dur[ée]e\s+(de\s+la\s+)?mission", re.IGNORECASE),
    re.compile(r"date\s+limite\s+de\s+(soumission|d[ée]p[ôo]t|candidature)", re.IGNORECASE),
    re.compile(r"consultant[e]?\s+(individuel|s[ée]nior|principal)", re.IGNORECASE),
    re.compile(r"honoraires|per\s+diem", re.IGNORECASE),
    re.compile(r"soumissionn", re.IGNORECASE),
    re.compile(r"dossier\s+de\s+candidature", re.IGNORECASE),
    re.compile(r"qualifications?\s+et\s+exp[ée]rience", re.IGNORECASE),
    re.compile(r"mandat\s+du\s+consultant", re.IGNORECASE),
]

# Poids 0.5 : faibles (RÉDUIT — étaient sources de faux positifs)
TDR_WEAK_KEYWORDS = [
    "livrable", "deliverable", "consultant", "prestataire",
    "manifestation d'intérêt", "expression of interest",
    "plan de travail", "rapport final", "termes de paiement",
    "méthodologie proposée",
]

# ─────────────────────────────────────────────────────────────
# SIGNAUX NÉGATIFS (élargis v3)
# ─────────────────────────────────────────────────────────────

NON_TDR_CONTENT_NEGATIVE = [
    # Restaurant / alimentation
    (re.compile(r"menu\s+du\s+jour", re.IGNORECASE), -5.0),
    (re.compile(r"plat\s+du\s+jour", re.IGNORECASE), -5.0),
    (re.compile(r"prix\s+(unitaire|ht\b|ttc)", re.IGNORECASE), -4.0),
    (re.compile(r"rotisserie|grillades|buffet", re.IGNORECASE), -4.0),
    (re.compile(r"ingredients?|recette", re.IGNORECASE), -3.0),
    # Commercial
    (re.compile(r"catalogue\s+produits?", re.IGNORECASE), -4.0),
    (re.compile(r"bon\s+de\s+commande", re.IGNORECASE), -3.0),
    (re.compile(r"facture\s+n[o°]", re.IGNORECASE), -5.0),
    (re.compile(r"remise\s+commerciale", re.IGNORECASE), -3.0),
    # Académique / publication
    (re.compile(r"\bdoi\s*:\s*10\.", re.IGNORECASE), -4.0),
    (re.compile(r"\bisbn[\s:-]", re.IGNORECASE), -3.0),
    (re.compile(r"abstract\s*:", re.IGNORECASE), -2.0),
    (re.compile(r"user\s+manual|guide\s+d.utilisation", re.IGNORECASE), -4.0),
    (re.compile(r"progress\s+report|rapport\s+d.avancement", re.IGNORECASE), -3.0),
    # NOUVEAU v3 — slides / specs techniques / règlements
    (re.compile(r"slide\s+\d+|click\s+to\s+edit", re.IGNORECASE), -4.0),
    (re.compile(r"figure\s+\d+\s*:|table\s+\d+\s*:", re.IGNORECASE), -1.5),
    (re.compile(r"datasheet|technical\s+specification", re.IGNORECASE), -3.0),
    (re.compile(r"procurement\s+regulations?", re.IGNORECASE), -4.0),
    (re.compile(r"general\s+conditions?\s+of\s+contract", re.IGNORECASE), -2.0),
    (re.compile(r"design\s+changes?|engineering\s+memo", re.IGNORECASE), -3.0),
    (re.compile(r"time[\s-]?domain\s+reflectometry", re.IGNORECASE), -5.0),  # TDR ≠ TdR
]

# ─────────────────────────────────────────────────────────────
# CLASSIFIEUR
# ─────────────────────────────────────────────────────────────

def classify_by_rules(text: str, filename: str = "") -> dict:
    filename_lower = filename.lower()

    # 1. Rejet sur nom fichier
    for pat in NON_TDR_FILENAME_PATTERNS:
        if pat.search(filename_lower):
            return {
                "is_tdr": False, "confidence": 0.97, "score": -15.0,
                "reason": f"Rejeté nom fichier: {pat.pattern}",
                "_method": "filename_reject",
            }

    text_lower = text.lower()
    header_text = text_lower[:6000]

    score = 0.0
    n_strong = 0  # compteur de signaux forts/très forts

    for pat in TDR_VERY_STRONG:
        if pat.search(header_text):
            score += 4.0
            n_strong += 1

    for pat in TDR_STRONG:
        if pat.search(text_lower):
            score += 2.5
            n_strong += 1

    for kw in TDR_WEAK_KEYWORDS:
        if kw in text_lower:
            score += 0.5

    for pat, weight in NON_TDR_CONTENT_NEGATIVE:
        if pat.search(text_lower):
            score += weight

    # 2. RÈGLE CLÉ v3 : exiger au moins 1 signal fort
    #    Un doc sans aucun signal fort/très fort n'est PAS un TdR,
    #    même si plein de mots faibles matchent.
    if n_strong == 0:
        return {
            "is_tdr": False,
            "confidence": 0.85,
            "score": round(score, 2),
            "reason": "Aucun signal TdR fort (mots génériques seulement)",
            "_method": "rules_v3",
        }

    # 3. Décision par seuils
    if score >= 8.0:
        return {"is_tdr": True, "confidence": min(0.97, 0.85 + score*0.01),
                "score": round(score, 2), "reason": "Signaux TdR très forts",
                "_method": "rules_v3"}
    if score >= 5.0:
        return {"is_tdr": True, "confidence": 0.75,
                "score": round(score, 2), "reason": "TdR probable",
                "_method": "rules_v3"}
    if score >= 3.0:
        return {"is_tdr": True, "confidence": 0.60,
                "score": round(score, 2), "reason": "TdR possible",
                "_method": "rules_v3"}

    return {"is_tdr": False, "confidence": 0.75,
            "score": round(score, 2),
            "reason": f"Score insuffisant ({score:.1f})",
            "_method": "rules_v3"}


def classify_document(text: str, filename: str = "", *args, **kwargs) -> dict:
    result = classify_by_rules(text, filename)
    result.setdefault("score", 0.0)
    return result


# ─────────────────────────────────────────────────────────────
# TESTS
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        ("turbo_deli_menu.pdf", "menu du jour pizza rotisserie prix 12€", False),
        ("TDR_consultant_sante.pdf",
         "termes de référence mission consultant profil recherché compétences requises livrables date limite de soumission", True),
        ("FAIR_TDRS_slides.pdf",
         "slide 1 click to edit figure 1 network mission objectives", False),
        ("Procurement-Regulations.pdf",
         "procurement regulations for borrowers general conditions of contract mission budget", False),
        ("TN_TDR_Design_Changes.pdf",
         "time-domain reflectometry design changes engineering memo", False),
        ("appel_offres_eau.pdf",
         "appel d'offres consultant senior livrables attendus durée de la mission honoraires", True),
    ]
    ok = 0
    for fname, txt, expected in tests:
        r = classify_document(txt, fname)
        status = "[TdR]" if r["is_tdr"] else "[NON]"
        good = "✅" if r["is_tdr"] == expected else "❌"
        if r["is_tdr"] == expected:
            ok += 1
        print(f"{good} {status} score={r['score']:6.1f}  {fname}")
    print(f"\n{ok}/{len(tests)} corrects")