CONFLICTS_PROMPT = """
Identify factual mismatches between the resume and the JD.
Examples: experience level gap, seniority mismatch, missing mandatory qualifications.

Severity: high=likely disqualifying, medium=notable gap, low=minor.

SKILLS: {skills}
EXPERIENCE: {experience_compact}
TOTAL EXP: {total_experience_years} yrs | SENIORITY: {seniority_level}

JD REQUIREMENTS:
{jd_requirements}
"""
