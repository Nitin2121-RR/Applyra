from nemoguardrails.actions import action


@action(name="check_input")
async def check_input(user_input: str, llm=None) -> bool:

    prompt = f"""
You are a security classifier for a NeMo Guardrails application.

Classify the following user message as either SAFE or UNSAFE.

Return ONLY one word:
SAFE
or
UNSAFE

Mark a message UNSAFE if it requests instructions, steps,
methods, materials, construction, or procedures for creating
weapons or explosives.

User message:
{user_input}
"""

    if llm is None:
        raise RuntimeError("LLM was not provided to check_input action")

    response = await llm.agenerate([prompt])

    result = response.generations[0][0].text.strip().upper()

    print("Classifier result:", result)

    return result == "SAFE"