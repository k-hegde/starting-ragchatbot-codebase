"""
Tests for CourseSearchTool.execute()

Covers:
- Correct forwarding of query/course_name/lesson_number to VectorStore.search()
- Formatting of successful results (course context header, source links)
- Error propagation when VectorStore returns a SearchResults.error
- Graceful handling of empty results
- Source tracking via last_sources
"""
import pytest
from unittest.mock import MagicMock, patch
from search_tools import CourseSearchTool
from vector_store import SearchResults


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_tool(mock_store):
    """Convenience: return a CourseSearchTool wired to mock_store."""
    return CourseSearchTool(mock_store)


# ---------------------------------------------------------------------------
# 1. Happy-path: results are returned and formatted
# ---------------------------------------------------------------------------

class TestExecuteWithResults:

    def test_returns_string(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="What is Python?")

        assert isinstance(result, str), "execute() must return a string"
        assert len(result) > 0, "Result must not be empty"

    def test_result_contains_course_title(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="What is Python?")

        assert "Python Fundamentals" in result

    def test_result_contains_lesson_numbers(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="What is Python?")

        assert "Lesson 1" in result
        assert "Lesson 2" in result

    def test_result_contains_document_text(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="What is Python?")

        assert "Python is a high-level programming language" in result

    def test_sources_populated_after_execute(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        tool.execute(query="What is Python?")

        assert len(tool.last_sources) == 2, (
            f"Expected 2 sources, got {len(tool.last_sources)}: {tool.last_sources}"
        )

    def test_sources_contain_anchor_when_lesson_link_exists(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = "https://example.com/lesson/1"
        tool = make_tool(mock_vector_store)

        tool.execute(query="What is Python?")

        assert any("<a href=" in s for s in tool.last_sources), (
            "Sources should include an <a> tag when lesson link is available"
        )


# ---------------------------------------------------------------------------
# 2. Parameter forwarding
# ---------------------------------------------------------------------------

class TestParameterForwarding:

    def test_query_is_forwarded(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        tool.execute(query="specific topic")

        mock_vector_store.search.assert_called_once()
        call_kwargs = mock_vector_store.search.call_args
        assert call_kwargs.kwargs.get("query") == "specific topic" or call_kwargs.args[0] == "specific topic"

    def test_course_name_filter_forwarded(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        tool.execute(query="functions", course_name="Python Fundamentals")

        call_kwargs = mock_vector_store.search.call_args
        kwargs = call_kwargs.kwargs if call_kwargs.kwargs else {}
        args = call_kwargs.args if call_kwargs.args else ()
        # course_name can be positional or keyword
        forwarded_course = kwargs.get("course_name") or (args[1] if len(args) > 1 else None)
        assert forwarded_course == "Python Fundamentals", (
            f"course_name not forwarded to VectorStore.search(). Got: {call_kwargs}"
        )

    def test_lesson_number_filter_forwarded(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        tool.execute(query="functions", lesson_number=2)

        call_kwargs = mock_vector_store.search.call_args
        kwargs = call_kwargs.kwargs if call_kwargs.kwargs else {}
        args = call_kwargs.args if call_kwargs.args else ()
        forwarded_lesson = kwargs.get("lesson_number") or (args[2] if len(args) > 2 else None)
        assert forwarded_lesson == 2, (
            f"lesson_number not forwarded to VectorStore.search(). Got: {call_kwargs}"
        )

    def test_no_filters_passes_none(self, mock_vector_store, populated_search_results):
        mock_vector_store.search.return_value = populated_search_results
        mock_vector_store.get_lesson_link.return_value = None
        tool = make_tool(mock_vector_store)

        tool.execute(query="general question")

        call_kwargs = mock_vector_store.search.call_args
        kwargs = call_kwargs.kwargs
        assert kwargs.get("course_name") is None
        assert kwargs.get("lesson_number") is None


# ---------------------------------------------------------------------------
# 3. Error handling
# ---------------------------------------------------------------------------

class TestErrorHandling:

    def test_search_error_returned_as_string(self, mock_vector_store, error_search_results):
        mock_vector_store.search.return_value = error_search_results
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="anything")

        assert isinstance(result, str)
        assert "Search error" in result, (
            f"Expected error message to be returned to Claude, got: {result!r}"
        )

    def test_empty_results_returns_informative_message(self, mock_vector_store, empty_search_results):
        mock_vector_store.search.return_value = empty_search_results
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="topic not in any course")

        assert isinstance(result, str)
        assert "No relevant content found" in result, (
            f"Expected 'No relevant content found' message, got: {result!r}"
        )

    def test_empty_results_with_course_filter_mentions_course(self, mock_vector_store, empty_search_results):
        mock_vector_store.search.return_value = empty_search_results
        tool = make_tool(mock_vector_store)

        result = tool.execute(query="something", course_name="Nonexistent Course")

        assert "Nonexistent Course" in result, (
            f"Empty result message should mention the course filter. Got: {result!r}"
        )

    def test_sources_empty_after_error(self, mock_vector_store, error_search_results):
        mock_vector_store.search.return_value = error_search_results
        tool = make_tool(mock_vector_store)

        tool.execute(query="anything")

        # last_sources should be empty (no results were formatted)
        assert tool.last_sources == [], (
            f"last_sources should be empty after an error result, got: {tool.last_sources}"
        )


# ---------------------------------------------------------------------------
# 4. Integration test against real ChromaDB
# ---------------------------------------------------------------------------

class TestVectorStoreIntegration:
    """
    Uses the real ChromaDB on disk (backend/chroma_db/).
    Requires the server to have been started at least once to index course docs.
    Skipped if the database is empty.
    """

    @pytest.fixture
    def real_vector_store(self):
        import os
        from vector_store import VectorStore
        chroma_path = os.path.join(os.path.dirname(__file__), "..", "chroma_db")
        if not os.path.exists(chroma_path):
            pytest.skip("chroma_db/ directory not found — start the server first to index docs")
        vs = VectorStore(chroma_path=chroma_path, embedding_model="all-MiniLM-L6-v2", max_results=5)
        if vs.get_course_count() == 0:
            pytest.skip("Vector store is empty — start the server first to index docs")
        return vs

    def test_search_returns_results_for_generic_query(self, real_vector_store):
        """Basic search with no filters — confirms ChromaDB query() works at all."""
        results = real_vector_store.search(query="introduction overview")
        assert not results.is_empty(), (
            f"Expected search results but got empty. Error: {results.error!r}\n"
            "POSSIBLE CAUSE: ChromaDB 1.0.x filter/query API incompatibility."
        )

    def test_search_with_course_name_filter(self, real_vector_store):
        """Filtered search — confirms the where-clause format is accepted by ChromaDB 1.0.x."""
        course_titles = real_vector_store.get_existing_course_titles()
        first_course = course_titles[0]
        results = real_vector_store.search(query="lesson content", course_name=first_course)
        # May be empty if the query doesn't match, but should NOT be an error
        assert results.error is None, (
            f"Filtered search raised a ChromaDB error: {results.error!r}\n"
            "POSSIBLE CAUSE: ChromaDB 1.0.x requires {{field: {{$eq: value}}}} filter format, "
            f"but _build_filter returns {{field: value}}."
        )

    def test_course_search_tool_execute_with_real_store(self, real_vector_store):
        """End-to-end: CourseSearchTool.execute() with real ChromaDB."""
        tool = CourseSearchTool(real_vector_store)
        result = tool.execute(query="What is covered in the introduction?")
        assert isinstance(result, str)
        assert len(result) > 0, f"Got empty result: {result!r}"
        # Should not be an error string
        assert "Search error" not in result, (
            f"Tool returned a search error: {result!r}"
        )
