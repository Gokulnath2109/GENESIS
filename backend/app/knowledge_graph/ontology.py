from enum import StrEnum

from app.knowledge_graph.exceptions import GraphOntologyError


class NodeType(StrEnum):
    RESEARCH_PROJECT = "ResearchProject"
    RESEARCH_PAPER = "ResearchPaper"
    SCIENTIFIC_DOCUMENT = "ScientificDocument"
    AUTHOR = "Author"
    DOCUMENT_SECTION = "DocumentSection"
    SCIENTIFIC_ENTITY = "ScientificEntity"
    SCIENTIFIC_CLAIM = "ScientificClaim"
    EVIDENCE_PASSAGE = "EvidencePassage"
    BIBLIOGRAPHIC_REFERENCE = "BibliographicReference"
    EXTRACTED_TABLE = "ExtractedTable"
    EXTRACTED_FIGURE = "ExtractedFigure"
    EXTRACTED_EQUATION = "ExtractedEquation"
    RELATIONSHIP_ASSERTION = "RelationshipAssertion"


class EntityCategory(StrEnum):
    MATERIAL = "Material"
    CHEMICAL_COMPOUND = "ChemicalCompound"
    PROTEIN = "Protein"
    GENE = "Gene"
    ORGANISM = "Organism"
    SCIENTIFIC_METHOD = "ScientificMethod"
    ALGORITHM = "Algorithm"
    SCIENTIFIC_PROPERTY = "ScientificProperty"
    DATASET = "Dataset"
    SCIENTIFIC_CONCEPT = "ScientificConcept"
    INSTRUMENT = "Instrument"
    EXPERIMENTAL_VARIABLE = "ExperimentalVariable"
    UNIT_OF_MEASUREMENT = "UnitOfMeasurement"
    OTHER = "Other"


class StructuralRelation(StrEnum):
    HAS_DOCUMENT = "HAS_DOCUMENT"
    REPRESENTS_PAPER = "REPRESENTS_PAPER"
    AUTHORED_BY = "AUTHORED_BY"
    HAS_SECTION = "HAS_SECTION"
    CONTAINS_CLAIM = "CONTAINS_CLAIM"
    SUPPORTED_BY = "SUPPORTED_BY"
    MENTIONS = "MENTIONS"
    HAS_TABLE = "HAS_TABLE"
    HAS_FIGURE = "HAS_FIGURE"
    HAS_EQUATION = "HAS_EQUATION"
    CITES = "CITES"
    REFERENCES_PAPER = "REFERENCES_PAPER"
    HAS_SUBJECT = "HAS_SUBJECT"
    HAS_OBJECT = "HAS_OBJECT"
    DERIVED_FROM = "DERIVED_FROM"


class ScientificPredicate(StrEnum):
    IS_A = "IS_A"
    PART_OF = "PART_OF"
    HAS_PROPERTY = "HAS_PROPERTY"
    USES_METHOD = "USES_METHOD"
    MEASURED_BY = "MEASURED_BY"
    PRODUCES = "PRODUCES"
    COMPARED_WITH = "COMPARED_WITH"
    ASSOCIATED_WITH = "ASSOCIATED_WITH"
    INHIBITS = "INHIBITS"
    ACTIVATES = "ACTIVATES"
    CORRELATES_WITH = "CORRELATES_WITH"
    CONTRADICTS = "CONTRADICTS"


class VerificationStatus(StrEnum):
    CANDIDATE = "candidate"
    EVIDENCE_SUPPORTED = "evidence_supported"
    REQUIRES_REVIEW = "requires_review"
    HUMAN_VERIFIED = "human_verified"
    REJECTED = "rejected"
    CONTRADICTED = "contradicted"


_MODULE04_TO_CATEGORY: dict[str, EntityCategory] = {
    "chemical_compound": EntityCategory.CHEMICAL_COMPOUND,
    "material": EntityCategory.MATERIAL,
    "protein": EntityCategory.PROTEIN,
    "gene": EntityCategory.GENE,
    "organism": EntityCategory.ORGANISM,
    "method": EntityCategory.SCIENTIFIC_METHOD,
    "algorithm": EntityCategory.ALGORITHM,
    "property": EntityCategory.SCIENTIFIC_PROPERTY,
    "measurement": EntityCategory.UNIT_OF_MEASUREMENT,
    "instrument": EntityCategory.INSTRUMENT,
    "dataset": EntityCategory.DATASET,
    "concept": EntityCategory.SCIENTIFIC_CONCEPT,
}


def map_module04_entity_type(raw_type: str) -> EntityCategory:
    return _MODULE04_TO_CATEGORY.get(raw_type.strip().lower(), EntityCategory.OTHER)


def map_category_to_reactflow_type(category: str) -> str:
    lower = category.lower()
    if "compound" in lower or "material" in lower:
        return "compound"
    if "method" in lower or "algorithm" in lower or "instrument" in lower:
        return "method"
    if "property" in lower or "unit" in lower or "variable" in lower:
        return "metric"
    if "organism" in lower or "protein" in lower or "gene" in lower:
        return "organism"
    return "concept"


def validate_predicate(predicate: str) -> ScientificPredicate:
    try:
        return ScientificPredicate(predicate)
    except ValueError as exc:
        raise GraphOntologyError(
            f"Unsupported scientific predicate '{predicate}'. "
            f"Allowed: {[p.value for p in ScientificPredicate]}"
        ) from exc
