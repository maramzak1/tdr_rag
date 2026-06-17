"""
Service d'extraction et de gestion des métadonnées TdR.
Lit les métadonnées depuis data/metadata/ (fichiers JSON pré-extraits)
et les mappe vers TDRMetadata. Garde la compatibilité avec l'extraction LLM
si un document n'a pas de fichier metadata correspondant.
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Optional, Any
from datetime import datetime

from app.models.schemas import TDRMetadata, Chunk, ExpertProfile
from app.utils.logger import get_logger, TimedLogger
from config.settings import settings

logger = get_logger("app.services.metadata")


class MetadataService:
    """
    Service de gestion des métadonnées TdR.

    Stratégie de chargement (par ordre de priorité) :
    1. Fichiers JSON dans data/metadata/  ← vos métadonnées pré-extraites
    2. Cache JSON consolidé (cache/metadata_cache.json)
    3. Extraction LLM en fallback si ni l'un ni l'autre n'existe
    """

    def __init__(
        self,
        metadata_dir: Path = settings.METADATA_DIR,
        cache_file: Path = settings.METADATA_CACHE_FILE,
    ):
        self.metadata_dir = metadata_dir
        self.cache_file = cache_file
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._load_cache()

    # ─── Chargement ──────────────────────────────────────────────────────────────

    def _load_cache(self):
        """
        Charge les métadonnées dans cet ordre :
        1. Fichiers individuels dans data/metadata/*.json
        2. Fichier cache consolidé (fallback)
        """
        loaded = 0

        # ── Priorité 1 : dossier data/metadata/ ──────────────────────────────
        if self.metadata_dir.exists() and self.metadata_dir.is_dir():
            json_files = list(self.metadata_dir.glob("*.json"))
            logger.info(
                f"Chargement metadata depuis {self.metadata_dir} "
                f"({len(json_files)} fichiers)"
            )
            for f in json_files:
                try:
                    with open(f, encoding="utf-8") as fp:
                        raw = json.load(fp)
                    doc_id = raw.get("document_id") or f.stem
                    self._cache[doc_id] = self._map_from_file(raw, doc_id)
                    loaded += 1
                except Exception as e:
                    logger.warning(f"Erreur lecture {f.name}: {e}")

            if loaded > 0:
                logger.info(f"Métadonnées chargées depuis dossier : {loaded} documents")
                return

        # ── Priorité 2 : cache consolidé ─────────────────────────────────────
        if self.cache_file.exists():
            try:
                with open(self.cache_file, encoding="utf-8") as f:
                    self._cache = json.load(f)
                logger.info(
                    f"Cache métadonnées chargé : {len(self._cache)} entrées "
                    f"(depuis {self.cache_file})"
                )
            except Exception as e:
                logger.warning(f"Impossible de charger le cache: {e}")
                self._cache = {}
        else:
            logger.warning(
                f"Aucune métadonnée trouvée dans {self.metadata_dir} "
                f"ni dans {self.cache_file}"
            )
            self._cache = {}

    def _map_from_file(self, raw: dict, doc_id: str) -> dict:
        """
        Mappe le format data/metadata/*.json vers le format TDRMetadata.

        Format source :
          document_id, intitule, domaine, bailleur, pays, region,
          profils, competences, objectif, livrables, duree, budget,
          date_limite, langue_document, filename, num_pages, _method
        """
        # Mapper les profils experts
        profils = []
        for p in raw.get("profils") or []:
            if isinstance(p, dict):
                profils.append({
                    "titre": p.get("titre"),
                    "domaines_expertise": p.get("domaines_expertise") or [],
                    "qualifications": p.get("qualifications") or [],
                    "experience_annees": p.get("experience_annees"),
                    "langues": p.get("langues") or [],
                    "nombre_experts": p.get("nombre_experts"),
                })
            elif isinstance(p, str):
                profils.append({"titre": p, "domaines_expertise": [], "qualifications": [], "langues": []})

        budget = raw.get("budget")

        return {
            "doc_id": doc_id,
            "source_file": raw.get("filename") or doc_id,
            "titre": raw.get("intitule") or None,
            "langue": raw.get("langue_document") or None,
            "type_mission": None,           # pas dans votre format source
            "domaine": raw.get("domaine") or None,
            "secteur": None,
            "objectif_general": raw.get("objectif") or None,
            "pays": raw.get("pays") or [],
            "regions": raw.get("region") or [],
            "zones_intervention": [],
            "bailleur": raw.get("bailleur") or None,
            "commanditaire": None,
            "beneficiaires": [],
            "date_debut": None,
            "date_fin": None,
            "duree_mission": raw.get("duree") or None,
            "date_limite_soumission": raw.get("date_limite") or None,
            "budget_indicatif": str(budget) if budget is not None else None,
            "devise": None,
            "profils_experts": profils,
            "competences_cles": raw.get("competences") or [],
            "methodes_requises": [],
            "livrables": raw.get("livrables") or [],
            "confidence_score": None,
            "extraction_date": None,
        }

    def _save_cache(self):
        """Persiste le cache consolidé sur disque."""
        try:
            self.cache_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(self._cache, f, ensure_ascii=False, indent=2, default=str)
        except Exception as e:
            logger.error(f"Erreur sauvegarde cache: {e}")

    # ─── Extraction principale (avec fallback LLM) ────────────────────────────────

    def extract_all(
        self,
        chunks: List[Chunk],
        force_refresh: bool = False,
    ) -> Dict[str, TDRMetadata]:
        """
        Retourne les métadonnées pour tous les documents.

        - Si le doc_id est dans le cache (data/metadata/) → utilise le cache
        - Sinon → fallback extraction LLM
        """
        # Grouper les chunks par doc_id
        doc_chunks: Dict[str, List[Chunk]] = {}
        for chunk in chunks:
            doc_id = chunk.doc_id or chunk.id.rsplit("_chunk_", 1)[0]
            if doc_id not in doc_chunks:
                doc_chunks[doc_id] = []
            doc_chunks[doc_id].append(chunk)

        logger.info(f"Résolution métadonnées pour {len(doc_chunks)} documents")

        metadata_map: Dict[str, TDRMetadata] = {}
        llm_needed = []

        for doc_id in doc_chunks:
            if not force_refresh and doc_id in self._cache:
                try:
                    meta = TDRMetadata(**self._cache[doc_id])
                    metadata_map[doc_id] = meta
                    logger.debug(f"Cache hit : {doc_id}")
                    continue
                except Exception as e:
                    logger.warning(f"Cache corrompu pour {doc_id}: {e}")

            llm_needed.append(doc_id)

        # Fallback LLM pour les documents sans métadonnées
        if llm_needed:
            logger.info(
                f"{len(llm_needed)} documents sans métadonnées → extraction LLM"
            )
            from app.services.llm_service import get_llm_service
            llm = get_llm_service()

            for idx, doc_id in enumerate(llm_needed):
                logger.info(f"[{idx+1}/{len(llm_needed)}] Extraction LLM : {doc_id}")
                try:
                    meta = self._extract_for_document(
                        doc_id, doc_chunks[doc_id], llm
                    )
                    metadata_map[doc_id] = meta
                    self._cache[doc_id] = meta.dict()
                except Exception as e:
                    logger.error(f"Erreur extraction {doc_id}: {e}")
                    meta = TDRMetadata(doc_id=doc_id, source_file=doc_id)
                    metadata_map[doc_id] = meta

            self._save_cache()

        logger.info(f"Métadonnées résolues : {len(metadata_map)} documents")
        return metadata_map

    def _extract_for_document(
        self,
        doc_id: str,
        chunks: List[Chunk],
        llm,
    ) -> TDRMetadata:
        """Extrait les métadonnées d'un document via LLM (fallback)."""
        sorted_chunks = sorted(chunks, key=lambda c: c.order)
        n = len(sorted_chunks)
        selected_indices = list(range(min(3, n)))
        if n > 6:
            mid = n // 2
            selected_indices += [mid - 1, mid, mid + 1]
        if n > 3:
            selected_indices.append(n - 1)

        selected = [sorted_chunks[i] for i in sorted(set(selected_indices)) if i < n]
        text = "\n\n".join(c.text for c in selected)

        raw_meta = llm.extract_metadata(text)
        meta = self._parse_llm_metadata(doc_id, raw_meta)
        meta.extraction_date = datetime.utcnow()
        return meta

    def _parse_llm_metadata(
        self, doc_id: str, raw: Dict[str, Any]
    ) -> TDRMetadata:
        """Parse et valide les métadonnées brutes du LLM."""
        expert_profiles = []
        for p in raw.get("profils_experts", []) or []:
            if isinstance(p, dict):
                try:
                    expert_profiles.append(ExpertProfile(
                        titre=p.get("titre"),
                        domaines_expertise=p.get("domaines_expertise") or [],
                        qualifications=p.get("qualifications") or [],
                        experience_annees=self._parse_int(p.get("experience_annees")),
                        langues=p.get("langues") or [],
                        nombre_experts=self._parse_int(p.get("nombre_experts")),
                    ))
                except Exception:
                    pass

        return TDRMetadata(
            doc_id=doc_id,
            source_file=doc_id,
            titre=raw.get("titre") or None,
            type_mission=self._normalize_mission_type(raw.get("type_mission")),
            domaine=raw.get("domaine") or None,
            secteur=raw.get("secteur") or None,
            pays=self._ensure_list(raw.get("pays")),
            regions=self._ensure_list(raw.get("regions")),
            bailleur=raw.get("bailleur") or None,
            commanditaire=raw.get("commanditaire") or None,
            date_debut=raw.get("date_debut") or None,
            date_fin=raw.get("date_fin") or None,
            duree_mission=raw.get("duree_mission") or None,
            budget_indicatif=raw.get("budget_indicatif") or None,
            competences_cles=self._ensure_list(raw.get("competences_cles")),
            profils_experts=expert_profiles,
            livrables=self._ensure_list(raw.get("livrables")),
            objectif_general=raw.get("objectif_general") or None,
        )

    # ─── Accès direct ────────────────────────────────────────────────────────────

    def get(self, doc_id: str) -> Optional[TDRMetadata]:
        """Retourne les métadonnées d'un document."""
        if doc_id in self._cache:
            try:
                return TDRMetadata(**self._cache[doc_id])
            except Exception:
                return None
        return None

    def get_all_cached(self) -> Dict[str, TDRMetadata]:
        """Retourne toutes les métadonnées disponibles."""
        result = {}
        for doc_id, raw in self._cache.items():
            try:
                result[doc_id] = TDRMetadata(**raw)
            except Exception as e:
                logger.warning(f"Erreur parsing {doc_id}: {e}")
        return result

    def get_filter_options(self) -> Dict[str, List[str]]:
        """Valeurs disponibles pour les filtres de recherche (dropdowns frontend)."""
        domaines, pays_set, bailleurs, types_mission, langues, regions = (
            set(), set(), set(), set(), set(), set()
        )

        for raw in self._cache.values():
            if raw.get("domaine"):
                domaines.add(raw["domaine"])
            if raw.get("bailleur"):
                bailleurs.add(raw["bailleur"])
            if raw.get("type_mission"):
                types_mission.add(raw["type_mission"])
            if raw.get("langue"):
                langues.add(raw["langue"])
            for p in raw.get("pays", []) or []:
                if p:
                    pays_set.add(p)
            for r in raw.get("regions", []) or []:
                if r:
                    regions.add(r)

        return {
            "domaines": sorted(domaines),
            "pays": sorted(pays_set),
            "bailleurs": sorted(bailleurs),
            "types_mission": sorted(types_mission),
            "langues": sorted(langues),
            "regions": sorted(regions),
        }

    # ─── Utilitaires ─────────────────────────────────────────────────────────────

    def _ensure_list(self, value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(v) for v in value if v]
        if isinstance(value, str):
            return [value] if value else []
        return []

    def _parse_int(self, value: Any) -> Optional[int]:
        if value is None:
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None

    def _normalize_mission_type(self, value: Optional[str]) -> Optional[str]:
        if not value:
            return None
        VALID_TYPES = {
            "Évaluation", "Audit", "Étude", "Assistance technique",
            "Formation", "Conseil", "Recherche", "Supervision", "Autre"
        }
        if value in VALID_TYPES:
            return value
        for t in VALID_TYPES:
            if t.lower() == value.lower():
                return t
        for t in VALID_TYPES:
            if t.lower() in value.lower():
                return t
        return "Autre"


# ─── Singleton ───────────────────────────────────────────────────────────────────

_metadata_service: Optional[MetadataService] = None


def get_metadata_service() -> MetadataService:
    """Retourne l'instance singleton du service de métadonnées."""
    global _metadata_service
    if _metadata_service is None:
        _metadata_service = MetadataService()
    return _metadata_service