"""
Shared fixtures and path setup for all tests.

Run from L1/ (uses pytest.ini_options):
    uv run pytest

Or from L1/backend/ directly:
    uv run pytest tests/ -v
"""
import sys
import os

# Add backend/ to path so all module imports resolve correctly
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from unittest.mock import MagicMock
from vector_store import SearchResults


# ---------------------------------------------------------------------------
# Reusable SearchResults fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def populated_search_results():
    """Non-empty SearchResults with realistic data."""
    return SearchResults(
        documents=[
            "Lesson 1 content: Python is a high-level programming language.",
            "Lesson 2 content: Functions allow code reuse.",
        ],
        metadata=[
            {"course_title": "Python Fundamentals", "lesson_number": 1, "chunk_index": 0},
            {"course_title": "Python Fundamentals", "lesson_number": 2, "chunk_index": 1},
        ],
        distances=[0.12, 0.25],
    )


@pytest.fixture
def empty_search_results():
    """Empty SearchResults — no matching documents."""
    return SearchResults(documents=[], metadata=[], distances=[])


@pytest.fixture
def error_search_results():
    """SearchResults carrying a ChromaDB error message."""
    return SearchResults.empty("Search error: collection has 0 elements, cannot query")


# ---------------------------------------------------------------------------
# Mock VectorStore
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_vector_store():
    """A MagicMock standing in for VectorStore."""
    return MagicMock()


# ---------------------------------------------------------------------------
# Minimal course outline data
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_course_outline():
    return {
        "title": "Python Fundamentals",
        "course_link": "https://example.com/python",
        "lessons": [
            {"lesson_number": 1, "lesson_title": "Introduction", "lesson_link": "https://example.com/python/1"},
            {"lesson_number": 2, "lesson_title": "Functions",    "lesson_link": "https://example.com/python/2"},
        ],
    }


# ---------------------------------------------------------------------------
# API test fixtures — minimal FastAPI app without static-file mount
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_rag():
    """Fresh MagicMock for RAGSystem; configure per-test via mock_rag.query.return_value etc."""
    m = MagicMock()
    m.query.return_value = ("Test answer", ["Python Fundamentals — Lesson 1"])
    m.get_course_analytics.return_value = {
        "total_courses": 2,
        "course_titles": ["Python Fundamentals", "Web Dev Basics"],
    }
    m.session_manager.create_session.return_value = "generated-session-id"
    return m


@pytest.fixture
def api_client(mock_rag):
    """
    (TestClient, mock_rag) pair.

    The TestClient wraps a minimal FastAPI app that mirrors the /api/query and
    /api/courses routes from app.py but does NOT mount static files, so it works
    in the test environment without a frontend/ directory.
    """
    import traceback
    from fastapi import FastAPI, HTTPException
    from fastapi.testclient import TestClient
    from pydantic import BaseModel
    from typing import List, Optional

    _app = FastAPI()

    class QueryRequest(BaseModel):
        query: str
        session_id: Optional[str] = None

    class QueryResponse(BaseModel):
        answer: str
        sources: List[str]
        session_id: str

    class CourseStats(BaseModel):
        total_courses: int
        course_titles: List[str]

    @_app.post("/api/query", response_model=QueryResponse)
    async def query_documents(request: QueryRequest):
        try:
            session_id = request.session_id
            if not session_id:
                session_id = mock_rag.session_manager.create_session()
            answer, sources = mock_rag.query(request.query, session_id)
            return QueryResponse(answer=answer, sources=sources, session_id=session_id)
        except Exception as e:
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=str(e))

    @_app.get("/api/courses", response_model=CourseStats)
    async def get_course_stats():
        try:
            analytics = mock_rag.get_course_analytics()
            return CourseStats(
                total_courses=analytics["total_courses"],
                course_titles=analytics["course_titles"],
            )
        except Exception as e:
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=str(e))

    return TestClient(_app), mock_rag
