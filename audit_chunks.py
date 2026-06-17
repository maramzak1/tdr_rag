import json
import re
from pathlib import Path
from collections import defaultdict

chunks_path = Path("data/chunks/_all_chunks.json")

with open(chunks_path, encoding="utf-8") as f:
    chunks = json.load(f)

errors = {
    "preamble_in_path": 0,
    "path_in_text": 0,
    "title_in_text": 0,
    "no_overlap": 0,
    "pagination": 0,
    "too_long": 0,
}

examples_no_overlap = []


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def tail_overlap(text: str, n: int = 80) -> str:
    text = norm(text)

    if len(text) <= n:
        return text

    return text[-n:]


by_doc = defaultdict(list)

for c in chunks:
    doc_id = (
        c.get("document_id")
        or c.get("metadata", {}).get("document_id")
        or c.get("metadata", {}).get("filename")
        or "__unknown__"
    )
    by_doc[doc_id].append(c)


# ─────────────────────────────────────────────────────────────
# AUDIT GLOBAL
# ─────────────────────────────────────────────────────────────

for c in chunks:
    text = c.get("text", "") or ""
    text_norm = norm(text)
    path = c.get("section_path", "") or ""
    section = c.get("section", "") or ""

    if "[Préambule] >" in path:
        errors["preamble_in_path"] += 1

    # Vrai path injecté : seulement si chemin hiérarchique complet avec >
    if path and " > " in path and norm(path) in text_norm:
        errors["path_in_text"] += 1

    # Titre injecté en début de texte
    if section and norm(section) and text_norm.startswith(norm(section)):
        errors["title_in_text"] += 1

    # Pagination OCR
    if re.search(r"P\s*a\s*g\s*e\s*\d+\s*[|/]\s*\d+", text, re.I):
        errors["pagination"] += 1

    if re.search(r"(?im)^\s*Page\s+\d+\s*(?:[|/]|sur)\s*\d+\s*$", text):
        errors["pagination"] += 1

    if re.search(r"\bPage\s+\d+\s*(?:[|/]|sur)\s*\d+\b", text, re.I):
        errors["pagination"] += 1

    if len(text) > 1500:
        errors["too_long"] += 1


# ─────────────────────────────────────────────────────────────
# AUDIT OVERLAP PAR DOCUMENT
# ─────────────────────────────────────────────────────────────

for doc_id, doc_chunks in by_doc.items():
    doc_chunks = sorted(doc_chunks, key=lambda x: x.get("chunk_index", 0))

    for i in range(1, len(doc_chunks)):
        prev = doc_chunks[i - 1].get("text", "")
        cur = doc_chunks[i].get("text", "")

        if not prev or not cur:
            continue

        prev_tail = tail_overlap(prev, 80)
        cur_head = norm(cur[:700])

        if prev_tail and prev_tail not in cur_head:
            errors["no_overlap"] += 1

            if len(examples_no_overlap) < 10:
                examples_no_overlap.append(
                    {
                        "document_id": doc_id,
                        "prev_chunk": doc_chunks[i - 1].get("chunk_index"),
                        "cur_chunk": doc_chunks[i].get("chunk_index"),
                        "prev_tail": prev[-250:],
                        "cur_head": cur[:350],
                    }
                )


# ─────────────────────────────────────────────────────────────
# SORTIE
# ─────────────────────────────────────────────────────────────

print("AUDIT CHUNKS")
print("============")

for k, v in errors.items():
    print(f"{k}: {v}")

print(f"Total chunks: {len(chunks)}")
print(f"Total documents: {len(by_doc)}")

if examples_no_overlap:
    print("\nEXEMPLES NO OVERLAP")
    print("===================")

    for ex in examples_no_overlap:
        print("\nDOC:", ex["document_id"])
        print("PREV:", ex["prev_chunk"], "CUR:", ex["cur_chunk"])
        print("PREV_TAIL:", repr(ex["prev_tail"]))
        print("CUR_HEAD:", repr(ex["cur_head"]))