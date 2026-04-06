"""
Tests for FastAPI endpoints: POST /api/query and GET /api/courses.

Uses the api_client fixture from conftest.py — a minimal FastAPI app that
mirrors the real app.py routes without mounting static files (which do not
exist in the test environment).

Each test receives (client, mock_rag) so it can both fire HTTP requests and
assert on how the RAGSystem mock was called.
"""
import pytest


# ---------------------------------------------------------------------------
# POST /api/query
# ---------------------------------------------------------------------------

class TestQueryEndpoint:

    def test_valid_query_returns_200(self, api_client):
        client, _ = api_client
        response = client.post("/api/query", json={"query": "What is Python?"})
        assert response.status_code == 200

    def test_response_schema(self, api_client):
        client, _ = api_client
        body = client.post("/api/query", json={"query": "What is Python?"}).json()
        assert "answer" in body
        assert "sources" in body
        assert "session_id" in body

    def test_answer_is_non_empty_string(self, api_client):
        client, _ = api_client
        body = client.post("/api/query", json={"query": "What is Python?"}).json()
        assert isinstance(body["answer"], str)
        assert len(body["answer"]) > 0

    def test_sources_is_list(self, api_client):
        client, _ = api_client
        body = client.post("/api/query", json={"query": "What is Python?"}).json()
        assert isinstance(body["sources"], list)

    def test_session_id_generated_when_absent(self, api_client):
        """When no session_id is supplied, one must be created and returned."""
        client, mock_rag = api_client
        body = client.post("/api/query", json={"query": "Hello?"}).json()
        mock_rag.session_manager.create_session.assert_called_once()
        assert body["session_id"] == "generated-session-id"

    def test_provided_session_id_passed_through(self, api_client):
        """When the caller supplies a session_id, create_session must NOT be called."""
        client, mock_rag = api_client
        body = client.post("/api/query", json={"query": "Hello?", "session_id": "my-session"}).json()
        mock_rag.session_manager.create_session.assert_not_called()
        assert body["session_id"] == "my-session"

    def test_query_and_session_forwarded_to_rag(self, api_client):
        client, mock_rag = api_client
        client.post("/api/query", json={"query": "Explain lesson 1", "session_id": "s1"})
        mock_rag.query.assert_called_once_with("Explain lesson 1", "s1")

    def test_missing_query_field_returns_422(self, api_client):
        client, _ = api_client
        response = client.post("/api/query", json={"session_id": "s1"})
        assert response.status_code == 422

    def test_empty_body_returns_422(self, api_client):
        client, _ = api_client
        response = client.post("/api/query", json={})
        assert response.status_code == 422

    def test_malformed_json_returns_422(self, api_client):
        client, _ = api_client
        response = client.post(
            "/api/query",
            content="not json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422

    def test_rag_exception_returns_500(self, api_client):
        client, mock_rag = api_client
        mock_rag.query.side_effect = RuntimeError("vector store unavailable")
        response = client.post("/api/query", json={"query": "What?"})
        assert response.status_code == 500

    def test_500_detail_contains_error_message(self, api_client):
        client, mock_rag = api_client
        mock_rag.query.side_effect = RuntimeError("db connection failed")
        body = client.post("/api/query", json={"query": "What?"}).json()
        assert "db connection failed" in body.get("detail", "")


# ---------------------------------------------------------------------------
# GET /api/courses
# ---------------------------------------------------------------------------

class TestCoursesEndpoint:

    def test_returns_200(self, api_client):
        client, _ = api_client
        assert client.get("/api/courses").status_code == 200

    def test_response_schema(self, api_client):
        client, _ = api_client
        body = client.get("/api/courses").json()
        assert "total_courses" in body
        assert "course_titles" in body

    def test_total_courses_is_int(self, api_client):
        client, _ = api_client
        body = client.get("/api/courses").json()
        assert isinstance(body["total_courses"], int)

    def test_course_titles_is_list(self, api_client):
        client, _ = api_client
        body = client.get("/api/courses").json()
        assert isinstance(body["course_titles"], list)

    def test_returns_data_from_rag_analytics(self, api_client):
        """total_courses and course_titles must reflect what RAGSystem.get_course_analytics returns."""
        client, _ = api_client
        body = client.get("/api/courses").json()
        assert body["total_courses"] == 2
        assert body["course_titles"] == ["Python Fundamentals", "Web Dev Basics"]

    def test_count_matches_titles_length(self, api_client):
        client, _ = api_client
        body = client.get("/api/courses").json()
        assert body["total_courses"] == len(body["course_titles"])

    def test_rag_exception_returns_500(self, api_client):
        client, mock_rag = api_client
        mock_rag.get_course_analytics.side_effect = RuntimeError("analytics error")
        assert client.get("/api/courses").status_code == 500

    def test_500_detail_contains_error_message(self, api_client):
        client, mock_rag = api_client
        mock_rag.get_course_analytics.side_effect = RuntimeError("analytics error")
        body = client.get("/api/courses").json()
        assert "analytics error" in body.get("detail", "")

    def test_get_course_analytics_called_once(self, api_client):
        client, mock_rag = api_client
        client.get("/api/courses")
        mock_rag.get_course_analytics.assert_called_once()
