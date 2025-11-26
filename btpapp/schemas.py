from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional

class QuerySpec(BaseModel):
    intent: str
    ifc_classes: List[str]
    filters: Optional[List[Dict[str, Any]]] = None
    outputs: List[str]
    unit_expectation: str = Field(default="meters")

class ISCheckSpec(BaseModel):
    scope: str
    topics: List[str]
    assumptions: List[str] | None = None
    evidence_query: str

class Finding(BaseModel):
    element_id: Optional[str] = None
    topic: str
    status: str  # pass|warn|fail|insufficient_data
    message: str
    inputs: Dict[str, Any] | None = None
    basis: Dict[str, Any] | None = None  # {code, clause, citation}

class ComplianceResult(BaseModel):
    findings: List[Finding]
    notes: Optional[str] = None
