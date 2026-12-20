import pytest
from query_processing.preprocessing import QueryPreprocessor


def test_normalize_preserves_gene_symbol_case():
    processor = QueryPreprocessor()
    assert processor.normalize("  BRCA1   and   p53 ") == "BRCA1 and p53"


def test_empty_question_rejected():
    processor = QueryPreprocessor()
    with pytest.raises(ValueError):
        processor.validate("   ")


def test_non_string_rejected():
    processor = QueryPreprocessor()
    with pytest.raises(TypeError):
        processor.validate(None)
