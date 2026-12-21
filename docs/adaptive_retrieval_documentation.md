# Adaptive Agentic GraphRAG Retrieval Documentation
## Adaptive Multi-Hop Agentic GraphRAG for Gastric Cancer

**Purpose:** This document explains the retrieval subsystem, its files, architecture, algorithms, development challenges, solutions, test results, limitations, and how to present the work to a project guide.

## 1. Executive overview

The retrieval module finds relevant biomedical entities and relationships from the Gastric Cancer Knowledge Graph (KG) after a natural-language question has been processed.

It does not use one fixed graph query for every question. It supports four main strategies:

1. **Single-hop retrieval:** finds entities directly connected to a source entity.
2. **Multi-hop retrieval:** explores paths containing multiple relationships.
3. **Semantic retrieval:** finds graph entities with similar stored embedding representations.
4. **Hybrid retrieval:** finds semantic candidates and then explores their graph neighbourhoods.

An agentic retriever coordinates the process. A planner selects a strategy, retrieval components collect candidates, a validator checks relationship endpoint patterns, a ranker orders results, and an adaptive controller can increase graph traversal depth when target coverage is insufficient.

The system provides structured graph evidence for downstream answer generation. A retrieval result, high ranking score, structurally consistent label pattern, or high embedding similarity is **not by itself proof of scientific or clinical truth**.

## 2. Graph and project context

The Neo4j graph information recorded during project verification was:

- Approximately 24,718 nodes.
- Approximately 107,171 relationships.
- Node labels include `Entity`, `Drug`, `Gene`, `Target`, and `Disease`.
- Neo4j relationships use the common relationship type `RELATION`.
- The original biomedical relationship category is stored in the relationship property `r.type`.
- Graph import files include `data/neo4j_import/nodes.csv` and `data/neo4j_import/relationships.csv`.

For example:

```cypher
(source:Entity)-[r:RELATION]-(target:Entity)
```

The query matches the common Neo4j relationship type. The original biomedical category is read from `r.type`, for example `GENE_ASSOCIATED_WITH_DISEASE` or `TREATS`.

Nodes can have more than one label. A node can have the general label `Entity` plus a biomedical label such as `Gene`, `Drug`, or `Disease`.

## 3. Where retrieval fits in the system

```text
Natural-language question
          |
          v
Query processing
  - preprocessing
  - biomedical entity recognition
  - entity normalization
  - intent detection
  - complexity analysis
  - graph entity resolution
          |
          v
BiomedicalQuery / retrieval requirements
          |
          v
Agentic retriever
          |
          v
Retrieval planner
          |
    +-----+------+------+
    |     |      |      |
    v     v      v      v
 Single Multi  Semantic Hybrid
  hop   hop             |
         |              +-- semantic candidates
         |              +-- graph-neighbour expansion
         v
 Adaptive controller
         |
         v
 Evidence ranking and relationship validation
         |
         v
 Gap / coverage analysis
         |
         v
 Structured retrieval output
         |
         v
 Main application
```

This is a conceptual overview. The actual route depends on the selected strategy. Hybrid retrieval combines semantic candidate discovery with graph expansion; it is not simply another name for multi-hop retrieval.

### 3.1 Query-processing hand-off

The retrieval layer receives a processed query or its retrieval requirements. Important fields include:

- `source_entities`: normalized source entity names.
- `target_entity_types`: expected target labels, such as `Gene` or `Drug`.
- `suggested_max_hops`: a suggested traversal depth.

The `source_entity_ids` in the mapping file were found to be stale in this project context. Name-based matching is therefore used instead of assuming those IDs still identify the current Neo4j nodes.

The `query_processing` modules belong to a teammate. Retrieval changes should integrate through their interface without casually modifying those modules.

### 3.2 Main application integration

The integrated application mode used during testing was `query_processing_and_agentic_retrieval`. The observed JSON output includes root fields such as `status`, `mode`, `question`, `query_processing`, and `agentic_retrieval`.

## 4. Essential terminology

- **Entity:** a biomedical concept represented by a graph node.
- **Relationship:** a connection between two graph entities.
- **Source entity:** the entity from which retrieval begins.
- **Target entity:** an entity reached by retrieval and evaluated as a possible answer.
- **Hop:** one relationship traversal. Disease → Gene is one hop; Disease → Gene → Drug is two hops.
- **Path:** a sequence of nodes connected by relationships.
- **Evidence count:** a graph-provided count used by ranking and filtering. It should not automatically be interpreted as a count of independent clinical studies.
- **Semantic similarity:** a numerical comparison of embedding vectors; it does not establish a biomedical relationship.
- **Retrieval sufficiency:** in the adaptive controller, whether the number of unique relevant target IDs reaches the configured minimum.

## 5. Retrieval strategies

### 5.1 Single-hop retrieval

**Purpose:** Retrieve entities directly connected to the source entity.

Example question:

> Which genes are associated with gastric cancer?

Conceptual pattern:

```text
Gastric cancer --> Gene
```

The retriever searches relationships adjacent to the source entity and filters target labels when target types are supplied.

Its result records include source ID/name, target ID/name, target labels, original relationship category, evidence count, and direction.

Single-hop is suitable when the question asks for direct associations and does not require an intermediate entity.

**Recorded integration test:** The question “Which genes are associated with gastric cancer?” selected `single_hop`, returned 2,471 results and 1,853 unique targets. These are application result counts, not 2,471 independently verified biological findings.

### 5.2 Multi-hop retrieval

**Purpose:** Retrieve paths involving multiple relationships.

Example question:

> Which drugs target genes associated with gastric cancer?

A possible path shape is:

```text
Gastric cancer --> Gene <-- Drug
```

The retriever explores paths up to a requested depth, subject to a maximum hop cap and result limit. It returns path nodes, path relationships, hop count, relationship categories, evidence counts, and validation information.

A multi-hop path is a graph connection. Its existence does not automatically prove that the complete chain is a clinically meaningful causal mechanism.

**Recorded integration test:** The drug-targeting question selected `multi_hop`, returned 100 paths and 63 unique targets. The result limit was 100, so the output was capped.

### 5.3 Semantic retrieval

**Purpose:** Find entities with similar embedding representations.

The semantic retriever uses precomputed entity vectors from:

```text
data/mkg_gc_original/embedding_vectors.npz
```

The inspected archive contained:

- `entity_ids`: 16,746 entries.
- `entity_names`: 16,746 entries.
- `vectors`: shape `(16746, 150)`, with `float32` values.

The general process is:

1. Resolve the input entity to an available embedding entry.
2. Compare its vector with candidate vectors using cosine similarity.
3. Select the top candidates.
4. Verify candidate names against Neo4j and retrieve their labels/details.
5. Return candidate entities with similarity values.

The mapping review file is:

```text
data/mkg_gc_original/embedding_mapping_review.csv
```

The mapping export used `EXACT_MATCH` and `NORMALIZED_MATCH` entries. During project checks, all 16,746 embedding entity names were found among graph node names in `nodes.csv`.

**Important limitation:** These are entity-to-entity similarities using stored entity vectors. They are not embeddings of the complete natural-language question. Similarity is a candidate-discovery signal, not a biomedical relationship.

A direct semantic-only strategy override test succeeded and returned 10 results.

### 5.4 Hybrid retrieval

**Purpose:** Combine semantic candidate discovery with graph-neighbour retrieval.

The hybrid retriever:

1. Uses semantic similarity to identify candidate entities.
2. Expands around those candidates using graph relationships.
3. Returns graph-neighbour information together with semantic similarity information.

Keep these signals distinct:

- Semantic similarity connects the source to a candidate in embedding space.
- A graph relationship is a stored Neo4j assertion with its own category and evidence information.

The current hybrid implementation expands one graph hop around semantic candidates. It should not be described as unrestricted arbitrary multi-hop traversal.

**Recorded integration tests:** The similar-mechanisms question returned 104 hybrid results and 89 unique targets. Another semantic-intent question returned 193 results and 181 unique targets.

## 6. File-by-file explanation

### 6.1 `retrieval/retrieval_planner.py`

**Responsibility:** Choose the retrieval strategy.

The planner considers question wording and query-processing information such as intent and complexity.

Supported strategies:

- `single_hop`
- `multi_hop`
- `semantic`
- `hybrid`

Examples of planning cues:

| Question requirement | Likely strategy |
|---|---|
| Direct association | Single-hop |
| Through, via, downstream, upstream, explicit multi-hop | Multi-hop |
| Similar meaning or similar entities, semantic only | Semantic |
| Similar pathways/genes plus graph evidence | Hybrid |

A planning issue was identified: the generic phrase “associated with” was too broad as a multi-hop cue. It was removed from the multi-hop cue list so direct association questions could select single-hop retrieval.

Four planner tests were reported as passing: single-hop, multi-hop, hybrid, and semantic selection. The later automatic integration regression test also passed for its four sample questions.

### 6.2 `retrieval/single_hop.py`

**Responsibility:** Retrieve direct graph neighbours.

Constructor:

```python
SingleHopRetriever(driver, database="neo4j")
```

Main method:

```python
retrieve(retrieval_requirements)
```

It uses the Neo4j driver and database name, matches source and target entities connected by a `RELATION` relationship, and reads the original category from `r.type`. It applies target-label filtering when target types are supplied.

### 6.3 `retrieval/multi_hop.py`

**Responsibility:** Retrieve graph paths up to a specified depth.

Constructor:

```python
MultiHopRetriever(
    driver,
    database="neo4j",
    max_hops_cap=5,
    result_limit=100
)
```

Main method:

```python
retrieve(retrieval_requirements, max_hops=None)
```

It explores paths up to the requested depth, subject to its cap. Results include path nodes, path relationships, relationship categories, evidence counts, and validation information.

A result count equal to the configured limit can mean that more paths exist beyond the returned set.

### 6.4 `retrieval/relationship_validator.py`

**Responsibility:** Check whether relationship endpoint labels match expected patterns and whether combinations have been observed in the dataset.

Strict expected patterns include:

| Relationship category | Expected endpoint pattern |
|---|---|
| `GENE_ASSOCIATED_WITH_GENE` | Gene–Gene |
| `GENE_ASSOCIATED_WITH_DISEASE` | Gene–Disease |
| `DRUG_ASSOCIATED_WITH_GENE` | Drug–Gene or Drug–Target |
| `DRUG_ASSOCIATED_WITH_DRUG` | Drug–Drug |
| `TREATS` | Drug–Disease |

Endpoint checking is symmetric where appropriate.

Validation statuses:

- **`consistent`:** endpoint labels match the strict expected pattern. This is structural consistency, not proof of biomedical truth.
- **`dataset_observed_unverified`:** the endpoint-label combination was observed in the exported graph data but does not match the strict expected pattern. Occurrence is not scientific verification.
- **`potential_label_mismatch`:** the combination was not found among the observed combinations used by the validator. This is a warning for inspection, not proof that the relationship is false.
- **`unknown`:** the relationship could not be assigned a known validation outcome.

The revised statuses avoid treating every unexpected endpoint combination as definitely false. Dataset-observed endpoint combinations show what occurs in the export; they are not a substitute for scientific validation.

### 6.5 `retrieval/gap_detector.py`

**Responsibility:** Identify retrieval coverage and relationship-validation gaps.

The revised gap analysis tracks:

- consistent relationship count
- dataset-observed-unverified relationship count
- potential-label-mismatch count
- separate gap categories
- unique target count
- whether further retrieval is required

The `requires_further_retrieval` decision is based on whether unique target count is below the configured minimum. It is not automatically true merely because a validation warning exists.

A result set can contain validation warnings and still meet target coverage. Conversely, it can have structurally consistent relationships but insufficient target coverage.

### 6.6 `retrieval/evidence_ranker.py`

**Responsibility:** Rank retrieved paths/results using multiple signals.

Current validation score mapping:

```python
VALIDATION_SCORES = {
    "consistent": 100.0,
    "dataset_observed_unverified": 75.0,
    "potential_label_mismatch": 40.0,
}
```

Unknown statuses use a default score of 50.

Current ranking weights:

| Component | Weight |
|---|---:|
| Evidence score | 0.40 |
| Hop score | 0.20 |
| Validation score | 0.20 |
| Target relevance score | 0.20 |

- **Evidence:** uses a log-normalized treatment of evidence counts.
- **Hop:** shorter paths receive a higher score; the implemented form is `100 / number_of_hops`.
- **Validation:** uses the validation-status score mapping.
- **Target relevance:** scores whether target labels intersect the requested target entity types. If target types are absent, a neutral score is used.

The weighted score is a heuristic for ordering candidates. It is not a probability, clinical confidence score, or measure of scientific truth.

A ranker test confirmed the intended order: consistent, dataset-observed-unverified, then potential-label-mismatch. The controlled test produced total scores of approximately 75.53, 70.53, and 63.53.

### 6.7 `retrieval/adaptive_controller.py`

**Responsibility:** Control iterative multi-hop retrieval based on target coverage.

Constructor:

```python
AdaptiveRetrievalController(
    retriever,
    max_hops=5,
    min_unique_targets=5,
    min_evidence_count=1,
    evidence_ranker=None,
)
```

Main method:

```python
retrieve(retrieval_requirements)
```

Execution:

1. Read `suggested_max_hops`.
2. Clamp the initial depth to at least one and at most the configured maximum.
3. Retrieve paths at the current depth.
4. Rank the retrieved results.
5. Evaluate target type and minimum evidence count.
6. Count unique target IDs among relevant results.
7. Stop if the unique target count reaches the threshold.
8. Otherwise increase hop depth by one and retrieve again.
9. Stop at sufficient coverage or the maximum hop limit.

**Why unique target IDs?** Many different paths can lead to the same target. Counting paths alone could make retrieval appear sufficient even if it found only a few distinct entities.

**Stopping reasons:**

- `sufficient_unique_targets_found`
- `maximum_hop_limit_reached`

**Execution history** records hop count, total paths, relevant path count, unique target count, sufficiency, ranking summary, and validation summary for each iteration.

**Path validation classification:** a path is classified by its least certain relationship. Potential mismatch takes precedence, then unknown, then dataset-observed-unverified, otherwise consistent.

`relationship_mismatch_percentage` counts only `potential_label_mismatch`. It does not count all relationships that are not `consistent`.

### 6.8 `retrieval/semantic_retriever.py`

**Responsibility:** Retrieve semantically similar graph entities using precomputed entity embeddings.

It loads the embedding archive, calculates cosine similarities, selects top candidates, and verifies candidates against graph entity information. Similarity values are ranking signals, not biomedical relation strengths.

### 6.9 `retrieval/hybrid_retriever.py`

**Responsibility:** Combine semantic candidate retrieval and graph-neighbour expansion.

It obtains semantic candidates and then retrieves graph relationships around them. Output can contain semantic similarity and graph evidence information.

The current implementation performs one-hop expansion around semantic candidates. It is not arbitrary-depth adaptive semantic graph traversal.

### 6.10 `retrieval/agentic_retriever.py`

**Responsibility:** Orchestrate planning and execution of the selected strategy.

It uses the planner and dispatches to the appropriate retrieval implementation.

Supported strategies:

```python
VALID_STRATEGIES = {
    "single_hop",
    "multi_hop",
    "semantic",
    "hybrid",
}
```

It supports an optional `strategy_override`. For example:

```python
AgenticRetriever(
    driver=driver,
    strategy_override="single_hop",
)
```

When no override is provided, normal automatic planning is used. The override allows controlled testing without replacing the planner's normal behaviour.

The agentic retriever also normalizes retrieval requirements and adapts the different result structures into a common orchestration output.

### 6.11 `main.py`

**Responsibility:** Connect query processing and agentic retrieval.

It accepts the question, invokes query processing, passes the processed query to retrieval, and returns the combined application result.

The integrated main application was tested with representative single-hop, multi-hop, and hybrid questions. Semantic-only override was tested directly through `AgenticRetriever`.

### 6.12 Supporting data/configuration

| File/location | Purpose |
|---|---|
| `data/neo4j_import/nodes.csv` | Exported graph nodes |
| `data/neo4j_import/relationships.csv` | Exported graph relationships and endpoint data |
| `data/mkg_gc_original/embedding_vectors.npz` | Entity names, IDs, and embedding vectors |
| `data/mkg_gc_original/embedding_mapping_review.csv` | Embedding-to-graph mapping review |
| `config.yaml` | Application configuration |
| `requirements.txt` | Python dependencies |

## 7. Important design decisions

1. **Preserve original relationship categories:** the graph uses `RELATION`, while `r.type` contains the original category.
2. **Preserve uncertain dataset relationships:** unexpected combinations are not automatically discarded or called false.
3. **Use unique target coverage:** multiple paths to one target do not count as multiple unique answer entities.
4. **Keep semantic and graph evidence distinct:** similarity is a candidate signal; graph edges are stored relationships.
5. **Keep automatic planning as default:** strategy override is optional and does not replace normal planning.
6. **Bound traversal and result volume:** the multi-hop retriever has a hop cap and result limit.

## 8. Problems encountered and solutions

### Problem 1: Generic association wording caused incorrect strategy selection

**Issue:** “Associated with” was too broad as a multi-hop cue. A direct gene-association question could be routed to multi-hop.

**Solution:** Removed the generic phrase from multi-hop cues. Direct association questions could then select single-hop; explicit path/targeting wording could still select multi-hop.

**Verification:** Planner tests and the final automatic strategy regression test passed.

### Problem 2: Semantic questions were automatically selecting hybrid

**Issue:** With semantic and graph retrieval both enabled, a semantic-intent question could be routed to hybrid.

**Solution:** Added optional `strategy_override` to the agentic retriever so semantic-only retrieval could be explicitly tested or selected.

**Verification:** Direct semantic override succeeded and returned 10 results. Automatic planning remained active when no override was provided.

**Interpretation:** Automatic hybrid selection for a semantic-intent question remains current planner behaviour when graph retrieval is available. It does not mean the semantic retriever itself is broken.

### Problem 3: Original relationship categories were stored in a property

**Issue:** Neo4j uses `RELATION` as the relationship type, while the biomedical category is in `r.type`.

**Solution:** Retrieval and validation read `r.type` rather than assuming the Neo4j type contains the biomedical category.

### Problem 4: Unexpected endpoint-label combinations

**Issue:** Some observed relationships did not match strict endpoint patterns. Calling all such cases invalid would overstate what the graph establishes.

**Solution:** Introduced `consistent`, `dataset_observed_unverified`, `potential_label_mismatch`, and `unknown`.

**Caution:** Dataset occurrence is not scientific verification.

### Problem 5: Validation warnings and coverage gaps were conflated

**Issue:** A relationship warning does not necessarily mean more retrieval is required. A result can also have too few targets despite structurally consistent relationships.

**Solution:** The gap detector tracks validation categories separately from unique target coverage. Adaptive stopping uses the unique-target threshold.

### Problem 6: Ranking needed multiple signals

**Issue:** Ranking only by evidence count would ignore path length, validation status, and target relevance.

**Solution:** The evidence ranker combines evidence, hop count, validation, and target relevance with the documented weights.

**Caution:** The score remains heuristic.

### Problem 7: Many paths can lead to the same target

**Issue:** Counting every path could exaggerate the number of distinct answer entities.

**Solution:** The adaptive controller counts unique target IDs after relevance and evidence filtering.

### Problem 8: Adaptive retrieval needed explicit stopping behaviour

**Issue:** The controller should not stop before enough targets are found, nor continue unnecessarily after sufficient coverage.

**Solution:** Start at the suggested depth, evaluate coverage, expand one hop at a time when insufficient, and stop at sufficient coverage or the maximum depth.

**Verification:** Three controlled unit tests passed. A real Neo4j test also confirmed early stopping when 94 unique targets were found at one hop.

### Problem 9: Mapping identifiers were stale

**Issue:** Element IDs in the entity-mapping CSV were not reliable for the current Neo4j graph state.

**Solution:** Use entity names for matching rather than stale element IDs.

**Remaining concern:** Name matching can still face synonyms, spelling variants, and ambiguous names.

### Problem 10: Protecting teammate-owned query-processing code

**Issue:** The query-processing folder belongs to a teammate, so retrieval work should not accidentally overwrite it.

**Solution:** Keep retrieval changes in the retrieval layer and inspect Git changes before committing. The final Git review is still required.

## 9. Tests performed and recorded results

These are the results reported during the project work. They document the tested scenarios, not exhaustive proof of every possible runtime behaviour.

### 9.1 Strategy override tests

| Strategy | Status | Strategy returned | Results | Unique targets |
|---|---|---|---:|---:|
| Single-hop | success | single_hop | 2,471 | 1,853 |
| Multi-hop | success | multi_hop | 100 | 63 |
| Hybrid | success | hybrid | 104 | 89 |
| Semantic | success | semantic | 10 | 10 |

All four override tests passed.

### 9.2 Automatic strategy regression

| Question | Expected | Actual | Result |
|---|---|---|---|
| Which genes are associated with gastric cancer? | single_hop | single_hop | Passed |
| Which drugs target genes associated with gastric cancer? | multi_hop | multi_hop | Passed |
| Find genes with similar biological mechanisms in gastric cancer. | hybrid | hybrid | Passed |
| Find entities with similar meanings to gastric carcinoma. | hybrid | hybrid | Passed |

All four automatic strategy tests passed.

### 9.3 Adaptive controller unit tests

**Expansion:** simulated retrieval returned two unique targets at hop 2 and five at hop 3. Calls were `[2, 3]`; the controller stopped at hop 3. Passed.

**Early stopping:** simulated retrieval returned five unique targets at hop 2. Calls were `[2]`; the controller stopped at hop 2. Passed.

**Maximum hop:** simulated retrieval did not reach five targets at hops 2, 3, or 4. Calls were `[2, 3, 4]`; the controller stopped at the configured maximum of four. Passed.

All three controlled adaptive tests passed.

### 9.4 Real Neo4j adaptive test

Recorded output:

```text
Status: success
Retrieval method: adaptive_ranked_multi_hop
Initial hops: 1
Final hops: 1
Maximum allowed hops: 5
Total results: 100
Unique targets: 94
Stopping reason: sufficient_unique_targets_found

Execution history:
Hops: 1 | Paths: 100 | Unique targets: 94 | Sufficient: True
```

**Interpretation:** The real graph returned enough unique targets at the initial one-hop depth, so expansion was unnecessary. This verifies real-graph execution and early stopping, not real-graph expansion.

### 9.5 Existing project test suite

Command:

```powershell
python -m pytest tests -v
```

Recorded result:

```text
6 passed in 0.40s
```

The six tests covered complexity, intent, and preprocessing. At the time of inspection, the existing `tests` folder did not contain dedicated adaptive-controller test files. Adaptive tests were run as standalone Python scripts.

### 9.6 Syntax compilation

Command:

```powershell
python -m compileall -q retrieval query_processing main.py
```

The command completed without reported errors. This checks syntax compilation for those paths, not every runtime scenario.

### 9.7 Error-handling tests

Five cases passed:

1. Maximum hops above five is rejected.
2. Zero maximum hops is rejected.
3. Zero minimum unique targets is rejected.
4. Negative minimum evidence count is rejected.
5. Non-integer suggested hop count is rejected.

Overall: 5 out of 5 passed.

## 10. How to explain the retrieval module to the guide

The following is a suggested speaking script.

### Opening

“Our project uses a gastric cancer knowledge graph stored in Neo4j. The query-processing module understands and structures the user's natural-language question. The retrieval module takes the processed entities and retrieval requirements and finds relevant graph evidence.

Instead of using one fixed graph query for every question, our retrieval system supports single-hop, multi-hop, semantic, and hybrid retrieval. An agentic retriever and planner select the strategy. The retrieved results are ranked, relationship patterns are checked, and adaptive retrieval can expand graph traversal depth if the number of unique targets is insufficient.”

### Why multiple strategies?

“A direct question such as ‘Which genes are associated with gastric cancer?’ generally needs one-hop retrieval because the answer entities are directly connected to the disease.

A question such as ‘Which drugs target genes associated with gastric cancer?’ may require a path through an intermediate gene, so multi-hop retrieval is appropriate.

A question asking for entities with similar meanings needs semantic retrieval because the user asks about similarity in representation rather than a stored direct graph edge.

A question asking for similar biological mechanisms together with graph evidence can benefit from hybrid retrieval. Hybrid retrieval first finds semantically similar candidate entities and then checks their graph neighbourhoods.”

### Planner

“The retrieval planner examines question cues and query-processing information. It decides whether the request is direct graph retrieval, multi-hop graph retrieval, semantic retrieval, or hybrid retrieval.

We tested the planner with representative questions. We corrected an issue where the generic phrase ‘associated with’ could trigger multi-hop selection even for a direct association question.”

### Validator

“The graph stores a common Neo4j relationship type called RELATION, while the original relationship category is stored in the `type` property. Our validator uses that original category and checks the endpoint labels.

We do not simply mark every unexpected combination as false. We distinguish structurally consistent combinations, combinations observed in the dataset but not matching the strict rule, potential label mismatches, and unknown cases.

This matters because observing a combination in the dataset does not prove it is scientifically correct. It only tells us that the combination exists in the graph data.”

### Ranker

“After retrieval, the evidence ranker orders candidates. It considers evidence count, hop length, relationship-validation status, and target-type relevance. Evidence has the largest weight in the current scoring configuration, followed by the other three components.

The score is a heuristic for ranking retrieval results. We do not interpret it as a clinical probability or proof that a relationship is true.”

### Adaptive controller

“The adaptive controller starts from the suggested hop depth. It retrieves paths, ranks them, and counts the number of unique relevant target entities. If the count is below the configured minimum, it increases the hop depth by one and tries again. It stops when enough unique targets are found or when the maximum hop limit is reached.

We count unique target IDs rather than raw paths because multiple paths can end at the same entity. Counting paths alone could exaggerate the amount of distinct information retrieved.”

### Testing

“We tested each strategy override, automatic strategy selection, adaptive expansion, early stopping, maximum-hop limits, actual Neo4j retrieval, error handling, syntax compilation, and the existing project tests.

All four strategy override tests passed. All four automatic strategy regression cases passed. The three controlled adaptive tests passed. The real graph test found 94 unique targets at one hop and correctly stopped. The existing pytest suite reported six passing tests, and five invalid-input tests passed.”

### Closing

“The retrieval layer provides multiple ways to search the knowledge graph, ranks returned candidates, reports relationship-validation information, and adapts traversal depth according to target coverage. Its output is structured graph evidence for downstream answer generation, while retaining the distinction between dataset observation, semantic similarity, and scientific validation.”

## 11. Likely guide questions and answers

**Q1. Why not use only single-hop retrieval?**  
Some questions require intermediate entities. Single-hop retrieval cannot represent a multi-relationship path when the answer is several connections away from the source.

**Q2. Why not use multi-hop for every question?**  
Multi-hop traversal can return many paths, including longer and less relevant paths. Direct questions are more efficiently handled by single-hop retrieval.

**Q3. What is the difference between semantic and hybrid retrieval?**  
Semantic retrieval finds entities with similar embedding vectors. Hybrid retrieval uses those semantic candidates and then expands around them using actual graph relationships.

**Q4. Does high semantic similarity prove a biological relationship?**  
No. It indicates similarity in the embedding representation. A graph relationship and its evidence must be examined separately.

**Q5. Does `consistent` mean scientifically verified?**  
No. It means endpoint labels match the strict expected pattern implemented by the validator. Scientific validation requires suitable external evidence and domain review.

**Q6. What does `dataset_observed_unverified` mean?**  
The endpoint-label combination was observed in the exported graph data but does not match the strict expected pattern. Its occurrence is not proof of biological correctness.

**Q7. Why is `potential_label_mismatch` not simply called invalid?**  
Absence from the validator's observed combinations does not prove that the relationship is false. It is a warning for further inspection.

**Q8. Why count unique targets instead of paths?**  
Different paths can lead to the same target. Unique-target counting better indicates how many distinct entities were retrieved.

**Q9. What makes retrieval adaptive?**  
The hop depth is not fixed for the whole execution. The controller evaluates target coverage and increases depth when necessary, subject to a maximum.

**Q10. Why is there a maximum hop limit?**  
To bound graph exploration, avoid excessive path growth, and control runtime and result volume.

**Q11. What does the ranking score mean?**  
It is a heuristic for ordering candidates using evidence, hop count, validation, and target relevance. It is not a probability or clinical confidence value.

**Q12. Why was a strategy override added?**  
It allows controlled tests of each strategy, including semantic-only retrieval. When no override is supplied, automatic planning remains active.

**Q13. Did the real graph test demonstrate adaptive expansion?**  
No. It demonstrated real-graph retrieval and early stopping. The initial one-hop result already contained 94 unique targets, so expansion was unnecessary. Expansion was verified using a controlled simulated retriever.

**Q14. Is hybrid retrieval arbitrary multi-hop retrieval?**  
No. The current hybrid implementation uses semantic candidates and one-hop graph expansion around them. Multi-hop graph retrieval is handled by the multi-hop retriever and adaptive controller.

**Q15. Does a result limit of 100 mean there are only 100 paths?**  
No. It means the retriever returned up to the configured result limit. Additional paths may exist beyond the returned set.

## 12. Limitations and future improvements

1. **Scientific validation:** structural label validation is not a replacement for literature review, expert validation, or clinical evidence assessment.
2. **Embedding scope:** current semantic retrieval uses precomputed entity-to-entity vectors. Natural-language question embeddings and query-to-entity retrieval could be investigated separately.
3. **Hybrid depth:** current hybrid expansion is one hop around semantic candidates. A future version could support configurable multi-hop expansion with careful validation.
4. **Result caps:** a capped result set may hide additional paths. Pagination, controlled sampling, or a larger limit could be evaluated.
5. **Name matching:** name matching avoids stale element IDs but can still face synonyms, spelling variants, and ambiguous names.
6. **Ranking calibration:** ranking weights are heuristic and should be evaluated against expert-labelled examples or a suitable benchmark.
7. **Coverage threshold:** the minimum unique-target threshold is configurable and should be justified for each use case.
8. **Dedicated tests:** the existing tests folder contained query-processing tests during inspection. The adaptive tests were standalone scripts and should be converted into maintained pytest test files.
9. **Real-graph expansion:** the real graph test stopped at one hop. A carefully chosen query or controlled graph fixture is needed to demonstrate real-graph expansion end to end.
10. **End-to-end answer quality:** retrieval success does not establish that the final natural-language answer is complete, correct, or clinically safe. Answer-generation evaluation is separate.

## 13. Useful verification commands

Run from the project root.

Run existing tests:

```powershell
python -m pytest tests -v
```

Compile the selected project paths:

```powershell
python -m compileall -q retrieval query_processing main.py
```

Run a single-hop example:

```powershell
python main.py --question "Which genes are associated with gastric cancer?" --output results\single_hop_test.json
```

Run a multi-hop example:

```powershell
python main.py --question "Which drugs target genes associated with gastric cancer?" --output results\multi_hop_test.json
```

Run a hybrid example:

```powershell
python main.py --question "Find genes with similar biological mechanisms in gastric cancer." --output results\semantic_test.json
```

Inspect Git changes before committing:

```powershell
git status --short
git diff --stat
git diff --name-only
```

Do not commit or push until the changed-file list has been reviewed. In particular, confirm that teammate-owned `query_processing` files have not been unintentionally changed.

## 14. Final verification checklist

- [x] Single-hop override test
- [x] Multi-hop override test
- [x] Hybrid override test
- [x] Pure semantic override test
- [x] Automatic strategy regression test
- [x] Adaptive expansion unit test
- [x] Adaptive early-stopping unit test
- [x] Adaptive maximum-hop unit test
- [x] Real Neo4j adaptive retrieval test
- [x] Existing pytest suite
- [x] Python syntax compilation
- [x] Adaptive-controller invalid-input tests
- [ ] Convert standalone adaptive tests into permanent pytest files
- [ ] Review all Git changes
- [ ] Confirm no unintended changes to teammate-owned modules
- [ ] Review README and setup instructions
- [ ] Complete final end-to-end regression review
- [ ] Commit and push only after review

## 15. Final summary

The retrieval module is the evidence-discovery layer of the gastric cancer GraphRAG system. It:

1. Selects a retrieval strategy appropriate to the question.
2. Retrieves direct graph neighbours, multi-hop paths, semantic candidates, or hybrid results.
3. Preserves original relationship categories from the graph.
4. Checks relationship endpoint-label patterns and reports validation statuses.
5. Ranks results using evidence, path length, validation, and target relevance.
6. Identifies target-coverage gaps.
7. Expands graph traversal adaptively when unique target coverage is insufficient.
8. Returns structured results and execution information to the application.

The reported tests show that strategy selection, strategy overrides, adaptive controller logic, real-graph early stopping, input validation, existing tests, and syntax compilation worked in the tested scenarios.

The key scientific caution is that **retrieval, structural consistency, semantic similarity, and ranking are not the same as biomedical truth**. The system organizes and prioritizes graph evidence; biological interpretation still requires appropriate evidence and domain validation.
