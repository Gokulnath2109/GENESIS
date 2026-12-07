import pytest

from app.knowledge_graph.exceptions import GraphOntologyError
from app.knowledge_graph.normalization.entity_normalizer import (
    EntityNormalizationService,
)
from app.knowledge_graph.normalization.entity_resolver import EntityResolutionService
from app.knowledge_graph.ontology import EntityCategory, validate_predicate
from app.knowledge_graph.storage.memory_store import InMemoryGraphStore


def test_ontology_predicate_validation():
    assert validate_predicate("INHIBITS").value == "INHIBITS"
    with pytest.raises(GraphOntologyError):
        validate_predicate("INVENTED_PREDICATE")


def test_entity_normalization_preserves_formulas_and_aliases():
    norm = EntityNormalizationService()
    canonical, search, aliases = norm.normalize_name("Poly(methyl methacrylate)")
    assert canonical == "PMMA"
    assert search == "pmma"
    assert "Poly(methyl methacrylate)" in aliases

    chem_can, _, _ = norm.normalize_name("  Li7La3Zr2O12  ")
    assert chem_can == "Li7La3Zr2O12"


def test_entity_resolution_type_safety_and_fuzzy_candidates():
    norm = EntityNormalizationService()
    resolver = EntityResolutionService()

    e1 = norm.build_entity_node(
        raw_name="PMMA",
        entity_type=EntityCategory.MATERIAL,
        document_id="doc-1",
    )
    e2_alias = norm.build_entity_node(
        raw_name="Poly(methyl methacrylate)",
        entity_type=EntityCategory.MATERIAL,
        document_id="doc-2",
    )
    e3_diff_type = norm.build_entity_node(
        raw_name="PMMA",
        entity_type=EntityCategory.SCIENTIFIC_METHOD,
        document_id="doc-2",
    )

    resolved, reason = resolver.resolve(e2_alias, [e1])
    assert resolved.entity_id == e1.entity_id
    assert reason is not None

    # Different entity types must never merge
    unresolved, reason2 = resolver.resolve(e3_diff_type, [e1])
    assert unresolved.entity_id != e1.entity_id
    assert reason2 is None


@pytest.mark.asyncio
async def test_inmemory_entity_merge_preserves_aliases_and_redirects():
    store = InMemoryGraphStore()
    norm = EntityNormalizationService()
    e_src = norm.build_entity_node(
        raw_name="LLZO-Cubic",
        entity_type=EntityCategory.MATERIAL,
        document_id="doc-1",
    )
    e_tgt = norm.build_entity_node(
        raw_name="Li7La3Zr2O12",
        entity_type=EntityCategory.MATERIAL,
        document_id="doc-2",
    )
    await store.upsert_entities([e_src, e_tgt])
    rec = await store.merge_entities(
        source_entity_id=e_src.entity_id,
        target_entity_id=e_tgt.entity_id,
        reason="Confirmed identical crystal phase",
        merged_by="dr.vance@genesis.edu",
    )
    assert rec.target_entity_id == e_tgt.entity_id
    assert await store.find_entity(e_src.entity_id) is None
    merged = await store.find_entity(e_tgt.entity_id)
    assert merged is not None
    assert "LLZO-Cubic" in merged.aliases
