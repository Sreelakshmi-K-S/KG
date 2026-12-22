
import json
from pathlib import Path

from answer_verification import AnswerValidator


def load_json(filename):
    path = Path(filename)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {filename}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def main():
    print("\nSTEP 1: LOADING GENERATED ANSWER")

    generated_answer = load_json("generated_answer.json")
    print("Generated answer loaded.")

    print("\nSTEP 2: LOADING EVIDENCE CONTEXT")

    evidence_context = load_json("evidence_context.json")
    print("Evidence context loaded.")

    print("\nSTEP 3: VERIFYING ANSWER")

    validator = AnswerValidator()

    verification_result = validator.validate(
        generated_answer,
        evidence_context
    )

    output_path = Path("answer_verification_output.json")

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(
            verification_result,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nANSWER VERIFICATION COMPLETED")
    print("--------------------------------")

    print("Status:", verification_result["status"])

    if verification_result["status"] == "completed":
        entity_result = verification_result["entity_verification"]
        relationship_result = verification_result[
            "relationship_verification"
        ]
        claim_result = verification_result["claim_verification"]

        print(
            "Supported entities:",
            entity_result["supported_entity_count"]
        )

        print(
            "Supported relationships:",
            relationship_result["supported_relationship_count"]
        )

        print(
            "Unverified relationships:",
            relationship_result["unverified_relationship_count"]
        )

        print(
            "Traceable sentences:",
            claim_result["traceable_count"]
        )

        print(
            "Untraceable sentences:",
            claim_result["untraceable_count"]
        )

    print("\nOutput saved:", output_path.resolve())


if __name__ == "__main__":
    main()
