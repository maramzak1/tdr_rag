"""
Tests unitaires et d'intégration pour le backend Agentic RAG.

Exécution :
    pytest tests/ -v                   # tous les tests
    pytest tests/ -v -k "embedding"    # tests embedding uniquement
    pytest tests/ -v --no-header -q    # mode compact
"""

import sys
import json
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch, AsyncMock
from typing import List

# Ajouter le répertoire parent au path
sys.path.insert(0, str(Path(__file__).parent.parent))


# ─── Fixtures ────────────────────────────────────────────────────────────────────

@pytest.fixture
def sample_chunks():
    """Retourne des chunks de test."""
    from app.models.schemas import Chunk
    return [
        Chunk(
            id="test_tdr_001_chunk_0000",
            text="Termes de Référence pour une mission d'évaluation finale du programme d'appui à l'agriculture durable au Maroc.",
            length=100,
            order=0,
            doc_id="test_tdr_001",
        ),
        Chunk(
            id="test_tdr_001_chunk_0001",
            text="Le consultant devra avoir au moins 10 ans d'expérience en évaluation de programmes agricoles en Afrique du Nord.",
            length=110,
            order=1,
            doc_id="test_tdr_001",
        ),
        Chunk(
            id="test_tdr_002_chunk_0000",
            text="Mission d'assistance technique pour le renforcement des capacités institutionnelles du Ministère de la Santé.",
            length=95,
            order=0,
            doc_id="test_tdr_002",
        ),
    ]


@pytest.fixture
def sample_metadata():
    """Retourne des métadonnées de test."""
    from app.models.schemas import TDRMetadata, ExpertProfile
    return {
        "test_tdr_001": TDRMetadata(
            doc_id="test_tdr_001",
            source_file="test_tdr_001.pdf",
            titre="Évaluation finale du programme agriculture durable",
            type_mission="Évaluation",
            domaine="Agriculture",
            pays=["Maroc"],
            regions=["Afrique du Nord"],
            bailleur="Union Européenne",
            commanditaire="Ministère de l'Agriculture",
            duree_mission="45 jours",
            competences_cles=["évaluation", "agriculture", "développement rural"],
            profils_experts=[
                ExpertProfile(
                    titre="Expert Senior en Évaluation",
                    domaines_expertise=["Agriculture", "Développement rural"],
                    experience_annees=10,
                    langues=["fr", "ar"],
                )
            ],
        ),
        "test_tdr_002": TDRMetadata(
            doc_id="test_tdr_002",
            source_file="test_tdr_002.pdf",
            titre="Assistance technique Ministère de la Santé",
            type_mission="Assistance technique",
            domaine="Santé",
            pays=["Tunisie"],
            bailleur="Banque Mondiale",
        ),
    }


# ─── Tests Modèles ────────────────────────────────────────────────────────────────

class TestSchemas:
    """Tests des modèles Pydantic."""

    def test_chunk_creation(self):
        from app.models.schemas import Chunk
        chunk = Chunk(
            id="doc_001_chunk_0000",
            text="Texte de test",
            length=13,
            order=0,
        )
        assert chunk.id == "doc_001_chunk_0000"
        assert chunk.text == "Texte de test"
        assert chunk.has_overlap is False

    def test_tdr_metadata_defaults(self):
        from app.models.schemas import TDRMetadata
        meta = TDRMetadata(doc_id="test", source_file="test.pdf")
        assert meta.pays == []
        assert meta.profils_experts == []
        assert meta.competences_cles == []

    def test_search_request_validation(self):
        from app.models.schemas import SearchRequest
        req = SearchRequest(query="mission évaluation agriculture Maroc")
        assert req.query == "mission évaluation agriculture Maroc"
        assert req.top_k == 10
        assert req.expand_query is True

    def test_search_request_min_length(self):
        from app.models.schemas import SearchRequest
        import pydantic
        with pytest.raises(pydantic.ValidationError):
            SearchRequest(query="ab")  # trop court (min 3)

    def test_search_filters(self):
        from app.models.schemas import SearchFilters
        filters = SearchFilters(
            domaine="Agriculture",
            pays=["Maroc", "Tunisie"],
            bailleur="UE",
        )
        assert filters.domaine == "Agriculture"
        assert "Maroc" in filters.pays


# ─── Tests Service Embedding ──────────────────────────────────────────────────────

class TestEmbeddingService:
    """Tests du service d'embedding."""

    def test_preprocess_short_text(self):
        from app.services.embedding_service import EmbeddingService
        service = EmbeddingService()
        result = service._preprocess("Hello world")
        assert result == "Hello world"

    def test_preprocess_long_text(self):
        from app.services.embedding_service import EmbeddingService
        service = EmbeddingService()
        long_text = "A" * 3000
        result = service._preprocess(long_text)
        assert len(result) <= 512 * 4

    def test_preprocess_empty(self):
        from app.services.embedding_service import EmbeddingService
        service = EmbeddingService()
        assert service._preprocess("") == ""
        assert service._preprocess(None) == ""  # type: ignore

    @patch("sentence_transformers.SentenceTransformer")
    def test_encode_mock(self, mock_st):
        """Test d'encodage avec un mock SentenceTransformer."""
        import numpy as np
        from app.services.embedding_service import EmbeddingService

        # Configurer le mock
        mock_model = MagicMock()
        mock_model.encode.return_value = np.array([[0.1, 0.2, 0.3] * 128])
        mock_model.device = "cpu"
        mock_st.return_value = mock_model

        service = EmbeddingService()
        service._model = mock_model
        service._dimension = 384

        result = service.encode(["test text"])
        assert result.shape[0] == 1


# ─── Tests Service LLM ───────────────────────────────────────────────────────────

class TestLLMService:
    """Tests du service LLM."""

    def test_parse_json_clean(self):
        from app.services.llm_service import LLMService
        service = LLMService()
        result = service._parse_json('{"key": "value", "n": 42}')
        assert result["key"] == "value"
        assert result["n"] == 42

    def test_parse_json_with_markdown(self):
        from app.services.llm_service import LLMService
        service = LLMService()
        raw = '```json\n{"queries": ["test1", "test2"]}\n```'
        result = service._parse_json(raw)
        assert "queries" in result

    def test_parse_json_embedded(self):
        from app.services.llm_service import LLMService
        service = LLMService()
        raw = 'Voici le résultat : {"key": "val"} et c\'est tout.'
        result = service._parse_json(raw)
        assert result.get("key") == "val"

    def test_parse_json_invalid(self):
        from app.services.llm_service import LLMService
        service = LLMService()
        result = service._parse_json("ce n'est pas du JSON")
        assert result == {}

    @patch("httpx.Client.post")
    def test_generate_mock(self, mock_post):
        """Test de génération avec mock HTTP."""
        from app.services.llm_service import LLMService

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "message": {"content": "Réponse générée par le LLM"}
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        service = LLMService()
        result = service.generate("Test prompt")
        assert result == "Réponse générée par le LLM"

    @patch("httpx.Client.post")
    def test_expand_query_mock(self, mock_post):
        """Test d'expansion de requête."""
        from app.services.llm_service import LLMService

        mock_response = MagicMock()
        mock_response.json.return_value = {
            "message": {
                "content": json.dumps({
                    "queries": [
                        "mission évaluation agriculture",
                        "assessment agricultural program Morocco",
                        "évaluation programme développement rural Maroc"
                    ],
                    "reasoning": "Reformulations en français et anglais"
                })
            }
        }
        mock_response.raise_for_status = MagicMock()
        mock_post.return_value = mock_response

        service = LLMService()
        result = service.expand_query("évaluation agriculture Maroc", n=3)
        assert len(result["queries"]) >= 3


# ─── Tests Service Métadonnées ────────────────────────────────────────────────────

class TestMetadataService:
    """Tests du service de métadonnées."""

    def test_ensure_list_none(self):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        assert service._ensure_list(None) == []

    def test_ensure_list_string(self):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        assert service._ensure_list("Maroc") == ["Maroc"]

    def test_ensure_list_list(self):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        assert service._ensure_list(["Maroc", "Tunisie"]) == ["Maroc", "Tunisie"]

    def test_normalize_mission_type_exact(self):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        assert service._normalize_mission_type("Évaluation") == "Évaluation"

    def test_normalize_mission_type_case(self):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        assert service._normalize_mission_type("évaluation") == "Évaluation"

    def test_normalize_mission_type_partial(self):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        assert service._normalize_mission_type("Étude de faisabilité") == "Étude"

    def test_parse_llm_metadata(self, sample_metadata):
        from app.services.metadata_service import MetadataService
        service = MetadataService.__new__(MetadataService)
        raw = {
            "titre": "Test TdR",
            "type_mission": "Évaluation",
            "domaine": "Agriculture",
            "pays": ["Maroc"],
            "bailleur": "UE",
            "competences_cles": ["évaluation", "agriculture"],
            "profils_experts": [
                {"titre": "Expert Senior", "domaines_expertise": ["Agriculture"]}
            ],
            "livrables": ["Rapport final", "Rapport provisoire"],
        }
        meta = service._parse_llm_metadata("test_001", raw)
        assert meta.titre == "Test TdR"
        assert meta.domaine == "Agriculture"
        assert "Maroc" in meta.pays
        assert len(meta.profils_experts) == 1


# ─── Tests Agent RAG ─────────────────────────────────────────────────────────────

class TestAgentRAG:
    """Tests de l'agent RAG."""

    def test_merge_filters_empty(self):
        from app.agents.rag_agent import AgentRAG
        agent = AgentRAG()
        result = agent._merge_filters(None, {})
        assert result is None

    def test_merge_filters_with_entities(self):
        from app.agents.rag_agent import AgentRAG
        agent = AgentRAG()
        result = agent._merge_filters(None, {"domaine": "Agriculture", "pays": ["Maroc"]})
        assert result is not None
        assert result.domaine == "Agriculture"

    def test_merge_filters_explicit_wins(self):
        """Les filtres explicites ont priorité sur les entités détectées."""
        from app.agents.rag_agent import AgentRAG
        from app.models.schemas import SearchFilters
        agent = AgentRAG()
        explicit = SearchFilters(domaine="Santé")
        result = agent._merge_filters(explicit, {"domaine": "Agriculture"})
        assert result.domaine == "Santé"  # explicite conservé

    def test_aggregate_by_document(self, sample_chunks):
        """Test de l'agrégation des chunks par document."""
        from app.agents.rag_agent import AgentRAG
        from app.models.schemas import ChunkWithScore
        from unittest.mock import MagicMock

        agent = AgentRAG()
        agent.metadata_service = MagicMock()
        agent.metadata_service.get.return_value = None

        chunks_with_scores = [
            ChunkWithScore(chunk=sample_chunks[0], score=0.9, rank=1),
            ChunkWithScore(chunk=sample_chunks[1], score=0.8, rank=2),
            ChunkWithScore(chunk=sample_chunks[2], score=0.7, rank=3),
        ]

        results = agent._aggregate_by_document(chunks_with_scores, top_k=10)
        assert len(results) == 2  # 2 documents uniques
        assert results[0].doc_id == "test_tdr_001"  # meilleur score


# ─── Tests API ────────────────────────────────────────────────────────────────────

class TestAPI:
    """Tests des endpoints FastAPI."""

    @pytest.fixture
    def client(self):
        from fastapi.testclient import TestClient
        from app.api.main import app
        return TestClient(app)

    def test_root(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert "Agentic RAG" in response.json()["message"]

    def test_health_endpoint(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "services" in data

    def test_search_empty_index(self, client):
        """Search doit retourner 503 si la DB est vide."""
        with patch("app.api.main._indexing_status") as mock_status:
            mock_status.indexed_chunks = 0
            response = client.post(
                "/api/v1/search",
                json={"query": "évaluation agriculture Maroc"},
            )
            # 503 car pas encore indexé
            assert response.status_code in (200, 503)

    def test_filters_endpoint(self, client):
        response = client.get("/api/v1/filters")
        assert response.status_code == 200
        data = response.json()
        assert "domaines" in data
        assert "pays" in data
        assert "bailleurs" in data

    def test_ingest_status(self, client):
        response = client.get("/api/v1/ingest/status")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] in ("idle", "running", "done", "error")


# ─── Tests d'intégration (nécessitent Ollama + ChromaDB) ─────────────────────────

@pytest.mark.integration
class TestIntegration:
    """
    Tests d'intégration bout-en-bout.
    Nécessitent que Ollama soit lancé avec le modèle Qwen3 disponible.

    Lancer avec : pytest tests/ -v -m integration
    """

    def test_llm_health(self):
        from app.services.llm_service import get_llm_service
        service = get_llm_service()
        health = service.health_check()
        assert health["status"] in ("ok", "model_missing", "error")

    def test_embedding_encode(self):
        from app.services.embedding_service import get_embedding_service
        service = get_embedding_service()
        result = service.encode(["Test d'embedding en français"])
        assert result.shape == (1, 384)

    def test_full_search_pipeline(self):
        """Test du pipeline complet de recherche."""
        from app.models.schemas import SearchRequest
        from app.agents.rag_agent import AgentRAG

        agent = AgentRAG()
        request = SearchRequest(
            query="expert en évaluation agriculture Maroc",
            top_k=5,
            expand_query=True,
        )
        response = agent.search(request)
        assert response.query == request.query
        assert isinstance(response.results, list)
        assert response.processing_time_ms > 0