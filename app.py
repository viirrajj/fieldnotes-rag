import json
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import AsyncIterator

import chromadb
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from openai import OpenAI
from pydantic import BaseModel, Field

load_dotenv()

BASE_DIR = Path(__file__).parent
DOCS_DIR = BASE_DIR / "docs"
VECTOR_DIR = BASE_DIR / "data" / "chroma"
EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
CHAT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
app = FastAPI(title="Fieldnotes RAG", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@dataclass
class Passage:
    id: str
    title: str
    filename: str
    text: str
    vector: list[float] | None = None


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


passages: list[Passage] = []
vector_collection = None


def split_passages(text: str, title: str, filename: str) -> list[Passage]:
    blocks = [re.sub(r"\s+", " ", part).strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    passages_out = []
    current = ""
    ordinal = 1
    for block in blocks:
        while len(block) > 1000:
            piece, block = block[:1000], block[850:]
            passages_out.append(Passage(f"{filename}:{ordinal}", title, filename, piece))
            ordinal += 1
        if current and len(current) + len(block) > 900:
            passages_out.append(Passage(f"{filename}:{ordinal}", title, filename, current))
            ordinal += 1
            current = current[-160:] + " " + block
        else:
            current = f"{current} {block}".strip()
    if current:
        passages_out.append(Passage(f"{filename}:{ordinal}", title, filename, current))
    return passages_out


def embed_texts(texts: list[str]) -> list[list[float]] | None:
    key = os.getenv("OPENAI_API_KEY")
    if not key or not texts:
        return None
    try:
        client = OpenAI(api_key=key)
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
        return [item.embedding for item in response.data]
    except Exception:
        return None


def read_doc(path: Path) -> list[Passage]:
    content = path.read_text(encoding="utf-8")
    title_line = next((line.lstrip("# ").strip() for line in content.splitlines() if line.strip()), path.stem.replace("-", " ").title())
    return split_passages(content, title_line, path.name)


@app.on_event("startup")
def load_library():
    global passages, vector_collection
    DOCS_DIR.mkdir(exist_ok=True)
    paths = sorted([*DOCS_DIR.glob("*.md"), *DOCS_DIR.glob("*.txt")])
    loaded = [passage for path in paths for passage in read_doc(path)]
    vectors = embed_texts([passage.text for passage in loaded])
    if vectors:
        for passage, vector in zip(loaded, vectors):
            passage.vector = vector
        try:
            client = chromadb.PersistentClient(path=str(VECTOR_DIR))
            vector_collection = client.get_or_create_collection("fieldnotes", metadata={"hnsw:space": "cosine"})
            vector_collection.upsert(
                ids=[passage.id for passage in loaded],
                documents=[passage.text for passage in loaded],
                embeddings=vectors,
                metadatas=[{"title": passage.title, "filename": passage.filename} for passage in loaded],
            )
        except Exception:
            vector_collection = None
    passages = loaded


def terms(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]{2,}", text.lower())


def lexical_scores(query: str) -> list[float]:
    query_terms = terms(query)
    if not query_terms or not passages:
        return [0.0] * len(passages)
    docs = [terms(passage.text) for passage in passages]
    frequencies = {term: sum(term in set(doc) for doc in docs) for term in set(query_terms)}
    scores = []
    for doc in docs:
        counts = {term: doc.count(term) for term in set(query_terms)}
        score = sum(count * math.log(1 + (len(docs) + 1) / (frequencies[term] + 1)) for term, count in counts.items())
        scores.append(score / math.sqrt(max(len(doc), 1)))
    maximum = max(scores, default=0) or 1
    return [score / maximum for score in scores]


def cosine(left: list[float], right: list[float]) -> float:
    product = sum(a * b for a, b in zip(left, right))
    magnitude = math.sqrt(sum(a * a for a in left) * sum(b * b for b in right))
    return product / magnitude if magnitude else 0.0


def retrieve(query: str, limit: int = 4) -> list[tuple[Passage, float]]:
    if not passages:
        return []
    if vector_collection is not None and all(passage.vector is not None for passage in passages):
        vectors = embed_texts([query])
        if vectors:
            result = vector_collection.query(query_embeddings=vectors, n_results=min(limit, len(passages)), include=["distances"])
            by_id = {passage.id: passage for passage in passages}
            return [(by_id[identifier], max(0.0, 1.0 - distance)) for identifier, distance in zip(result["ids"][0], result["distances"][0]) if identifier in by_id]
    scores = lexical_scores(query)
    ranked = sorted(zip(passages, scores), key=lambda item: item[1], reverse=True)
    return [(passage, score) for passage, score in ranked[:limit]]


def fallback_answer(question: str, sources: list[tuple[Passage, float]]) -> str:
    if not sources or sources[0][1] < 0.08:
        return "I couldn't find enough information in the indexed sources to answer that confidently. Try asking about a topic covered in the library, or add a relevant note."
    selected = sources[:2]
    excerpts = []
    for index, (passage, _) in enumerate(selected, 1):
        excerpt = passage.text
        if len(excerpt) > 420:
            excerpt = excerpt[:417].rsplit(" ", 1)[0] + "…"
        excerpts.append(f"{excerpt} [{index}]")
    return " ".join(excerpts)


async def answer_events(question: str) -> AsyncIterator[str]:
    selected = retrieve(question)
    source_rows = [{"number": index, "id": passage.id, "title": passage.title, "filename": passage.filename, "text": passage.text, "score": round(score, 3)} for index, (passage, score) in enumerate(selected, 1)]
    yield json.dumps({"type": "meta", "mode": "vector" if vector_collection is not None else "keyword", "sources": source_rows}) + "\n"
    context = "\n\n".join(f"[{index}] {passage.title}: {passage.text}" for index, (passage, _) in enumerate(selected, 1))
    key = os.getenv("OPENAI_API_KEY")
    if key and selected:
        try:
            client = OpenAI(api_key=key)
            stream = client.chat.completions.create(model=CHAT_MODEL, temperature=0.2, stream=True, messages=[
                {"role": "system", "content": "Answer using only the provided source passages. Cite every substantive claim with the source number in brackets, such as [1]. If the sources do not support an answer, say so plainly. Do not invent citations."},
                {"role": "user", "content": f"Question: {question}\n\nSource passages:\n{context}"},
            ])
            for chunk in stream:
                content = chunk.choices[0].delta.content
                if content:
                    yield json.dumps({"type": "token", "text": content}) + "\n"
        except Exception:
            answer = fallback_answer(question, selected)
            for offset in range(0, len(answer), 24):
                yield json.dumps({"type": "token", "text": answer[offset:offset + 24]}) + "\n"
    else:
        answer = fallback_answer(question, selected)
        for offset in range(0, len(answer), 24):
            yield json.dumps({"type": "token", "text": answer[offset:offset + 24]}) + "\n"
    yield json.dumps({"type": "done"}) + "\n"


@app.get("/")
def home():
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/library")
def library():
    docs: dict[str, dict[str, str | int]] = {}
    for passage in passages:
        row = docs.setdefault(passage.filename, {"filename": passage.filename, "title": passage.title, "passages": 0})
        row["passages"] = int(row["passages"]) + 1
    return {"documents": list(docs.values()), "passage_count": len(passages), "embedding_enabled": vector_collection is not None}


@app.post("/api/chat")
def chat(request: Question):
    return StreamingResponse(answer_events(request.question), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/api/documents")
async def add_document(file: UploadFile = File(...)):
    name = Path(file.filename or "upload.txt").name
    if Path(name).suffix.lower() not in {".txt", ".md"}:
        raise HTTPException(status_code=415, detail="Upload a .txt or .md file.")
    content = await file.read(100001)
    if len(content) > 100000:
        raise HTTPException(status_code=413, detail="Keep documents under 100 KB.")
    try:
        text = content.decode("utf-8").strip()
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="Use a UTF-8 text document.")
    if not text:
        raise HTTPException(status_code=400, detail="The document is empty.")
    destination = DOCS_DIR / name
    if destination.exists():
        raise HTTPException(status_code=409, detail="A document with that name already exists.")
    destination.write_text(text, encoding="utf-8")
    added = read_doc(destination)
    vectors = embed_texts([passage.text for passage in added])
    if vectors:
        for passage, vector in zip(added, vectors):
            passage.vector = vector
        if vector_collection is not None:
            vector_collection.upsert(
                ids=[passage.id for passage in added],
                documents=[passage.text for passage in added],
                embeddings=vectors,
                metadatas=[{"title": passage.title, "filename": passage.filename} for passage in added],
            )
    passages.extend(added)
    return {"filename": name, "passages": len(added)}
