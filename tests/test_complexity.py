from query_processing.complexity_analysis import QueryComplexityAnalyzer
from query_processing.schemas import EntityMention, IntentResult


def test_pathway_signal_suggests_multi_hop():
    analyzer = QueryComplexityAnalyzer({"multi_hop_hint": 3, "max_hops_cap": 5})
    entities = [
        EntityMention(text="APP", label="GENE_OR_GENE_PRODUCT"),
        EntityMention(text="Alzheimer's disease", label="DISEASE"),
    ]
    intent = IntentResult(
        intent="MECHANISM_EXPLANATION",
        confidence=0.75,
        method="test",
    )
    result = analyzer.analyze(
        "Explain the pathway connecting APP to Alzheimer's disease through intermediates.",
        entities,
        intent,
    )
    assert result.level == "POTENTIALLY_MULTI_HOP"
    assert result.suggested_max_hops == 3
    assert result.requires_graph_assessment is True
