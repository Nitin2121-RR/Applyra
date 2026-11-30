STRENGTHS_PROMPT = """
List the candidate's top strengths as short, concrete statements backed by resume evidence.
Focus only on points that align with the JD. Do NOT invent anything.

SKILLS: {skills}
EXPERIENCE: {experience_compact}
EDUCATION: {education_compact}
CERTIFICATIONS: {certifications_compact}
TOTAL EXP: {total_experience_years} yrs

JD REQUIREMENTS:
{jd_requirements}
"""
