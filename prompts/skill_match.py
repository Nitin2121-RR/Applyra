SKILL_MATCHING_PROMPT = """
For every JD requirement decide if the resume provides clear evidence of it.

Rules:
- MATCHED: explicitly stated OR demonstrated in projects/internships/work.
- Confidence 0.0-1.0: 0.9-1.0 explicit, 0.6-0.89 demonstrated, <0.6 inferred.
- Mark required=True for essential skills, False for nice-to-have.
- Every requirement appears exactly once (matched or unmatched).
- Do NOT invent skills or experience.

SKILLS: {skills}
EXPERIENCE: {experience_compact}
TOTAL EXP: {total_experience_years} yrs | DOMAINS: {domains} | SENIORITY: {seniority_level}

JD REQUIREMENTS:
{jd_requirements}
"""
