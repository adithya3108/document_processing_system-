# Document Processing System

This project is now organized into two application layers:

- `backend/`: Python document processing pipeline with optional Pinecone/OpenAI enrichment
- `frontend/`: browser UI for text and file-based document analysis

## Backend

From `document_processing_system/backend`:

```powershell
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python document_logging_demo.py
python api_server.py
```

The backend contains:

- `document_processing_system/`: the core package
- `tests/`: unit tests
- `logs/`: generated log files
- `api_server.py`: FastAPI endpoint used by the browser frontend

Optional AI/vector configuration:

- `OPENAI_API_KEY` for embeddings and summaries
- `PINECONE_API_KEY` for semantic retrieval
- `DOCUMENT_DATA_PATH` for policy/document seed data
- `PORT` to change the backend port

If Pinecone and OpenAI are configured, the API will upsert and retrieve semantic matches in Pinecone and return an OpenAI-generated summary.

## Frontend

From `document_processing_system/frontend`:

```powershell
npm install
npm start
```

Then open `http://localhost:3000`.

The frontend sends documents to the backend API at `http://127.0.0.1:8002/process` by default.
