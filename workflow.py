"""
Resume-vs-JD Check Workflow
============================
Async LangGraph pipeline: user checks their resume against a job description.

Pipeline
--------
START
  ├── Ingestion          (PDF -> ParsedResume)
  └── jd_understanding   (JD text -> requirements list)
        both finish
  ├── SkillMatching          ─┐
  ├── strengths_node          │  parallel
  └── detect_conflicts_node  ─┘
        all finish
  └── generate_summary_node
        -> END
"""

import os
import time
import fitz
from pathlib import Path
from dotenv import load_dotenv
from typing import Optional, Annotated

from pydantic import BaseModel
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import StateGraph, START, END

from state import (
    PipelineState,
    ParsedResume,
    Conflict,
    SkillMatch,
)
from prompts import (
    RESUME_PARSE_PROMPT,
    JD_STRUCTURING_PROMPT,
    SKILL_MATCHING_PROMPT,
    STRENGTHS_PROMPT,
    CONFLICTS_PROMPT,
    SUMMARY_PROMPT,
    SCORING_PROMPT,
)

# ---------------------------------------------------------------------------
# Environment & LLMs
# ---------------------------------------------------------------------------

load_dotenv(".env")

_KEY1 = os.getenv("GEMINI_API_KEY_1")
_KEY2 = os.getenv("GEMINI_API_KEY_2")

llm_1 = ChatGoogleGenerativeAI(model="gemini-3.1-flash-lite", google_api_key=_KEY1)
llm_2 = ChatGoogleGenerativeAI(model="gemini-3.1-flash-lite", google_api_key=_KEY2)

# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def log_time(node_name: str):
    def decorator(func):
        async def wrapper(state):
            start = time.time()
            result = await func(state)
            print(f"[time] {node_name}: {time.time() - start:.2f}s")
            return result
        return wrapper
    return decorator


def _extract_pdf_text(uuid: str) -> str:
    doc = fitz.open(str(Path("resume") / f"{uuid}.pdf"))
    return "\n".join(page.get_text("text", sort=True) for page in doc).strip()


# ---------------------------------------------------------------------------
# Output schemas
# ---------------------------------------------------------------------------

class _JdStruct(BaseModel):
    company_name: str = "Unknown"
    role: str = "Unknown"
    jd_req: list[str] = []

class _SkillMatchList(BaseModel):
    matching: list[SkillMatch] = []

class _StrengthsOutput(BaseModel):
    strengths: list[str] = []

class _ConflictsOutput(BaseModel):
    conflicts: Annotated[list[Conflict], "Conflicts raised"] = []

class _SummaryOutput(BaseModel):
    summary: str = ""

class _ScoringOutput(BaseModel):
    skill_coverage: float = 0.0        # 0-100
    experience_relevance: float = 0.0  # 0-100
    conflict_impact: float = 100.0     # 0-100 (starts high, penalised down)
    strengths_bonus: float = 0.0       # 0-100
    final_score: float = 0.0           # weighted composite 0-100
    verdict: str = ""                  # one-sentence plain-English summary


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------

@log_time("Ingestion")
async def Ingestion(state: PipelineState):
    uuid       = state["uuid"]
    raw_resume = state.get("raw_resume") or _extract_pdf_text(uuid)
    parsed     = await llm_1.with_structured_output(ParsedResume).ainvoke(
        RESUME_PARSE_PROMPT.format(raw_resume=raw_resume)
    )
    return {"raw_resume": raw_resume, "parsed_resume": parsed.model_dump()}


@log_time("JD Understanding")
async def jd_understanding(state: PipelineState):
    resp = await llm_2.with_structured_output(_JdStruct).ainvoke(
        JD_STRUCTURING_PROMPT.format(jd_text=state["raw_jd"])
    )
    return {
        "jd_requirements": resp.jd_req,
        "company_name": resp.company_name,
        "role": resp.role,
    }


@log_time("Skill Matching")
async def SkillMatching(state: PipelineState):
    resume = state["parsed_resume"]
    exp_compact = "; ".join(
        f"{e['title']}@{e['company']} ({e['duration_months']}mo): {e['description'][:80]}"
        for e in resume["experience"]
    ) or "none"

    resp = await llm_1.with_structured_output(_SkillMatchList).ainvoke(
        SKILL_MATCHING_PROMPT.format(
            skills                = ", ".join(resume["skills"]) or "none",
            experience_compact    = exp_compact,
            total_experience_years= resume["total_experience_years"],
            domains               = ", ".join(resume["domains"]) or "unspecified",
            seniority_level       = resume["seniority_level"] or "unspecified",
            jd_requirements       = "\n".join(f"- {r}" for r in state["jd_requirements"]),
        )
    )
    return {"match_results": [m.model_dump() for m in resp.matching]}


@log_time("Strengths")
async def strengths_node(state: PipelineState):
    resume = state["parsed_resume"]
    resp = await llm_2.with_structured_output(_StrengthsOutput).ainvoke(
        STRENGTHS_PROMPT.format(
            skills                = ", ".join(resume["skills"]) or "none",
            experience_compact    = "; ".join(
                f"{e['title']}@{e['company']} ({e['duration_months']}mo): {e['description'][:200]}"
                for e in resume["experience"]
            ) or "none",
            education_compact     = "; ".join(
                f"{e['degree']} in {e['field_of_study']}, {e['institution']}"
                for e in resume["education"]
            ) or "none",
            certifications_compact= ", ".join(c["name"] for c in resume["certifications"]) or "none",
            total_experience_years= resume["total_experience_years"],
            jd_requirements       = "\n".join(f"- {r}" for r in state["jd_requirements"]),
        )
    )
    return {"strengths": resp.strengths}


@log_time("Conflict Detection")
async def detect_conflicts_node(state: PipelineState):
    resume = state["parsed_resume"]
    resp = await llm_2.with_structured_output(_ConflictsOutput).ainvoke(
        CONFLICTS_PROMPT.format(
            skills                = ", ".join(resume["skills"]) or "none",
            experience_compact    = "; ".join(
                f"{e['title']}@{e['company']} ({e['start_date']}-{e['end_date']}, {e['duration_months']}mo)"
                for e in resume["experience"]
            ) or "none",
            total_experience_years= resume["total_experience_years"],
            seniority_level       = resume["seniority_level"] or "unspecified",
            jd_requirements       = "\n".join(f"- {r}" for r in state["jd_requirements"]),
        )
    )
    return {"conflicts": [c.model_dump() for c in resp.conflicts]}


@log_time("Summary")
async def generate_summary_node(state: PipelineState):
    resume        = state["parsed_resume"]
    match_results = state.get("match_results") or []
    strengths     = state.get("strengths") or []
    conflicts     = state.get("conflicts") or []

    # Simple score: % of required skills matched
    required = [m for m in match_results if m.get("required")]
    final_score = round(
        len([m for m in required if m.get("matched")]) / len(required) * 100
        if required else 0.0,
        1
    )

    matched_str   = "; ".join(
        f"{m['skill']} ({'mandatory' if m['required'] else 'optional'})"
        for m in match_results if m.get("matched")
    ) or "none"

    unmatched_str = "; ".join(
        f"{m['skill']} ({'mandatory' if m['required'] else 'optional'})"
        for m in match_results if not m.get("matched")
    ) or "none"

    resp = await llm_1.with_structured_output(_SummaryOutput).ainvoke(
        SUMMARY_PROMPT.format(
            skills                 = ", ".join(resume["skills"]) or "none",
            experience_compact     = "; ".join(
                f"{e['title']}@{e['company']} ({e['duration_months']}mo)"
                for e in resume["experience"]
            ) or "none",
            education_compact      = "; ".join(
                f"{e['degree']} in {e['field_of_study']}, {e['institution']}"
                for e in resume["education"]
            ) or "none",
            total_experience_years = resume["total_experience_years"],
            seniority_level        = resume["seniority_level"] or "unspecified",
            final_score            = final_score,
            jd_requirements        = "\n".join(f"- {r}" for r in state.get("jd_requirements", [])),
            matched_skills         = matched_str,
            unmatched_requirements = unmatched_str,
            strengths              = "; ".join(strengths) or "none",
            conflicts              = "; ".join(
                f"{c['field']} ({c.get('severity', 'low')})"
                for c in conflicts
            ) or "none",
        )
    )
    summary = resp.summary if resp is not None else ""
    return {"candidate_summary": summary, "final_score": final_score}


@log_time("Scoring")
async def scoring_node(state: PipelineState):
    """
    Semantic scoring node — uses ALL knowledge gathered by previous nodes
    to produce a holistic 0-100 score across four weighted dimensions:
      skill_coverage        40 %
      experience_relevance  30 %
      conflict_impact       20 %
      strengths_bonus       10 %
    """
    resume        = state["parsed_resume"]
    match_results = state.get("match_results") or []
    conflicts     = state.get("conflicts") or []
    strengths     = state.get("strengths") or []

    # ── Build compact strings for the prompt ─────────────────────────────────
    skill_match_compact = "\n".join(
        f"  {m['skill']} | req={m['required']} | matched={m['matched']} | conf={m['confidence']:.2f}"
        for m in match_results
    ) or "none"

    conflicts_compact = "\n".join(
        f"  [{c.get('severity','low').upper()}] {c['field']}: {c['description']}"
        for c in conflicts
    ) or "none"

    strengths_compact = "\n".join(
        f"  - {s}" for s in strengths
    ) or "none"

    experience_compact = "; ".join(
        f"{e['title']}@{e['company']} ({e['duration_months']}mo)"
        for e in resume["experience"]
    ) or "none"

    resp = await llm_1.with_structured_output(_ScoringOutput).ainvoke(
        SCORING_PROMPT.format(
            jd_requirements        = "\n".join(f"- {r}" for r in state.get("jd_requirements", [])),
            skill_match_compact    = skill_match_compact,
            total_experience_years = resume["total_experience_years"],
            seniority_level        = resume["seniority_level"] or "unspecified",
            domains                = ", ".join(resume["domains"]) or "unspecified",
            experience_compact     = experience_compact,
            conflict_count         = len(conflicts),
            conflicts_compact      = conflicts_compact,
            strength_count         = len(strengths),
            strengths_compact      = strengths_compact,
            candidate_summary      = state.get("candidate_summary") or "not available",
        )
    )

    if resp is None:
        resp = _ScoringOutput()

    # Clamp all dimensions to [0, 100]
    def clamp(v: float) -> float:
        return round(max(0.0, min(100.0, v)), 1)

    skill_coverage       = clamp(resp.skill_coverage)
    experience_relevance = clamp(resp.experience_relevance)
    conflict_impact      = clamp(resp.conflict_impact)
    strengths_bonus      = clamp(resp.strengths_bonus)

    # Recompute final score locally from the LLM dimensions so it's always consistent
    final_score = clamp(
        skill_coverage       * 0.40 +
        experience_relevance * 0.30 +
        conflict_impact      * 0.20 +
        strengths_bonus      * 0.10
    )

    score_breakdown = {
        "final_score":           final_score,
        "skill_coverage":        skill_coverage,
        "experience_relevance":  experience_relevance,
        "conflict_impact":       conflict_impact,
        "strengths_bonus":       strengths_bonus,
        "verdict":               resp.verdict or "",
        "weights": {
            "skill_coverage":       0.40,
            "experience_relevance": 0.30,
            "conflict_impact":      0.20,
            "strengths_bonus":      0.10,
        },
    }

    return {
        "final_score":    final_score,
        "score_breakdown": score_breakdown,
    }


# ---------------------------------------------------------------------------
# Graph
# ---------------------------------------------------------------------------

graph = StateGraph(PipelineState)

graph.add_node("Ingestion",             Ingestion)
graph.add_node("jd_understanding",      jd_understanding)
graph.add_node("SkillMatching",         SkillMatching)
graph.add_node("strengths_node",        strengths_node)
graph.add_node("detect_conflicts_node", detect_conflicts_node)
graph.add_node("generate_summary_node", generate_summary_node)
graph.add_node("scoring_node",          scoring_node)

# Phase 1 — parallel ingestion
graph.add_edge(START, "Ingestion")
graph.add_edge(START, "jd_understanding")

# Phase 2 — analysis (waits for both Phase-1 nodes)
for node in ["SkillMatching", "strengths_node", "detect_conflicts_node"]:
    graph.add_edge("Ingestion",        node)
    graph.add_edge("jd_understanding", node)

# Phase 3 — summary (waits for all analysis nodes)
graph.add_edge("SkillMatching",         "generate_summary_node")
graph.add_edge("strengths_node",        "generate_summary_node")
graph.add_edge("detect_conflicts_node", "generate_summary_node")

# Phase 4 — semantic scoring (waits for summary + all analysis)
graph.add_edge("generate_summary_node", "scoring_node")

graph.add_edge("scoring_node", END)

graph = graph.compile()
