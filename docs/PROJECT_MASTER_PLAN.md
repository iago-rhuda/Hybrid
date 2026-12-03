# Research Knowledge Graph Platform

## Project Overview

This project aims to build a Research Knowledge Graph (RKG) focused on the scientific, technological and innovation ecosystem.

The graph will integrate heterogeneous data sources into a unified knowledge representation stored in KuzuDB and accessible through a modern graph-first web platform.

The long-term goal is to support strategic decision-making for:

- Universities
- Research laboratories
- Companies
- Funding agencies
- Researchers
- Public institutions

This project is intended as both:

1. A software platform.
2. A scientific research project targeting publication in an international journal.

---

# Main Objectives

## Short-Term Objective

Build a reproducible and navigable knowledge graph integrating:

- OpenAIRE Graph
- OpenAlex
- ROR
- ScanR

with visual graph exploration capabilities.

## Mid-Term Objective

Enable natural language querying through LLM-driven Cypher generation.

## Long-Term Objective

Create recommendation systems capable of identifying:

- Potential collaborators
- Funding opportunities
- Strategic partnerships
- Emerging research domains
- Innovation ecosystems

---

# Primary Data Sources

## OpenAIRE Graph

Primary source of information and graph backbone.

Responsible for:

- Projects
- Publications
- Organizations
- Researchers
- Funding information

---

## OpenAlex

Graph enrichment layer.

Responsible for:

- Citation enrichment
- Missing publication relations
- Additional project-publication links
- Author-publication validation

---

## ScanR

Responsible for:

- Patents
- Innovation ecosystem data
- Technology transfer aspects
- Industrial participation

---

## ROR

Responsible for:

- Organization normalization
- Institutional disambiguation
- Canonical organization identifiers

---

# Technology Stack

## Database

KuzuDB

Repository:

https://github.com/kuzudb/kuzu

Reasons:

- Native graph storage
- Cypher support
- High traversal performance
- Lightweight deployment
- Research-friendly architecture

---

## Backend

Python

Potential framework:

- FastAPI

---

## Frontend

TypeScript

Potential stack:

- Next.js
- React
- TailwindCSS

---

## Graph Visualization

Candidates:

- Cytoscape.js
- Sigma.js
- React Force Graph
- Neo4j Bloom inspired UX

---

## AI Layer

### LLM Layer 1

Natural language → Cypher conversion

Responsibilities:

- Intent detection
- Entity detection
- Query planning
- Cypher generation

### LLM Layer 2

Research assistant

Responsibilities:

- Context synthesis
- Report generation
- Recommendations
- Explanation generation

---

# Scientific Contribution

The expected scientific contribution includes:

- Multi-source research knowledge graph construction.
- Entity resolution methodology.
- Graph-based exploration of research ecosystems.
- Explainable recommendation framework.
- Hybrid graph + LLM architecture.