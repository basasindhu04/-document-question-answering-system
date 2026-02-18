# Gemini Document Q&A System

A powerful, containerized RAG (Retrieval-Augmented Generation) system built with **FastAPI**, **Streamlit**, and **Google Gemini 1.5 Pro**. 

This system allows users to upload PDF, DOCX, and TXT documents, process them into manageable chunks, and engage in a chat-based Q&A session. It features efficient API batching, source attribution, token usage tracking, and conversation export to PDF.

## 🚀 Key Features

- **Multi-Format Support**: Seamlessly parse `.pdf`, `.docx`, and `.txt` files.
- **Asynchronous Processing**: Non-blocking document chunking and indexing.
- **AI-Powered Q&A**: Leverages Google Gemini 1.5 Pro for accurate, context-aware answers.
- **Batched Retrieval**: Optimizes API calls by grouping relevant context chunks into a single prompt.
- **Source Attribution**: Every answer cites the specific chunks from the original documents.
- **Usage Tracking**: Monitor API costs with real-time token usage reporting.
- **PDF Export**: Save your AI conversations for future reference.
- **Dockerized**: Easy deployment with Docker Compose and health checks.

## 🛠️ Architecture

The system is decoupled into two main services:
- **API (Backend)**: Built with FastAPI. Handles file management, text extraction, chunking, and Gemini API integration.
- **UI (Frontend)**: Built with Streamlit. Provides a sleek, interactive chat interface.

## 📋 Prerequisites

- Docker and Docker Compose installed.
- A Google Cloud Platform (GCP) project with **Vertex AI API** enabled.
- [Google Gemini API Key](https://aistudio.google.com/app/apikey).

## ⚙️ Setup & Installation

1. **Clone the repository**:
   ```bash
   git clone <repository-url>
   cd <repository-directory>
   ```

2. **Configure Environment Variables**:
   Create a `.env` file in the root directory based on `.env.example`:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and add your `GEMINI_API_KEY`:
   ```env
   GEMINI_API_KEY="your_actual_api_key_here"
   API_PORT=8000
   UI_PORT=8501
   ```

3. **Run with Docker Compose**:
   ```bash
   docker-compose up --build
   ```

## 🖥️ Usage

1. Open your browser and navigate to `http://localhost:8501`.
2. Use the sidebar to **Upload Documents**.
3. Wait for the status to change to **Completed** (✅).
4. Type your question in the chat input.
5. Expand "Source Chunks" to see exactly where the information came from.
6. Click **Export Conversation to PDF** to download a transcript.

## 🧪 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check. |
| POST | `/upload` | Upload a document (multipart/form-data). |
| GET | `/documents/{id}/status` | Check processing status. |
| GET | `/documents/{id}/chunks` | Retrieve text chunks for a document. |
| POST | `/ask` | Submit a question and get a batched answer. |
| GET | `/session/{id}` | Retrieve chat history. |
| GET | `/session/{id}/export` | Export chat history as a PDF. |

## 🧩 Tech Stack

- **Backend**: Python, FastAPI, Pydantic, Uvicorn.
- **AI**: Google Generative AI SDK (Gemini 1.5 Pro).
- **Frontend**: Streamlit, Requests.
- **Document Parsing**: PyPDF, python-docx.
- **PDF Export**: FPDF2.
- **DevOps**: Docker, Docker Compose.



