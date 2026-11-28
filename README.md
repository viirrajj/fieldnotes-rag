# Fieldnotes RAG

Fieldnotes is a source-grounded chat interface for a curated set of engineering notes. It retrieves relevant passages before answering, streams the response, and attaches citations that open the matching source text.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000`. The sample library is indexed on startup. Add an `OPENAI_API_KEY` to `.env` for OpenAI embeddings and streamed model responses. Without a key, Fieldnotes uses local keyword retrieval and returns a concise extractive answer. Add `.txt` or `.md` files from the library panel.

## Stack

Python, FastAPI, OpenAI Embeddings and Chat Completions, in-memory vector retrieval, HTML, CSS, JavaScript
