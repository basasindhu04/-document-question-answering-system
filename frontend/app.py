import streamlit as st
import requests
import uuid
import os
import time
from dotenv import load_dotenv

load_dotenv()

# Backend API URL from environment space
API_URL = os.getenv("BACKEND_API_URL", "http://api:8000")

st.set_page_config(page_title="Gemini Document Q&A", layout="wide")

# Initialize session state
if "session_id" not in st.session_state:
    st.session_state.session_id = str(uuid.uuid4())
if "messages" not in st.session_state:
    st.session_state.messages = []
if "document_ids" not in st.session_state:
    st.session_state.document_ids = []
if "token_usage" not in st.session_state:
    st.session_state.token_usage = {"prompt_tokens": 0, "candidates_tokens": 0, "total_tokens": 0}

st.title("📄 Gemini Document Q&A System")
st.markdown("Ask questions about your documents using Google Gemini 1.5 Pro.")

# Sidebar for Upload and Stats
with st.sidebar:
    st.header("Upload Documents")
    uploaded_files = st.file_uploader("Choose PDF, DOCX, or TXT files", type=["pdf", "docx", "txt"], accept_multiple_files=True)
    
    if uploaded_files:
        for uploaded_file in uploaded_files:
            # Check if already uploaded
            if uploaded_file.name not in [d.get("filename") for d in st.session_state.document_ids]:
                with st.spinner(f"Uploading {uploaded_file.name}..."):
                    files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                    try:
                        resp = requests.post(f"{API_URL}/upload", files=files)
                        if resp.status_code == 202:
                            data = resp.json()
                            st.session_state.document_ids.append({
                                "document_id": data["document_id"],
                                "filename": uploaded_file.name,
                                "status": "processing"
                            })
                            st.success(f"Uploaded {uploaded_file.name}")
                        else:
                            st.error(f"Failed to upload {uploaded_file.name}: {resp.text}")
                    except Exception as e:
                        st.error(f"Error uploading {uploaded_file.name}: {e}")

    # Document Statuses
    if st.session_state.document_ids:
        st.header("Document Status")
        for doc in st.session_state.document_ids:
            if doc["status"] == "processing":
                try:
                    resp = requests.get(f"{API_URL}/documents/{doc['document_id']}/status")
                    if resp.status_code == 200:
                        doc["status"] = resp.json()["status"]
                except:
                    pass
            
            status_emoji = "⏳" if doc["status"] == "processing" else "✅" if doc["status"] == "completed" else "❌"
            st.write(f"{status_emoji} {doc['filename']}")

    # Token Usage
    st.header("Token Usage")
    st.info(f"Prompt: {st.session_state.token_usage['prompt_tokens']}")
    st.info(f"Candidates: {st.session_state.token_usage['candidates_tokens']}")
    st.success(f"Total: {st.session_state.token_usage['total_tokens']}")
    
    # Export PDF
    if st.button("Export Conversation to PDF"):
        try:
            resp = requests.get(f"{API_URL}/session/{st.session_state.session_id}/export")
            if resp.status_code == 200:
                st.download_button(
                    label="Download PDF",
                    data=resp.content,
                    file_name=f"session_{st.session_state.session_id}.pdf",
                    mime="application/pdf"
                )
            else:
                st.error("No conversation to export yet.")
        except Exception as e:
            st.error(f"Export failed: {e}")

# Chat Interface
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if "source_chunks" in message and message["source_chunks"]:
            with st.expander("Source Chunks"):
                for chunk in message["source_chunks"]:
                    st.write(f"**Chunk {chunk['chunk_id']} from {chunk['document_id']}**")
                    st.write(chunk["text"])

if prompt := st.chat_input("Ask a question about your documents"):
    if not st.session_state.document_ids:
        st.warning("Please upload at least one document first.")
    else:
        # Add user message to state
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
            
        # Call Backend
        with st.chat_message("assistant"):
            with st.spinner("Gemini is thinking..."):
                try:
                    doc_ids = [d["document_id"] for d in st.session_state.document_ids if d["status"] == "completed"]
                    if not doc_ids:
                        st.error("Documents are still processing. Please wait.")
                    else:
                        payload = {
                            "session_id": st.session_state.session_id,
                            "document_ids": doc_ids,
                            "question": prompt
                        }
                        resp = requests.post(f"{API_URL}/ask", json=payload)
                        if resp.status_code == 200:
                            data = resp.json()
                            answer = data["answer"]
                            source_chunks = data["source_chunks"]
                            tokens = data["tokens_used"]
                            
                            st.markdown(answer)
                            if source_chunks:
                                with st.expander("Source Chunks"):
                                    for chunk in source_chunks:
                                        st.write(f"**Chunk {chunk['chunk_id']} from {chunk['document_id']}**")
                                        st.write(chunk["text"])
                            
                            # Update state
                            st.session_state.messages.append({
                                "role": "assistant",
                                "content": answer,
                                "source_chunks": source_chunks
                            })
                            st.session_state.token_usage["prompt_tokens"] += tokens["prompt_tokens"]
                            st.session_state.token_usage["candidates_tokens"] += tokens["candidates_tokens"]
                            st.session_state.token_usage["total_tokens"] += tokens["total_tokens"]
                            
                            # Rerun to update sidebar stats (optional but cleaner)
                            st.rerun()
                        else:
                            st.error(f"Error from Gemini: {resp.text}")
                except Exception as e:
                    st.error(f"Failed to get answer: {e}")
