"""
Service d'embedding vectoriel basé sur sentence-transformers/all-MiniLM-L6-v2.
Gère le chargement du modèle, la mise en cache et l'encodage par batches.
"""

import time
from typing import List, Optional
from functools import lru_cache
import numpy as np

from app.utils.logger import get_logger, TimedLogger
from config.settings import settings

logger = get_logger("app.services.embedding")


class EmbeddingService:
    """
    Service d'embedding basé sur sentence-transformers.

    Modèle : all-MiniLM-L6-v2
    - Dimension : 384
    - Score cosine recommandé
    - Très rapide, bon multilingual (fr/en/ar)
    - ~80MB sur disque
    """

    def __init__(
        self,
        model_name: str = settings.EMBEDDING_MODEL,
        batch_size: int = settings.EMBEDDING_BATCH_SIZE,
        device: Optional[str] = None,
    ):
        self.model_name = model_name
        self.batch_size = batch_size
        self.device = device
        self._model = None
        self._dimension: Optional[int] = None

    def _load_model(self):
        """Charge le modèle (lazy loading)."""
        if self._model is not None:
            return

        logger.info(f"Chargement du modèle d'embedding : {self.model_name}")
        try:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(
                self.model_name,
                device=self.device,
            )
            # Déterminer la dimension
            test_embed = self._model.encode(["test"], show_progress_bar=False)
            self._dimension = test_embed.shape[1]
            logger.info(
                f"Modèle chargé — dimension={self._dimension}, "
                f"device={self._model.device}"
            )
        except ImportError:
            raise ImportError(
                "sentence-transformers non installé. "
                "Exécuter : pip install sentence-transformers"
            )

    @property
    def dimension(self) -> int:
        """Dimension des vecteurs produits."""
        if self._dimension is None:
            self._load_model()
        return self._dimension or settings.EMBEDDING_DIMENSION

    def encode(self, texts: List[str], show_progress: bool = False) -> np.ndarray:
        """
        Encode une liste de textes en vecteurs.

        Args:
            texts: Liste de textes à encoder
            show_progress: Afficher une barre de progression

        Returns:
            numpy array de shape (len(texts), dimension)
        """
        self._load_model()

        if not texts:
            return np.array([])

        # Nettoyage minimal
        cleaned = [self._preprocess(t) for t in texts]

        with TimedLogger(logger, f"Encoding {len(texts)} textes"):
            embeddings = self._model.encode(
                cleaned,
                batch_size=self.batch_size,
                show_progress_bar=show_progress,
                normalize_embeddings=True,   # cosine similarity = dot product
                convert_to_numpy=True,
            )

        logger.debug(f"Encodés {len(texts)} textes → shape {embeddings.shape}")
        return embeddings

    def encode_single(self, text: str) -> np.ndarray:
        """Encode un seul texte (pour les requêtes utilisateur)."""
        result = self.encode([text])
        return result[0] if len(result) > 0 else np.zeros(self.dimension)

    def _preprocess(self, text: str) -> str:
        """Nettoyage léger avant embedding."""
        if not text:
            return ""
        # Tronquer si trop long (limite ~512 tokens pour MiniLM)
        # ~4 chars par token en moyenne
        max_chars = 512 * 4
        text = text.strip()
        if len(text) > max_chars:
            text = text[:max_chars]
        return text

    def similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Cosine similarity entre deux vecteurs normalisés."""
        # Les vecteurs sont déjà normalisés → dot product = cosine sim
        return float(np.dot(vec1, vec2))

    def batch_similarity(
        self, query_vec: np.ndarray, doc_vecs: np.ndarray
    ) -> np.ndarray:
        """Cosine similarity entre une requête et N documents."""
        return np.dot(doc_vecs, query_vec)

    def health_check(self) -> dict:
        """Vérifie que le modèle est fonctionnel."""
        try:
            self._load_model()
            test = self.encode_single("test de fonctionnement")
            return {
                "status": "ok",
                "model": self.model_name,
                "dimension": self.dimension,
                "device": str(self._model.device) if self._model else "unknown",
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}


# ─── Singleton ───────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_embedding_service() -> EmbeddingService:
    """Retourne l'instance singleton du service d'embedding."""
    return EmbeddingService()