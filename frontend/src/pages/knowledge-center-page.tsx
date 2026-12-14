import { useMemo, useState, type FormEvent } from "react";
import { AlertTriangle, BookOpenText, FileText, Search, Upload, X } from "lucide-react";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { getApiErrorMessage } from "../api/client";
import { useKnowledgeChunks, useKnowledgeDocuments, useSearchKnowledge, useUploadKnowledgeDocument } from "../hooks/use-operations";
import { titleCase } from "../lib/format";
import type { KnowledgeCategory } from "../types/backend";

const categories: KnowledgeCategory[] = ["road_safety_guidelines", "traffic_regulations", "flood_safety_guidelines", "emergency_response_procedures", "road_infrastructure_docs", "emergency_vehicle_guidelines"];

export function KnowledgeCenterPage() {
  const documents = useKnowledgeDocuments();
  const upload = useUploadKnowledgeDocument();
  const search = useSearchKnowledge();
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const chunks = useKnowledgeChunks(selectedId);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState<KnowledgeCategory>("road_safety_guidelines");
  const [uploadError, setUploadError] = useState("");
  const [query, setQuery] = useState("");
  const [searchCategory, setSearchCategory] = useState<KnowledgeCategory | "">("");
  const [topK, setTopK] = useState("5");
  const indexedCount = useMemo(() => documents.data?.filter((doc) => doc.ingestion_status === "indexed").length ?? 0, [documents.data]);

  function submitUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setUploadError("");
    if (!file || !file.name.toLowerCase().endsWith(".pdf") || (file.type && file.type !== "application/pdf")) {
      setUploadError("Choose a PDF file. The server will also validate the document contents before indexing.");
      return;
    }
    upload.mutate({ file, title: title.trim() || file.name, category });
    setFile(null);
    setTitle("");
    const input = document.getElementById("knowledge-file") as HTMLInputElement | null;
    if (input) input.value = "";
  }

  function submitSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    search.mutate({ query: query.trim(), category: searchCategory || undefined, top_k: Number(topK) });
  }

  const uploadFailure = upload.error ? getApiErrorMessage(upload.error) : "";
  const searchFailure = search.error ? getApiErrorMessage(search.error) : "";

  return <div className="knowledge-page">
    <div className="page-heading"><div><div className="eyebrow"><span className="eyebrow-mark"/>ROAD SAFETY KNOWLEDGE</div><h1>Knowledge center</h1><p className="page-subtitle">Manage indexed reference PDFs and search only the guidance returned by the knowledge service.</p></div><Badge tone="teal"><BookOpenText size={12}/>{indexedCount} INDEXED</Badge></div>
    <div className="knowledge-grid">
      <div className="knowledge-main-column">
        <Card className="knowledge-search-card"><div className="knowledge-card-heading"><div><span className="knowledge-icon"><Search size={16}/></span><div><h2>Search the knowledge base</h2><p>Retrieved quotes retain their source document and PDF page reference.</p></div></div></div>
          <form className="knowledge-search-form" onSubmit={submitSearch}><label className="form-field">Search question<input minLength={3} maxLength={500} required value={query} onChange={(e) => setQuery(e.target.value)} placeholder="e.g. Guidance for driving through standing flood water"/></label><div className="knowledge-search-controls"><label className="form-field">Category<select value={searchCategory} onChange={(e) => setSearchCategory(e.target.value as KnowledgeCategory | "")}><option value="">All categories</option>{categories.map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}</select></label><label className="form-field">Passages<select value={topK} onChange={(e) => setTopK(e.target.value)}>{[3,5,10,20].map((n) => <option value={n} key={n}>{n}</option>)}</select></label><Button type="submit" variant="primary" disabled={search.isPending} icon={<Search size={14}/ >}>{search.isPending ? "Searching…" : "Search"}</Button></div></form>
          {searchFailure && <div className="page-error" role="alert"><AlertTriangle size={15}/>{searchFailure}<Button size="sm" onClick={() => search.reset()}>Dismiss</Button></div>}
          {search.data && <div className="search-results" aria-live="polite"><div className={`rag-result-banner ${search.data.rag_sufficient ? "rag-result-found" : "rag-result-missing"}`}><span>{search.data.rag_sufficient ? "Evidence found" : "Guidance could not be verified"}</span><p>{search.data.answer}</p></div><div className="passage-heading"><strong>Retrieved passages</strong><Badge>{search.data.citations.length} CITATIONS</Badge></div>{search.data.citations.length ? search.data.citations.map((citation) => <article className="knowledge-passage" key={citation.chunk_id}><div className="passage-source"><div><FileText size={14}/><strong>{citation.document_title}</strong></div><Badge tone="teal">Page {citation.page_number}</Badge></div><div className="passage-file">{citation.filename} · relevance {(citation.relevance_score * 100).toFixed(0)}%</div><blockquote>{citation.quote}</blockquote><small>Document {citation.document_id} · chunk {citation.chunk_id}</small></article>) : <p className="knowledge-empty-note">No source passages were returned for this query.</p>}</div>}
        </Card>

        <Card className="document-library"><div className="knowledge-card-heading"><div><span className="knowledge-icon"><BookOpenText size={16}/></span><div><h2>Document library</h2><p>Document metadata from the indexed knowledge service.</p></div></div><Button size="sm" icon={<X size={13}/>} variant="ghost" onClick={() => setSelectedId(null)} disabled={!selectedId}>Clear selection</Button></div>
          {documents.isPending && <div className="state-message">Loading knowledge documents…</div>}
          {documents.isError && <div className="page-error" role="alert"><AlertTriangle size={15}/>{getApiErrorMessage(documents.error)}<Button size="sm" onClick={() => void documents.refetch()}>Retry</Button></div>}
          {!documents.isPending && !documents.isError && documents.data?.length === 0 && <div className="knowledge-empty-library"><BookOpenText size={23}/><strong>No documents in the library</strong><span>Upload a PDF to begin indexing.</span></div>}
          {!!documents.data?.length && <div className="document-table-scroll"><table className="document-table"><thead><tr><th>DOCUMENT</th><th>CATEGORY</th><th>PAGES / CHUNKS</th><th>STATUS</th><th/></tr></thead><tbody>{documents.data.map((doc) => <tr key={doc.id} className={selectedId === doc.id ? "document-selected" : ""}><td><button type="button" className="document-select" onClick={() => setSelectedId(doc.id)}><strong>{doc.title}</strong><span>{doc.filename}</span>{doc.is_simulated_sample && <Badge tone="amber">SAMPLE</Badge>}</button></td><td>{titleCase(doc.category)}</td><td>{doc.page_count} pages · {doc.chunk_count} chunks</td><td><Badge tone={doc.ingestion_status === "indexed" ? "green" : doc.ingestion_status === "failed" ? "red" : "amber"}>{titleCase(doc.ingestion_status)}</Badge>{doc.error_message && <small className="document-error-text">{doc.error_message}</small>}</td><td><Button size="sm" variant="secondary" onClick={() => setSelectedId(doc.id)}>View chunks</Button></td></tr>)}</tbody></table></div>}
          {selectedId && <div className="chunk-browser"><div className="passage-heading"><strong>Extracted chunks</strong>{chunks.data && <Badge>{chunks.data.pages[0]?.total ?? 0} TOTAL</Badge>}</div>{chunks.isPending && <div className="state-message">Loading extracted page chunks…</div>}{chunks.isError && <div className="page-error" role="alert">{getApiErrorMessage(chunks.error)}<Button size="sm" onClick={() => void chunks.refetch()}>Retry</Button></div>}{chunks.data?.pages.flatMap((page) => page.items).map((chunk) => <article className="chunk-row" key={chunk.id}><div><Badge tone="blue">Page {chunk.page_number}</Badge><Badge>Chunk {chunk.chunk_index + 1}</Badge><span>{chunk.token_estimate} token estimate</span></div><p>{chunk.content_preview}</p><small>Chunk reference: {chunk.chroma_id}</small></article>)}{chunks.hasNextPage && <Button size="sm" variant="secondary" className="load-chunks-button" disabled={chunks.isFetchingNextPage} onClick={() => void chunks.fetchNextPage()}>{chunks.isFetchingNextPage ? "Loading more chunks…" : "Load more chunks"}</Button>}</div>}
        </Card>
      </div>

      <Card className="upload-card"><div className="knowledge-card-heading"><div><span className="knowledge-icon"><Upload size={16}/></span><div><h2>Upload reference PDF</h2><p>Documents are extracted, chunked, embedded, and indexed by the backend.</p></div></div></div><form className="upload-form" onSubmit={submitUpload}><label className="form-field">PDF file <span className="required">Required</span><input id="knowledge-file" type="file" accept="application/pdf,.pdf" required onChange={(e) => setFile(e.target.files?.[0] ?? null)}/></label>{file && <div className="selected-file"><FileText size={15}/><span>{file.name}</span><small>{(file.size / 1024 / 1024).toFixed(2)} MB</small></div>}<label className="form-field">Document title<input maxLength={200} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Defaults to the filename"/></label><label className="form-field">Knowledge category<select value={category} onChange={(e) => setCategory(e.target.value as KnowledgeCategory)}>{categories.map((item) => <option key={item} value={item}>{titleCase(item)}</option>)}</select></label>{uploadError && <div className="field-error" role="alert">{uploadError}</div>}{uploadFailure && <div className="page-error" role="alert"><AlertTriangle size={14}/>{uploadFailure}</div>}{upload.data && <div className="upload-success"><strong>Upload accepted</strong><span>{upload.data.title} · {titleCase(upload.data.ingestion_status)}</span>{upload.data.error_message && <small>{upload.data.error_message}</small>}</div>}<Button type="submit" variant="primary" disabled={upload.isPending || !file} icon={<Upload size={14}/ >}>{upload.isPending ? "Uploading and indexing…" : "Upload and index"}</Button></form><div className="upload-security-note"><AlertTriangle size={14}/><span>Only PDF files are accepted here. The API validates content and enforces its configured upload size limit.</span></div></Card>
    </div>
  </div>;
}
