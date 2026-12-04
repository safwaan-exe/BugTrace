import pytest
from pydantic import ValidationError
from backend.app.schemas import BUILTIN_CASES, RunRequest, RepositoryRequest


def test_builtin_references_cannot_select_arbitrary_host_paths():
    for case in BUILTIN_CASES:
        request = RunRequest(url="builtin://" + case, model="local", issue="Known synthetic failure")
        assert request.url == "builtin://" + case
    for source in [
        "builtin://../boundary",
        "builtin://C:/secrets",
        "builtin:///etc/passwd",
        "builtin://unknown",
    ]:
        with pytest.raises(ValidationError):
            RunRequest(url=source, model="local", issue="Known synthetic failure")
    with pytest.raises(ValidationError):
        RepositoryRequest(url="builtin://boundary")


def test_run_defaults_follow_validated_engine_settings():
    from backend.app.config import settings

    request = RunRequest(url="builtin://boundary", model="local", issue="Known synthetic failure")
    assert (request.context, request.max_tokens, request.timeout, request.attempts) == (
        settings.context,
        settings.max_tokens,
        settings.timeout,
        settings.attempts,
    )
