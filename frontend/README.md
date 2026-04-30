# Frontend

Run `npm start` in `frontend/` and visit `http://localhost:3000`.

## What it does

- Accepts pasted text or uploaded `.txt` / `.json` files
- Sends documents to the Python backend API
- Uses regex-based extraction for emails, ISO dates, currency, and intent hints
- Shows parsed document data, extracted entities, decision output, and generated response
- Displays Pinecone semantic matches and the OpenAI summary when those backend services are configured

## Notes

- A minimal `package.json` and local Node server are included for easier `npm start` usage.
- Start the backend first with `python api_server.py` from `document_processing_system/backend`.
- The frontend talks to `http://127.0.0.1:8002/process` by default.
