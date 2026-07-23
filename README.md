# HR Policy Chatbot 🏢

A standalone, browser-based HR Policy Q&A assistant. Employees ask questions about company HR policies in natural language and get accurate, source-cited answers — powered by local AI (Ollama) with a cloud fallback.

**No ERP. No login required. Any browser, any device.**

---

## ✨ Features

| Feature | Details |
|---|---|
| 💬 Chat UI | WhatsApp-style, beautiful dark design |
| 🧠 Local AI | Ollama (Llama 3.1 / Mistral) — runs on your server |
| ⚡ Cloud fallback | Groq API (free) if Ollama is unavailable |
| 📄 Source citations | Every answer cites the exact policy document |
| 📤 Admin upload | Drag & drop PDF/DOCX upload, auto-indexed |
| 🛡️ Admin panel | Password-protected, view documents & chat history |
| 🔍 Vector search | ChromaDB + Sentence Transformers |
| 📊 Logging | SQLite conversation history |

---

## 🚀 Quick Start (Development)

### 1. Prerequisites

- **Python 3.11+** — [python.org](https://www.python.org/)
- **Node.js 18+** — [nodejs.org](https://nodejs.org/)
- **Ollama** — [ollama.ai](https://ollama.ai/) *(optional, has cloud fallback)*

### 2. Install Ollama + Pull Model

```bash
# Install Ollama (Windows: download installer from ollama.ai)
# Then pull a model:
ollama pull llama3.1:8b
# or lighter:
ollama pull mistral:7b
```

### 3. Backend Setup

```bash
cd backend

# Copy and configure environment
copy .env.example .env
# Edit .env with your settings (admin password, API keys etc.)

# Create virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Start backend
uvicorn main:app --reload --port 8000
```

Backend runs at: http://localhost:8000
API docs at: http://localhost:8000/docs

### 4. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Frontend runs at: http://localhost:5173

### 5. Upload Your First Policy

1. Open http://localhost:5173
2. Click **Admin Panel** in the sidebar
3. Enter admin password (default: `admin123` — change in `.env`!)
4. Drag & drop your HR Policy PDF
5. Wait for indexing → Start asking questions!

---

## 🐳 Production (Docker)

```bash
# Copy env config
copy backend\.env.example backend\.env
# Edit backend\.env with your settings

# Build and start
docker-compose up -d
```

App available at: http://localhost:3000

---

## ⚙️ Configuration (.env)

| Variable | Description | Default |
|---|---|---|
| `OLLAMA_MODEL` | Model to use | `llama3.1:8b` |
| `FALLBACK_PROVIDER` | `groq` or `gemini` | `groq` |
| `GROQ_API_KEY` | Groq API key (free at console.groq.com) | — |
| `ADMIN_PASSWORD` | Admin panel password | `admin123` |
| `EMBEDDING_MODEL` | Sentence Transformer model | `all-MiniLM-L6-v2` |

---

## 📁 Project Structure

```
hr-policy-chatbot/
├── frontend/          # React + Vite (chat UI)
├── backend/           # FastAPI (API + RAG pipeline)
├── policies/          # Uploaded policy documents
├── chroma_db/         # Vector embeddings (auto-created)
├── data/              # SQLite database (auto-created)
└── docker-compose.yml
```

---

## 🔒 Security Notes

- Change `ADMIN_PASSWORD` before deployment
- For production, add HTTPS (Nginx + Let's Encrypt)
- Restrict CORS origins in `.env` (remove `*`)

venv\Scripts\uvicorn main:app --reload
