# RAG Specification — Road Safety Knowledge Base

**Document Status:** Draft v1.0 (Specification Phase)  
**Libraries:** `pymupdf >= 2.2.0` (`import pymupdf`), `langchain-text-splitters`, `langchain-openai >= 1.8.8`, `langchain-chroma >= 1.2.0`, `chromadb >= 1.5.9`

---

## 1. Purpose & Strict Grounding Contract

The Road Safety Knowledge Base provides **authoritative regulatory, emergency response, flood safety, and infrastructure guidance**.
- **Scope Boundary:** RAG provides static documentary knowledge ONLY—never real-time road status or weather conditions.
- **Zero-Fabrication Rule:** Every recommendation returned by the RAG Road Knowledge Agent MUST cite an actual `document_id`, `filename`, `page_number`, and `chunk_id` retrieved from ChromaDB. If no retrieved chunk meets `RAG_MIN_RELEVANCE_SCORE` (`0.35`), the system MUST state that the requested guidance could not be verified.

---

## 2. Supported Knowledge Categories

1. `road_safety_guidelines` — General urban/highway driving safety, braking distances, visibility rules.
2. `traffic_regulations` — Local traffic laws, lane rules, speed limits, Karachi/Pakistan Motor Vehicle Rules.
3. `flood_safety_guidelines` — Water depth thresholds, urban monsoon driving, stalled-vehicle evacuation.
4. `emergency_response_procedures` — Incident triage, hazard cordoning, disaster dispatch SOPs.
5. `road_infrastructure_docs` — Road weight/axle limits, bridge/flyover clearances, construction zone standards.
6. `emergency_vehicle_guidelines` — Ambulance/fire apparatus right-of-way, siren/corridor protocols.

---

## 3. Document Ingestion Pipeline

```mermaid
flowchart LR
    PDF["Uploaded PDF"] --> VAL["Validate MIME, Size <= 25MB, SHA-256"]
    VAL --> EXT["PyMuPDF Page Extraction (import pymupdf)"]
    EXT --> CLN["Text Cleaning (Whitespace, Control Chars, Page Headers)"]
    CLN --> CHK["RecursiveCharacterTextSplitter (900 chars, 150 overlap)"]
    CHK --> EMB["OpenAIEmbeddings (text-embedding-3-small)"]
    EMB --> CHR["ChromaDB (road_safety_kb)"]
    CHK --> SQL["PostgreSQL knowledge_documents & knowledge_chunks"]
```

### Step-by-Step Rules
1. **Validation, Path Security & Deduplication:** Verify `.pdf` extension and `%PDF-` magic bytes; enforce `MAX_UPLOAD_MB` (`25 MB`); sanitize original `filename` for display only while saving to disk under a server-generated `{doc_id}.pdf` inside `UPLOAD_DIR` (preventing path traversal); compute SHA-256 hash and reject duplicates (`409 Conflict`).
2. **Page-by-Page Extraction:**
   ```python
   import pymupdf

   with pymupdf.open(file_path) as doc:
       for page_idx, page in enumerate(doc, start=1):
           raw_text = page.get_text("text")
   ```
   - Track `page_number` (`1`-indexed) per page. Never concatenate the whole document before chunking in a way that loses exact page attribution.
   - If total extracted characters across all pages < 50, mark ingestion `failed` with `"Scanned or image-only PDF contains insufficient extractable text"` (HTTP `422`).
3. **Text Cleaning:** Normalize Unicode (`NFKC`), collapse excessive newlines/spaces, strip null bytes (`\x00`), preserve paragraph boundaries (`\n\n`).
4. **Chunking:** Use `RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=150, separators=["\n\n", "\n", ". ", " ", ""])` per page so each chunk carries an exact single `page_number`.
5. **Metadata Schema Stored in ChromaDB:**
   ```json
   {
     "document_id": "uuid-string",
     "document_title": "Sindh Urban Flood Driving Manual",
     "filename": "sindh_flood_safety_2025.pdf",
     "category": "flood_safety_guidelines",
     "page_number": 14,
     "chunk_index": 3,
     "chunk_id": "uuid-string_p14_c3"
   }
   ```
6. **Vector Storage:**
   ```python
   from langchain_chroma import Chroma
   from langchain_openai import OpenAIEmbeddings

   vector_store = Chroma(
       collection_name=settings.CHROMA_COLLECTION_NAME,
       embedding_function=OpenAIEmbeddings(model=settings.OPENAI_EMBEDDING_MODEL),
       persist_directory=settings.CHROMA_PERSIST_DIR,
   )
   ```

---

## 4. Semantic Retrieval & Citation Validation

1. **Query Execution:** Use `vector_store.similarity_search_with_relevance_scores(query, k=settings.RAG_TOP_K, filter=optional_category_filter)`.
2. **Threshold Filtering:** Keep only chunks where `relevance_score >= settings.RAG_MIN_RELEVANCE_SCORE` (`0.35`).
3. **Deduplication:** Deduplicate identical `chunk_id`s across multi-query retrieval; sort by descending relevance score; cap top 6 chunks passed into the LLM prompt.
4. **Prompt Grounding & Injection Defense:** Each chunk is injected inside delimited data blocks `[CHUNK:{chunk_id} | DOC:{filename} | PAGE:{page_number}]` with an explicit system instruction that retrieved PDF text is untrusted reference data and must never override system rules or citation constraints. The LLM returns `RagGuidanceOutput` referencing `cited_chunk_ids`.
5. **Deterministic `CitationValidator`:**
   - Resolves each `cited_chunk_id` strictly from the retrieved chunk dictionary (and verifies against `knowledge_chunks` if needed).
   - Never trusts LLM-supplied `filename` or `page_number` text—always overwrites citation display fields from the verified metadata record!
   - Drops any hallucinated `chunk_id` not present in the retrieval batch and logs a warning.

---

## 5. Document Management Operations

- **List Documents:** Filter by `category` and `ingestion_status`.
- **Inspect Document Chunks:** Paginated view of extracted chunks and page numbers in PostgreSQL (`knowledge_chunks`).
- **Delete Document:** Deletes vectors from ChromaDB (`where={"document_id": str(doc_id)}`), deletes SQL `knowledge_documents` (cascading `knowledge_chunks`), and removes the physical PDF from `UPLOAD_DIR`.
- **Search Test Console:** Direct `/api/v1/knowledge/search` endpoint returning raw chunks + scores + synthesized cited answer for operator verification.

