"""
Modèles de données Pydantic pour le système Agentic RAG TdR.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum


# ─── Enums ──────────────────────────────────────────────────────────────────────

class Language(str, Enum):
    FR = "fr"
    EN = "en"
    AR = "ar"
    OTHER = "other"


class MissionType(str, Enum):
    EVALUATION = "Évaluation"
    AUDIT = "Audit"
    ETUDE = "Étude"
    ASSISTANCE_TECHNIQUE = "Assistance technique"
    FORMATION = "Formation"
    CONSEIL = "Conseil"
    RECHERCHE = "Recherche"
    SUPERVISION = "Supervision"
    AUTRE = "Autre"


class ExpertiseLevel(str, Enum):
    JUNIOR = "Junior"
    SENIOR = "Senior"
    EXPERT = "Expert"
    CHEF_EQUIPE = "Chef d'équipe"


# ─── Métadonnées TdR ─────────────────────────────────────────────────────────────

class ExpertProfile(BaseModel):
    """Profil d'expert requis dans le TdR."""
    titre: Optional[str] = None
    niveau: Optional[ExpertiseLevel] = None
    domaines_expertise: List[str] = Field(default_factory=list)
    qualifications: List[str] = Field(default_factory=list)
    experience_annees: Optional[int] = None
    experience_specifique: List[str] = Field(default_factory=list)
    langues: List[str] = Field(default_factory=list)
    nombre_experts: Optional[int] = None


class TDRMetadata(BaseModel):
    """Métadonnées structurées extraites d'un TdR."""
    # Identifiant
    doc_id: str
    source_file: str

    # Informations générales
    titre: Optional[str] = None
    langue: Optional[Language] = None
    type_mission: Optional[MissionType] = None
    domaine: Optional[str] = None          # ex: Agriculture, Santé, Education...
    secteur: Optional[str] = None          # sous-domaine
    objectif_general: Optional[str] = None

    # Localisation
    pays: List[str] = Field(default_factory=list)
    regions: List[str] = Field(default_factory=list)
    zones_intervention: List[str] = Field(default_factory=list)

    # Parties prenantes
    bailleur: Optional[str] = None         # ex: UE, Banque Mondiale, AFD...
    commanditaire: Optional[str] = None    # organisation qui lance l'appel
    beneficiaires: List[str] = Field(default_factory=list)

    # Calendrier
    date_debut: Optional[str] = None
    date_fin: Optional[str] = None
    duree_mission: Optional[str] = None
    date_limite_soumission: Optional[str] = None

    # Budget
    budget_indicatif: Optional[str] = None
    devise: Optional[str] = None

    # Profils & compétences
    profils_experts: List[ExpertProfile] = Field(default_factory=list)
    competences_cles: List[str] = Field(default_factory=list)
    methodes_requises: List[str] = Field(default_factory=list)

    # Livrables
    livrables: List[str] = Field(default_factory=list)

    # Scores
    confidence_score: Optional[float] = None
    extraction_date: Optional[datetime] = None

    class Config:
        use_enum_values = True


# ─── Chunks ──────────────────────────────────────────────────────────────────────

class Chunk(BaseModel):
    """Chunk de texte avec métadonnées."""
    id: str
    text: str
    overlap_text: str = ""
    length: int
    overlap_length: int = 0
    sentence_count: Optional[int] = None
    has_overlap: bool = False
    order: int = 0
    doc_id: str = ""           # extrait du chunk id
    metadata: Optional[TDRMetadata] = None


class ChunkWithScore(BaseModel):
    """Chunk avec score de similarité."""
    chunk: Chunk
    score: float
    rank: int = 0


# ─── Requêtes ────────────────────────────────────────────────────────────────────

class SearchFilters(BaseModel):
    """Filtres de recherche avancée."""
    domaine: Optional[str] = None
    pays: Optional[List[str]] = None
    bailleur: Optional[str] = None
    type_mission: Optional[str] = None
    date_debut_min: Optional[str] = None
    date_debut_max: Optional[str] = None
    langue: Optional[str] = None
    regions: Optional[List[str]] = None
    secteur: Optional[str] = None


class SearchRequest(BaseModel):
    """Requête de recherche utilisateur."""
    query: str = Field(..., min_length=3, max_length=2000,
                       description="Question ou mots-clés de recherche")
    filters: Optional[SearchFilters] = None
    top_k: int = Field(default=10, ge=1, le=50)
    include_similar: bool = True      # missions similaires
    expand_query: bool = True         # enrichissement de la requête
    language: Optional[str] = None


class QueryExpansion(BaseModel):
    """Résultat d'expansion de requête."""
    original_query: str
    expanded_queries: List[str]
    reasoning: Optional[str] = None


# ─── Résultats ───────────────────────────────────────────────────────────────────

class TDRResult(BaseModel):
    """Résultat d'une mission TdR."""
    doc_id: str
    title: Optional[str] = None
    score: float
    rank: int
    metadata: Optional[TDRMetadata] = None
    relevant_chunks: List[ChunkWithScore] = Field(default_factory=list)
    summary: Optional[str] = None
    expert_profiles: List[ExpertProfile] = Field(default_factory=list)
    key_competences: List[str] = Field(default_factory=list)


class SimilarMission(BaseModel):
    """Mission similaire."""
    doc_id: str
    title: Optional[str] = None
    similarity_score: float
    domaine: Optional[str] = None
    pays: List[str] = Field(default_factory=list)
    bailleur: Optional[str] = None


class SearchResponse(BaseModel):
    """Réponse complète à une recherche."""
    query: str
    expanded_queries: List[str] = Field(default_factory=list)
    total_results: int
    results: List[TDRResult]
    similar_missions: List[SimilarMission] = Field(default_factory=list)
    answer: Optional[str] = None       # réponse LLM synthétisée
    processing_time_ms: float = 0.0
    agent_trace: List[Dict[str, Any]] = Field(default_factory=list)


# ─── Agent ───────────────────────────────────────────────────────────────────────

class AgentAction(BaseModel):
    """Action exécutée par l'agent RAG."""
    step: int
    action: str
    input: Dict[str, Any] = Field(default_factory=dict)
    output: Optional[str] = None
    duration_ms: float = 0.0


class AgentState(BaseModel):
    """État courant de l'agent."""
    query: str
    iteration: int = 0
    expanded_queries: List[str] = Field(default_factory=list)
    retrieved_chunks: List[ChunkWithScore] = Field(default_factory=list)
    final_answer: Optional[str] = None
    actions: List[AgentAction] = Field(default_factory=list)
    metadata_filters: Optional[SearchFilters] = None


# ─── Indexation ──────────────────────────────────────────────────────────────────

class IndexingStatus(BaseModel):
    """Statut d'indexation."""
    total_chunks: int
    indexed_chunks: int
    failed_chunks: int
    total_documents: int
    status: str     # "idle", "running", "done", "error"
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    """Réponse health check."""
    status: str
    version: str = "1.0.0"
    services: Dict[str, str] = Field(default_factory=dict)
    indexed_chunks: int = 0
    indexed_documents: int = 0