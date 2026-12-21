# Adaptive Multi-Hop Agentic GraphRAG for Gastric Cancer

An integrated biomedical question-answering retrieval project combining a biomedical query-processing pipeline with an adaptive, graph-based retrieval subsystem over the Gastric Cancer Knowledge Graph.

The system processes a natural-language biomedical question, extracts and normalizes entities, identifies query intent and complexity, and then selects an appropriate retrieval strategy. Retrieval can use graph neighbourhoods, multi-hop paths, stored entity embeddings, or a hybrid of semantic candidate discovery and graph expansion.

> **Research note:** Retrieved paths, structural relationship validation, ranking scores, and embedding similarity are evidence signals. They do not independently establish biomedical causality, clinical validity, or scientific truth.

## 1. System overview

The project has two connected major components:

1. **Biomedical query processing** — preprocesses the question, performs biomedical named-entity recognition, normalizes entity mentions, detects intent, estimates complexity, and resolves entities against the graph.
2. **Agentic GraphRAG retrieval** — plans and executes single-hop, multi-hop, semantic, or hybrid retrieval; validates relationship endpoint patterns; detects evidence gaps; ranks results; and can adapt graph traversal depth.

### High-level workflow

```text
Natural-language biomedical question
                |
                v
       Query-processing module
   preprocessing / NER / normalization
      intent / complexity / resolution
                |
                v
        Retrieval requirements
                |
                v
         Agentic retrieval planner
                |
       +--------+---------+----------+
       |        |         |          |
       v        v         v          v
   Single-hop Multi-hop Semantic   Hybrid
       |        |         |          |
       +--------+---------+----------+
                |
                v
       Relationship validation
                |
                v
       Gap detection and ranking
                |
                v
       Adaptive retrieval control
                |
                v
       Structured retrieval evidence
```

## 2. Repository structure

```text
KG-main/
├── main.py
├── config.yaml
├── requirements.txt
├── query_processing/             # Biomedical query-processing component
├── retrieval/                    # Agentic GraphRAG retrieval subsystem
│   ├── adaptive_controller.py
│   ├── agentic_retriever.py
│   ├── evidence_ranker.py
│   ├── gap_detector.py
│   ├── hybrid_retriever.py
│   ├── multi_hop.py
│   ├── relationship_validator.py
│   ├── retrieval_planner.py
│   ├── semantic_retriever.py
│   └── single_hop.py
├── data/
│   ├── mkg_gc_original/
│   └── neo4j_import/
├── tests/
├── results/                      # Saved retrieval experiment outputs
├── docs/
│   ├── adaptive_retrieval_documentation.md
│   └── adaptive_retrieval_documentation.txt
└── README.md
```

## 3. Requirements

- Windows 10/11 or another supported Python environment.
- Python 3.10 or 3.11 (recommended for the current project setup).
- A running Neo4j instance containing the Gastric Cancer Knowledge Graph.
- Access to the graph using the connection settings configured for the project.
- Internet access on the first run if the configured Hugging Face NER model is not already cached.
- Sufficient disk space and memory for the biomedical model and embedding data.

Install dependencies in Windows PowerShell:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation for the current terminal session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## 4. Configuration and Neo4j

Review `config.yaml` before running the system. Configure the Neo4j connection to point to the Neo4j instance that contains the project graph.

Do not commit passwords, API keys, access tokens, or personal credentials. Keep secrets in local environment variables or another private configuration mechanism. Each collaborator should configure their own local credentials.

The graph import data is located under `data/neo4j_import/`. The graph used by the retrieval subsystem is expected to contain the project entity labels and relationship data. The current graph representation uses the Neo4j relationship type `RELATION`, with the original biomedical relationship category stored in the relationship property `r.type`.

## 5. Running the integrated system

Run a complete question-processing and retrieval workflow:

```powershell
python main.py --question "What genes are associated with gastric cancer?"
```

Run query processing without graph retrieval:

```powershell
python main.py --question "Which diseases are associated with BRCA1?" --query-only
```

For software-path testing without loading the biomedical NER model:

```powershell
python main.py --question "Which diseases are associated with BRCA1?" --disable-ner
```

`--disable-ner` is for software-path testing only. It does not perform biomedical entity recognition and must not be used to report NER performance.

Save the final machine-readable output:

```powershell
python main.py --question "What genes are associated with gastric cancer?" --output results\my_query.json
```

## 6. Retrieval strategies

| Strategy | Purpose |
|---|---|
| Single-hop | Retrieves entities directly connected to resolved source entities. |
| Multi-hop | Explores graph paths over multiple relationship steps. |
| Semantic | Retrieves graph entities with similar stored embedding representations. |
| Hybrid | Uses semantic candidates and expands their graph neighbourhoods. |

The retrieval planner selects a strategy using query requirements, intent, and complexity signals. The agentic retriever coordinates the selected retrieval components and returns structured evidence.

## 7. Adaptive retrieval, validation, and ranking

The adaptive controller begins with an initial graph traversal depth and evaluates the returned evidence. It can increase the hop depth when the number of unique targets is below the configured minimum, subject to a maximum hop limit. It can stop early when sufficient unique targets have been found.

The relationship validator compares observed endpoint labels with expected endpoint patterns for supported biomedical relationship categories. Its statuses distinguish structurally consistent patterns from dataset-observed but unverified patterns, potential label mismatches, and unknown cases.

The gap detector summarizes evidence coverage and validation findings. The evidence ranker combines evidence strength, hop depth, validation status, and target relevance into a ranking score.

These are retrieval and structural-quality mechanisms. They do not replace biomedical expert review or independent scientific validation.

## 8. Tests

Run the project test suite:

```powershell
python -m pytest -v
```

Run an individual retrieval test script when needed:

```powershell
python test_single_hop.py
python test_multi_hop.py
python test_relationship_validator.py
python test_evidence_ranker.py
python test_adaptive_retrieval.py
```

The saved files in `results/` and `adaptive_output.txt` are experiment outputs from the development environment. Their contents should be interpreted alongside the documented test conditions and limitations; they are not a substitute for rerunning tests on another machine.

## 9. Detailed documentation

For the full retrieval design, module-by-module explanation, algorithms, validation and ranking logic, test observations, known limitations, and a guide-facing explanation, see:

- [Adaptive retrieval documentation (Markdown)](docs/adaptive_retrieval_documentation.md)
- [Adaptive retrieval documentation (text)](docs/adaptive_retrieval_documentation.txt)

## 10. Important limitations and research practice

- Graph retrieval depends on a correctly configured and accessible Neo4j database.
- Entity normalization and graph resolution can produce candidates; a candidate match is not automatically proof of identity.
- Structural relationship validation checks label-pattern consistency, not the biological truth of an assertion.
- Dataset-observed endpoint combinations are evidence of occurrence in the dataset, not independent scientific verification.
- Semantic similarity is calculated using the available stored entity embeddings. Similarity does not prove a biomedical relationship.
- Hybrid retrieval expands graph neighbourhoods around semantic candidates; it is not equivalent to unrestricted multi-hop traversal.
- Retrieval ranking is a prioritization mechanism, not a clinical confidence score.
- Adaptive expansion should be evaluated on representative questions. A real-graph early-stop result does not by itself demonstrate that real-graph expansion was triggered.
- Report evaluation data, model versions, configuration, thresholds, and software versions when presenting research results.

## 11. Collaboration

To assess the project on another machine, a collaborator should:

1. Clone the repository.
2. Create and activate a Python virtual environment.
3. Install `requirements.txt`.
4. Configure their own Neo4j connection and private credentials.
5. Confirm that the required graph is available in Neo4j.
6. Run the tests and a sample question.
7. Review the detailed documentation and saved experiment outputs.

