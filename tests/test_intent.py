from query_processing.intent_detection import IntentDetector


def test_relationship_intent():
    result = IntentDetector().predict(
        "How is APP related to Alzheimer's disease?"
    )
    assert result.intent == "RELATIONSHIP_IDENTIFICATION"


def test_definition_intent():
    result = IntentDetector().predict("What is Alzheimer's disease?")
    assert result.intent == "DEFINITION"
