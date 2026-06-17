const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  HeadingLevel, AlignmentType, BorderStyle, WidthType, ShadingType,
  LevelFormat, PageNumber, Header, Footer
} = require('docx');
const fs = require('fs');

const COLOR_PRIMARY = "1F4E79";
const COLOR_ACCENT  = "2E75B6";
const COLOR_LIGHT   = "DEEAF1";
const COLOR_GRAY    = "F2F2F2";

function heading1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    children: [new TextRun({ text, bold: true, color: COLOR_PRIMARY, size: 28, font: "Arial" })],
    spacing: { before: 320, after: 160 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: COLOR_ACCENT, space: 4 } },
  });
}

function heading2(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_2,
    children: [new TextRun({ text, bold: true, color: COLOR_ACCENT, size: 24, font: "Arial" })],
    spacing: { before: 240, after: 120 },
  });
}

function para(text, opts = {}) {
  return new Paragraph({
    children: [new TextRun({ text, size: 22, font: "Arial", ...opts })],
    spacing: { before: 80, after: 80 },
    alignment: opts.justify ? AlignmentType.JUSTIFIED : AlignmentType.LEFT,
  });
}

function bullet(text) {
  return new Paragraph({
    numbering: { reference: "bullets", level: 0 },
    children: [new TextRun({ text, size: 22, font: "Arial" })],
    spacing: { before: 40, after: 40 },
  });
}

function tableHeaderRow(cells) {
  return new TableRow({
    children: cells.map(c => new TableCell({
      borders: cellBorder(),
      shading: { fill: COLOR_PRIMARY, type: ShadingType.CLEAR },
      margins: { top: 80, bottom: 80, left: 120, right: 120 },
      children: [new Paragraph({
        children: [new TextRun({ text: c, bold: true, color: "FFFFFF", size: 20, font: "Arial" })],
        alignment: AlignmentType.CENTER,
      })],
      width: { size: Math.floor(9360 / cells.length), type: WidthType.DXA },
    })),
  });
}

function tableRow(cells, shade = false) {
  return new TableRow({
    children: cells.map(c => new TableCell({
      borders: cellBorder(),
      shading: { fill: shade ? COLOR_GRAY : "FFFFFF", type: ShadingType.CLEAR },
      margins: { top: 80, bottom: 80, left: 120, right: 120 },
      children: [new Paragraph({
        children: [new TextRun({ text: c, size: 20, font: "Arial" })],
      })],
      width: { size: Math.floor(9360 / cells.length), type: WidthType.DXA },
    })),
  });
}

function cellBorder() {
  const b = { style: BorderStyle.SINGLE, size: 1, color: "CCCCCC" };
  return { top: b, bottom: b, left: b, right: b };
}

function makeTable(headers, rows) {
  return new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: headers.map(() => Math.floor(9360 / headers.length)),
    rows: [
      tableHeaderRow(headers),
      ...rows.map((r, i) => tableRow(r, i % 2 === 1)),
    ],
  });
}

function separator() {
  return new Paragraph({
    children: [],
    spacing: { before: 120, after: 120 },
  });
}

const doc = new Document({
  numbering: {
    config: [{
      reference: "bullets",
      levels: [{
        level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
        style: { paragraph: { indent: { left: 720, hanging: 360 } } },
      }],
    }],
  },
  styles: {
    default: { document: { run: { font: "Arial", size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 28, bold: true, font: "Arial", color: COLOR_PRIMARY },
        paragraph: { spacing: { before: 320, after: 160 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 24, bold: true, font: "Arial", color: COLOR_ACCENT },
        paragraph: { spacing: { before: 240, after: 120 }, outlineLevel: 1 } },
    ],
  },
  sections: [{
    properties: {
      page: {
        size: { width: 11906, height: 16838 },
        margin: { top: 1440, right: 1134, bottom: 1440, left: 1134 },
      },
    },
    headers: {
      default: new Header({
        children: [
          new Paragraph({
            children: [
              new TextRun({ text: "Compte Rendu Technique — Système Agentic RAG TdR", size: 18, color: "888888", font: "Arial" }),
            ],
            alignment: AlignmentType.RIGHT,
            border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: COLOR_ACCENT, space: 4 } },
          }),
        ],
      }),
    },
    footers: {
      default: new Footer({
        children: [
          new Paragraph({
            children: [
              new TextRun({ text: "Confidentiel — ", size: 16, color: "888888", font: "Arial" }),
              new TextRun({ children: [PageNumber.CURRENT], size: 16, color: "888888", font: "Arial" }),
              new TextRun({ text: " / ", size: 16, color: "888888", font: "Arial" }),
              new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: "888888", font: "Arial" }),
            ],
            alignment: AlignmentType.CENTER,
            border: { top: { style: BorderStyle.SINGLE, size: 4, color: COLOR_ACCENT, space: 4 } },
          }),
        ],
      }),
    },
    children: [

      // ── PAGE DE TITRE ──
      new Paragraph({
        children: [new TextRun({ text: "COMPTE RENDU TECHNIQUE", bold: true, size: 44, color: COLOR_PRIMARY, font: "Arial" })],
        alignment: AlignmentType.CENTER,
        spacing: { before: 1440, after: 240 },
      }),
      new Paragraph({
        children: [new TextRun({ text: "Système Agentic RAG pour les Termes de Référence", size: 32, color: COLOR_ACCENT, font: "Arial" })],
        alignment: AlignmentType.CENTER,
        spacing: { before: 0, after: 480 },
      }),

      new Table({
        width: { size: 7200, type: WidthType.DXA },
        columnWidths: [3600, 3600],
        rows: [
          new TableRow({ children: [
            new TableCell({ borders: cellBorder(), shading: { fill: COLOR_LIGHT, type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Projet", bold: true, size: 20, font: "Arial" })] })] }),
            new TableCell({ borders: cellBorder(), shading: { fill: "FFFFFF", type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Agentic RAG TdR v1.0", size: 20, font: "Arial" })] })] }),
          ]}),
          new TableRow({ children: [
            new TableCell({ borders: cellBorder(), shading: { fill: COLOR_LIGHT, type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Date", bold: true, size: 20, font: "Arial" })] })] }),
            new TableCell({ borders: cellBorder(), shading: { fill: "FFFFFF", type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Juin 2025", size: 20, font: "Arial" })] })] }),
          ]}),
          new TableRow({ children: [
            new TableCell({ borders: cellBorder(), shading: { fill: COLOR_LIGHT, type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Technologie principale", bold: true, size: 20, font: "Arial" })] })] }),
            new TableCell({ borders: cellBorder(), shading: { fill: "FFFFFF", type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Python · FastAPI · ChromaDB · Ollama", size: 20, font: "Arial" })] })] }),
          ]}),
          new TableRow({ children: [
            new TableCell({ borders: cellBorder(), shading: { fill: COLOR_LIGHT, type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "Statut", bold: true, size: 20, font: "Arial" })] })] }),
            new TableCell({ borders: cellBorder(), shading: { fill: "FFFFFF", type: ShadingType.CLEAR }, margins: { top: 80, bottom: 80, left: 120, right: 120 }, width: { size: 3600, type: WidthType.DXA },
              children: [new Paragraph({ children: [new TextRun({ text: "En cours de développement", size: 20, font: "Arial" })] })] }),
          ]}),
        ],
      }),

      separator(), separator(),

      // ── 1. INTRODUCTION ──
      heading1("1. Introduction et objectifs du projet"),

      para("Ce compte rendu présente l'état d'avancement du développement d'un système de Retrieval-Augmented Generation (RAG) agentique dédié à l'analyse et à la recherche intelligente dans des Termes de Référence (TdR) d'appels d'offres.", { justify: true }),

      para("Le projet vise à construire un pipeline complet, de l'ingestion des documents PDF jusqu'à la génération de réponses synthétisées, en passant par l'extraction structurée de métadonnées, le chunking sémantique, l'indexation vectorielle et la recherche multi-requêtes augmentée par LLM.", { justify: true }),

      separator(),
      heading2("1.1 Contexte et besoins"),

      para("Les TdR constituent des documents essentiels pour les consultants et organisations cherchant des missions de développement international. Leur volume, leur hétérogénéité (langues multiples, formats variables) et leur richesse sémantique rendent leur exploration manuelle laborieuse. L'objectif est d'automatiser cette exploration via une interface de recherche intelligente.", { justify: true }),

      separator(),
      heading2("1.2 Périmètre fonctionnel"),

      bullet("Ingestion automatique de PDFs (scannés ou numériques)"),
      bullet("Classification des documents TdR vs non-TdR"),
      bullet("Extraction de métadonnées structurées (bailleur, pays, domaine, profils, livrables…)"),
      bullet("Chunking sémantique avec overlap"),
      bullet("Indexation vectorielle dans ChromaDB"),
      bullet("Recherche sémantique multi-requêtes avec fusion RRF"),
      bullet("Génération de réponses synthétisées via LLM (Ollama)"),
      bullet("API REST exposée via FastAPI"),

      separator(),

      // ── 2. ARCHITECTURE ──
      heading1("2. Architecture générale du système"),

      para("L'architecture suit un modèle de pipeline en couches successives. Chaque couche est indépendante et interchangeable, ce qui garantit la maintenabilité et l'extensibilité du système.", { justify: true }),

      separator(),
      heading2("2.1 Pipeline de traitement des documents"),

      makeTable(
        ["Étape", "Module", "Description"],
        [
          ["1 – Extraction PDF", "pdf_extractor.py", "Extraction texte par PyMuPDF, OCR Tesseract pour les pages scannées, correction des césures (4 types), détection de langue."],
          ["2 – Classification", "tdr_classifier.py", "Scoring multi-couches sans LLM. Signaux très forts (×4), forts (×2.5), faibles (×0.5). Blacklist nom/contenu. Seuil minimum : score ≥ 3.0 ET ≥ 1 signal fort."],
          ["3 – Parsing", "section_parser.py", "Détection des titres et sections par règles regex strictes. Produit une structure hiérarchique (level, page_start, page_end)."],
          ["4 – Chunking", "chunk_documents.py", "Chunking sémantique v5 : MAX 800 chars, MIN 300 chars avec fusion, overlap de 2 phrases (≤ 400 chars), aligné sur début de phrase."],
          ["5 – Extraction métadonnées", "metadata_extractor.py", "Extraction 100% règles regex v6 : domaine, bailleur, pays, région, profils, compétences, durée, budget, date limite, livrables."],
          ["6 – Indexation vectorielle", "vector_store_service.py", "ChromaDB avec HNSW cosine similarity. Embedding all-MiniLM-L6-v2 (dim. 384). Batches de 100. Upsert incrémental."],
        ]
      ),

      separator(),
      heading2("2.2 Pipeline de recherche (AgentRAG)"),

      para("L'agent RAG orchestre la recherche en 8 étapes successives, avec traçabilité complète de chaque action :", { justify: true }),

      makeTable(
        ["Étape", "Action", "Détail technique"],
        [
          ["1", "Classification d'intention", "Appel LLM pour identifier les entités (pays, domaine, bailleur, type_mission) dans la requête."],
          ["2", "Expansion de requête", "Génération de N reformulations (défaut : 3) en FR/EN avec synonymes et termes techniques."],
          ["3", "Retrieval multi-requêtes", "Recherche vectorielle sur top_k × 5 chunks pour chaque requête expandée."],
          ["4", "Filtrage post-retrieval", "Filtrage par pays et domaine sur les métadonnées réelles (ChromaDB ne supporte pas $contains sur strings)."],
          ["5", "Reranking", "Fusion linéaire : 70% similarité cosine re-calculée + 30% score initial."],
          ["6", "Agrégation par document", "Score pondéré décroissant (poids 1.0 / 0.7 / 0.4 / 0.3 / 0.2) sur les meilleurs chunks de chaque TdR."],
          ["7", "Génération de réponse LLM", "Prompt RAG structuré sur les 5 meilleurs chunks en contexte."],
          ["8", "Missions similaires", "Centroïde des embeddings du document de référence → recherche par similarité."],
        ]
      ),

      separator(),

      // ── 3. COMPOSANTS TECHNIQUES ──
      heading1("3. Description des composants techniques"),

      heading2("3.1 Extraction PDF (pdf_extractor.py — v4)"),
      para("Le module gère deux types de documents :", { justify: true }),
      bullet("Documents numériques natifs : extraction directe via PyMuPDF (fitz)."),
      bullet("Documents scannés : OCR Tesseract multilingue (fra+eng+deu) à 300 DPI."),
      para("La v4 applique la correction des césures en PREMIER, avant tout autre nettoyage. Quatre types de césures sont traités : tiret strict en fin de ligne, tiret avec espaces, double saut de ligne, codes alphanumériques (RN5-\\nRN19 → RN5-RN19). Une liste de mots composés légitimes protège les préfixes non-, sous-, co-, etc.", { justify: true }),

      separator(),
      heading2("3.2 Classifieur TdR (tdr_classifier.py — v3)"),
      para("Le classifieur fonctionne entièrement par règles regex, sans recours au LLM. Son architecture repose sur trois niveaux de signaux :", { justify: true }),
      bullet("Signaux très forts (poids ×4) : 'termes de référence', 'appel d'offres', 'terms of reference', etc."),
      bullet("Signaux forts (poids ×2.5) : 'profil recherché', 'livrables attendus', 'date limite de soumission', 'honoraires', etc."),
      bullet("Signaux faibles (poids ×0.5) : 'livrable', 'consultant', 'prestataire', etc."),
      para("La règle clé de la v3 exige au moins 1 signal fort ou très fort pour valider un document comme TdR, empêchant les faux positifs générés par une accumulation de mots génériques. Les signaux négatifs (restaurant, facture, catalogue, slides, fiches techniques) peuvent pénaliser jusqu'à -5.0.", { justify: true }),

      separator(),
      heading2("3.3 Parser de sections (section_parser.py)"),
      para("La détection des titres applique des règles strictes pour éviter les faux positifs : numérotation hiérarchique (1. / 1.1 / 1.1.1), titres en ALLCAPS courts, titres avec colon correspondant à un mot-clé TdR, titres en gras OCR (délimiteurs **).", { justify: true }),
      para("Des filtres négatifs éliminent les fragments (phrases verbales, parenthèses non équilibrées, abréviations, numéros de téléphone, adresses, lignes de table des matières). Une blacklist de mots ambigus ('mission', 'durée', 'budget') requiert une numérotation explicite pour être considérés comme titres.", { justify: true }),

      separator(),
      heading2("3.4 Chunking sémantique (chunk_documents.py — v5)"),
      para("Le chunking utilise la tokenisation de phrases NLTK (punkt_tab/french) comme unité de base. Les paramètres sont les suivants :", { justify: true }),
      makeTable(
        ["Paramètre", "Valeur", "Rôle"],
        [
          ["MAX_CHARS", "800 caractères", "Taille maximale d'un chunk"],
          ["MIN_CHARS", "300 caractères", "Seuil de fusion des micro-chunks"],
          ["OVERLAP_SENTENCES", "2 phrases", "Recouvrement sémantique entre chunks"],
          ["OVERLAP_CHARS_MAX", "400 caractères", "Limite de longueur de l'overlap"],
        ]
      ),
      para("L'overlap est calculé une seule fois après finalisation d'un chunk et garantit un début propre sur une majuscule. Les micro-chunks (< MIN_CHARS) sont fusionnés avec le chunk précédent ou suivant.", { justify: true }),

      separator(),
      heading2("3.5 Extraction de métadonnées (metadata_extractor.py — v6)"),
      para("L'extraction des métadonnées fonctionne entièrement par règles regex, sans LLM. Les champs extraits couvrent :", { justify: true }),
      bullet("Domaine : 15 catégories (élevage, agriculture, santé, infrastructure, numérique, gouvernance, etc.) avec scoring par fréquence et poids des termes."),
      bullet("Bailleur : liste de 30+ organisations (DGD, Enabel, Banque Mondiale, AFD, UE, PNUD, FAD, USAID, etc.) avec priorité DGD et word boundary."),
      bullet("Pays : 50+ pays africains et autres avec normalisation des variantes."),
      bullet("Compétences : liste blanche canonique de 20 compétences normalisées."),
      bullet("Profils : map de normalisation évitant doublons et troncatures."),
      bullet("Budget, durée, date limite : regex spécialisées (format européen 13.872.901,26 €)."),

      separator(),
      heading2("3.6 Store vectoriel (vector_store_service.py)"),
      para("ChromaDB est utilisé en mode persistant (PersistentClient) avec l'espace métrique cosine (HNSW). Les vecteurs sont produits par all-MiniLM-L6-v2 (dimension 384), avec normalisation L2 permettant le produit scalaire direct.", { justify: true }),
      para("Les métadonnées scalaires (domaine, bailleur, type_mission, langue) sont indexées pour le filtrage ChromaDB. Les champs de type liste (pays, compétences) sont sérialisés en JSON string et filtrés en post-processing dans l'agent, ChromaDB ne supportant pas $contains sur les chaînes.", { justify: true }),

      separator(),
      heading2("3.7 Service LLM (llm_service.py)"),
      para("Le service dialogue avec Ollama via son API HTTP (/api/chat). Le modèle par défaut est llama3.2:3b (configurable). Trois fonctions spécialisées sont implémentées :", { justify: true }),
      bullet("expand_query() : génère N reformulations en JSON avec température 0.3."),
      bullet("extract_metadata() : extraction structurée avec température 0.0 (déterministe), tronquant le texte à 6000 chars en prenant les premiers et derniers tiers."),
      bullet("classify_query_intent() : détecte l'intention et les entités de la requête pour guider les filtres."),
      para("Un mécanisme de parsing JSON robuste nettoie les artefacts LLM (blocs markdown ```json ```) et utilise une extraction regex de fallback.", { justify: true }),

      separator(),
      heading2("3.8 Service de métadonnées (metadata_service.py)"),
      para("Le service implémente une stratégie de chargement à trois niveaux de priorité : (1) fichiers individuels JSON dans data/metadata/, (2) cache consolidé metadata_cache.json, (3) extraction LLM en fallback. Ce design permet de pré-charger les métadonnées hors ligne et d'éviter des appels LLM redondants lors des démarrages.", { justify: true }),

      separator(),

      // ── 4. API REST ──
      heading1("4. API REST — FastAPI"),

      para("L'application est exposée via FastAPI avec documentation Swagger automatique (/docs). Les routes principales sont :", { justify: true }),

      makeTable(
        ["Méthode", "Route", "Description"],
        [
          ["GET", "/api/v1/health", "Health check des services (embedding, LLM, ChromaDB)."],
          ["POST", "/api/v1/search", "Recherche RAG complète avec expansion, reranking et réponse LLM."],
          ["GET", "/api/v1/documents", "Liste paginée des TdR indexés avec filtres domaine/bailleur/pays."],
          ["GET", "/api/v1/documents/{doc_id}", "Détail d'un TdR (métadonnées + 5 premiers chunks)."],
          ["GET", "/api/v1/similar/{doc_id}", "Top-K missions similaires par similarité cosine sur centroïde."],
          ["GET", "/api/v1/filters", "Valeurs disponibles pour les dropdowns du frontend."],
          ["POST", "/api/v1/ingest/trigger", "Déclenche l'indexation en tâche de fond (BackgroundTasks)."],
          ["GET", "/api/v1/ingest/status", "Statut courant du pipeline d'ingestion."],
        ]
      ),

      separator(),
      para("Les middlewares configurés sont : CORS (origines configurables), GZip (seuil 1000 bytes), et un middleware de timing X-Process-Time-Ms sur chaque réponse. La recherche est exécutée dans un thread pool (loop.run_in_executor) pour ne pas bloquer l'event loop asyncio.", { justify: true }),

      separator(),

      // ── 5. DÉPLOIEMENT ──
      heading1("5. Déploiement et configuration"),

      heading2("5.1 Docker"),
      para("Le Dockerfile utilise un build multi-étapes (builder + production) basé sur python:3.11-slim. La séparation permet de n'embarquer que les packages Python sans les outils de compilation. Un utilisateur non-root (appuser, UID 1000) est créé pour la sécurité. Le serveur démarre avec uvicorn en 2 workers sur le port 8000.", { justify: true }),

      separator(),
      heading2("5.2 Configuration (settings.py)"),
      para("La configuration centrale utilise pydantic-settings avec surcharge par variables d'environnement ou fichier .env. Les paramètres clés sont :", { justify: true }),
      makeTable(
        ["Paramètre", "Valeur par défaut", "Description"],
        [
          ["LLM_MODEL", "llama3.2:3b", "Modèle LLM Ollama"],
          ["EMBEDDING_MODEL", "all-MiniLM-L6-v2", "Modèle d'embedding sentence-transformers"],
          ["EMBEDDING_DIMENSION", "384", "Dimension des vecteurs"],
          ["TOP_K_RETRIEVAL", "20", "Chunks récupérés avant reranking"],
          ["TOP_K_RERANK", "10", "Chunks conservés après reranking"],
          ["SIMILARITY_THRESHOLD", "0.30", "Score cosine minimum"],
          ["CHUNK_SIZE", "512 tokens", "Taille cible des chunks"],
          ["CHUNK_OVERLAP", "64 tokens", "Overlap de configuration"],
          ["QUERY_EXPANSION_N", "3", "Nombre de reformulations"],
        ]
      ),

      separator(),

      // ── 6. SCHÉMAS DE DONNÉES ──
      heading1("6. Modèles de données"),

      para("Les modèles Pydantic définis dans schemas.py structurent l'ensemble des échanges de données :", { justify: true }),
      bullet("TDRMetadata : métadonnées complètes d'un TdR (titre, domaine, pays, bailleur, profils, compétences, livrables, calendrier, budget)."),
      bullet("ExpertProfile : profil expert requis (titre, niveau, domaines, qualifications, expérience, langues)."),
      bullet("Chunk / ChunkWithScore : unité de texte avec score de similarité et rang."),
      bullet("SearchRequest / SearchFilters : requête utilisateur avec filtres avancés (domaine, pays, bailleur, type_mission, dates, langue)."),
      bullet("SearchResponse : réponse complète incluant résultats, requêtes expandées, missions similaires, réponse LLM et trace agent."),
      bullet("AgentState / AgentAction : état courant et historique des actions de l'agent."),
      bullet("IndexingStatus : suivi du pipeline d'ingestion (idle / running / done / error)."),

      separator(),

      // ── 7. POINTS TECHNIQUES NOTABLES ──
      heading1("7. Points techniques notables et décisions d'architecture"),

      makeTable(
        ["Problème", "Solution retenue"],
        [
          ["ChromaDB ne supporte pas $contains sur les listes stockées en string JSON", "Filtrage pays et domaine déplacé en post-retrieval dans l'agent, après chargement des métadonnées réelles."],
          ["Faux positifs TdR pour documents institutionnels génériques", "Classifieur v3 : exige ≥ 1 signal fort/très fort ET score ≥ 3.0. Blacklist contenu élargie."],
          ["Césures dans les PDFs scannés cassant les mots", "fix_hyphen_eol() appliqué EN PREMIER (avant nettoyage), traitant 4 types de césures dont codes alphanumériques."],
          ["Micro-chunks trop courts dégradant la qualité de retrieval", "Fusion des chunks < MIN_CHARS (300 chars) avec le chunk précédent ou suivant."],
          ["Overlap commençant au milieu d'un mot", "Alignement systématique de l'overlap sur le début d'une phrase (majuscule après . ! ?)."],
          ["Titres de sections faussement détectés", "Règles strictes : blacklist de mots ambigus, rejet des phrases verbales, des fragments courts terminés par '.', des acronymes seuls."],
          ["Appels LLM redondants à chaque démarrage", "Stratégie de cache à 3 niveaux : dossier metadata/, cache consolidé JSON, LLM en fallback uniquement."],
          ["Blocage de l'event loop asyncio lors des appels LLM synchrones", "Exécution dans un thread pool via loop.run_in_executor()."],
          ["Filtrage trop strict retournant 0 résultats", "Fallback automatique : si 0 chunk après filtrage pays, on retourne tous les chunks sans filtre pays."],
        ]
      ),

      separator(),

      // ── 8. ÉTAT D'AVANCEMENT ──
      heading1("8. État d'avancement et travaux en cours"),

      heading2("8.1 Composants complétés"),
      bullet("Pipeline d'extraction PDF avec OCR et correction de césures (v4)"),
      bullet("Classifieur TdR sans LLM avec blacklists et signaux multi-niveaux (v3)"),
      bullet("Parser de sections avec règles strictes anti-faux-positifs"),
      bullet("Chunking sémantique avec overlap aligné sur phrases (v5)"),
      bullet("Extracteur de métadonnées par règles regex (v6)"),
      bullet("Service d'embedding avec cache singleton et batch encoding"),
      bullet("Store vectoriel ChromaDB avec indexation incrémentale et recherche multi-requêtes (RRF)"),
      bullet("Agent RAG en 8 étapes avec trace complète"),
      bullet("API REST FastAPI avec 8 routes, CORS, GZip, timing"),
      bullet("Configuration centralisée pydantic-settings"),
      bullet("Logger structuré (JSON production / texte coloré développement)"),
      bullet("Dockerisation multi-étapes"),

      separator(),
      heading2("8.2 Travaux en cours et axes d'amélioration"),
      bullet("Tests unitaires et d'intégration : les modules contiennent des fonctions _run_tests() à formaliser en suites pytest."),
      bullet("Frontend de recherche : l'API expose les filtres dynamiques et la recherche, mais l'interface utilisateur n'est pas encore développée."),
      bullet("Évaluation de la qualité RAG : métriques de précision/rappel sur un corpus annoté de TdR."),
      bullet("Support multilingue étendu : les modèles d'embedding et LLM gèrent FR/EN mais l'arabe (AR) mérite validation."),
      bullet("Optimisation du reranking : le modèle de reranking actuel est basé sur l'embedding ; un cross-encoder dédié améliorerait la précision."),
      bullet("Gestion de la concurrence : le pipeline d'ingestion est mono-thread ; une parallélisation par batch améliorerait les performances."),

      separator(),

      // ── 9. STACK TECHNIQUE ──
      heading1("9. Stack technique"),

      makeTable(
        ["Couche", "Technologie", "Version / Remarque"],
        [
          ["Framework API", "FastAPI", "Async, Swagger auto, BackgroundTasks"],
          ["Serveur ASGI", "Uvicorn", "2 workers, port 8000"],
          ["LLM", "Ollama + llama3.2:3b", "Configurable via LLM_MODEL"],
          ["Embedding", "sentence-transformers/all-MiniLM-L6-v2", "Dim. 384, cosine similarity"],
          ["Vector DB", "ChromaDB", "HNSW cosine, PersistentClient"],
          ["PDF", "PyMuPDF (fitz) + Tesseract", "OCR multilingue fra+eng+deu"],
          ["NLP", "NLTK (punkt_tab/french)", "Tokenisation de phrases"],
          ["Validation", "Pydantic v2", "Schémas et settings"],
          ["HTTP client", "httpx", "Sync + async pour Ollama"],
          ["Conteneurisation", "Docker multi-stage", "python:3.11-slim, non-root"],
          ["Détection langue", "langdetect", "FR, EN, DE, AR, other"],
        ]
      ),

      separator(),

      // ── CONCLUSION ──
      heading1("10. Conclusion"),

      para("Le système Agentic RAG TdR constitue une solution complète et modulaire pour la recherche intelligente dans des documents d'appels d'offres. Chaque composant du pipeline a fait l'objet d'itérations successives (v3 à v6 selon les modules) pour améliorer la précision et réduire les faux positifs.", { justify: true }),

      para("Les décisions architecturales clés — classifieur sans LLM, chunking sémantique avec overlap, filtrage post-retrieval pour contourner les limitations de ChromaDB, cache de métadonnées à trois niveaux — garantissent des performances correctes même en l'absence d'un LLM disponible.", { justify: true }),

      para("Les prochaines étapes prioritaires portent sur la mise en place d'une suite de tests formelle, le développement du frontend, et l'évaluation quantitative de la qualité de recherche sur un corpus de référence.", { justify: true }),

      separator(),
      new Paragraph({
        children: [new TextRun({ text: "— Fin du compte rendu technique —", size: 18, color: "888888", italics: true, font: "Arial" })],
        alignment: AlignmentType.CENTER,
        spacing: { before: 480 },
      }),
    ],
  }],
});

Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync('/mnt/user-data/outputs/compte_rendu_technique_RAG_TdR.docx', buf);
  console.log('Done.');
});