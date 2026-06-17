#!/usr/bin/env python3
"""
Chunking intelligent avec overlap sémantique — V5
Corrections:
- MIN_CHARS effectivement utilisé (fusion des micro-chunks)
- Overlap calculé UNE seule fois, dans _build_chunks_smart
- _create_chunk ne re-split plus le chunk précédent
- Overlap toujours aligné sur un début de phrase (majuscule)
"""

import json
import logging
from pathlib import Path
import re
import nltk
from nltk.tokenize import sent_tokenize
from typing import List, Optional

try:
    nltk.data.find('tokenizers/punkt_tab/french/')
except LookupError:
    nltk.download("punkt_tab", quiet=True)

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────────────────────
MAX_CHARS = 800
MIN_CHARS = 300          # Chunk trop court → fusionner avec le suivant
OVERLAP_SENTENCES = 2    # Phrases de recouvrement entre chunks
OVERLAP_CHARS_MAX = 400

# Patterns de headers techniques répétitifs à supprimer
HEADER_PATTERNS = [
    r"^Consulting,?\s.*$",
    r"^EMA-Referenznummer:.*$",
    r"^Land:\s*$",
    r"^Abgabetermin:\s*$",
    r"^Finanzierung:\s*$",
    r"^Weltbankgruppe.*$",
    r"^Referenznummer:\s*$",
    r"^Betreff:\s*$",
    r"^Vorgesehen:\s*$",
    r"^•\s*Übernahme.*$",
    r"^Weitere Details entnehmen.*$",
]

_HEADER_RE = re.compile(
    "|".join(f"(?:{p})" for p in HEADER_PATTERNS),
    re.IGNORECASE | re.MULTILINE,
)


# ─────────────────────────────────────────────────────────────
# NETTOYAGE
# ─────────────────────────────────────────────────────────────

def _clean_headers(text: str) -> str:
    """Supprime les lignes qui correspondent à un header technique."""
    lines = text.split('\n')
    cleaned, consecutive_empty = [], 0
    for line in lines:
        stripped = line.strip()
        if _HEADER_RE.fullmatch(stripped):
            continue
        if not stripped:
            consecutive_empty += 1
            if consecutive_empty <= 2:
                cleaned.append(line)
        else:
            consecutive_empty = 0
            cleaned.append(line)
    return '\n'.join(cleaned).strip()


def _clean_text(text: str) -> str:
    """Normalise espaces, sauts de ligne et numéros de page."""
    text = text or ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?im)^\s*page\s*\d+(\s*[|/]\s*\d+|\s+sur\s+\d+)?\s*$", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_clean_content(doc: dict) -> str:
    """Extrait le contenu pertinent depuis un document JSON parsé."""
    text = ""

    if "sections" in doc and isinstance(doc["sections"], list):
        parts = []
        for sec in doc["sections"]:
            if isinstance(sec, dict):
                title = sec.get("title", "").strip()
                content = sec.get("content", "").strip()
                if title or content:
                    parts.append(f"{title}\n{content}" if title else content)
        text = "\n\n".join(parts)

    if not text:
        text = doc.get("full_text") or doc.get("text") or doc.get("content") or ""

    text = _clean_headers(text)
    text = _clean_text(text)
    return text


# ─────────────────────────────────────────────────────────────
# TOKENISATION
# ─────────────────────────────────────────────────────────────

def _split_sentences(text: str) -> List[str]:
    """Découpe le texte en phrases nettoyées (min 15 chars, contenu alphanumérique)."""
    if not text or len(text.strip()) < 10:
        return []
    try:
        sentences = sent_tokenize(text, language="french")
    except Exception:
        try:
            sentences = sent_tokenize(text)
        except Exception:
            sentences = re.split(r'(?<=[.!?])\s+', text)

    return [
        s.strip() for s in sentences
        if len(s.strip()) > 15 and re.search(r"[a-zA-ZÀ-ÿ0-9]", s)
    ]


# ─────────────────────────────────────────────────────────────
# CONSTRUCTION DES CHUNKS
# ─────────────────────────────────────────────────────────────

def _sentences_to_text(sentences: List[str]) -> str:
    return " ".join(sentences)


def _build_overlap_text(sentences: List[str]) -> str:
    """
    Construit l'overlap à partir des dernières phrases d'un groupe de phrases.
    Garantit que le texte commence au début d'une phrase (majuscule).
    """
    if not sentences:
        return ""

    tail = sentences[-OVERLAP_SENTENCES:] if len(sentences) >= OVERLAP_SENTENCES else sentences[:]
    overlap = _sentences_to_text(tail)

    # Tronquer si trop long, en cherchant un début de phrase propre
    if len(overlap) > OVERLAP_CHARS_MAX:
        truncated = overlap[-OVERLAP_CHARS_MAX:]
        # Chercher le prochain début de phrase après la troncature
        match = re.search(r'(?<=[.!?])\s+([A-ZÀ-Ű\(«"])', truncated)
        if match:
            overlap = truncated[match.start():].lstrip()
        else:
            # Fallback: début après saut de ligne
            match = re.search(r'\n\s*([A-ZÀ-Ű])', truncated)
            overlap = truncated[match.start():].strip() if match else truncated

    # Supprimer si le résultat commence au milieu d'un mot (minuscule isolée)
    if overlap and overlap[0].islower():
        # Chercher la première majuscule après un séparateur de phrase
        match = re.search(r'(?<=[.!?])\s+([A-ZÀ-Ű])', overlap)
        if match:
            overlap = overlap[match.start():].lstrip()
        else:
            return ""  # Pas de début de phrase propre trouvable

    # Nettoyer les headers éventuels qui auraient glissé dans l'overlap
    overlap = _clean_headers(overlap)

    return overlap.strip() if len(overlap.strip()) >= 20 else ""


def _create_chunk(
    sentences: List[str],
    overlap_text: str = "",
) -> dict:
    """Crée un chunk dict. L'overlap est passé en paramètre (calculé en amont)."""
    text = _sentences_to_text(sentences)
    ol = overlap_text.strip()

    # Sanity-check: l'overlap ne doit pas être un préfixe du chunk lui-même
    if ol and text.startswith(ol[:50]):
        ol = ""

    return {
        "text": text,
        "overlap_text": ol,
        "length": len(text),
        "overlap_length": len(ol),
        "sentence_count": len(sentences),
        "has_overlap": len(ol) > 20,
    }


def _build_chunks_smart(sentences: List[str]) -> List[dict]:
    """
    Construit les chunks avec overlap sémantique.

    Algorithme :
    1. Accumule les phrases jusqu'à MAX_CHARS.
    2. Quand le plafond est atteint, finalise le chunk courant.
    3. Calcule l'overlap à partir des dernières phrases du chunk finalisé.
    4. Démarre le nouveau chunk SANS les phrases d'overlap dans `sentences`
       (l'overlap est stocké séparément dans `overlap_text`).
    5. Les chunks trop courts (< MIN_CHARS) sont fusionnés au suivant.
    """
    if not sentences:
        return []

    raw_chunks: List[dict] = []   # chunks sans fusion MIN_CHARS
    current: List[str] = []
    current_len = 0
    pending_overlap = ""          # overlap calculé depuis le chunk précédent
    idx = 0

    while idx < len(sentences):
        sent = sentences[idx]
        sent_len = len(sent)

        # ── Phrase trop longue → sous-découpage par caractères ──
        if sent_len > MAX_CHARS:
            if current:
                raw_chunks.append(_create_chunk(current, pending_overlap))
                pending_overlap = _build_overlap_text(current)
                current, current_len = [], 0

            for i in range(0, sent_len, MAX_CHARS):
                sub = sent[i:i + MAX_CHARS].strip()
                if sub:
                    raw_chunks.append(_create_chunk([sub], pending_overlap))
                    pending_overlap = _build_overlap_text([sub])

            idx += 1
            continue

        # ── Ajout normal dans le chunk courant ──
        if current_len + sent_len + 1 <= MAX_CHARS:
            current.append(sent)
            current_len += sent_len + 1
            idx += 1
        else:
            # Finaliser le chunk courant
            raw_chunks.append(_create_chunk(current, pending_overlap))
            pending_overlap = _build_overlap_text(current)
            current, current_len = [], 0
            # Ne pas incrémenter idx : la phrase courante passe au prochain chunk

    # Dernier groupe de phrases
    if current:
        raw_chunks.append(_create_chunk(current, pending_overlap))

    # ── Fusion des micro-chunks (< MIN_CHARS) ──
    merged: List[dict] = []
    buffer_sentences: List[str] = []
    buffer_overlap = ""

    for chunk in raw_chunks:
        chunk_sents = _split_sentences(chunk["text"])

        if chunk["length"] < MIN_CHARS and merged:
            # Trop court : accumuler dans le buffer pour fusionner avec le suivant
            if not buffer_sentences:
                # Initialiser le buffer depuis le dernier chunk finalisé
                buffer_sentences = _split_sentences(merged[-1]["text"])
                buffer_overlap = merged[-1]["overlap_text"]
                merged.pop()
            buffer_sentences.extend(chunk_sents)
        else:
            if buffer_sentences:
                # Fusionner le buffer avec ce chunk
                all_sents = buffer_sentences + chunk_sents
                # Respecter MAX_CHARS lors de la fusion
                if sum(len(s) for s in all_sents) + len(all_sents) <= MAX_CHARS * 1.2:
                    merged.append(_create_chunk(all_sents, buffer_overlap))
                else:
                    # Trop grand après fusion → sauvegarder le buffer seul puis ce chunk
                    merged.append(_create_chunk(buffer_sentences, buffer_overlap))
                    merged.append(_create_chunk(chunk_sents, chunk["overlap_text"]))
                buffer_sentences = []
                buffer_overlap = ""
            else:
                merged.append(chunk)

    # Flush du buffer restant (dernier chunk trop court)
    if buffer_sentences:
        if merged:
            # Fusionner avec le dernier chunk finalisé
            prev_sents = _split_sentences(merged[-1]["text"])
            prev_overlap = merged[-1]["overlap_text"]
            merged[-1] = _create_chunk(prev_sents + buffer_sentences, prev_overlap)
        else:
            merged.append(_create_chunk(buffer_sentences, buffer_overlap))

    return merged


# ─────────────────────────────────────────────────────────────
# API PUBLIQUE
# ─────────────────────────────────────────────────────────────

def smart_chunk(text: str) -> List[dict]:
    """Pipeline principal : nettoie le texte puis construit les chunks."""
    if not text or not isinstance(text, str):
        return []
    text = _clean_headers(text)
    text = _clean_text(text)
    sentences = _split_sentences(text)
    if not sentences:
        return []
    return _build_chunks_smart(sentences)


def batch_chunk(
    parsed_dir: Path,
    metadata_dir: Path,
    output_dir: Path,
    force: bool = False,
) -> dict:
    """Batch processing : lit les JSON parsés, chunke, sauvegarde."""
    parsed_dir = Path(parsed_dir)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    parsed_files = sorted(parsed_dir.glob("*.json"))
    if not parsed_files:
        logger.warning(f"❌ Aucun fichier parsé dans {parsed_dir}")
        return {"total_chunks": 0, "avg_chunk_length": 0, "processed_files": 0}

    logger.info(f"📂 Chunking de {len(parsed_files)} fichiers")

    total_chunks = 0
    total_chars = 0
    total_overlap = 0
    processed_count = 0
    all_chunks: List[dict] = []

    for idx, parsed_file in enumerate(parsed_files, 1):
        try:
            with open(parsed_file, "r", encoding="utf-8") as f:
                doc = json.load(f)

            text = _extract_clean_content(doc)
            if not text or len(text.strip()) < 100:
                logger.warning(f"⚠️  [{idx}/{len(parsed_files)}] Texte insuffisant : {parsed_file.name}")
                continue

            chunk_dicts = smart_chunk(text)
            if not chunk_dicts:
                logger.warning(f"⚠️  [{idx}/{len(parsed_files)}] Pas de chunks : {parsed_file.name}")
                continue

            base_name = parsed_file.stem
            enriched = [
                {
                    "id": f"{base_name}_chunk_{i:04d}",
                    **chunk,
                    "order": i,
                }
                for i, chunk in enumerate(chunk_dicts)
            ]

            chunk_chars = sum(c["length"] for c in enriched)
            overlap_chars = sum(c["overlap_length"] for c in enriched)
            avg_overlap_pct = (overlap_chars / chunk_chars * 100) if chunk_chars else 0

            chunk_data = {
                "source_file": parsed_file.name,
                "chunk_count": len(enriched),
                "total_chars": chunk_chars,
                "overlap_chars": overlap_chars,
                "avg_overlap_pct": avg_overlap_pct,
                "chunks": enriched,
            }

            chunk_file = output_dir / f"chunk_{base_name}.json"
            with open(chunk_file, "w", encoding="utf-8") as f:
                json.dump(chunk_data, f, ensure_ascii=False, indent=2)

            total_chunks += len(enriched)
            total_chars += chunk_chars
            total_overlap += overlap_chars
            processed_count += 1
            all_chunks.extend(enriched)

            logger.info(
                f"✅ [{idx}/{len(parsed_files)}] {parsed_file.name}: "
                f"{len(enriched)} chunks | overlap: {avg_overlap_pct:.1f}% | {chunk_chars} chars"
            )

        except Exception as e:
            logger.error(f"❌ [{idx}/{len(parsed_files)}] {parsed_file.name}: {e}")

    if all_chunks:
        with open(output_dir / "_all_chunks.json", "w", encoding="utf-8") as f:
            json.dump(all_chunks, f, ensure_ascii=False, indent=2)

    avg_len = total_chars / total_chunks if total_chunks else 0
    avg_overlap_pct = (total_overlap / total_chars * 100) if total_chars else 0

    logger.info(
        f"\n✅ Chunking terminé:\n"
        f"   • {total_chunks} chunks | {avg_len:.0f} chars/chunk\n"
        f"   • Overlap moyen: {avg_overlap_pct:.1f}%\n"
        f"   • {processed_count}/{len(parsed_files)} fichiers traités"
    )

    return {
        "total_chunks": total_chunks,
        "avg_chunk_length": avg_len,
        "processed_files": processed_count,
        "avg_overlap_pct": avg_overlap_pct,
    }