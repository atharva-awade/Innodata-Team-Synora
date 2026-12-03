"""Typed artifacts that flow between pipeline stages."""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator

SLUG = re.compile(r"^[a-z][a-z0-9-]{2,48}$")
CLAUSE_ID = re.compile(r"^C\d{1,2}$")


class Clause(BaseModel):
    id: str
    kind: Literal["must", "must_not"] = "must"
    text: str

    @field_validator("id")
    @classmethod
    def _clause_id(cls, value: str) -> str:
        if not CLAUSE_ID.match(value):
            raise ValueError(f"clause id must look like C1..C99, got {value!r}")
        return value


class Example(BaseModel):
    title: str
    language: Literal["python", "console"] = "python"
    code: str


class Contract(BaseModel):
    """The single source of truth a task is generated from."""

    slug: str
    title: str
    axis: str
    summary: str
    motivation: str = ""
    interface: list[str] = Field(default_factory=list)
    clauses: list[Clause]
    examples: list[Example] = Field(default_factory=list)
    non_goals: list[str] = Field(default_factory=list)
    touched_symbols: list[str] = Field(default_factory=list)

    @field_validator("slug")
    @classmethod
    def _slug(cls, value: str) -> str:
        if not SLUG.match(value):
            raise ValueError(f"slug must be lowercase kebab-case, got {value!r}")
        return value

    @field_validator("clauses")
    @classmethod
    def _unique_clauses(cls, value: list[Clause]) -> list[Clause]:
        ids = [c.id for c in value]
        if len(ids) != len(set(ids)):
            raise ValueError("clause ids must be unique")
        return value


class TestFile(BaseModel):
    __test__ = False

    name: str
    content: str

    @field_validator("name")
    @classmethod
    def _test_module(cls, value: str) -> str:
        if not re.match(r"^test_[a-z0-9_]+\.py$", value):
            raise ValueError(f"test file must be test_<name>.py, got {value!r}")
        return value


class TaskBundle(BaseModel):
    """Everything needed to write one Harbor task package."""

    contract: Contract
    instruction: str
    patch: str
    feature_tests: list[TestFile]
    guard_tests: list[TestFile] = Field(default_factory=list)
    fail_to_pass: list[str] = Field(default_factory=list)
    pass_to_pass: list[str] = Field(default_factory=list)
    metrics: dict[str, float | int | str] = Field(default_factory=dict)

    @property
    def task_id(self) -> str:
        return f"click-{self.contract.slug}"
