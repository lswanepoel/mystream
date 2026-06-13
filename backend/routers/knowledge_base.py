import os
import io

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlmodel import Session

from backend.database import get_session
from backend.dependencies import get_current_user
from backend.models.agent import Agent, KnowledgeBaseFile
from backend.models.user import User
from backend.schemas.agent import KnowledgeBaseFilePublic
from backend.services import rag_service
from backend.config import settings

router = APIRouter(tags=["knowledge_base"])


def _extract_text(filename: str, content: bytes) -> str:
    if filename.lower().endswith(".pdf"):
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(content))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception:
            return content.decode("utf-8", errors="ignore")
    return content.decode("utf-8", errors="ignore")


@router.post("/{agent_id}/knowledge-base", response_model=KnowledgeBaseFilePublic)
async def upload_file(
    agent_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent.contributor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your agent")

    content = await file.read()
    text = _extract_text(file.filename or "file.txt", content)

    kb_file = KnowledgeBaseFile(
        agent_id=agent_id,
        filename=file.filename or "upload",
        file_size_bytes=len(content),
        status="processing",
    )
    db.add(kb_file)
    db.commit()
    db.refresh(kb_file)

    # Save raw file
    os.makedirs(settings.uploads_path, exist_ok=True)
    with open(os.path.join(settings.uploads_path, kb_file.id), "wb") as f:
        f.write(content)

    # Ingest into vector store
    try:
        chunk_count = rag_service.ingest_file(agent_id, kb_file.id, text)
        kb_file.chunk_count = chunk_count
        kb_file.status = "ready"
        agent.has_knowledge_base = True
    except Exception as e:
        kb_file.status = "failed"

    db.add(kb_file)
    db.add(agent)
    db.commit()
    db.refresh(kb_file)

    return KnowledgeBaseFilePublic(
        id=kb_file.id,
        filename=kb_file.filename,
        file_size_bytes=kb_file.file_size_bytes,
        chunk_count=kb_file.chunk_count,
        status=kb_file.status,
        uploaded_at=kb_file.uploaded_at,
    )


@router.get("/{agent_id}/knowledge-base", response_model=list[KnowledgeBaseFilePublic])
def list_files(agent_id: str, db: Session = Depends(get_session)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return [
        KnowledgeBaseFilePublic(
            id=f.id,
            filename=f.filename,
            file_size_bytes=f.file_size_bytes,
            chunk_count=f.chunk_count,
            status=f.status,
            uploaded_at=f.uploaded_at,
        )
        for f in agent.knowledge_base_files
    ]


@router.delete("/{agent_id}/knowledge-base/{file_id}")
def delete_file(
    agent_id: str,
    file_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_session),
):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    if agent.contributor_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your agent")

    kb_file = db.get(KnowledgeBaseFile, file_id)
    if not kb_file or kb_file.agent_id != agent_id:
        raise HTTPException(status_code=404, detail="File not found")

    rag_service.delete_file_chunks(agent_id, file_id)
    db.delete(kb_file)

    # If no more files, mark agent as having no KB
    remaining = [f for f in agent.knowledge_base_files if f.id != file_id]
    if not remaining:
        agent.has_knowledge_base = False
        db.add(agent)

    db.commit()
    return {"ok": True}
