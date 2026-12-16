import re
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .config import settings

BUILTIN_CASES = frozenset(
    {"boundary", "off-by-one", "aggregation", "null-handling", "validation", "wrong-call", "regression-trap"}
)


def run_source(value: str) -> str:
    if value.startswith("builtin://") and value.removeprefix("builtin://") in BUILTIN_CASES:
        return value
    return repository_url(value)


class Category(str, Enum):
    REPOSITORY_ACCESS_FAILURE = "REPOSITORY_ACCESS_FAILURE"
    REPOSITORY_UNSUPPORTED = "REPOSITORY_UNSUPPORTED"
    INDEXING_FAILURE = "INDEXING_FAILURE"
    RETRIEVAL_MISS = "RETRIEVAL_MISS"
    LOCALIZATION_ERROR = "LOCALIZATION_ERROR"
    DIAGNOSIS_ERROR = "DIAGNOSIS_ERROR"
    PATCH_GENERATION_ERROR = "PATCH_GENERATION_ERROR"
    PATCH_VALIDATION_ERROR = "PATCH_VALIDATION_ERROR"
    TEST_REPRODUCTION_FAILURE = "TEST_REPRODUCTION_FAILURE"
    TEST_EXECUTION_FAILURE = "TEST_EXECUTION_FAILURE"
    REGRESSION_FAILURE = "REGRESSION_FAILURE"
    MODEL_TIMEOUT = "MODEL_TIMEOUT"
    MODEL_OUTPUT_INVALID = "MODEL_OUTPUT_INVALID"
    RESOURCE_LIMIT_EXCEEDED = "RESOURCE_LIMIT_EXCEEDED"
    RETRY_BUDGET_EXHAUSTED = "RETRY_BUDGET_EXHAUSTED"
    VERIFIED_FIX = "VERIFIED_FIX"
    INCONCLUSIVE = "INCONCLUSIVE"


def repository_url(value: str) -> str:
    if not re.fullmatch(
        r"https://github\.com/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}/[A-Za-z0-9][A-Za-z0-9_.-]{0,99}(?:\.git)?/?",
        value,
    ):
        raise ValueError("Use a public https://github.com/owner/repository URL")
    return value.rstrip("/").removesuffix(".git")


class RepositoryRequest(BaseModel):
    url: str
    ref: str = Field(default="HEAD", max_length=150)

    _url = field_validator("url")(repository_url)

    @field_validator("ref")
    @classmethod
    def safe_ref(cls, value):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/\-]*", value) or ".." in value:
            raise ValueError("Invalid Git reference")
        return value


class RunRequest(RepositoryRequest):
    _url = field_validator("url")(run_source)
    issue: str = Field(min_length=10, max_length=20000)
    stack_trace: str = Field(default="", max_length=20000)
    test_command: str = "python -m pytest tests"
    regression_command: str = "python -m pytest tests"
    model: str = Field(min_length=1, max_length=150)
    strategy: str = Field(default="full", pattern="^(minimal|retrieval|diagnosis|full)$")
    attempts: int = Field(default=settings.attempts, ge=1, le=3)
    context: int = Field(default=settings.context, ge=1024, le=32768)
    max_tokens: int = Field(default=settings.max_tokens, ge=128, le=8192)
    timeout: int = Field(default=settings.timeout, ge=5, le=600)


class Evidence(BaseModel):
    path: str
    start: int = Field(ge=1)
    end: int = Field(ge=1)


class Hypothesis(BaseModel):
    title: str = Field(max_length=200)
    explanation: str = Field(max_length=4000)
    evidence: list[Evidence] = Field(min_length=1, max_length=10)
    missing_evidence: str
    alternatives: list[str] = Field(max_length=5)
    verification_test: str


class Edit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    old: str = Field(min_length=1, max_length=20000)
    new: str = Field(max_length=20000)


class ScopedEdit(Edit):
    start: int = Field(ge=1, description="First line of the edit span within supplied evidence, inclusive")
    end: int = Field(ge=1, description="Last line of the edit span within supplied evidence, inclusive")


class Proposal(BaseModel):
    hypotheses: list[Hypothesis] = Field(min_length=1, max_length=5)
    edits: list[ScopedEdit] = Field(min_length=1, max_length=5)


class RecordedProposal(BaseModel):
    hypotheses: list[Hypothesis] = Field(min_length=1, max_length=5)
    edits: list[ScopedEdit | Edit] = Field(min_length=1, max_length=5)


class BenchmarkRequest(BaseModel):
    model: str = Field(min_length=1, max_length=150)
    context: int = Field(default=4096, ge=1024, le=32768)
    max_tokens: int = Field(default=1024, ge=128, le=8192)
    timeout: int = Field(default=180, ge=5, le=600)
    attempts: int = Field(default=2, ge=1, le=3)
    strategies: list[str] = Field(
        default=["minimal", "retrieval", "diagnosis", "full"], min_length=1, max_length=4
    )

    @field_validator("strategies")
    @classmethod
    def strategies_valid(cls, values):
        if any(v not in {"minimal", "retrieval", "diagnosis", "full"} for v in values):
            raise ValueError("Unknown strategy")
        return list(dict.fromkeys(values))
