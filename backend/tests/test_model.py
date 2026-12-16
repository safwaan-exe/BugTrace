import json

import httpx
import pytest
from backend.app import model
from backend.app.repository import EngineError
from backend.app.schemas import RunRequest


def test_separate_validated_diagnosis_and_local_only_requests(monkeypatch):
    monkeypatch.setattr(model, "models", lambda: {"available": True, "models": ["mock"]})
    evidence = [{"path": "logic.py", "start": 1, "end": 2, "source": "def f():\n    return 1"}]
    hypothesis = {
        "title": "Wrong value",
        "explanation": "Contract needs two",
        "evidence": [{"path": "logic.py", "start": 1, "end": 2}],
        "missing_evidence": "Additional inputs",
        "alternatives": [],
        "verification_test": "test_f",
    }
    calls = []

    def fake_post(url, **kwargs):
        assert url == "http://127.0.0.1:11434/api/chat"
        assert kwargs["trust_env"] is False
        payload = kwargs["json"]
        calls.append(payload)
        document = {"hypotheses": [hypothesis]}
        if payload["format"]["title"] == "Proposal":
            document["edits"] = [
                {"path": "logic.py", "start": 1, "end": 2, "old": "return 1", "new": "return 2"}
            ]
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "message": {"content": __import__("json").dumps(document)},
                "prompt_eval_count": 10,
                "eval_count": 20,
            },
        )

    monkeypatch.setattr(model.httpx, "post", fake_post)
    request = RunRequest(url="https://github.com/a/b", issue="f returns incorrect value", model="mock")
    result, usage = model.generate(request, evidence)
    assert len(calls) == len(usage["calls"]) == 2
    assert result.edits[0].new == "return 2"
    assert "Validated diagnosis artifact" in calls[1]["messages"][-1]["content"]
    assert all(call["evidence_spans"] == [hypothesis["evidence"][0]] for call in usage["calls"])


def test_large_class_does_not_crowd_out_retrieved_methods(monkeypatch):
    monkeypatch.setattr(model, "models", lambda: {"available": True, "models": ["mock"]})
    source = ["class NumericRange:", *["    # class documentation " * 3] * 100]
    source += ["    def __hash__(self):", "        return hash(self.start)"]
    source += ["    def __eq__(self, other):", "        return self.start == other.start"]
    chunks = [
        {"path": "range.py", "start": 1, "end": 105, "symbol": "NumericRange", "source": "\n".join(source)},
        {
            "path": "range.py",
            "start": 102,
            "end": 103,
            "symbol": "__hash__",
            "source": "\n".join(source[101:103]),
        },
        {
            "path": "range.py",
            "start": 104,
            "end": 105,
            "symbol": "__eq__",
            "source": "\n".join(source[103:105]),
        },
    ]
    expected = [{"path": "range.py", "start": start, "end": start + 1} for start in (102, 104)]

    def post(url, **kwargs):
        payload = kwargs["json"]
        prompt = json.loads(payload["messages"][1]["content"])
        assert prompt["allowed_citations"][:2] == expected
        for chunk in prompt["evidence"]:
            assert chunk["source"] == "\n".join(source[chunk["start"] - 1 : chunk["end"]])
        document = {
            "hypotheses": [
                {
                    "title": "Range methods",
                    "explanation": "Both methods need review",
                    "evidence": expected,
                    "missing_evidence": "",
                    "alternatives": [],
                    "verification_test": "test_range",
                }
            ]
        }
        if payload["format"]["title"] == "Proposal":
            document["edits"] = [{**expected[0], "old": "return hash(self.start)", "new": "return 1"}]
        return httpx.Response(
            200, request=httpx.Request("POST", url), json={"message": {"content": json.dumps(document)}}
        )

    monkeypatch.setattr(model.httpx, "post", post)
    request = RunRequest(
        url="https://github.com/a/b", issue="Range hashing and equality overflow", model="mock"
    )
    _, usage = model.generate(request, chunks, failure={"log": "OverflowError"})
    assert len(usage["calls"]) == 2
    assert all(call["evidence_spans"][:2] == expected for call in usage["calls"])


def test_context_limit_fails_before_generation(monkeypatch):
    monkeypatch.setattr(model, "models", lambda: {"available": True, "models": ["mock"]})
    monkeypatch.setattr(
        model.httpx, "post", lambda *a, **k: pytest.fail("Context overflow must not generate")
    )
    request = RunRequest(url="https://github.com/a/b", issue="a" * 20000, model="mock", context=1024)
    with pytest.raises(EngineError, match="context budget"):
        model.generate(request, [])


def test_invalid_schema_keeps_real_provider_usage(monkeypatch):
    monkeypatch.setattr(model, "models", lambda: {"available": True, "models": ["mock"]})

    def fake_post(url, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"message": {"content": "{}"}, "prompt_eval_count": 7, "eval_count": 2},
        )

    monkeypatch.setattr(model.httpx, "post", fake_post)
    request = RunRequest(
        url="builtin://boundary", issue="The endpoint is missing", model="mock", strategy="retrieval"
    )
    with pytest.raises(EngineError) as error:
        model.generate(
            request, [{"path": "logic.py", "start": 1, "end": 2, "source": "def f():\n    return 1"}]
        )
    assert error.value.category == "MODEL_OUTPUT_INVALID"
    assert len(error.value.model_calls) == 2
    assert error.value.model_calls[0]["input_tokens"] == 7
    assert error.value.model_calls[0]["output_tokens"] == 2


@pytest.mark.parametrize("reason", ["length", "stop"])
@pytest.mark.parametrize("large_feedback", [False, True])
def test_structured_correction_is_bounded_and_keeps_usage(monkeypatch, reason, large_feedback):
    import json

    monkeypatch.setattr(model, "models", lambda: {"available": True, "models": ["mock"]})
    payloads = []
    document = {
        "hypotheses": [
            {
                "title": "Wrong value",
                "explanation": "Expected two",
                "evidence": [{"path": "logic.py", "start": 1, "end": 2}],
                "missing_evidence": "Other inputs",
                "alternatives": [],
                "verification_test": "test_f",
            }
        ],
        "edits": [{"path": "logic.py", "start": 1, "end": 2, "old": "return 1", "new": "return 2"}],
    }

    def post(url, **kwargs):
        payloads.append(kwargs["json"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "message": {"content": "{" if len(payloads) == 1 else json.dumps(document)},
                "done_reason": reason if len(payloads) == 1 else "stop",
                "prompt_eval_count": 10,
                "eval_count": 20,
            },
        )

    monkeypatch.setattr(model.httpx, "post", post)
    request = RunRequest(
        url="builtin://boundary", issue="Return two rather than one", model="mock", strategy="retrieval"
    )
    result, usage = model.generate(
        request,
        [{"path": "logic.py", "start": 1, "end": 2, "source": "def f():\n    return 1"}],
        feedback=json.dumps(
            {
                "error": "Candidate failed",
                "previous_diff": "x" * 5000,
                "failure": {"assertions": ["assert 3 == 2"]},
            }
        )
        if large_feedback
        else "",
        failure={"log": "assert 1 == 2"},
    )
    assert result.edits[0].new == "return 2"
    assert len(usage["calls"]) == 2
    assert usage["calls"][0]["validation_error"]
    if large_feedback:
        prompt = json.loads(payloads[0]["messages"][1]["content"])
        assert prompt["previous_attempt"]["assertions"] == ["assert 3 == 2"]
        assert "previous_diff" not in prompt["previous_attempt"]
    else:
        assert "assert 1 == 2" in payloads[0]["messages"][1]["content"]
    assert payloads[1]["options"]["num_predict"] == (2048 if reason == "length" else 1024)
    assert payloads[1]["options"]["num_ctx"] <= 32768


def test_cloud_models_are_not_exposed_for_local_inference(monkeypatch):
    def fake_get(url, **kwargs):
        assert kwargs["trust_env"] is False
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={
                "models": [
                    {"name": "local:3b"},
                    {"name": "remote:cloud"},
                    {"name": "alias:latest", "remote_host": "https://example.com"},
                ]
            },
        )

    monkeypatch.setattr(model.httpx, "get", fake_get)
    assert model.models()["models"] == ["local:3b"]
