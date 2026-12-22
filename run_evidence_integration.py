
import json
from pathlib import Path

from evidence_integration.evidence_merger import EvidenceMerger
from evidence_integration.evidence_deduplicator import EvidenceDeduplicator
from evidence_integration.evidence_organizer import EvidenceOrganizer
from evidence_integration.context_builder import ContextBuilder


def main():

    input_file = Path("retrieval_output.json")

    with input_file.open("r", encoding="utf-8") as file:
        data = json.load(file)

    retrieval = data["agentic_retrieval"]

    print("\nSTEP 1: MERGING EVIDENCE")

    merger = EvidenceMerger()
    merged = merger.merge_single(retrieval)

    print("Merged evidence:", len(merged))

    print("\nSTEP 2: DEDUPLICATING EVIDENCE")

    deduplicator = EvidenceDeduplicator()
    unique = deduplicator.deduplicate(merged)

    print("Unique evidence:", len(unique))

    print("\nSTEP 3: ORGANISING EVIDENCE")

    organizer = EvidenceOrganizer()
    organized = organizer.organize(unique)

    print("Unique targets:", organized["unique_targets"])
    print("Validation groups:")

    for status, items in organized["validation_groups"].items():
        print(f"  {status}: {len(items)}")

    print("\nSTEP 4: BUILDING CONTEXT")

    builder = ContextBuilder(max_evidence_items=100)

    context = builder.build(
        question=data["question"],
        evidence_items=unique,
        retrieval_metadata={
            "retrieval_method": retrieval.get("retrieval_method"),
            "total_results": retrieval.get("total_results"),
            "gap_analysis": retrieval.get("gap_analysis"),
            "execution_history": retrieval.get("execution_history"),
            "agent_decisions": retrieval.get("agent_decisions"),
        },
    )

    output_file = Path("evidence_context.json")

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(context, file, indent=2, ensure_ascii=False)

    print("\nPIPELINE COMPLETED")
    print("Available evidence:", context["total_available_evidence"])
    print("Included evidence:", context["included_evidence_count"])
    print("Context truncated:", context["evidence_truncated"])
    print("Output saved:", output_file.resolve())


if __name__ == "__main__":
    main()
