SUMMARY_PROMPT = """
Write a 3-4 sentence candidate summary for a hiring dashboard (third person, under 80 words).
Cover: overall fit (mention score), key strengths, main gaps, and a clear recommendation.

SKILLS: {skills}
EXPERIENCE: {experience_compact}
EDUCATION: {education_compact}
TOTAL EXP: {total_experience_years} yrs | SENIORITY: {seniority_level}
SCORE: {final_score}/100

JD REQUIREMENTS:
{jd_requirements}

MATCHED: {matched_skills}
UNMATCHED: {unmatched_requirements}
STRENGTHS: {strengths}
CONFLICTS: {conflicts}
"""
