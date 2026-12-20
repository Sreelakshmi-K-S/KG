# Biomedical Query Processing Module

A standalone, modular query-processing component for a biomedical GraphRAG system.
It can be developed before the Neo4j knowledge graph exists. Graph-dependent entity
resolution is explicitly marked as pending until a graph/ontology catalogue is connected.

## Recommended NER checkpoint

Default: `quorumbio/biomedical-ner-gene-chemical-disease-species`

This BioMedBERT-based token-classification checkpoint recognizes Gene (including gene
products), Chemical, Disease, Species, Variant and CellLine mentions. It does not provide
a dedicated Biological Process or Pathway class. Validate it on your own biomedical
question set before claiming performance. The checkpoint is configurable in
`config.yaml`; it can be replaced without changing the rest of the pipeline.

Model card:
https://huggingface.co/quorumbio/biomedical-ner-gene-chemical-disease-species

## 1. Requirements

- Windows 10/11
- Python 3.10 or 3.11 (recommended)
- VS Code with the Python extension
- Internet access for the first model download
- RAM: 8 GB minimum is preferable; CPU inference works but may be slower.
  A compatible NVIDIA GPU is optional.

## 2. Setup in Windows PowerShell

Open this folder in VS Code. In the integrated terminal:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation for this terminal session only:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

If `py -3.11` is unavailable, install Python 3.11 and select that interpreter in VS Code.

## 3. Run

First run downloads the Hugging Face model and may take several minutes:

```powershell
python main.py --question "How is the APP gene related to Alzheimer's disease?"
```

For a quick pipeline test without loading the large NER model:

```powershell
python main.py --question "Which diseases are associated with BRCA1?" --disable-ner
```

The `--disable-ner` option is for software-path testing only. It does not perform biomedical
entity recognition and must not be used to report NER results.

Save machine-readable output:

```powershell
python main.py --question "What diseases are associated with BRCA1?" --output reports\query.json
```

Run unit tests:

```powershell
python -m pytest
```

## 4. Architecture

1. `preprocessing.py` - conservative text normalization; preserves the original question.
2. `biomedical_ner.py` - pluggable Hugging Face token-classification inference.
3. `entity_normalization.py` - alias normalization and optional fuzzy candidate suggestions.
4. `intent_detection.py` - transparent baseline intent classifier.
5. `complexity_analysis.py` - heuristic retrieval requirement estimate, not a graph traversal decision.
6. `query_processor.py` - orchestrates the stages and produces a stable JSON-compatible request.
7. `schemas.py` - typed data contracts.

## 5. Important limitations and research practice

- This module does not execute Cypher and does not claim an entity is present in Neo4j.
- Entity linking to the actual graph requires the graph's labels, canonical IDs, aliases and
  relationship schema. Until supplied, mentions remain `unresolved` or `catalogue_only`.
- A fuzzy match is a candidate, not proof of identity. Never auto-merge biomedical concepts
  solely because their names are similar.
- The intent and complexity components are initial transparent baselines. Evaluate them on
  an annotated question set; refine or train a classifier if the baseline is inadequate.
- `maximum_hops` is a retrieval hint, not a guarantee. The adaptive retriever should make the
  final graph-aware decision after inspecting graph connectivity and evidence.
- NER model performance varies by domain and entity type. Build an annotated test set from
  the types of biomedical questions your system will receive, and report precision, recall
  and F1 before making performance claims.
- For a publication-quality system, record model ID/revision, package versions, config,
  threshold, evaluation dataset and random seeds. Pin a model revision after selecting it.

## 6. Next integration point

When the graph becomes available, implement a `GraphEntityCatalog` adapter that returns
canonical entity IDs, labels, aliases and supported relationship types. Replace the
catalogue stub in `entity_normalization.py` with this adapter. Keep the output contract
in `schemas.py` stable so the adaptive retrieval module can consume it.

## 7. Project layout

```text
biomedical_query_processing/
├── config.yaml
├── requirements.txt
├── main.py
├── query_processing/
│   ├── __init__.py
│   ├── config.py
│   ├── schemas.py
│   ├── preprocessing.py
│   ├── biomedical_ner.py
│   ├── entity_normalization.py
│   ├── intent_detection.py
│   ├── complexity_analysis.py
│   └── query_processor.py
└── tests/
    ├── test_preprocessing.py
    ├── test_intent.py
    └── test_complexity.py
```
