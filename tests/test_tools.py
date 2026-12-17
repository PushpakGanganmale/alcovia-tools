import app.tools as tools


def test_faq_search_prefers_question_match(monkeypatch):
    monkeypatch.setattr(tools, "DATA", {
        "faqs": [
            {
                "faq_id": "F004",
                "question": "How long is a mentor session?",
                "answer": "A one-on-one mentor session is 45 minutes.",
                "updated_at": "2026-02-11",
                "audience": "all"
            },
            {
                "faq_id": "F001",
                "question": "What is the Alcovia programme?",
                "answer": "A year-long programme with mentor sessions.",
                "updated_at": "2026-01-05",
                "audience": "all"
            }
        ]
    })

    result = tools.search_faqs(
        "ST004",
        "teen",
        {"query": "how long is a mentor session"}
    )

    assert result["results"]
    assert result["results"][0]["faq_id"] == "F004"
    assert all(
        item["faq_id"] != "F001"
        for item in result["results"]
    )


def test_empty_faq_query_rejected():
    try:
        tools.search_faqs("ST004", "teen", {"query": "   "})
        assert False, "Expected ToolError"
    except tools.ToolError as error:
        assert error.code == "invalid_request"
