"""
Shared fixtures and path setup for all tests.
Run from L1/backend/: uv run pytest tests/ -v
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
