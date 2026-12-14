# AGENTS.md — Persistent Development Instructions for SafeRoute AI

This repository follows **Spec-Driven Development (SDD)**. Every AI coding agent and human contributor MUST adhere to these rules.

---

## 1. Mandatory Pre-Implementation Protocol

Before implementing ANY module, endpoint, agent, or UI page:
1. **Read the relevant specifications** in `docs/`:
   - Product & scope: `docs/PRD.md`
   - Stack, env, versions: `docs/TRD.md`
   - System & module design: `docs/HLD.md`, `docs/LLD.md`
   - Database tables & enums: `docs/DATABASE_SCHEMA.md`
   - REST contracts: `docs/API_SPECIFICATION.md`
   - LangGraph Supervisor & 6 agents: `docs/AGENT_SPECIFICATIONS.md`
   - RAG & citations: `docs/RAG_SPECIFICATION.md`
   - OSRM, geocoding & spatial scoring: `docs/ROUTING_SPECIFICATION.md`
   - Testing gates: `docs/TEST_SPECIFICATION.md`
   - Sequencing: `docs/IMPLEMENTATION_PLAN.md`
   - Design rationale: `docs/ARCHITECTURE_DECISIONS.md`
2. **Identify dependencies** and confirm compatibility with pinned versions.
3. **Outline the concise module implementation plan** before writing code.
4. **Implement ONLY the scoped module** (avoid drive-by refactors).
5. **Write and execute unit/integration tests** per `docs/TEST_SPECIFICATION.md`.
6. **Update documentation** if any contract, schema, or decision evolves.

---

## 2. Hard Engineering & Safety Guardrails

1. **No Fabricated Claims or Safety Guarantees:**
   - NEVER output `"completely safe"`, `"100% safe"`, `"guaranteed safe"`, or claim live traffic/closure detection.
   - Use ONLY the canonical `AssessmentStatus` values:
     - `reported_hazard_detected`
     - `no_reported_hazards_found`
     - `insufficient_information`
     - `requires_human_verification`
2. **Separate Deterministic Math from LLM Reasoning:**
   - All distance-to-route measurements (`pyproj` UTM Zone 42N + `shapely`), risk scores, rankings, and citation existence checks MUST be deterministic Python/PostGIS code. LLMs may only summarize locked deterministic results.
3. **Zero Fabricated RAG Citations:**
   - Every RAG citation must pass `CitationValidator` matching actual ChromaDB retrieved `chunk_id`, `document_id`, `filename`, and `page_number`.
   - If no chunk passes `RAG_MIN_RELEVANCE_SCORE`, explicitly return that guidance could not be verified.
4. **Simulated Data Transparency:**
   - All Karachi demonstration incidents MUST set `is_simulated = true` and remain visually distinguishable in the API and UI.
5. **Verified Modern Imports Only:**
   - PyMuPDF: `import pymupdf` (NOT `import fitz`).
   - ChromaDB LangChain: `from langchain_chroma import Chroma`.
   - LangGraph HITL: `from langgraph.types import interrupt, Command, Send`.
   - Pydantic v2 & SQLAlchemy 2.x conventions only.
6. **Secrets & Environment Hygiene:**
   - Never hardcode `OPENAI_API_KEY` or DB credentials in source files.
   - Never commit `.env`; keep `.env.example` updated.

---

## 3. Repository Commands (Once Implemented)

- **Backend tests:** `pytest` (from `backend/`)
- **Backend lint/types:** `ruff check .` / `mypy app`
- **Frontend tests:** `npm test` (from `frontend/`)
- **Frontend typecheck & build:** `npm run build`
- **Migrations:** `alembic upgrade head` (from `backend/`)

