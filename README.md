# 🤖 RAG Chatbot — Document Intelligence Platform

> Upload any PDF and have an intelligent conversation with it. Powered by **Groq LLM**, **ChromaDB**, and **HuggingFace Embeddings** with a modern ChatGPT-style interface.

[![FastAPI](https://img.shields.io/badge/FastAPI-0.111-009688?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-61DAFB?style=flat&logo=react)](https://reactjs.org)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat&logo=docker)](https://docker.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_DB-FF6B35?style=flat)](https://trychroma.com)
[![Groq](https://img.shields.io/badge/Groq-LLaMA_3.3-F55036?style=flat)](https://groq.com)

---

## 📸 Screenshots

### 🏠 Home Screen
![Home](assets/Home.png)

### 💬 Chat Interface
![Chat](assets/chat.png)

### 📚 Multi-PDF Mode
![Multi PDF](assets/Multi-PDF-Mode.png)

### 🧠 Smart Summary Card
![Summary](assets/Summary-card.png)

### 🔍 Semantic Search
![Semantic Search](assets/Semantic-search.png)

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 📄 **PDF Upload** | Drag & drop any PDF — auto-indexed in seconds |
| 🧠 **Smart Summary Card** | AI auto-generates TL;DR, key topics, entities & dates on upload |
| 💬 **Intelligent Chat** | Ask questions, get accurate answers with source citations |
| 🔍 **Semantic Search + Re-ranking** | ChromaDB vector search + Cross-Encoder re-ranking for accuracy |
| 📚 **Multi-PDF Support** | Select multiple documents and chat across all of them simultaneously |
| 🎙️ **Voice Input** | Speak your question using Web Speech API |
| 💾 **Chat History** | All conversations saved locally — persistent across sessions |
| 🌈 **Premium UI** | ChatGPT-style dark interface with rainbow input animation |
| 📱 **Fully Responsive** | Works on desktop, tablet, and mobile |
| 🐳 **Docker Ready** | One command to run the entire stack |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    RAG Pipeline                          │
│                                                         │
│  PDF Upload → Text Extract → Chunking → Embeddings      │
│                                    ↓                    │
│                              ChromaDB                   │
│                            (Vector Store)               │
│                                    ↓                    │
│  User Query → Embed Query → Similarity Search           │
│                                    ↓                    │
│                           Cross-Encoder                 │
│                            Re-ranking                   │
│                                    ↓                    │
│                          Groq LLM (LLaMA 3.3)           │
│                                    ↓                    │
│                         Answer + Sources                │
└─────────────────────────────────────────────────────────┘
```

---

## 🛠️ Tech Stack

### Backend
| Technology | Purpose |
|-----------|---------|
| **FastAPI** | REST API framework |
| **ChromaDB** | Vector database for embeddings |
| **HuggingFace** `all-mpnet-base-v2` | Text embeddings (768 dimensions) |
| **Groq** `llama-3.3-70b-versatile` | LLM for answer generation |
| **Cross-Encoder** `ms-marco-MiniLM-L-6-v2` | Re-ranking for accuracy |
| **LangChain** | LLM orchestration |
| **pypdf** | PDF text extraction |

### Frontend
| Technology | Purpose |
|-----------|---------|
| **React 18** | UI framework |
| **Vite** | Build tool |
| **Axios** | HTTP client |
| **React Markdown** | Markdown rendering |
| **Web Speech API** | Voice input |

### Infrastructure
| Technology | Purpose |
|-----------|---------|
| **Docker** | Containerization |
| **Docker Compose** | Multi-container orchestration |
| **Nginx** | Frontend serving |

---

## 📁 Project Structure

```
RAG_chatbot/
│
├── backend/                    # FastAPI Backend
│   ├── app/
│   │   ├── routes/             # API Endpoints
│   │   │   ├── upload.py       # PDF upload & indexing
│   │   │   ├── chat.py         # Single PDF chat
│   │   │   └── summary.py      # Smart document summary
│   │   ├── services/           # Core RAG Pipeline
│   │   │   ├── pdf_loader.py   # PDF text extraction
│   │   │   ├── chunking.py     # Text chunking
│   │   │   ├── embeddings.py   # HuggingFace embeddings
│   │   │   ├── vector_store.py # ChromaDB + re-ranking
│   │   │   └── llm.py          # Groq LLM integration
│   │   ├── models/             # Pydantic request models
│   │   └── config.py           # Environment configuration
│   ├── main.py                 # FastAPI app entry point
│   ├── requirements.txt        # Python dependencies
│   └── Dockerfile              # Backend container
│
├── frontend/                   # React Frontend
│   ├── src/
│   │   ├── App.jsx             # Main application component
│   │   └── App.css             # Styles
│   ├── Dockerfile              # Frontend container
│   └── nginx.conf              # Nginx configuration
│
├── assets/                     # Screenshots
│   ├── Home.png
│   ├── chat.png
│   ├── Multi-PDF-Mode.png
│   ├── Summary-card.png
│   └── Semantic-search.png
│
├── docker-compose.yml          # Multi-container setup
├── .env.example                # Environment variables template
└── README.md                   # This file
```

---

## 🚀 Quick Start

### Prerequisites
- [Docker](https://docker.com) installed
- [Groq API Key](https://console.groq.com) (free)
- [HuggingFace API Key](https://huggingface.co/settings/tokens) (free)

### 1. Clone the repository
```bash
git clone https://github.com/YOUR_USERNAME/rag-chatbot.git
cd rag-chatbot
```

### 2. Setup environment variables
```bash
cp .env.example .env
```

Edit `.env`:
```env
GROQ_API_KEY=your_groq_api_key_here
HUGGINGFACE_API_KEY=your_huggingface_key_here
EMBEDDING_MODEL=sentence-transformers/all-mpnet-base-v2
LLM_MODEL=llama-3.3-70b-versatile
CHUNK_SIZE=800
CHUNK_OVERLAP=150
```

### 3. Run with Docker
```bash
docker-compose up --build
```

### 4. Open in browser
| URL | Service |
|-----|---------|
| `http://localhost` | 🌐 RAG Chatbot UI |
| `http://localhost:8000/docs` | 📖 API Documentation |

---

## 📖 How to Use

1. **Upload a PDF** — Click the library icon or drag & drop a PDF file
2. **Review Summary** — AI automatically generates a smart summary card
3. **Ask Questions** — Type or speak your question about the document
4. **Multi-PDF Mode** — Select multiple PDFs to search across all simultaneously
5. **View Sources** — Click the source cards to see exact text excerpts

---

## 🔧 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/upload` | Upload & index a PDF |
| `POST` | `/api/chat` | Chat with single document |
| `POST` | `/api/chat-multi` | Chat across multiple documents |
| `POST` | `/api/summary` | Generate smart document summary |
| `GET` | `/` | Health check |

---

## ⚙️ Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `GROQ_API_KEY` | Required | Groq API key |
| `HUGGINGFACE_API_KEY` | Required | HuggingFace token |
| `EMBEDDING_MODEL` | `all-mpnet-base-v2` | Embedding model |
| `LLM_MODEL` | `llama-3.3-70b-versatile` | LLM model |
| `CHUNK_SIZE` | `800` | Text chunk size |
| `CHUNK_OVERLAP` | `150` | Chunk overlap |

---

## 🧠 RAG Pipeline Details

### 1. Document Indexing
```
PDF → pypdf extraction → RecursiveCharacterTextSplitter
    → HuggingFace embeddings (768 dim) → ChromaDB storage
```

### 2. Query Processing
```
User Query → Embed (768 dim) → ChromaDB similarity search (top 15)
           → Cross-Encoder re-ranking → Top 5 chunks selected
           → Groq LLaMA 3.3 generation → Answer + Sources
```

### 3. Accuracy Improvements
- **Semantic chunking** with overlap for context preservation
- **Dense retrieval** using `all-mpnet-base-v2` (better than MiniLM)
- **Cross-encoder re-ranking** for relevance scoring
- **Multi-collection search** merges results across all selected PDFs

---

## 🐳 Docker Configuration

```yaml
services:
  backend:   # FastAPI → port 8000
  frontend:  # React + Nginx → port 80
```

Both services are containerized and communicate internally.

---

## 📝 License

MIT License — free to use, modify, and distribute.

---

## 👨‍💻 Author

Built with ❤️ as a production-ready RAG system demonstration.

> **Note:** This project showcases end-to-end RAG pipeline implementation including vector search, re-ranking, multi-document support, and a polished UI — suitable for production use cases.
