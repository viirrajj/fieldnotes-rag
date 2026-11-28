# Fieldnotes RAG

Fieldnotes answers questions from a small document library and shows the passages behind each answer. The retrieval pipeline chunks Markdown and text files, creates OpenAI embeddings, stores them in a persistent Chroma collection, and streams cited responses from the chat model.

## What it does

- Embeds source passages with `text-embedding-3-small`
- Persists vectors and document metadata in ChromaDB
- Retrieves relevant passages before the LLM sees the question
- Streams answer tokens as newline-delimited JSON
- Links inline citations to the retrieved source excerpts
- Supports `.md` and `.txt` uploads from the library panel
- Uses weighted keyword retrieval and extractive answers when no API key is configured

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000`. The sample library is indexed on startup. Add an `OPENAI_API_KEY` to `.env` for OpenAI embeddings and streamed model responses. Set `OPENAI_MODEL` and `OPENAI_EMBEDDING_MODEL` to choose supported models. Chroma stores vectors under `data/chroma`; that local database is ignored by Git.

## Run with Docker

```bash
docker build -t fieldnotes-rag .
docker run --env-file .env -p 8000:8000 -v fieldnotes-data:/app/data fieldnotes-rag
```

The named volume keeps Chroma's database between container restarts.

## API

| Route | Purpose |
| --- | --- |
| `GET /api/library` | Lists indexed documents and passage counts |
| `POST /api/chat` | Streams a grounded response and its source set as NDJSON |
| `POST /api/documents` | Adds a UTF-8 Markdown or text file to the library |

## Stack

Python, FastAPI, OpenAI Embeddings and Chat Completions, ChromaDB, Docker, GitHub Actions, HTML, CSS, JavaScript
