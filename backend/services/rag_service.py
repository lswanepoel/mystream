import os
from typing import List

from backend.config import settings

_voyage = None
_chroma = None


def _get_voyage():
    global _voyage
    if _voyage is None and settings.voyage_api_key:
        import voyageai
        _voyage = voyageai.Client(api_key=settings.voyage_api_key)
    return _voyage


def _get_chroma():
    global _chroma
    if _chroma is None:
        import chromadb
        os.makedirs(settings.chroma_path, exist_ok=True)
        _chroma = chromadb.PersistentClient(path=settings.chroma_path)
    return _chroma


def _chunk(text: str, size: int = 512, overlap: int = 64) -> List[str]:
    words = text.split()
    if not words:
        return [text] if text.strip() else []
    chunks = []
    i = 0
    while i < len(words):
        chunk = " ".join(words[i : i + size])
        chunks.append(chunk)
        i += size - overlap
    return chunks


def ingest_file(agent_id: str, file_id: str, text: str) -> int:
    chroma = _get_chroma()
    chunks = _chunk(text)
    if not chunks:
        return 0

    voyage = _get_voyage()
    col = chroma.get_or_create_collection(f"agent_{agent_id}")

    add_kwargs: dict = {
        "ids": [f"{file_id}_{i}" for i in range(len(chunks))],
        "documents": chunks,
    }
    if voyage:
        result = voyage.embed(chunks, model="voyage-code-2")
        add_kwargs["embeddings"] = result.embeddings

    col.add(**add_kwargs)
    return len(chunks)


def retrieve(agent_id: str, query: str, top_k: int = 5) -> List[str]:
    chroma = _get_chroma()
    try:
        col = chroma.get_collection(f"agent_{agent_id}")
    except Exception:
        return []

    count = col.count()
    if count == 0:
        return []

    n = min(top_k, count)
    voyage = _get_voyage()

    if voyage:
        q_emb = voyage.embed([query], model="voyage-code-2").embeddings[0]
        results = col.query(query_embeddings=[q_emb], n_results=n)
    else:
        results = col.query(query_texts=[query], n_results=n)

    return results["documents"][0] if results.get("documents") else []


def delete_file_chunks(agent_id: str, file_id: str) -> None:
    chroma = _get_chroma()
    try:
        col = chroma.get_collection(f"agent_{agent_id}")
        all_items = col.get()
        ids_to_delete = [id_ for id_ in all_items["ids"] if id_.startswith(f"{file_id}_")]
        if ids_to_delete:
            col.delete(ids=ids_to_delete)
    except Exception:
        pass


def delete_agent_collection(agent_id: str) -> None:
    chroma = _get_chroma()
    try:
        chroma.delete_collection(f"agent_{agent_id}")
    except Exception:
        pass
