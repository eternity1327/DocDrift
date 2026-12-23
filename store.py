import json
import urllib.request
from pathlib import Path

import chromadb

DOCS_DIR = Path(__file__).parent / "docs"
DB_DIR = Path(__file__).parent / "chroma"
COLLECTION = "docs"
OLLAMA_URL = "http://localhost:11434/api/embed"
EMBED_MODEL = "nomic-embed-text"


def embed(texts, prefix):
    body = json.dumps({"model": EMBED_MODEL, "input": [prefix + t for t in texts]}).encode()
    request = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request) as response:
        return json.load(response)["embeddings"]


def parse_front_matter(text):
    _, header, body = text.split("---", 2)
    meta = {}
    for line in header.strip().splitlines():
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip()
    return meta, body.strip()


def split_sections(body):
    sections = []
    for block in body.split("\n## ")[1:]:
        heading, _, content = block.partition("\n")
        sections.append((heading.strip(), content.strip()))
    return sections


def load_chunks():
    chunks = []
    for path in sorted(DOCS_DIR.rglob("*.md")):
        source = path.relative_to(DOCS_DIR).as_posix()
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        for heading, content in split_sections(body):
            chunks.append({
                "id": f"{source}#{heading}",
                "text": f"{meta['title']} - {heading}\n{content}",
                "metadata": {
                    "source": source,
                    "section": heading,
                    "title": meta["title"],
                    "department": meta["department"],
                    "owner": meta["owner"],
                    "version": meta["version"],
                    "effective_date": meta["effective_date"],
                    "status": meta["status"],
                },
            })
    return chunks


def get_client():
    return chromadb.PersistentClient(path=str(DB_DIR))


def build_index():
    client = get_client()
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    collection = client.create_collection(
        COLLECTION, embedding_function=None, metadata={"hnsw:space": "cosine"}
    )
    chunks = load_chunks()
    texts = [c["text"] for c in chunks]
    collection.add(
        ids=[c["id"] for c in chunks],
        documents=texts,
        embeddings=embed(texts, "search_document: "),
        metadatas=[c["metadata"] for c in chunks],
    )
    return len(chunks)


def search(question, k=4):
    collection = get_client().get_collection(COLLECTION, embedding_function=None)
    result = collection.query(query_embeddings=embed([question], "search_query: "), n_results=k)
    return [
        {"text": text, "distance": distance, **meta}
        for text, distance, meta in zip(
            result["documents"][0], result["distances"][0], result["metadatas"][0]
        )
    ]
