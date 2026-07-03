import { useState, useRef, useEffect } from "react";
import axios from "axios";
import ReactMarkdown from "react-markdown";
import "./App.css";

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

// ── Sanitize collection name (mirrors backend) ─────────
const sanitizeName = (filename) => {
  let n = filename.replace(/\.pdf$/i, "");
  n = n.replace(/[^a-zA-Z0-9._-]/g, "_");
  n = n.replace(/^[^a-zA-Z0-9]+/, "").replace(/[^a-zA-Z0-9]+$/, "");
  n = n.replace(/[._-]{2,}/g, "_");
  if (n.length < 3) n += "_doc";
  return n.slice(0, 512);
};

// ── Icons ──────────────────────────────────────────────
const I = {
  Bot: () => <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="3" y="8" width="18" height="13" rx="2"/><path d="M8 8V6a4 4 0 018 0v2"/><circle cx="9" cy="14" r="1.5" fill="currentColor" stroke="none"/><circle cx="15" cy="14" r="1.5" fill="currentColor" stroke="none"/><path d="M9 18h6"/></svg>,
  Plus: () => <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round"><path d="M12 5v14M5 12h14"/></svg>,
  Send: () => <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M22 2L11 13M22 2l-7 20-4-9M22 2L2 9l9 4"/></svg>,
  Edit: () => <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M11 4H4a2 2 0 00-2 2v14a2 2 0 002 2h14a2 2 0 002-2v-7M18.5 2.5a2.121 2.121 0 013 3L12 15l-4 1 1-4 9.5-9.5z"/></svg>,
  Trash: () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 01-2 2H8a2 2 0 01-2-2L5 6"/></svg>,
  File: () => <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8L14 2z"/><path d="M14 2v6h6"/></svg>,
  Upload: () => <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round"><path d="M4 14.5S2 13 2 10a6 6 0 016-6c.3 0 .6 0 .9.1C9.8 2.5 11.8 1 14 1a7 7 0 017 7c0 .4 0 .7-.1 1.1A5 5 0 0118 20M12 22V12M12 12l-3 3M12 12l3 3"/></svg>,
  X: () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round"><path d="M18 6L6 18M6 6l12 12"/></svg>,
  Check: () => <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"><path d="M20 6L9 17l-5-5"/></svg>,
  Copy: () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/></svg>,
  Up: () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M14 9V5a3 3 0 00-6 0v4H5a1 1 0 00-1 1v10a2 2 0 002 2h12a2 2 0 002-2V10a1 1 0 00-1-1h-3zM9 21v-6a1 1 0 011-1h4a1 1 0 011 1v6"/></svg>,
  Down: () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M10 15v4a3 3 0 006 0v-4h3a1 1 0 001-1V4a2 2 0 00-2-2H6a2 2 0 00-2 2v10a1 1 0 001 1h3zM15 3v6a1 1 0 01-1 1H10a1 1 0 01-1-1V3"/></svg>,
  Sparkle: () => <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round"><path d="M12 2l2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5L12 2z"/></svg>,
  Book: () => <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 19.5A2.5 2.5 0 016.5 17H20M4 19.5A2.5 2.5 0 004 22h16V2H6.5A2.5 2.5 0 004 4.5v15z"/></svg>,
  Library: () => <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2zM22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z"/></svg>,
};

// ── Summary Card Component ──────────────────────────────
const SummaryCard = ({ summary, filename, onClose }) => {
  if (!summary) return null;

  const diffColor = {
    "Technical": "#f59e0b",
    "General":   "#10b981",
    "Mixed":     "#818cf8"
  }[summary.difficulty] || "#818cf8";

  const docTypeEmoji = {
    "Report":   "📊", "Research": "🔬",
    "Manual":   "📖", "Contract": "📝",
    "Article":  "📰", "Other":    "📄"
  }[summary.doc_type] || "📄";

  return (
    <div className="summary-overlay" onClick={onClose}>
      <div className="summary-card" onClick={e => e.stopPropagation()}>

        {/* Header */}
        <div className="summary-header">
          <div className="summary-header-left">
            <span className="summary-doc-emoji">{docTypeEmoji}</span>
            <div>
              <div className="summary-filename">{filename?.replace(".pdf","")}</div>
              <div className="summary-doc-type">{summary.doc_type} · {summary.language}</div>
            </div>
          </div>
          <button className="summary-close" onClick={onClose}>✕</button>
        </div>

        {/* TL;DR */}
        <div className="summary-tldr">
          <div className="summary-tldr-label">⚡ TL;DR</div>
          <div className="summary-tldr-text">{summary.tldr}</div>
        </div>

        {/* Difficulty */}
        <div className="summary-difficulty">
          <span className="summary-diff-label">Difficulty</span>
          <span className="summary-diff-badge" style={{ background: diffColor + "22", color: diffColor, border: `1px solid ${diffColor}44` }}>
            {summary.difficulty === "Technical" ? "🔧" : summary.difficulty === "General" ? "✅" : "⚖️"} {summary.difficulty}
          </span>
        </div>

        {/* Topics */}
        {summary.topics?.length > 0 && (
          <div className="summary-section">
            <div className="summary-section-label">🏷️ Key Topics</div>
            <div className="summary-tags">
              {summary.topics.map((t,i) => (
                <span key={i} className="summary-tag topic-tag">{t}</span>
              ))}
            </div>
          </div>
        )}

        {/* Entities */}
        {summary.entities?.length > 0 && (
          <div className="summary-section">
            <div className="summary-section-label">👤 Key Entities</div>
            <div className="summary-tags">
              {summary.entities.map((e,i) => (
                <span key={i} className="summary-tag entity-tag">{e}</span>
              ))}
            </div>
          </div>
        )}

        {/* Dates */}
        {summary.dates?.length > 0 && (
          <div className="summary-section">
            <div className="summary-section-label">📅 Key Dates</div>
            <div className="summary-tags">
              {summary.dates.map((d,i) => (
                <span key={i} className="summary-tag date-tag">{d}</span>
              ))}
            </div>
          </div>
        )}

      </div>
    </div>
  );
};

// ── Mic Icon ──────────────────────────────────────────────
const MicIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
    <path d="M12 1C10.3 1 9 2.3 9 4V12C9 13.7 10.3 15 12 15C13.7 15 15 13.7 15 12V4C15 2.3 13.7 1 12 1Z" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M19 10V12C19 15.9 15.9 19 12 19C8.1 19 5 15.9 5 12V10" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
    <path d="M12 19V23M8 23H16" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
);

// ── PDF Icon ────────────────────────────────────────────
const PdfIcon = () => <div className="pdf-icon">PDF</div>;

// ── Source Card ──────────────────────────────────────────
const SourceCard = ({ src }) => {
  const [open, setOpen] = useState(false);
  const isObj  = typeof src === "object";
  const file   = isObj ? src.file   : src.split(" (Page")[0];
  const page   = isObj ? src.page   : src.split("Page ")[1]?.replace(")", "");
  const preview= isObj ? src.preview: null;
  return (
    <div className={`source-card ${open ? "open" : ""}`}>
      <div className="source-head" onClick={() => preview && setOpen(o => !o)}>
        <PdfIcon />
        <div className="source-info">
          <div className="source-name">{file}</div>
          <div className="source-pg">Page {page}</div>
        </div>
        {preview && <span className="source-caret">{open ? "▲" : "▼"}</span>}
      </div>
      {open && preview && (
        <div className="source-body">
          <div className="source-body-label">Excerpt</div>
          <blockquote className="source-quote">"{preview}..."</blockquote>
        </div>
      )}
    </div>
  );
};

// ── Typing indicator ─────────────────────────────────────
const Typing = () => (
  <div className="msg-row bot-row">
    <div className="bot-ava"><I.Bot /></div>
    <div className="typing"><span className="dot"/><span className="dot"/><span className="dot"/></div>
  </div>
);

// ── Document Modal (NOW SUPPORTS MULTI-SELECT) ───────────
// - Each document has a checkbox instead of single-select
// - User can pick ONE or MULTIPLE PDFs to chat with together
// - "Start Chat" button confirms the selection and closes modal
const DocModal = ({ docs, selectedDocIds, onToggleSelect, onUpload, onDelete, onClose, onConfirm, uploading, progress, uploadingName, error }) => {
  const fileRef   = useRef(null);
  const [drag, setDrag] = useState(false);

  const handleFile = f => {
    if (!f) return;
    if (!f.name.toLowerCase().endsWith(".pdf")) return;
    onUpload(f);
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={e => e.stopPropagation()}>
        <div className="modal-head">
          <span className="modal-head-title"><I.Library /> Document Library</span>
          <button className="modal-close" onClick={onClose}><I.X /></button>
        </div>

        <div className="modal-body">
          {/* Drop zone */}
          {!uploading ? (
            <div
              className={`dropzone ${drag ? "drag-over" : ""}`}
              onClick={() => fileRef.current?.click()}
              onDragOver={e => { e.preventDefault(); setDrag(true); }}
              onDragLeave={() => setDrag(false)}
              onDrop={e => { e.preventDefault(); setDrag(false); handleFile(e.dataTransfer.files[0]); }}
            >
              <div className="dz-icon"><I.Upload /></div>
              <div className="dz-title">Drop PDF here or <span>browse</span></div>
              <div className="dz-sub">Only .pdf files · max 20 MB</div>
              <input ref={fileRef} type="file" accept=".pdf" style={{ display: "none" }}
                onChange={e => { handleFile(e.target.files[0]); e.target.value = ""; }} />
            </div>
          ) : (
            <div className="upload-progress">
              <div className="up-row">
                <span className="up-filename">{uploadingName}</span>
                <span className="up-pct">{progress < 95 ? `${progress}%` : "Indexing…"}</span>
              </div>
              <div className="up-bar"><div className="up-fill" style={{ width: `${progress}%` }} /></div>
              <div className="up-status">{progress < 95 ? "Uploading…" : "Storing chunks in ChromaDB…"}</div>
            </div>
          )}

          {error && <div className="modal-error">⚠ {error}</div>}

          {/* Library — checkbox-based multi-select */}
          {docs.length > 0 && (
            <div>
              <div className="lib-label">
                Loaded PDFs ({docs.length}) — select one or more to chat with
              </div>
              <div className="lib-list">
                {docs.map(doc => {
                  const isSelected = selectedDocIds.includes(doc.id);
                  return (
                    <div
                      key={doc.id}
                      className={`lib-item ${isSelected ? "active" : ""}`}
                      onClick={() => onToggleSelect(doc.id)}
                    >
                      {/* Checkbox shows which documents are part of this chat */}
                      <span className={`lib-checkbox ${isSelected ? "checked" : ""}`}>
                        {isSelected && <I.Check />}
                      </span>
                      <PdfIcon />
                      <div className="lib-item-info">
                        <div className="lib-item-name">{doc.name}</div>
                        <div className="lib-item-meta">{doc.size} · {doc.chunks} chunks</div>
                      </div>
                      <button className="lib-del" onClick={e => { e.stopPropagation(); onDelete(doc.id); }}>
                        <I.Trash />
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Footer — shows how many docs are selected + confirm button */}
        {docs.length > 0 && (
          <div className="modal-footer">
            <span className="modal-footer-count">
              {selectedDocIds.length === 0
                ? "No document selected"
                : `${selectedDocIds.length} document${selectedDocIds.length > 1 ? "s" : ""} selected`}
            </span>
            <button
              className="modal-confirm-btn"
              onClick={onConfirm}
              disabled={selectedDocIds.length === 0}
            >
              Start Chat
            </button>
          </div>
        )}
      </div>
    </div>
  );
};

// ── Helpers ──────────────────────────────────────────────
const genId   = () => `s_${Date.now()}_${Math.random().toString(36).slice(2,6)}`;
const saveLS  = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch {} };
const loadLS  = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return d; } };
const ts      = () => new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
const fmtSize = b => b < 1048576 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1048576).toFixed(1)} MB`;

// ── App ──────────────────────────────────────────────────
export default function App() {
  const [sbOpen, setSbOpen]         = useState(true);
  const [mobSb, setMobSb]           = useState(false);
  const [showModal, setShowModal]   = useState(false);

  const [sessions, setSessions]     = useState(() => loadLS("rag_s3", []));
  const [activeId, setActiveId]     = useState(() => loadLS("rag_s3", [])[0]?.id || null);
  const [messages, setMessages]     = useState(() => loadLS("rag_s3", [])[0]?.messages || []);

  const [docs, setDocs]             = useState(() => loadLS("rag_d3", []));

  // ── Multi-PDF selection state ──────────────────────
  // Replaces the old single "activeDocId" — now stores an ARRAY of doc IDs.
  // Initialized from the loaded session's saved doc selection (if any).
  const [selectedDocIds, setSelectedDocIds] = useState(() => {
    const sess = loadLS("rag_s3", [])[0];
    if (sess?.docIds) return sess.docIds;       // new multi format
    if (sess?.docId)  return [sess.docId];      // backward-compat with old single format
    return [];
  });

  const [uploading, setUploading]   = useState(false);
  const [progress, setProgress]     = useState(0);
  const [uploadingName, setUploadingName] = useState("");
  const [uploadError, setUploadError] = useState("");

  const [input, setInput]           = useState("");
  const [thinking, setThinking]     = useState(false);
  const [copied, setCopied]         = useState(null);
  const [isListening, setIsListening] = useState(false);
  const [summary, setSummary]               = useState(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [showSummary, setShowSummary]       = useState(false);

  const endRef   = useRef(null);
  const taRef    = useRef(null);

  // Resolve selected docs from their IDs (used everywhere instead of "activeDoc")
  const selectedDocs  = docs.filter(d => selectedDocIds.includes(d.id));
  const isMultiMode   = selectedDocIds.length > 1;
  const hasSelection  = selectedDocIds.length > 0;
  const activeSession = sessions.find(s => s.id === activeId) || null;

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages, thinking]);
  useEffect(() => { saveLS("rag_s3", sessions); }, [sessions]);
  useEffect(() => { saveLS("rag_d3", docs); }, [docs]);
  useEffect(() => {
    if (!activeId) return;
    // Save selectedDocIds (plural) into the session instead of single docId
    setSessions(p => p.map(s => s.id === activeId ? { ...s, messages, docIds: selectedDocIds, updatedAt: Date.now() } : s));
  }, [messages, selectedDocIds]);

  // ── Session management ──────────────────────────────
  const newChat = () => {
    const id = genId();
    setSessions(p => [{ id, title: "New chat", messages: [], docIds: selectedDocIds, createdAt: Date.now(), updatedAt: Date.now() }, ...p]);
    setActiveId(id); setMessages([]); setInput(""); setMobSb(false);
  };
  const loadSess = s => {
    setActiveId(s.id); setMessages(s.messages || []);
    // Support both old (docId) and new (docIds) session formats
    setSelectedDocIds(s.docIds || (s.docId ? [s.docId] : []));
    setInput(""); setMobSb(false);
  };
  const delSess = (e, id) => {
    e.stopPropagation();
    const rest = sessions.filter(s => s.id !== id);
    setSessions(rest);
    if (activeId === id) rest.length ? loadSess(rest[0]) : (setActiveId(null), setMessages([]));
  };
  const setTitle = msgs => {
    const first = msgs.find(m => m.role === "user");
    if (!first) return;
    const t = first.content.slice(0, 34) + (first.content.length > 34 ? "…" : "");
    setSessions(p => p.map(s => s.id === activeId ? { ...s, title: t } : s));
  };

  // ── Upload ──────────────────────────────────────────
  const handleUpload = async file => {
    if (!file || !file.name.toLowerCase().endsWith(".pdf")) {
      setUploadError("Only PDF files are allowed."); return;
    }
    if (file.size > 20 * 1024 * 1024) { setUploadError("Max file size is 20 MB."); return; }

    setUploadError(""); setUploading(true); setProgress(0); setUploadingName(file.name);

    const fd = new FormData(); fd.append("file", file);
    try {
      const res = await axios.post(`${API_BASE}/upload`, fd, {
        headers: { "Content-Type": "multipart/form-data" },
        onUploadProgress: ev => setProgress(Math.min(Math.round(ev.loaded * 100 / ev.total), 92))
      });
      setProgress(100);

      const coll = res.data.collection_name || sanitizeName(file.name);
      const doc  = { id: coll, name: file.name, chunks: res.data.total_chunks, size: fmtSize(file.size), coll, addedAt: Date.now() };

      setDocs(p => { const x = p.find(d => d.id === coll); return x ? p.map(d => d.id === coll ? doc : d) : [doc, ...p]; });

      // Newly uploaded doc is auto-added to the current selection
      setSelectedDocIds(prev => prev.includes(coll) ? prev : [...prev, coll]);

      // ensure a session exists
      let sessId = activeId;
      if (!sessId) {
        sessId = genId();
        const ns = { id: sessId, title: file.name.replace(/\.pdf$/i, ""), messages: [], docIds: [coll], createdAt: Date.now(), updatedAt: Date.now() };
        setSessions(p => [ns, ...p]);
        setActiveId(sessId);
      }

      const notify = { role: "bot", content: `**${file.name}** is ready.\n\nAsk me anything!`, sources: [], followup_questions: [], time: ts() };
      setMessages(p => [...p, notify]);
      fetchSummary(coll, file.name);
      setSessions(p => p.map(s => s.id === sessId ? { ...s, title: file.name.replace(/\.pdf$/i, "") } : s));

      setTimeout(() => { setUploading(false); setProgress(0); }, 700);
    } catch (err) {
      setUploadError(err.response?.data?.detail || "Upload failed. Is the backend running?");
      setUploading(false); setProgress(0);
    }
  };

  const delDoc = id => {
    setDocs(p => p.filter(d => d.id !== id));
    setSelectedDocIds(prev => prev.filter(x => x !== id));
  };

  // Toggle a document's selection — checkbox click handler
  // Adds the doc if not selected, removes it if already selected
  const toggleDocSelect = id => {
    setSelectedDocIds(prev =>
      prev.includes(id)
        ? prev.filter(x => x !== id)   // unselect
        : [...prev, id]                 // select
    );
  };

  // ── Send message ─────────────────────────────────────
  const send = async (override = null) => {
    const q = override || input.trim();
    if (!q || thinking || selectedDocIds.length === 0) return;
    if (!activeId) newChat();

    const userMsg = { role: "user", content: q, sources: [], followup_questions: [], time: ts() };
    const updated = [...messages, userMsg];
    setMessages(updated); setInput(""); setThinking(true); setTitle(updated);
    if (taRef.current) taRef.current.style.height = "auto";

    try {
      let res;

      // 2+ documents selected → use the multi-PDF endpoint (searches across all of them)
      // 1 document selected   → use the normal single-PDF endpoint
      if (selectedDocIds.length > 1) {
        const collNames = docs.filter(d => selectedDocIds.includes(d.id)).map(d => d.coll);
        res = await axios.post(`${API_BASE}/chat-multi`, {
          question: q,
          collection_names: collNames
        });
      } else {
        const doc = docs.find(d => d.id === selectedDocIds[0]);
        res = await axios.post(`${API_BASE}/chat`, {
          question: q,
          collection_name: doc.coll
        });
      }

      setMessages(p => [...p, {
        role: "bot",
        content: res.data.answer,
        sources: res.data.sources || [],
        followup_questions: res.data.followup_questions || [],
        time: ts()
      }]);
    } catch {
      setMessages(p => [...p, { role: "bot", content: "Something went wrong. Please check the backend.", sources: [], followup_questions: [], time: ts() }]);
    } finally { setThinking(false); }
  };

  const handleVoice = () => {
    const SpeechRecognition =
        window.SpeechRecognition ||
        window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
        alert("Please use Google Chrome.");
        return;
    }

    const recognition = new SpeechRecognition();

    recognition.lang = "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    setIsListening(true);

    recognition.start();

    recognition.onresult = (event) => {
    const text = event.results[0][0].transcript.trim();

    if (!text) {
        setIsListening(false);
        return;
    }

    // Input box me text dikhane ke liye
    setInput(text);

    // Automatically message send karega
    setTimeout(() => {
        send(text);
    }, 100);

    setIsListening(false);
};

    recognition.onerror = () => {
        setIsListening(false);
    };

    recognition.onend = () => {
        setIsListening(false);
    };
};

const fetchSummary = async (collectionName, filename) => {
  setSummaryLoading(true);
  try {
    const res = await axios.post(`${API_BASE}/summary`, {
      collection_name: collectionName,
      filename: filename
    });
    setSummary(res.data);
    setShowSummary(true);
  } catch (err) {
    console.error("Summary failed:", err);
  } finally {
    setSummaryLoading(false);
  }
};

  const onKey    = e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } };
  const resize   = e => { e.target.style.height = "auto"; e.target.style.height = Math.min(e.target.scrollHeight, 160) + "px"; };
  const copyMsg  = (t, i) => { navigator.clipboard.writeText(t); setCopied(i); setTimeout(() => setCopied(null), 1500); };

  const today = sessions.filter(s => Date.now() - s.updatedAt < 86400000);
  const older = sessions.filter(s => Date.now() - s.updatedAt >= 86400000);

  // Display label for the input placeholder / empty state — adapts to single vs multi selection
  const selectionLabel = selectedDocIds.length === 0
    ? null
    : selectedDocIds.length === 1
      ? selectedDocs[0]?.name.replace(/\.pdf$/i, "")
      : `${selectedDocIds.length} documents`;

return (
    <div className="app">
      {mobSb && <div className="mob-overlay" onClick={() => setMobSb(false)} />}

      {/* ✅ Summary Card */}
      {showSummary && summary && (
        <SummaryCard
          summary={summary}
          filename={selectedDocs[selectedDocs.length - 1]?.name}
          onClose={() => setShowSummary(false)}
        />
      )}

      {showModal && (
        <DocModal
          docs={docs}
          selectedDocIds={selectedDocIds}
          onToggleSelect={toggleDocSelect}
          onUpload={handleUpload}
          onDelete={delDoc}
          onClose={() => { setShowModal(false); setUploadError(""); }}
          onConfirm={() => setShowModal(false)}
          uploading={uploading} progress={progress}
          uploadingName={uploadingName} error={uploadError}
        />
      )}


      {/* ── SIDEBAR ── */}
      <aside className={`sidebar ${sbOpen ? "expanded" : "collapsed"} ${mobSb ? "mob-open" : ""}`}>
        <div className="sb-head">
          <button className="sb-logo-btn" onClick={() => setSbOpen(p => !p)}>
            <div className="logo-gem"><I.Bot /></div>
            {sbOpen && <span className="logo-text">RAG Chat</span>}
          </button>
          <button className="sb-new-btn" title="New chat" onClick={newChat}><I.Edit /></button>
        </div>

        {sbOpen && (
          <div className="sb-history">
            {today.length > 0 && <>
              <div className="sb-section-label">Today</div>
              {today.map(s => (
                <div key={s.id} className={`sb-item ${s.id === activeId ? "active" : ""}`} onClick={() => loadSess(s)}>
                  <span className="sb-item-icon"><I.File /></span>
                  <span className="sb-item-text">{s.title}</span>
                  <button className="sb-del" onClick={e => delSess(e, s.id)}><I.Trash /></button>
                </div>
              ))}
            </>}
            {older.length > 0 && <>
              <div className="sb-section-label">Older</div>
              {older.map(s => (
                <div key={s.id} className={`sb-item ${s.id === activeId ? "active" : ""}`} onClick={() => loadSess(s)}>
                  <span className="sb-item-icon"><I.File /></span>
                  <span className="sb-item-text">{s.title}</span>
                  <button className="sb-del" onClick={e => delSess(e, s.id)}><I.Trash /></button>
                </div>
              ))}
            </>}
            {sessions.length === 0 && <div className="sb-empty">No chats yet</div>}
          </div>
        )}

        <div className="sb-footer">
          <button className={`sb-doc-row ${hasSelection ? "loaded" : ""}`} onClick={() => { setShowModal(true); if (!sbOpen) setSbOpen(true); }}>
            <I.Library />
            {sbOpen && <span className="sb-doc-name">{selectionLabel || "Open library"}</span>}
            {hasSelection && <span className="sb-doc-dot" />}
          </button>
        </div>
      </aside>

      {/* ── MAIN ── */}
      <main className={`chat-main ${!sbOpen ? "sb-collapsed" : ""}`}>
        <div className="topbar">
          <button className="mobile-menu-btn" onClick={() => setMobSb(p => !p)}><I.Bot /></button>
          <span className="topbar-title"></span>
          {hasSelection && (
            <button className="topbar-doc-chip" onClick={() => setShowModal(true)}>
              <span className="chip-dot" />
              <span>{selectionLabel}</span>
            </button>
          )}
        </div>

        {/* Messages */}
        <div className="messages">
          {messages.length === 0 && (
            <div className="empty">
              <div className="empty-gem"><I.Bot /></div>
              <h1>Where should we begin?</h1>
              <p>{hasSelection ? `Ask anything about "${selectionLabel}"` : "Load one or more PDFs to start a conversation."}</p>
              {!hasSelection && (
                <button className="empty-cta" onClick={() => setShowModal(true)}>
                  <I.Upload style={{ width: 16, height: 16 }} /> Load a document
                </button>
              )}
            </div>
          )}

          {messages.map((m, i) => (
            <div key={i} className={`msg-row ${m.role === "user" ? "user-row" : "bot-row"}`}>
              {m.role === "bot" && <div className="bot-ava"><I.Bot /></div>}
              <div className="msg-wrap">
                {m.role === "user" ? (
                  <div className="user-bubble"><ReactMarkdown>{m.content}</ReactMarkdown></div>
                ) : (
                  <div className="bot-body">
                    <div className="bot-text"><ReactMarkdown>{m.content}</ReactMarkdown></div>

                    <div className="msg-acts">
                      <button className="act-btn" onClick={() => copyMsg(m.content, i)}>
                        <I.Copy /> {copied === i ? "Copied" : ""}
                      </button>
                      <button className="act-btn"><I.Up /></button>
                      <button className="act-btn"><I.Down /></button>
                      <span className="msg-ts">{m.time}</span>
                    </div>

                    {m.sources?.length > 0 && (
                      <div>
                        <div className="sec-label"><I.Book /> Sources</div>
                        <div className="sources-list">{m.sources.map((s, j) => <SourceCard key={j} src={s} />)}</div>
                      </div>
                    )}

                    {m.followup_questions?.length > 0 && (
                      <div>
                        <div className="sec-label"><I.Sparkle /> You might also ask</div>
                        <div className="fq-list">
                          {m.followup_questions.map((q, j) => (
                            <button key={j} className="fq-btn" onClick={() => send(q)}>
                              <span className="fq-arrow">→</span><span>{q}</span>
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {thinking && <Typing />}
          <div ref={endRef} />
        </div>

        {/* Input */}
        <div className="input-area">
          {!hasSelection && (
            <div className="input-hint" style={{ marginBottom: 6 }}>⬆ Select one or more documents to start asking questions</div>
          )}
          <div className={`input-box ${!hasSelection ? "no-doc" : ""}`}>
            {/* ✅ ONLY + button opens document library */}
            <button
              className="plus-btn"
              onClick={() => setShowModal(true)}
              title="Manage documents"
            >
              <I.Plus />
              {hasSelection && <span className="pdot" />}
            </button>

            <textarea
              ref={taRef}
              className="chat-textarea"
              rows={1}
              placeholder={hasSelection ? `Ask about "${selectionLabel}"…` : "Load a document to start…"}
              value={input}
              onChange={e => { setInput(e.target.value); resize(e); }}
              onKeyDown={onKey}
              disabled={!hasSelection || thinking}
            />
            {/*  mic-btn */}
                <button
                  className={`mic-btn ${isListening ? "listening" : ""}`}
                  onClick={handleVoice}
                  disabled={!hasSelection || thinking}>
                  <MicIcon />
                </button>
            <button
              className={`send-btn ${input.trim() && hasSelection && !thinking ? "on" : ""}`}
              onClick={() => send()}
              disabled={!input.trim() || !hasSelection || thinking}
            >
              <I.Send />
            </button>
          </div>
          <div className="input-hint">RAG Chat may make mistakes — verify important info.</div>
        </div>
      </main>
    </div>
  );
}
