import hashlib
import re
import unicodedata

from app.knowledge_graph.ontology import EntityCategory
from app.knowledge_graph.schemas import GraphEntityNode

_WS_RE = re.compile(r"\s+")

DEFAULT_SCIENTIFIC_ALIASES: dict[str, str] = {
    "poly(methyl methacrylate)": "PMMA",
    "polymethyl methacrylate": "PMMA",
    "li7la3zr2o12": "Li7La3Zr2O12",
    "llzo": "Li7La3Zr2O12",
    "density functional theory": "DFT",
    "electrochemical impedance spectroscopy": "EIS",
    "x-ray diffraction": "XRD",
    "scanning electron microscopy": "SEM",
    "transmission electron microscopy": "TEM",
}


class EntityNormalizationService:
    """Normalizes scientific entity names while preserving chemical formulas and Greek symbols."""

    def __init__(self, alias_map: dict[str, str] | None = None) -> None:
        self.alias_map = {**DEFAULT_SCIENTIFIC_ALIASES, **(alias_map or {})}

    def normalize_name(self, raw_name: str) -> tuple[str, str, list[str]]:
        """Returns (canonical_name, normalized_search_name, aliases)."""
        cleaned = _WS_RE.sub(" ", unicodedata.normalize("NFKC", raw_name)).strip()
        lowered = cleaned.lower()

        aliases: list[str] = []
        canonical = self.alias_map.get(lowered, cleaned)
        if canonical != cleaned:
            aliases.append(cleaned)

        search_key = _WS_RE.sub(" ", canonical.lower()).strip()
        return canonical, search_key, aliases

    def stable_entity_id(self, canonical_name: str, entity_type: EntityCategory) -> str:
        seed = f"{entity_type.value}:{canonical_name.lower()}"
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]
        return f"ent-{digest}"

    def build_entity_node(
        self,
        *,
        raw_name: str,
        entity_type: EntityCategory,
        document_id: str,
        research_id: str | None = None,
        paper_id: str | None = None,
        external_ids: dict[str, str] | None = None,
        extraction_method: str = "rule_based",
    ) -> GraphEntityNode:
        canonical, search_name, aliases = self.normalize_name(raw_name)
        entity_id = self.stable_entity_id(canonical, entity_type)
        return GraphEntityNode(
            entity_id=entity_id,
            original_name=raw_name.strip(),
            canonical_name=canonical,
            normalized_search_name=search_name,
            entity_type=entity_type,
            aliases=aliases,
            external_ids=external_ids or {},
            source_document_ids=[document_id],
            source_paper_ids=[paper_id] if paper_id else [],
            research_ids=[research_id] if research_id else [],
            extraction_method=extraction_method,
        )
