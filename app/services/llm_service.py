"""
Service LLM basé sur Ollama pour Qwen3:4b-instruct-2507-q4_K_M.
Gère les appels synchrones/async, le streaming et la gestion d'erreurs.
"""

import json
import time
import httpx
from typing import List, Optional, Dict, Any, AsyncGenerator

from app.utils.logger import get_logger, TimedLogger
from config.settings import settings

logger = get_logger("app.services.llm")


# ─── Prompts système ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT_FR = """Tu es un assistant expert en analyse de Termes de Référence (TdR) d'appels d'offres pour des missions de conseil et d'expertise technique en développement international.

Tu aides les utilisateurs à :
- Trouver des missions pertinentes selon leurs compétences et domaines d'expertise
- Comprendre les profils et compétences requis dans les TdR
- Analyser les exigences des bailleurs de fonds et commanditaires
- Identifier les missions similaires et tendances sectorielles

Réponds toujours en français, de manière structurée, précise et professionnelle.
Base tes réponses UNIQUEMENT sur le contexte fourni. Si l'information n'est pas disponible dans le contexte, indique-le clairement."""

QUERY_EXPANSION_PROMPT = """Tu es un expert en recherche documentaire de Termes de Référence (TdR) d'appels d'offres.

Génère exactement {n} reformulations de la requête suivante pour améliorer la recherche vectorielle.
Les reformulations doivent :
- Utiliser des synonymes et termes techniques du domaine
- Inclure des termes en français ET en anglais si pertinent
- Varier le niveau d'abstraction (général ↔ spécifique)
- Rester focalisées sur les compétences et profils demandés

Requête originale : "{query}"

Réponds UNIQUEMENT avec un objet JSON valide de ce format exact (sans markdown, sans explication) :
{{
  "queries": ["reformulation 1", "reformulation 2", "reformulation 3"],
  "reasoning": "explication courte en une phrase"
}}"""

METADATA_EXTRACTION_PROMPT = """Tu es un expert en analyse de documents d'appels d'offres.
Analyse ce texte extrait d'un Terme de Référence et extrais les métadonnées structurées.

Texte :
{text}

Réponds UNIQUEMENT avec un objet JSON valide (sans markdown, sans commentaires) respectant ce schéma :
{{
  "titre": "titre de la mission ou null",
  "type_mission": "Évaluation|Audit|Étude|Assistance technique|Formation|Conseil|Recherche|Supervision|Autre ou null",
  "domaine": "secteur principal (Agriculture, Santé, Education, Environnement, Gouvernance, etc.) ou null",
  "secteur": "sous-domaine ou null",
  "pays": ["liste de pays"],
  "regions": ["liste de régions/zones géographiques"],
  "bailleur": "nom du bailleur de fonds ou null",
  "commanditaire": "organisation commanditaire ou null",
  "date_debut": "date approximative ou null",
  "date_fin": "date approximative ou null",
  "duree_mission": "durée (ex: 6 mois) ou null",
  "budget_indicatif": "budget ou null",
  "competences_cles": ["compétence 1", "compétence 2"],
  "profils_experts": [
    {{
      "titre": "titre du poste",
      "niveau": "Junior|Senior|Expert|Chef d'équipe",
      "domaines_expertise": ["domaine 1"],
      "qualifications": ["qualification requise"],
      "experience_annees": null,
      "langues": ["fr", "en"]
    }}
  ],
  "livrables": ["livrable 1", "livrable 2"],
  "objectif_general": "résumé de l'objectif en 1-2 phrases ou null"
}}"""

RAG_ANSWER_PROMPT = """Tu es un assistant expert en analyse de Termes de Référence (TdR).

Question de l'utilisateur : {query}

Contexte extrait des TdR pertinents :
{context}

Sur la base du contexte ci-dessus, réponds de manière structurée et professionnelle à la question.
- Cite les missions spécifiques quand c'est pertinent
- Mentionne les profils et compétences si la question les concerne
- Si le contexte ne permet pas de répondre complètement, indique-le

Réponse :"""


class LLMService:
    """
    Service LLM utilisant Ollama avec Qwen3:4b-instruct-2507-q4_K_M.

    Fonctionnalités :
    - Génération de texte (sync et async)
    - Extraction de JSON structuré
    - Expansion de requêtes
    - Extraction de métadonnées
    - Génération de réponses RAG
    """

    def __init__(
        self,
        base_url: str = settings.OLLAMA_BASE_URL,
        model: str = settings.LLM_MODEL,
        temperature: float = settings.LLM_TEMPERATURE,
        max_tokens: int = settings.LLM_MAX_TOKENS,
        timeout: int = settings.LLM_TIMEOUT,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout
        self._client = httpx.Client(timeout=timeout)
        self._async_client: Optional[httpx.AsyncClient] = None

    # ─── Appel de base ──────────────────────────────────────────────────────────

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> str:
        """
        Génère une réponse LLM synchrone.

        Args:
            prompt: Texte du prompt utilisateur
            system: Prompt système optionnel
            temperature: Override la température par défaut
            max_tokens: Override max_tokens
            json_mode: Force la sortie JSON

        Returns:
            Texte généré
        """
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "num_predict": max_tokens if max_tokens is not None else self.max_tokens,
                "top_p": 0.9,
                "repeat_penalty": 1.1,
            },
        }

        if json_mode:
            payload["format"] = "json"

        with TimedLogger(logger, f"LLM generate [{self.model}]"):
            try:
                response = self._client.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return data["message"]["content"].strip()
            except httpx.TimeoutException:
                logger.error(f"Timeout après {self.timeout}s pour le modèle {self.model}")
                raise
            except httpx.HTTPStatusError as e:
                logger.error(f"Erreur HTTP Ollama: {e.response.status_code} — {e.response.text}")
                raise
            except Exception as e:
                logger.error(f"Erreur LLM: {e}")
                raise

    async def agenerate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> str:
        """Version asynchrone de generate."""
        if self._async_client is None:
            self._async_client = httpx.AsyncClient(timeout=self.timeout)

        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "num_predict": max_tokens if max_tokens is not None else self.max_tokens,
                "top_p": 0.9,
                "repeat_penalty": 1.1,
            },
        }

        if json_mode:
            payload["format"] = "json"

        try:
            response = await self._async_client.post(
                f"{self.base_url}/api/chat",
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
            return data["message"]["content"].strip()
        except Exception as e:
            logger.error(f"Erreur LLM async: {e}")
            raise

    # ─── Fonctions spécialisées ──────────────────────────────────────────────────

    def expand_query(self, query: str, n: int = settings.QUERY_EXPANSION_N) -> Dict[str, Any]:
        """
        Enrichit et reformule une requête pour améliorer la recherche.

        Returns:
            {"queries": [...], "reasoning": "..."}
        """
        prompt = QUERY_EXPANSION_PROMPT.format(query=query, n=n)
        try:
            raw = self.generate(prompt, json_mode=True, temperature=0.3)
            result = self._parse_json(raw)
            if "queries" not in result:
                result = {"queries": [query], "reasoning": "Échec de l'expansion"}
            # S'assurer que la requête originale est incluse
            if query not in result["queries"]:
                result["queries"] = [query] + result["queries"]
            return result
        except Exception as e:
            logger.warning(f"Expansion de requête échouée: {e} — utilisation requête originale")
            return {"queries": [query], "reasoning": "Échec de l'expansion"}

    def extract_metadata(self, text: str) -> Dict[str, Any]:
        """
        Extrait les métadonnées structurées d'un texte de TdR.

        Returns:
            Dictionnaire de métadonnées
        """
        # Tronquer si trop long (garder premier + dernier tiers)
        max_chars = 6000
        if len(text) > max_chars:
            part_size = max_chars // 2
            text = text[:part_size] + "\n...\n" + text[-part_size:]

        prompt = METADATA_EXTRACTION_PROMPT.format(text=text)
        try:
            raw = self.generate(
                prompt,
                temperature=0.0,  # déterministe pour l'extraction
                json_mode=True,
            )
            return self._parse_json(raw)
        except Exception as e:
            logger.warning(f"Extraction métadonnées échouée: {e}")
            return {}

    def generate_rag_answer(
        self,
        query: str,
        context_chunks: List[str],
        system: Optional[str] = None,
    ) -> str:
        """
        Génère une réponse synthétisée à partir du contexte RAG.

        Args:
            query: Question originale
            context_chunks: Liste de chunks de contexte pertinents
            system: Prompt système (défaut: SYSTEM_PROMPT_FR)

        Returns:
            Réponse textuelle générée
        """
        context = "\n\n---\n\n".join(
            f"[Document {i+1}]\n{chunk}"
            for i, chunk in enumerate(context_chunks)
        )

        prompt = RAG_ANSWER_PROMPT.format(query=query, context=context)
        system_prompt = system or SYSTEM_PROMPT_FR

        try:
            return self.generate(
                prompt,
                system=system_prompt,
                temperature=0.2,
                max_tokens=1024,
            )
        except Exception as e:
            logger.error(f"Génération réponse RAG échouée: {e}")
            return f"Impossible de générer une réponse synthétisée. {len(context_chunks)} documents trouvés."

    def classify_query_intent(self, query: str) -> Dict[str, Any]:
        """
        Classifie l'intention d'une requête pour orienter la recherche.

        Returns:
            {"intent": "...", "entities": {...}, "filters": {...}}
        """
        prompt = f"""Analyse cette requête de recherche de Termes de Référence et extrais l'intention et les entités.

Requête : "{query}"

Réponds UNIQUEMENT en JSON :
{{
  "intent": "profil_expert|mission_search|competence_search|domaine_search|bailleur_search|general",
  "entities": {{
    "domaine": null,
    "pays": [],
    "bailleur": null,
    "type_mission": null,
    "competences": [],
    "langue": null
  }},
  "search_focus": "description courte de ce que l'utilisateur cherche"
}}"""

        try:
            raw = self.generate(prompt, temperature=0.0, json_mode=True)
            return self._parse_json(raw)
        except Exception as e:
            logger.warning(f"Classification intention échouée: {e}")
            return {
                "intent": "general",
                "entities": {},
                "search_focus": query
            }

    # ─── Utilitaires ────────────────────────────────────────────────────────────

    def _parse_json(self, raw: str) -> Dict[str, Any]:
        """Parse un JSON avec nettoyage des artefacts LLM."""
        # Supprimer les blocs markdown ```json ... ```
        raw = raw.strip()
        if raw.startswith("```"):
            lines = raw.split("\n")
            raw = "\n".join(lines[1:] if lines[0].startswith("```") else lines)
            if raw.endswith("```"):
                raw = raw[:-3].strip()

        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            # Tentative de trouver un objet JSON dans le texte
            import re
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group())
                except json.JSONDecodeError:
                    pass
            logger.warning(f"JSON invalide reçu du LLM: {raw[:200]}")
            return {}

    def health_check(self) -> Dict[str, Any]:
        """Vérifie que Ollama est accessible et le modèle disponible."""
        try:
            response = self._client.get(f"{self.base_url}/api/tags", timeout=5)
            response.raise_for_status()
            models = response.json().get("models", [])
            model_names = [m["name"] for m in models]
            model_available = any(
                self.model in name or name in self.model
                for name in model_names
            )
            return {
                "status": "ok" if model_available else "model_missing",
                "ollama_url": self.base_url,
                "model": self.model,
                "available_models": model_names,
                "model_available": model_available,
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e),
                "ollama_url": self.base_url,
            }

    def __del__(self):
        try:
            self._client.close()
        except Exception:
            pass


# ─── Singleton ───────────────────────────────────────────────────────────────────

_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Retourne l'instance singleton du service LLM."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service