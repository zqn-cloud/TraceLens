"""Shared output schema for every workflow under comparison.

All three workflows (TraceLens, one-shot, one-shot + retrieval) emit the same
:class:`Diagnosis` structure so that one rubric scores them uniformly.
"""
from __future__ import annotations

from pydantic import BaseModel, Field, ValidationError


class FaultLocation(BaseModel):
    file: str = Field(description="Repository-relative path of the most likely faulty file")
    function: str = Field(description="Function or method containing the fault; '' if unknown")
    line_range: str = Field(description="Best estimate 'start-end' (1-based, buggy snapshot) or 'unknown'")


class EvidenceCitation(BaseModel):
    evidence_id: str = Field(description="Evidence id assigned by TraceLens (e.g. E3) or a file:line reference")
    claim: str = Field(description="What this evidence shows and how it supports the diagnosis")


class Uncertainty(BaseModel):
    summary: str = Field(description="What remains uncertain and why")
    alternatives: list[str] = Field(default_factory=list, description="Alternative root-cause hypotheses that were not ruled out")
    unverified: list[str] = Field(default_factory=list, description="Claims that would need further checking")


class Diagnosis(BaseModel):
    fault_location: FaultLocation
    failure_mechanism: str = Field(description="Cause-effect chain: what the code does wrong and why that produces the observed symptom")
    evidence: list[EvidenceCitation] = Field(default_factory=list)
    uncertainty: Uncertainty
    confidence: float = Field(ge=0.0, le=1.0)

    @classmethod
    def from_llm(cls, data: dict) -> "Diagnosis":
        """Coerce loosely-typed model output into the schema."""
        d = dict(data)
        fl = d.get("fault_location") or {}
        if isinstance(fl, str):
            fl = {"file": fl}
        fl = {k: (v if v is not None else "") for k, v in fl.items()}
        fl.setdefault("function", "")
        fl.setdefault("line_range", "unknown")
        d["fault_location"] = fl
        unc = d.get("uncertainty") or {}
        if isinstance(unc, str):
            unc = {"summary": unc}
        unc.setdefault("summary", "")
        unc["alternatives"] = [str(a) for a in unc.get("alternatives", []) if a]
        unc["unverified"] = [str(a) for a in unc.get("unverified", []) if a]
        d["uncertainty"] = unc
        ev = []
        for e in d.get("evidence", []) or []:
            if isinstance(e, str):
                e = {"evidence_id": e, "claim": ""}
            if isinstance(e, dict) and e.get("evidence_id"):
                ev.append({"evidence_id": str(e["evidence_id"]), "claim": str(e.get("claim", ""))})
        d["evidence"] = ev
        try:
            d["confidence"] = float(d.get("confidence", 0.5))
        except (TypeError, ValueError):
            d["confidence"] = 0.5
        return cls.model_validate(d)


DIAGNOSIS_SCHEMA = """{
  "fault_location": {"file": "<repo-relative path>", "function": "<function or method name, '' if unknown>", "line_range": "<'start-end' or 'unknown'>"},
  "failure_mechanism": "<2-5 sentences: what the code does wrong and why that produces the observed symptom>",
  "evidence": [{"evidence_id": "<id>", "claim": "<what it shows>"}],
  "uncertainty": {"summary": "<what remains uncertain>", "alternatives": ["<alternative hypothesis>", ...], "unverified": ["<claim not yet checked>", ...]},
  "confidence": <0.0-1.0>
}"""
