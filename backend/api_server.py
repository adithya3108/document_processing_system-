from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover
    OpenAI = None

try:
    from pinecone.grpc import PineconeGRPC as Pinecone
    from pinecone import ServerlessSpec
except ImportError:  # pragma: no cover
    Pinecone = None
    ServerlessSpec = None

from document_processing_system.components.analyzers import (
    HeuristicSummaryAnalyzer,
    KeywordEntityAnalyzer,
)
from document_processing_system.components.decision_engines import RuleBasedDecisionEngine
from document_processing_system.components.parsers import JSONDocumentParser, PlainTextParser
from document_processing_system.components.response_generators import TemplateResponseGenerator
from document_processing_system.logging_utils import get_logger
from document_processing_system.models import ParsedDocument, RawInput


BASE_DIR = Path(__file__).resolve().parent
if load_dotenv is not None:
    load_dotenv(BASE_DIR / ".env")

logger = get_logger("document_processing_system.api_server", log_to_file=True)

DATA_PATH = Path(os.getenv("DOCUMENT_DATA_PATH", BASE_DIR / "data" / "policies.json"))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
OPENAI_EMBEDDING_MODEL = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small").strip()
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY", "").strip()
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME", "document-processing-lab").strip()
PINECONE_NAMESPACE = os.getenv("PINECONE_NAMESPACE", "documents").strip()
PINECONE_CLOUD = os.getenv("PINECONE_CLOUD", "aws").strip()
PINECONE_REGION = os.getenv("PINECONE_REGION", "us-east-1").strip()
PINECONE_ENABLED = bool(PINECONE_API_KEY and OPENAI_API_KEY and Pinecone and ServerlessSpec)

OPENAI_CLIENT = OpenAI(api_key=OPENAI_API_KEY) if OpenAI and OPENAI_API_KEY else None
PINECONE_CLIENT = Pinecone(api_key=PINECONE_API_KEY) if Pinecone and PINECONE_API_KEY else None
PINECONE_INDEX = None


class SemanticMatch(BaseModel):
    id: str
    score: float
    text: str
    source_type: str | None = None
    file_name: str | None = None
    intent: str | None = None


class ProcessRequest(BaseModel):
    mode: Literal["text", "file"]
    analyzer_strategy: Literal["keyword_entity", "heuristic_summary"] = "keyword_entity"
    search_keyword: str | None = None
    text: str | None = None
    json_payload: dict[str, Any] | None = None
    file_type: Literal["txt", "json"] | None = None
    file_name: str | None = None


class ProcessResponse(BaseModel):
    parsed_document: dict[str, Any]
    analysis: dict[str, Any]
    decision: dict[str, Any]
    response: str
    cache_hit: bool = False
    keyword_matches: list[dict[str, Any]] = Field(default_factory=list)
    semantic_matches: list[SemanticMatch] = Field(default_factory=list)
    ai_summary: str | None = None
    vector_store: str = "local"


app = FastAPI(title="Document Processing API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def load_policy_docs() -> list[dict[str, str]]:
    if DATA_PATH.exists():
        payload = json.loads(DATA_PATH.read_text(encoding="utf-8"))
        return [{"title": str(item["title"]), "content": str(item["content"])} for item in payload]

    return [
        {
            "title": "Invoice",
            "content": "Invoice documents usually contain payment amounts, due dates, and billing contact information.",
        },
        {
            "title": "Support",
            "content": "Support requests often mention errors, failed actions, troubleshooting, and contact details.",
        },
        {
            "title": "Schedule",
            "content": "Scheduling documents often mention meetings, appointments, and calendar dates.",
        },
    ]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


POLICY_DOCS = load_policy_docs()
TOKENIZED_CORPUS = [tokenize(f"{doc['title']} {doc['content']}") for doc in POLICY_DOCS]


def _text_fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _metadata_value(value: Any) -> str | int | float | bool | list[str]:
    if value is None:
        return ""
    if isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return value
    return str(value)


def _force_split(text: str, chunk_size: int) -> list[str]:
    return [text[start : start + chunk_size].strip() for start in range(0, len(text), chunk_size) if text[start : start + chunk_size].strip()]


def _recursive_break_text(
    text: str,
    separators: list[str],
    chunk_size: int,
) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size or not separators:
        return [cleaned]

    for index, separator in enumerate(separators):
        if not separator:
            continue
        if separator not in cleaned:
            continue

        parts = [part.strip() for part in cleaned.split(separator) if part.strip()]
        if len(parts) == 1:
            continue

        next_separators = separators[index + 1 :]
        pieces: list[str] = []
        for part in parts:
            if len(part) <= chunk_size:
                pieces.append(part)
            else:
                pieces.extend(_recursive_break_text(part, next_separators, chunk_size))
        return pieces

    return _force_split(cleaned, chunk_size)


def _chunk_text(text: str, chunk_size: int = 1200, overlap: int = 160) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []

    base_segments = _recursive_break_text(
        cleaned,
        separators=["\n\n", "\n", ". ", "? ", "! ", "; ", ", ", " "],
        chunk_size=chunk_size,
    )

    if not base_segments:
        return []

    chunks: list[str] = []
    current = ""

    for segment in base_segments:
        if not current:
            current = segment
            continue

        candidate = f"{current}\n{segment}".strip()
        if len(candidate) <= chunk_size:
            current = candidate
            continue

        chunks.append(current)
        overlap_text = current[-overlap:].strip() if overlap > 0 else ""
        current = f"{overlap_text}\n{segment}".strip() if overlap_text else segment

    if current:
        chunks.append(current)

    return [chunk for chunk in chunks if chunk.strip()]


def _find_keyword_matches(text: str, keyword: str, limit: int = 8) -> list[dict[str, Any]]:
    needle = keyword.strip()
    if not needle:
        return []

    lower_text = text.lower()
    lower_needle = needle.lower()
    matches: list[dict[str, Any]] = []
    start = 0

    while len(matches) < limit:
        index = lower_text.find(lower_needle, start)
        if index == -1:
            break

        snippet_start = max(index - 80, 0)
        snippet_end = min(index + len(needle) + 120, len(text))
        snippet = text[snippet_start:snippet_end].strip()
        matches.append(
            {
                "keyword": needle,
                "start": index,
                "end": index + len(needle),
                "snippet": snippet,
            }
        )
        start = index + len(needle)

    return matches


def _pinecone_ready() -> bool:
    return bool(PINECONE_ENABLED and PINECONE_CLIENT and ServerlessSpec)


def _openai_ready() -> bool:
    return OPENAI_CLIENT is not None


def _ensure_pinecone_index():
    global PINECONE_INDEX
    if PINECONE_INDEX is not None:
        return PINECONE_INDEX
    if not _pinecone_ready():
        return None

    assert PINECONE_CLIENT is not None
    if not PINECONE_CLIENT.has_index(PINECONE_INDEX_NAME):
        print(
            f"Creating Pinecone index '{PINECONE_INDEX_NAME}' for semantic document search.",
            flush=True,
        )
        PINECONE_CLIENT.create_index(
            name=PINECONE_INDEX_NAME,
            vector_type="dense",
            dimension=1536,
            metric="cosine",
            spec=ServerlessSpec(cloud=PINECONE_CLOUD, region=PINECONE_REGION),
            deletion_protection="disabled",
        )

    PINECONE_INDEX = PINECONE_CLIENT.Index(PINECONE_INDEX_NAME)
    return PINECONE_INDEX


def _embed_text(text: str) -> list[float]:
    if not _openai_ready():
        raise RuntimeError("OPENAI_API_KEY is required for semantic embeddings.")

    assert OPENAI_CLIENT is not None
    response = OPENAI_CLIENT.embeddings.create(
        model=OPENAI_EMBEDDING_MODEL,
        input=text,
    )
    return response.data[0].embedding


def _query_pinecone(text: str, top_k: int = 3) -> list[SemanticMatch]:
    index = _ensure_pinecone_index()
    if index is None:
        return []
    if not text.strip():
        return []

    vector = _embed_text(text[:6000])
    result = index.query(
        namespace=PINECONE_NAMESPACE,
        vector=vector,
        top_k=top_k,
        include_metadata=True,
    )

    raw_matches = getattr(result, "matches", None) or result.get("matches", [])
    matches: list[SemanticMatch] = []
    for match in raw_matches:
        metadata = getattr(match, "metadata", None) or match.get("metadata", {}) or {}
        matches.append(
            SemanticMatch(
                id=str(getattr(match, "id", None) or match.get("id", "")),
                score=float(getattr(match, "score", None) or match.get("score", 0.0)),
                text=str(metadata.get("text", "")),
                source_type=metadata.get("source_type"),
                file_name=metadata.get("file_name"),
                intent=metadata.get("intent"),
            )
        )
    return matches


def _upsert_pinecone(document: ParsedDocument, decision_intent: str, source_name: str | None = None) -> int:
    index = _ensure_pinecone_index()
    if index is None:
        return 0

    chunks = _chunk_text(document.text)
    if not chunks:
        return 0

    vectors = []
    doc_id = _text_fingerprint(document.text)
    metadata_base = {
        "source_type": _metadata_value(document.metadata.get("source_type", "text")),
        "file_name": _metadata_value(source_name or document.metadata.get("file_name") or ""),
        "intent": _metadata_value(decision_intent),
    }

    for chunk_index, chunk in enumerate(chunks):
        chunk_id = f"{doc_id}-{chunk_index}"
        vectors.append(
            {
                "id": chunk_id,
                "values": _embed_text(chunk[:6000]),
                "metadata": {
                    **metadata_base,
                    "text": chunk[:1200],
                    "chunk_index": chunk_index,
                },
            }
        )

    index.upsert(vectors=vectors, namespace=PINECONE_NAMESPACE)
    return len(vectors)


def _generate_openai_summary(
    document: ParsedDocument,
    analysis: Any,
    decision: Any,
    semantic_matches: list[SemanticMatch],
) -> str | None:
    if not _openai_ready():
        return None

    assert OPENAI_CLIENT is not None
    matches_text = "\n\n".join(
        f"{match.file_name or match.source_type or 'document'} | score={match.score:.3f}\n{match.text}"
        for match in semantic_matches
    )
    prompt = (
        "Summarize the document processing result in 2-4 sentences.\n"
        "Mention the likely intent, key entities, and what the user should do next.\n\n"
        f"Document:\n{document.text[:5000]}\n\n"
        f"Decision:\nintent={decision.intent}\nconfidence={decision.confidence}\nrationale={decision.rationale}\n\n"
        f"Entities:\n{json.dumps(analysis.entities, ensure_ascii=False)}\n\n"
        f"Signals:\n{json.dumps(analysis.signals, ensure_ascii=False)}\n\n"
        f"Similar documents:\n{matches_text or 'No similar documents found.'}"
    )

    response = OPENAI_CLIENT.responses.create(
        model=OPENAI_MODEL,
        instructions="You are a concise document processing assistant.",
        input=prompt,
    )
    return (getattr(response, "output_text", "") or "").strip() or None


def _serialize_match(match: SemanticMatch) -> dict[str, Any]:
    return {
        "id": match.id,
        "score": match.score,
        "text": match.text,
        "source_type": match.source_type,
        "file_name": match.file_name,
        "intent": match.intent,
    }


def _build_pipeline():
    return {
        "text_parser": PlainTextParser(),
        "json_parser": JSONDocumentParser(),
        "keyword_analyzer": KeywordEntityAnalyzer(),
        "summary_analyzer": HeuristicSummaryAnalyzer(),
        "decision_engine": RuleBasedDecisionEngine(),
        "response_generator": TemplateResponseGenerator(),
    }


PIPELINE = _build_pipeline()


def _parse_document(payload: ProcessRequest) -> ParsedDocument:
    if payload.mode == "text":
        text = (payload.text or "").strip()
        return PIPELINE["text_parser"].parse(RawInput(payload=text, source_type="text"))

    if payload.file_type == "json":
        if payload.json_payload is None:
            raise HTTPException(status_code=400, detail="json_payload is required for JSON files.")
        return PIPELINE["json_parser"].parse(RawInput(payload=payload.json_payload, source_type="json"))

    text = (payload.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text is required for TXT files.")
    return PIPELINE["text_parser"].parse(RawInput(payload=text, source_type="txt"))


def _run_pipeline(payload: ProcessRequest) -> ProcessResponse:
    print(
        f"API request received mode={payload.mode} analyzer={payload.analyzer_strategy} file_type={payload.file_type} file_name={payload.file_name}",
        flush=True,
    )
    logger.info(
        "Processing document mode=%s analyzer=%s file_type=%s file_name=%s",
        payload.mode,
        payload.analyzer_strategy,
        payload.file_type,
        payload.file_name,
    )

    document = _parse_document(payload)
    analyzer = (
        PIPELINE["summary_analyzer"]
        if payload.analyzer_strategy == "heuristic_summary"
        else PIPELINE["keyword_analyzer"]
    )
    decision_engine = PIPELINE["decision_engine"]
    response_generator = PIPELINE["response_generator"]

    analysis = analyzer.analyze(document)
    decision = decision_engine.decide(analysis, document)
    response = response_generator.generate(decision, analysis, document)
    keyword_matches = _find_keyword_matches(document.text, payload.search_keyword or "")

    semantic_matches = []
    vector_store = "local"
    if _pinecone_ready() and document.text.strip():
        try:
            semantic_matches = _query_pinecone(document.text, top_k=3)
            upserted = _upsert_pinecone(document, decision.intent, payload.file_name)
            vector_store = "pinecone"
            print(
                f"Pinecone semantic search complete. matches={len(semantic_matches)} upserted_chunks={upserted}",
                flush=True,
            )
            logger.info(
                "Pinecone semantic search complete. matches=%s upserted_chunks=%s",
                len(semantic_matches),
                upserted,
            )
        except Exception as exc:
            print(f"Pinecone integration failed: {exc}", flush=True)
            logger.exception("Pinecone integration failed.")

    ai_summary = None
    if _openai_ready():
        try:
            ai_summary = _generate_openai_summary(document, analysis, decision, semantic_matches)
            if ai_summary:
                print(f"OpenAI summary preview: {ai_summary[:300]}", flush=True)
        except Exception as exc:
            print(f"OpenAI summary failed: {exc}", flush=True)
            logger.exception("OpenAI summary failed.")

    print(f"Completed request intent={decision.intent} confidence={decision.confidence}", flush=True)
    logger.info("Completed request intent=%s confidence=%s", decision.intent, decision.confidence)

    return ProcessResponse(
        parsed_document={"text": document.text, "metadata": document.metadata},
        analysis={"entities": analysis.entities, "signals": analysis.signals},
        decision={
            "intent": decision.intent,
            "confidence": decision.confidence,
            "rationale": decision.rationale,
        },
        response=response,
        cache_hit=False,
        keyword_matches=keyword_matches,
        semantic_matches=[SemanticMatch(**_serialize_match(match)) for match in semantic_matches],
        ai_summary=ai_summary,
        vector_store=vector_store,
    )


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "openai_enabled": _openai_ready(),
        "pinecone_enabled": _pinecone_ready(),
        "vector_store": "pinecone" if _pinecone_ready() else "local",
    }


@app.post("/process", response_model=ProcessResponse)
def process(payload: ProcessRequest) -> ProcessResponse:
    try:
        return _run_pipeline(payload)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected error while processing document.")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    default_port = int(os.getenv("PORT", "8002"))
    print(f"Starting document processing API at http://127.0.0.1:{default_port}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=default_port, reload=False)
