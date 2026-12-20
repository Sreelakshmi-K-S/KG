from query_processing.graph_entity_resolver import GraphEntityResolver
from query_processing.schemas import EntityMention
from query_processing.config import load_config


def main():
    app_config = load_config("config.yaml")
    graph_config = app_config.raw.get("graph", {})

    resolver = GraphEntityResolver(graph_config)

    try:
        print("Checking Neo4j connection...")

        if not resolver.verify_connection():
            print("Connection failed.")
            return

        print("Connected successfully!")

        mentions = [
            EntityMention(
                text="APP",
                label="GENE_OR_GENE_PRODUCT",
            ),
            EntityMention(
                text="gastric cancer",
                label="DISEASE",
            ),
        ]

        result = resolver.resolve_many(mentions)

        print("\nResolution summary:")
        print(result["summary"])

        for item in result["results"]:
            print(item)

    finally:
        resolver.close()


if __name__ == "__main__":
    main()