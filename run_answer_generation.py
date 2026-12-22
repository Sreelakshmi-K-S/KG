
import json
from pathlib import Path

from answer_generation import BiomedicalAnswerGenerator


def main():

    input_file = Path("evidence_context.json")

    with input_file.open(
        "r", encoding="utf-8"
    ) as file:
        context = json.load(file)

    print("Generating biomedical answer using Llama...")

    generator = BiomedicalAnswerGenerator(
        model="llama3.2:3b"
    )

    result = generator.generate(context)

    print("\nANSWER GENERATION RESULT")
    print("=" * 60)

    print("Status:", result["status"])
    print("Question:", result["question"])

    print("\nGenerated answer:\n")
    print(result["answer"])

    output_file = Path("generated_answer.json")

    with output_file.open(
        "w", encoding="utf-8"
    ) as file:
        json.dump(
            result,
            file,
            indent=2,
            ensure_ascii=False,
        )

    print("\nSaved:", output_file.resolve())


if __name__ == "__main__":
    main()
