from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path

from query_processing.config import load_config
from query_processing.query_processor import QueryProcessor


def parse_args():
    parser = argparse.ArgumentParser(
        description="Biomedical GraphRAG query-processing module"
    )
    parser.add_argument("--question", required=True, help="Biomedical question")
    parser.add_argument("--config", default="config.yaml", help="YAML config path")
    parser.add_argument("--output", help="Optional JSON output path")
    parser.add_argument(
        "--disable-ner",
        action="store_true",
        help="Skip NER for orchestration testing only",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    config = load_config(args.config)
    processor = QueryProcessor(config.raw, disable_ner=args.disable_ner)
    result = processor.process(args.question)
    rendered = json.dumps(result.to_dict(), indent=2, ensure_ascii=False)

    print(rendered)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(rendered, encoding="utf-8")
        print(f"\nSaved result to: {output_path.resolve()}")


if __name__ == "__main__":
    main()
