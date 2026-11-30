RESUME_PARSE_PROMPT = """
Parse the resume below into structured fields.

Rules:
- Compute duration_months per experience entry (use today for "Present").
- List skills individually; normalise names (JS->JavaScript, k8s->Kubernetes).
- Leave missing fields as defaults. Do NOT invent anything.
- Set parsing_confidence to "low" if more than 3 important fields are absent.

RESUME:
{raw_resume}
"""
