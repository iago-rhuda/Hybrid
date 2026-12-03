# Research Questions

This project investigates the construction, enrichment, normalization, and hybrid querying of a multi-source Research Knowledge Graph (RKG), instantiated on an institution-centric ecosystem (Université de Technologie de Compiègne — UTC) and validated with concrete cases such as the ToICar project.

---

## RQ1 — Multi-Source Typed Graph Integration & Completeness

**How does integrating heterogeneous bibliographic, funding, and innovation sources (OpenAIRE, OpenAlex, ROR, ScanR) into a unified typed property graph improve structural completeness and cross-entity connectivity compared to single-source repositories?**

- *Focus:* Graph density, entity coverage, reduction of isolated/disconnected nodes, and provenance tracking across sources.

---

## RQ2 — Cross-Source Project–Publication Link Enrichment

**To what extent does enriching an OpenAIRE-based project backbone with OpenAlex metadata improve the recall and accuracy of project–publication and citation linkages?**

- *Focus:* Quantitative gain in project–publication recall (e.g., publications linked to `ANR-21-CE33-0012` / ToICar and UTC projects missed by OpenAIRE alone) and precision of cross-source matching.

---

## RQ3 — Entity Resolution & Institutional Normalization via ROR

**How effectively does ROR-based organization normalization combined with contextual affiliation modeling (`PersonOrganization`) reduce institutional fragmentation and improve disambiguation quality in an academic–industrial ecosystem?**

- *Focus:* Deduplication rate, disambiguation precision/recall (especially for joint research units such as UTC/CNRS UMRs), and preservation of temporal affiliations.

---

## RQ4 — Innovation Ecosystem Visibility (Academic–Industrial Transfer)

**How does linking patent and innovation data (ScanR) with academic projects and publications enhance the mapping of technology transfer and university–industry collaboration patterns?**

- *Focus:* Coverage of `Organization–Patent–Author–Domain` paths and identification of cross-sector collaboration bridges.

---

## RQ5 — Reliability of Hybrid LLM-Driven Cypher Querying

**How reliably can schema-aware LLMs translate natural language strategic research questions into executable Cypher queries over a typed Research Knowledge Graph, and how do hybrid (graph + LLM) workflows reduce hallucination compared to standard text-based RAG?**

- *Focus:* Execution Accuracy (EX), syntax validity, schema adherence, faithfulness of synthesized answers, and latency.

---

## RQ6 — Explainable Discovery & Collaboration Recommendation

**To what extent can structural graph features and hybrid graph–LLM explanations improve the discovery of relevant collaborators, funding opportunities, and emerging research domains compared to keyword-based baselines?**

- *Focus:* Recommendation quality (e.g., Hits@K / MRR on temporal backtesting of collaborations) and qualitative explainability for institutional decision-makers.
