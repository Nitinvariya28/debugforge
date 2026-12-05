"""Pydantic v2 structured contracts for Generator, Validator, Judge, and HintWriter."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class GeneratedEvidenceFile(BaseModel):
    path: str = Field(min_length=1)
    language: str = Field(min_length=1)
    content: str = Field(min_length=1)


class EvidenceRef(BaseModel):
    path: str = Field(min_length=1)
    lines: tuple[int, int]

    @field_validator("lines")
    @classmethod
    def check_lines(cls, v: tuple[int, int]) -> tuple[int, int]:
        if v[0] < 1 or v[1] < v[0]:
            raise ValueError("evidence_ref.lines must be 1-based [start, end] with start <= end.")
        return v


class GeneratedExpectedFinding(BaseModel):
    key: str = Field(min_length=2)
    title: str = Field(min_length=5)
    category: str
    severity: Literal["Critical", "High", "Medium", "Low"]
    evidence_ref: EvidenceRef
    root_cause: str = Field(min_length=5)
    accepted_fixes: list[str] = Field(min_length=1)
    weight: Literal[1, 2, 3, 5]


class CaseFingerprint(BaseModel):
    domain: str
    classes: list[str] = Field(min_length=1)
    pattern: str


class GeneratedCase(BaseModel):
    level: int = Field(ge=1, le=10)
    track: str = Field(min_length=1)
    scenario: str = Field(min_length=10)
    learner_task: str = Field(min_length=10)
    evidence: list[GeneratedEvidenceFile] = Field(min_length=1)
    expected_findings: list[GeneratedExpectedFinding] = Field(min_length=1)
    reference_solution: str = Field(min_length=10)
    fingerprint: CaseFingerprint


class ValidationResult(BaseModel):
    is_valid: bool
    evidence_grounded: bool
    difficulty_appropriate: bool
    no_secrets_or_pii: bool
    issues: list[str] = Field(default_factory=list)


class JudgeMatchItem(BaseModel):
    finding_key: str
    credit: Literal[0.0, 0.5, 1.0]
    quote: str = ""
    reason: str = ""


class JudgeFalsePositiveItem(BaseModel):
    learner_finding: str
    reason: str


class AdditionalValidFinding(BaseModel):
    title: str
    reason: str = ""


class JudgeCriteria(BaseModel):
    evidence_root_cause: int = Field(ge=0, le=4)
    technical_correctness: int = Field(ge=0, le=4)
    impact_risk: int = Field(ge=0, le=4)
    correction: int = Field(ge=0, le=4)
    prevention_clarity: int = Field(ge=0, le=4)
    interaction_analysis: int | None = Field(default=None, ge=0, le=4)


class JudgeFeedback(BaseModel):
    strengths: list[str] = Field(default_factory=list)
    missed_categories: list[str] = Field(default_factory=list)
    notes: str = ""


class JudgeOutput(BaseModel):
    matches: list[JudgeMatchItem]
    false_positives: list[JudgeFalsePositiveItem] = Field(default_factory=list)
    additional_valid_findings: list[AdditionalValidFinding] = Field(default_factory=list)
    criteria: JudgeCriteria
    section_status: dict[str, str] = Field(default_factory=dict)
    feedback: JudgeFeedback = Field(default_factory=JudgeFeedback)


class HintOutput(BaseModel):
    hint_text: str = Field(min_length=10)
    focus_area: str = ""
