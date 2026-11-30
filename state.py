from typing import List, Optional, Literal, TypedDict
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# Original State — kept for backward compatibility with existing routers
# ---------------------------------------------------------------------------

class State(TypedDict):
    company_name: str
    role: str
    match_score: int
    required_skills: List[str]
    matched_skills: List[str]
    missing_skills: List[str]
    recommendation: Optional[str]
    resume_text: str
    job_description_text: str
    uuid: str
    email_suggestion: Optional[str]


# ---------------------------------------------------------------------------
# Supporting Pydantic models
# ---------------------------------------------------------------------------

class ExperienceEntry(BaseModel):
    company: str = ""
    title: str = ""
    start_date: str = ""
    end_date: str = ""
    duration_months: int = 0
    description: str = ""
    tools_used: list[str] = []


class EducationEntry(BaseModel):
    institution: str = ""
    degree: str = ""
    field_of_study: str = ""
    graduation_year: str = ""


class CertificationEntry(BaseModel):
    name: str = ""
    issuer: str = ""
    year: str = ""


class SkillMatch(BaseModel):
    skill: str
    required: bool
    matched: bool
    confidence: float
    evidence: Optional[str] = None


class Conflict(BaseModel):
    field: str
    resume_value: str
    jd_value: str
    description: str
    severity: Literal["low", "medium", "high"]


class ParsedResume(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin_url: str = ""
    skills: list[str] = []
    experience: list[ExperienceEntry] = []
    education: list[EducationEntry] = []
    certifications: list[CertificationEntry] = []
    total_experience_years: float = 0.0
    domains: list[str] = []
    seniority_level: str = ""
    parsing_confidence: str = "high"
    missing_fields: list[str] = []


# ---------------------------------------------------------------------------
# PipelineState — resume-vs-JD workflow state
# ---------------------------------------------------------------------------

class PipelineState(TypedDict):
    # Inputs
    uuid: str
    raw_resume: str
    raw_jd: str

    # Phase 1 outputs
    parsed_resume: Optional[dict]
    jd_requirements: Optional[list[str]]
    company_name: Optional[str]
    role: Optional[str]

    # Phase 2 outputs
    match_results: Optional[list[dict]]
    strengths: Optional[list[str]]
    conflicts: Optional[list[dict]]

    # Phase 3 output
    candidate_summary: Optional[str]
    final_score: Optional[float]

    # Phase 4 output — semantic scoring
    score_breakdown: Optional[dict]   # skill_coverage, experience_relevance, conflict_impact, strengths_bonus, verdict
