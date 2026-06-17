# 🔍 Agentic RAG — Termes de Référence

> Moteur de recherche sémantique intelligent pour les Termes de Référence d'appels d'offres de développement international.

[![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110-green?logo=fastapi)](https://fastapi.tiangolo.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-vector_store-orange)](https://www.trychroma.com)
[![Ollama](https://img.shields.io/badge/Ollama-LLM_local-purple)](https://ollama.ai)
[![Docker](https://img.shields.io/badge/Docker-multi--stage-blue?logo=docker)](https://docker.com)

---

## Table des matières

- [Vue d'ensemble](#-vue-densemble)
- [Architecture générale](#-architecture-générale)
- [Pipeline de traitement des documents](#-pipeline-de-traitement-des-documents)
- [Pipeline de recherche (AgentRAG)](#-pipeline-de-recherche-agentrag)
- [Structure du projet](#-structure-du-projet)
- [Description des modules](#-description-des-modules)
- [API REST](#-api-rest)
- [Modèles de données](#-modèles-de-données)
- [Configuration](#-configuration)
- [Installation et démarrage](#-installation-et-démarrage)
- [Déploiement Docker](#-déploiement-docker)
- [Stack technique](#-stack-technique)

---

## 🎯 Vue d'ensemble

Ce système permet d'**ingérer, indexer et interroger** des Termes de Référence (TdR) d'appels d'offres sous forme de fichiers PDF. Il combine :

- **Extraction intelligente** des PDFs (texte natif + OCR pour les scannés)
- **Classification automatique** TdR vs non-TdR sans LLM
- **Chunking sémantique** avec recouvrement aligné sur les phrases
- **Indexation vectorielle** dans ChromaDB
- **Recherche augmentée** par LLM (expansion de requête, reranking, réponse synthétisée)
- **API REST** complète exposée via FastAPI

Le système est conçu pour fonctionner **entièrement en local** (LLM via Ollama), sans dépendance à des API cloud.

---

## 🏛️ Architecture générale

```
┌─────────────────────────────────────────────────────────────────────┐
│                         PIPELINE D'INGESTION                        │
│                                                                     │
│  PDF bruts  ──►  Extraction  ──►  Classification  ──►  Parsing     │
│                  (fitz/OCR)       (règles regex)      (sections)    │
│                                                                     │
│                 Chunking  ──►  Métadonnées  ──►  Indexation        │
│                (sémantique)    (règles/LLM)     (ChromaDB)         │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       VECTOR STORE (ChromaDB)                       │
│                                                                     │
│   Chunks texte  +  Embeddings (all-MiniLM-L6-v2, dim 384)         │
│                 +  Métadonnées scalaires (domaine, bailleur…)       │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       PIPELINE DE RECHERCHE                         │
│                                                                     │
│  Requête  ──►  Intent  ──►  Expansion  ──►  Retrieval multi-query  │
│  ──►  Post-filter  ──►  Reranking  ──►  Agrégation  ──►  LLM      │
└─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────┐
│                           API REST (FastAPI)                         │
│    /search  /documents  /similar  /filters  /ingest  /health        │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 📥 Pipeline de traitement des documents

Le pipeline transforme un PDF brut en chunks indexés en 6 étapes successives.

### Étape 1 — Extraction PDF (`pdf_extractor.py` · v4)

```
PDF ──► Détection type page ──► Extraction texte / OCR
                                        │
                              ┌─────────▼─────────┐
                              │  correct_text()    │
                              │  1. fix_hyphen_eol │  ← EN PREMIER
                              │  2. fix_letter_nl  │
                              │  3. fix_dbl_space  │
                              │  4. clean_ocr_text │
                              │  5. clean_noise    │
                              └───────────────────-┘
```

- **Pages numériques** : extraction directe via PyMuPDF (`fitz`)
- **Pages scannées** : OCR Tesseract multilingue `fra+eng+deu` à 300 DPI
- **Correction des césures** : 4 types traités (tiret strict, tiret espacé, double saut de ligne, codes alphanumériques comme `RN5-\nRN19`)
- **Mots composés protégés** : `sous-traitance`, `non-respect`, `co-financement`… (liste blanche)

### Étape 2 — Classification TdR (`tdr_classifier.py` · v3)

Classifieur 100% règles, sans LLM. Scoring multi-couches :

| Signal | Poids | Exemples |
|--------|-------|----------|
| **Très fort** | +4.0 | `termes de référence`, `appel d'offres`, `terms of reference` |
| **Fort** | +2.5 | `profil recherché`, `livrables attendus`, `date limite de soumission`, `honoraires` |
| **Faible** | +0.5 | `livrable`, `consultant`, `prestataire` |
| **Négatif** | -1.5 à -5.0 | `menu du jour`, `facture n°`, `time-domain reflectometry`, `slide N` |

**Règle clé v3** : un document est TdR si et seulement si `score ≥ 3.0` **ET** `≥ 1 signal fort/très fort`. Les mots génériques seuls ne suffisent plus.

```
Seuil ≥ 8.0  →  TdR certain      (confiance ≥ 0.85)
Seuil ≥ 5.0  →  TdR probable     (confiance 0.75)
Seuil ≥ 3.0  →  TdR possible     (confiance 0.60)
Seuil < 3.0  →  Non-TdR
```

### Étape 3 — Parsing structurel (`section_parser.py`)

Détecte les titres et construit une hiérarchie de sections :

```
Document
├── [Préambule]
├── 1. CONTEXTE ET JUSTIFICATION          (level 1)
│   └── 1.1 Présentation du projet        (level 2)
├── 2. OBJECTIFS                          (level 1)
├── 3. PROFIL DU CONSULTANT               (level 1)
│   └── 3.1 Compétences requises          (level 2)
└── 4. LIVRABLES ET CALENDRIER            (level 1)
```

**Règles de détection des titres** :
- Numérotation hiérarchique : `1.` / `1.1` / `1.1.1`
- Chiffres romains : `I.` / `II.` / `III.`
- ALLCAPS courts (1–10 mots)
- Gras OCR (délimiteurs `**`)
- Mot-clé TdR suivi de deux-points

**Filtres anti-faux-positifs** : phrases verbales, parenthèses non équilibrées, acronymes seuls (`CIDE`, `PPIPEM`), numéros de téléphone, adresses, lignes de table des matières.

### Étape 4 — Chunking sémantique (`chunk_documents.py` · v5)

```
Texte ──► Tokenisation NLTK (phrases) ──► _build_chunks_smart()
                                                   │
                              ┌────────────────────▼──────────────────────┐
                              │  Accumulation jusqu'à MAX_CHARS (800)     │
                              │  Finalisation du chunk                    │
                              │  Calcul overlap (2 dernières phrases)     │
                              │  Overlap aligné sur majuscule (. ! ?)     │
                              │  Fusion micro-chunks (< MIN_CHARS 300)    │
                              └───────────────────────────────────────────┘
```

| Paramètre | Valeur | Rôle |
|-----------|--------|------|
| `MAX_CHARS` | 800 | Taille maximale d'un chunk |
| `MIN_CHARS` | 300 | Seuil de fusion des micro-chunks |
| `OVERLAP_SENTENCES` | 2 | Phrases de recouvrement |
| `OVERLAP_CHARS_MAX` | 400 | Taille max de l'overlap |

L'overlap est stocké séparément dans `overlap_text` et n'est jamais réinjecté dans les phrases du chunk suivant (évite la duplication).

### Étape 5 — Extraction de métadonnées (`metadata_extractor.py` · v6)

Extraction 100% règles regex, sans LLM :

| Champ | Méthode |
|-------|---------|
| `domaine` | Scoring fréquence sur 15 catégories (élevage, agriculture, santé, infrastructure, numérique…) |
| `bailleur` | Liste de 30+ organisations avec word boundary (DGD prioritaire) |
| `pays` | 50+ pays avec normalisation des variantes (`rdc` → `RD Congo`) |
| `region` | Inférence géographique (Afrique de l'Ouest, Grands Lacs, Maghreb…) |
| `profils` | Map de normalisation (élimine doublons et troncatures) |
| `competences` | Liste blanche de 20 compétences canoniques |
| `duree` | Regex `environ 45 jours`, `6 mois`… |
| `budget` | Format européen `13.872.901,26 €` + formats `USD`, `FCFA` |
| `date_limite` | Date textuelle prioritaire, puis format `DD/MM/YYYY` |

### Étape 6 — Indexation vectorielle (`vector_store_service.py`)

```
Chunks ──► Embedding all-MiniLM-L6-v2 (dim 384) ──► ChromaDB
                                                          │
                                              Collection HNSW cosine
                                              + métadonnées scalaires
                                              + listes JSON sérialisées
```

- Embedding avec normalisation L2 → similarité cosine = produit scalaire direct
- Upsert incrémental (skip des chunks déjà présents)
- Batches de 100 chunks

> **Limitation ChromaDB** : les champs de type liste (`pays`, `competences`) sont sérialisés en JSON string. Le filtrage par pays est donc effectué en post-processing dans l'agent plutôt qu'au niveau du store.

---

## 🤖 Pipeline de recherche (AgentRAG)

L'agent orchestre la recherche en 8 étapes avec traçabilité complète (`agent_trace`).

```
Requête utilisateur
        │
        ▼
┌───────────────────┐
│ 1. Classify Intent │  →  Extraction entités LLM (pays, domaine, bailleur…)
└────────┬──────────┘
         │
         ▼
┌───────────────────┐
│ 2. Query Expansion │  →  N reformulations FR/EN avec synonymes techniques
└────────┬──────────┘
         │
         ▼
┌───────────────────────┐
│ 3. Multi-Query Retrieval│  →  top_k×5 chunks par requête, fusion RRF
└──────────┬────────────┘
           │
           ▼
┌──────────────────────┐
│ 4. Post-Filter       │  →  Filtrage pays/domaine sur métadonnées réelles
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ 5. Reranking         │  →  70% cosine + 30% score initial
└──────────┬───────────┘
           │
           ▼
┌───────────────────────┐
│ 6. Document Aggregation│  →  Score pondéré (1.0/0.7/0.4/0.3/0.2) par TdR
└──────────┬────────────┘
           │
           ▼
┌──────────────────────┐
│ 7. LLM Answer        │  →  Réponse synthétisée sur les 5 meilleurs chunks
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ 8. Similar Missions  │  →  Centroïde embeddings → top-K missions proches
└──────────────────────┘
```

### Fusion RRF (Reciprocal Rank Fusion)

Pour la recherche multi-requêtes, les scores sont fusionnés par RRF :

```
score_final = Σ  1 / (k + rank_i)   avec k = 60
```

Le score final d'un chunk combine le score RRF pondéré et son meilleur score de similarité :

```
score = rrf_score × 10 + max_cosine_score × 0.1
```

---

## 📁 Structure du projet

```
.
├── app/
│   ├── agents/
│   │   └── rag_agent.py          # Agent RAG principal (8 étapes)
│   ├── api/
│   │   └── main.py               # Application FastAPI + routes
│   ├── models/
│   │   └── schemas.py            # Modèles Pydantic
│   ├── services/
│   │   ├── embedding_service.py  # Embedding all-MiniLM-L6-v2
│   │   ├── llm_service.py        # Service Ollama (sync + async)
│   │   ├── metadata_service.py   # Gestion métadonnées (cache 3 niveaux)
│   │   └── vector_store_service.py  # ChromaDB
│   └── utils/
│       └── logger.py             # Logger structuré (JSON/texte coloré)
│
├── scripts/
│   ├── pdf_extractor.py          # Extraction PDF + OCR (v4)
│   ├── tdr_classifier.py         # Classifieur TdR sans LLM (v3)
│   ├── section_parser.py         # Parser de sections
│   ├── chunk_documents.py        # Chunking sémantique (v5)
│   └── metadata_extractor.py    # Extraction métadonnées regex (v6)
│
├── config/
│   └── settings.py               # Configuration centralisée pydantic-settings
│
├── data/
│   ├── raw/                      # PDFs sources
│   ├── extracted/                # JSONs extraits (pages + texte)
│   ├── parsed/                   # JSONs parsés (sections hiérarchiques)
│   ├── chunks/                   # JSONs des chunks
│   ├── metadata/                 # Métadonnées pré-extraites par doc
│   └── chroma_db/                # Base vectorielle ChromaDB
│
├── cache/
│   └── metadata_cache.json       # Cache consolidé des métadonnées
│
├── Dockerfile.backend            # Build multi-stage Python 3.11-slim
├── docker-compose.yml
└── .env.example
```

---

## 🔧 Description des modules

### `pdf_extractor.py` — Extraction PDF (v4)

Responsabilité : transformer un PDF en texte structuré page par page.

```python
# Usage
from scripts.pdf_extractor import extract_pdf, batch_extract

# Extraction d'un fichier
result = extract_pdf("data/raw/mon_tdr.pdf")
# result: { filename, pages: [{page_num, text, ocr, corrections}],
#           is_tdr, language, corrections_applied, title }

# Batch
summary = batch_extract("data/raw/", "data/extracted/")
```

### `tdr_classifier.py` — Classifieur (v3)

Responsabilité : décider si un document est un TdR.

```python
from scripts.tdr_classifier import classify_document

result = classify_document(text, filename="doc.pdf")
# result: { is_tdr: bool, confidence: float, score: float, reason: str }
```

### `section_parser.py` — Parser de sections

Responsabilité : structurer le texte en sections hiérarchiques.

```python
from scripts.section_parser import parse_document, batch_parse

parsed = parse_document(extracted_dict)
# parsed: { filename, sections: [{title, level, page_start, page_end, content}],
#           total_sections, is_tdr }
```

### `chunk_documents.py` — Chunking (v5)

Responsabilité : découper le texte en chunks sémantiques avec overlap.

```python
from scripts.chunk_documents import smart_chunk, batch_chunk

chunks = smart_chunk(text)
# chunks: [{ text, overlap_text, length, overlap_length, sentence_count, has_overlap }]
```

### `metadata_extractor.py` — Extraction métadonnées (v6)

Responsabilité : extraire les métadonnées structurées d'un TdR.

```python
from scripts.metadata_extractor import extract_metadata, batch_extract_metadata

meta = extract_metadata(parsed_doc)
# meta: { document_id, intitule, domaine, bailleur, pays, region,
#         profils, competences, objectif, livrables, duree, budget,
#         date_limite, langue_document, filename, num_pages }
```

### `embedding_service.py` — Service d'embedding

Responsabilité : encoder les textes en vecteurs.

```python
from app.services.embedding_service import get_embedding_service

emb = get_embedding_service()           # Singleton
vec = emb.encode_single("ma requête")  # shape (384,)
vecs = emb.encode(["texte 1", "texte 2"])  # shape (N, 384)
```

### `vector_store_service.py` — Store vectoriel

Responsabilité : indexer et rechercher des chunks dans ChromaDB.

```python
from app.services.vector_store_service import get_vector_store

vs = get_vector_store()
vs.index_chunks(chunks, metadata_map, reset=False)
results = vs.search("consultant évaluation santé Mali", top_k=20)
# results: [ChunkWithScore(chunk, score, rank)]
```

### `llm_service.py` — Service LLM

Responsabilité : appels Ollama pour l'expansion, l'extraction et la génération.

```python
from app.services.llm_service import get_llm_service

llm = get_llm_service()
expansion = llm.expand_query("consultant eau assainissement")
meta = llm.extract_metadata(texte_tdr)
answer = llm.generate_rag_answer(query, context_chunks)
```

### `metadata_service.py` — Gestion des métadonnées

Stratégie de chargement à **3 niveaux de priorité** :

```
1. data/metadata/*.json   ← Fichiers pré-extraits (priorité max)
        │
        ▼ (si absent)
2. cache/metadata_cache.json  ← Cache consolidé
        │
        ▼ (si absent)
3. LLM (Ollama)  ← Fallback extraction à la volée
```

---

## 🌐 API REST

L'API est documentée automatiquement sur `/docs` (Swagger UI) et `/redoc`.

### Routes disponibles

| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/api/v1/health` | Statut des services (embedding, LLM, ChromaDB) |
| `POST` | `/api/v1/search` | Recherche RAG complète |
| `GET` | `/api/v1/documents` | Liste paginée des TdR avec filtres |
| `GET` | `/api/v1/documents/{doc_id}` | Détail d'un TdR |
| `GET` | `/api/v1/similar/{doc_id}` | Missions similaires (centroïde) |
| `GET` | `/api/v1/filters` | Valeurs disponibles pour les dropdowns |
| `POST` | `/api/v1/ingest/trigger` | Lance l'indexation en arrière-plan |
| `GET` | `/api/v1/ingest/status` | Statut du pipeline d'ingestion |

### Exemple de recherche

```bash
curl -X POST http://localhost:8000/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "consultant senior évaluation programme eau Mali",
    "filters": {
      "pays": ["Mali"],
      "domaine": "eau"
    },
    "top_k": 5,
    "expand_query": true,
    "include_similar": true
  }'
```

**Réponse** :
```json
{
  "query": "consultant senior évaluation programme eau Mali",
  "expanded_queries": ["évaluateur WASH Afrique de l'Ouest", "expert eau potable assainissement"],
  "total_results": 3,
  "results": [
    {
      "doc_id": "TDR_Eval_Eau_Mali_2023",
      "title": "Évaluation du programme WASH au Mali",
      "score": 4.82,
      "rank": 1,
      "metadata": { "bailleur": "UNICEF", "pays": ["Mali"], ... },
      "expert_profiles": [...],
      "key_competences": ["suivi-évaluation", "eau potable", "français"]
    }
  ],
  "answer": "Sur la base des TdR disponibles, le programme WASH au Mali recherche...",
  "processing_time_ms": 1240.5,
  "agent_trace": [...]
}
```

### Paramètres de recherche

```json
{
  "query": "string (3–2000 chars)",
  "filters": {
    "domaine": "eau",
    "pays": ["Mali", "Niger"],
    "bailleur": "UNICEF",
    "type_mission": "Évaluation",
    "langue": "fr"
  },
  "top_k": 10,
  "expand_query": true,
  "include_similar": true
}
```

---

## 📐 Modèles de données

### `TDRMetadata`

```python
class TDRMetadata(BaseModel):
    doc_id: str
    source_file: str
    titre: Optional[str]
    langue: Optional[Language]          # fr | en | ar | other
    type_mission: Optional[MissionType] # Évaluation | Audit | Étude | …
    domaine: Optional[str]
    pays: List[str]
    bailleur: Optional[str]
    duree_mission: Optional[str]
    budget_indicatif: Optional[str]
    profils_experts: List[ExpertProfile]
    competences_cles: List[str]
    livrables: List[str]
    objectif_general: Optional[str]
```

### `SearchResponse`

```python
class SearchResponse(BaseModel):
    query: str
    expanded_queries: List[str]
    total_results: int
    results: List[TDRResult]
    similar_missions: List[SimilarMission]
    answer: Optional[str]          # Réponse LLM synthétisée
    processing_time_ms: float
    agent_trace: List[Dict]        # Historique des 8 étapes agent
```

---

## ⚙️ Configuration

Toutes les valeurs sont surchargeable via `.env` ou variables d'environnement.

```bash
cp .env.example .env
```

### Paramètres principaux

```env
# LLM
OLLAMA_BASE_URL=http://localhost:11434
LLM_MODEL=llama3.2:3b
LLM_TEMPERATURE=0.1
LLM_MAX_TOKENS=2048
LLM_TIMEOUT=600

# Embedding
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DIMENSION=384
EMBEDDING_BATCH_SIZE=64

# ChromaDB
VECTOR_DB_PATH=./data/chroma_db
CHROMA_COLLECTION_NAME=tdr_chunks

# Recherche
TOP_K_RETRIEVAL=20
TOP_K_RERANK=10
SIMILARITY_THRESHOLD=0.30
MAX_CONTEXT_CHUNKS=5
QUERY_EXPANSION_N=3

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=text   # "text" (dev coloré) | "json" (production)
```

---

## 🚀 Installation et démarrage

### Prérequis

- Python 3.11+
- [Ollama](https://ollama.ai) installé et le modèle téléchargé
- Tesseract OCR (pour les PDFs scannés)

```bash
# Installer Ollama et le modèle
ollama pull llama3.2:3b

# Installer Tesseract (Linux)
apt-get install tesseract-ocr tesseract-ocr-fra tesseract-ocr-deu
```

### Installation Python

```bash
git clone <repo>
cd agentic-rag-tdr

python -m venv .venv
source .venv/bin/activate  # Windows : .venv\Scripts\activate

pip install -r requirements.txt
```

### Pipeline d'ingestion complet

```bash
# 1. Extraire les PDFs
python scripts/pdf_extractor.py data/raw/ data/extracted/

# 2. Parser les sections
python scripts/section_parser.py   # lit data/extracted/, écrit data/parsed/

# 3. Chunker les documents
python scripts/chunk_documents.py  # lit data/parsed/, écrit data/chunks/

# 4. Extraire les métadonnées
python scripts/metadata_extractor.py  # lit data/parsed/, écrit data/metadata/
```

### Démarrer l'API

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Puis déclencher l'indexation via l'API :

```bash
curl -X POST http://localhost:8000/api/v1/ingest/trigger
```

### Tests unitaires des modules

```bash
python scripts/pdf_extractor.py --test
python scripts/tdr_classifier.py
python scripts/section_parser.py --test
python scripts/metadata_extractor.py --test
```

---

## 🐳 Déploiement Docker

```bash
# Build et démarrage
docker compose up --build

# Vérifier le statut
curl http://localhost:8000/api/v1/health
```

### Architecture Docker

```
docker-compose.yml
├── backend    (Dockerfile.backend — multi-stage)
│   ├── Stage builder : python:3.11-slim + dépendances
│   └── Stage production : code uniquement, utilisateur non-root (UID 1000)
└── ollama     (image officielle ollama/ollama)
```

---

## 🛠️ Stack technique

| Couche | Technologie | Rôle |
|--------|-------------|------|
| **Framework API** | FastAPI | Routes async, Swagger auto, BackgroundTasks |
| **Serveur ASGI** | Uvicorn | 2 workers, port 8000 |
| **LLM** | Ollama (`llama3.2:3b`) | Expansion, extraction, génération |
| **Embedding** | `all-MiniLM-L6-v2` | Vecteurs dim 384, cosine similarity |
| **Vector DB** | ChromaDB | HNSW cosine, PersistentClient |
| **Extraction PDF** | PyMuPDF + Tesseract | Texte natif + OCR multilingue |
| **NLP** | NLTK `punkt_tab` | Tokenisation de phrases |
| **Validation** | Pydantic v2 | Schémas, settings, parsing |
| **HTTP client** | httpx | Appels Ollama sync + async |
| **Détection langue** | langdetect | FR, EN, DE, AR |
| **Conteneurisation** | Docker multi-stage | Sécurité, taille minimale |

---

## 🔑 Décisions d'architecture notables

| Problème | Solution |
|----------|----------|
| ChromaDB ne supporte pas `$contains` sur les listes JSON | Filtrage `pays` et `domaine` en post-retrieval dans l'agent |
| Faux positifs TdR pour documents institutionnels | Classifieur v3 : ≥ 1 signal fort requis ET score ≥ 3.0 |
| Césures PDF cassant les mots | `fix_hyphen_eol()` appliqué EN PREMIER, 4 types traités |
| Micro-chunks dégradant le retrieval | Fusion automatique des chunks < 300 chars |
| Overlap commençant au milieu d'un mot | Alignement systématique sur majuscule après `.` `!` `?` |
| Appels LLM redondants au démarrage | Cache métadonnées à 3 niveaux (dossier → JSON → LLM) |
| Blocage event loop asyncio par les appels LLM | `loop.run_in_executor()` pour les appels synchrones |
| Filtrage trop strict → 0 résultats | Fallback automatique : retour sans filtre pays si 0 chunk |

---

## 📄 Licence

Ce projet est à usage interne. Voir `LICENSE` pour les détails.