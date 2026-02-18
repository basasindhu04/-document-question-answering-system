import os
import uuid
import asyncio
from typing import List, Dict, Optional
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException, Response
from pydantic import BaseModel
from dotenv import load_dotenv
import google.generativeai as genai
from fpdf import FPDF

load_dotenv()

app = FastAPI(title="Gemini Document Q&A API")

# In-memory storage
# documents = { doc_id: { "filename": str, "status": str, "chunks": list } }
documents = {}
# sessions = { session_id: [ { "role": str, "content": str } ] }
sessions = {}

class HealthStatus(BaseModel):
    status: str

class DocumentUploadResponse(BaseModel):
    document_id: str
    filename: str
    message: str

class DocumentStatusResponse(BaseModel):
    document_id: str
    status: str # 'processing', 'completed', 'failed'

class Chunk(BaseModel):
    chunk_id: int
    text: str

class ChunksResponse(BaseModel):
    document_id: str
    chunks: List[Chunk]

class AskRequest(BaseModel):
    session_id: str
    document_ids: List[str]
    question: str

class SourceChunk(BaseModel):
    document_id: str
    chunk_id: int
    text: str

class TokensUsed(BaseModel):
    prompt_tokens: int
    candidates_tokens: int
    total_tokens: int

class AskResponse(BaseModel):
    answer: str
    session_id: str
    source_chunks: List[SourceChunk]
    batch_size: int
    tokens_used: TokensUsed

class Message(BaseModel):
    role: str
    content: str

class SessionHistoryResponse(BaseModel):
    session_id: str
    history: List[Message]

import io
from pypdf import PdfReader
from docx import Document as DocxDocument

# Directory for uploads
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.get("/health", response_model=HealthStatus)
async def health_check():
    return {"status": "ok"}

def chunk_text(text: str, chunk_size: int = 2000, overlap: int = 200) -> List[str]:
    chunks = []
    if not text:
        return chunks
    
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += (chunk_size - overlap)
        if start >= len(text):
            break
    return chunks

def extract_text(file_path:str, extension: str) -> str:
    text = ""
    if extension == ".pdf":
        reader = PdfReader(file_path)
        for page in reader.pages:
            text += page.extract_text() + "\n"
    elif extension == ".docx":
        doc = DocxDocument(file_path)
        for para in doc.paragraphs:
            text += para.text + "\n"
    elif extension == ".txt":
        with open(file_path, "r", encoding="utf-8") as f:
            text = f.read()
    return text

async def process_document(document_id: str, file_path: str, extension: str):
    try:
        text = extract_text(file_path, extension)
        chunks = chunk_text(text)
        
        chunk_objects = []
        for i, chunk_text_content in enumerate(chunks):
            chunk_objects.append({"chunk_id": i, "text": chunk_text_content})
            
        documents[document_id]["status"] = "completed"
        documents[document_id]["chunks"] = chunk_objects
    except Exception as e:
        print(f"Error processing document {document_id}: {e}")
        documents[document_id]["status"] = "failed"

@app.post("/upload", response_model=DocumentUploadResponse, status_code=202)
async def upload_document(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    extension = os.path.splitext(file.filename)[1].lower()
    if extension not in [".pdf", ".docx", ".txt"]:
        raise HTTPException(status_code=400, detail="Unsupported file extension. Only .pdf, .docx, and .txt are allowed.")
    
    document_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{document_id}{extension}")
    
    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())
        
    documents[document_id] = {
        "filename": file.filename,
        "status": "processing",
        "chunks": []
    }
    
    background_tasks.add_task(process_document, document_id, file_path, extension)
    
    return {
        "document_id": document_id,
        "filename": file.filename,
        "message": "Document accepted for processing."
    }

@app.get("/documents/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(document_id: str):
    if document_id not in documents:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {
        "document_id": document_id,
        "status": documents[document_id]["status"]
    }

@app.get("/documents/{document_id}/chunks", response_model=ChunksResponse)
async def get_document_chunks(document_id: str):
    if document_id not in documents:
        raise HTTPException(status_code=404, detail="Document not found.")
    if documents[document_id]["status"] != "completed":
        raise HTTPException(status_code=400, detail="Document processing not completed.")
    
    return {
        "document_id": document_id,
        "chunks": [Chunk(**c) for c in documents[document_id]["chunks"]]
    }

# Gemini Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    print(f"Gemini SDK Version: {genai.__version__}")
    model = genai.GenerativeModel('gemini-1.5-flash-latest')
else:
    model = None

def get_relevant_chunks(document_ids: List[str], question: str, top_k: int = 5) -> List[SourceChunk]:
    relevant_chunks = []
    query_words = set(question.lower().split())
    
    candidates = []
    for doc_id in document_ids:
        if doc_id in documents and documents[doc_id]["status"] == "completed":
            for chunk in documents[doc_id]["chunks"]:
                # Simple keyword matching score
                content = chunk["text"].lower()
                score = sum(1 for word in query_words if word in content)
                if score > 0:
                    candidates.append({
                        "score": score,
                        "document_id": doc_id,
                        "chunk_id": chunk["chunk_id"],
                        "text": chunk["text"]
                    })
    
    # Sort by score and take top_k
    candidates.sort(key=lambda x: x["score"], reverse=True)
    for c in candidates[:top_k]:
        relevant_chunks.append(SourceChunk(
            document_id=c["document_id"],
            chunk_id=c["chunk_id"],
            text=c["text"]
        ))
    return relevant_chunks

@app.post("/ask", response_model=AskResponse)
async def ask_question(request: AskRequest):
    if not model:
        raise HTTPException(status_code=500, detail="Gemini API not configured.")
    
    # Initialize session if not exists
    if request.session_id not in sessions:
        sessions[request.session_id] = []
    
    # Retrieve relevant chunks
    source_chunks = get_relevant_chunks(request.document_ids, request.question)
    
    # Build prompt
    context_text = "\n".join([f"[CHUNK {i}]: {c.text}" for i, c in enumerate(source_chunks)])
    
    system_instruction = (
        "You are a helpful assistant. Answer the user's question based ONLY on the provided text chunks. "
        "Cite the chunk IDs (e.g., [CHUNK 0]) for each part of your answer. "
        "If the answer is not in the provided text, say so."
    )
    
    full_prompt = (
        f"{system_instruction}\n\n"
        f"CONTEXT_CHUNKS:\n{context_text}\n\n"
        f"USER_QUESTION: {request.question}"
    )
    
    try:
        # Gemini call
        response = model.generate_content(full_prompt)
        
        answer = response.text
        
        # Track usage
        usage = response.usage_metadata
        tokens_used = TokensUsed(
            prompt_tokens=usage.prompt_token_count,
            candidates_tokens=usage.candidates_token_count,
            total_tokens=usage.total_token_count
        )
        
        # Update history
        sessions[request.session_id].append({"role": "user", "content": request.question})
        sessions[request.session_id].append({"role": "assistant", "content": answer})
        
        return AskResponse(
            answer=answer,
            session_id=request.session_id,
            source_chunks=source_chunks,
            batch_size=len(source_chunks),
            tokens_used=tokens_used
        )
    except Exception as e:
        print(f"Error calling Gemini: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/session/{session_id}", response_model=SessionHistoryResponse)
async def get_session_history(session_id: str):
    if session_id not in sessions:
        return {"session_id": session_id, "history": []}
    return {
        "session_id": session_id,
        "history": [Message(**m) for m in sessions[session_id]]
    }

@app.get("/session/{session_id}/export")
async def export_session_pdf(session_id: str):
    if session_id not in sessions:
        raise HTTPException(status_code=404, detail="Session not found.")
    
    history = sessions[session_id]
    
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", 'B', 16)
    pdf.cell(200, 10, txt=f"Chat Session: {session_id}", ln=True, align='C')
    pdf.ln(10)
    
    pdf.set_font("helvetica", size=12)
    for msg in history:
        role = "User" if msg["role"] == "user" else "Assistant"
        pdf.set_font("helvetica", 'B', 12)
        pdf.cell(200, 10, txt=f"{role}:", ln=True)
        pdf.set_font("helvetica", size=12)
        pdf.multi_cell(0, 10, txt=msg["content"])
        pdf.ln(5)
    
    pdf_output = pdf.output(dest='S')
    
    return Response(
        content=pdf_output,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="session_{session_id}.pdf"'
        }
    )
