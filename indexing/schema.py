"""
Schéma Qdrant : config collection + index de payload pour filtrage rapide.
"""

from qdrant_client.models import (
    Distance, VectorParams, PayloadSchemaType,
)

COLLECTION_NAME = "tdr_collection"
VECTOR_SIZE = 384  # paraphrase-multilingual-MiniLM-L12-v2
DISTANCE = Distance.COSINE

# Champs sur lesquels on filtre depuis le frontend → indexés pour vitesse
PAYLOAD_INDEXES: dict[str, PayloadSchemaType] = {
    "domaine":         PayloadSchemaType.KEYWORD,
    "bailleur":        PayloadSchemaType.KEYWORD,
    "pays":            PayloadSchemaType.KEYWORD,
    "region":          PayloadSchemaType.KEYWORD,
    "competences":     PayloadSchemaType.KEYWORD,
    "profils":         PayloadSchemaType.KEYWORD,
    "langue_document": PayloadSchemaType.KEYWORD,
    "document_id":     PayloadSchemaType.KEYWORD,
    "section":         PayloadSchemaType.KEYWORD,
}

VECTOR_CONFIG = VectorParams(size=VECTOR_SIZE, distance=DISTANCE)