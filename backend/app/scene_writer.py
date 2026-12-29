"""Turn "I want to practise..." into a scene the user can edit."""

from __future__ import annotations

from app.feedback.coach import Ask, read_lines
from app.scenes import SceneDraft

SYSTEM = (
    "You set up spoken role-plays for someone who wants to practise a conversation. The AI plays the other person. "
    "Reply only with the labelled lines asked for, in plain text, one line each."
)
EXAMPLE = """Request: I want to practise returning a faulty phone to a shop
The user is: a customer with a faulty phone
The AI is: a shop assistant
TITLE: Returning a faulty phone
PARTNER: Daniel
GENDER: man
SUMMARY: Get a refund from a shop assistant who would rather offer a repair.
GOAL: Explain the fault clearly, say what you want, and stay polite but firm.
SCENARIO: Daniel works at the phone shop. You bought the phone two weeks ago and it keeps switching off.
PERSONA: You are Daniel, a shop assistant at a phone shop. A customer has come to your counter. You are polite but must follow the returns policy, so you first offer a repair. Agree to a refund only if they explain the fault clearly and ask for it.
SKILLS: Explaining a problem | Making a clear request | Staying polite under pressure

Request: tell my boss I am quitting
The user is: an employee who is resigning
The AI is: their manager
TITLE: Resigning from a job
PARTNER: Laura
GENDER: woman
SUMMARY: Tell your manager you are leaving, and keep things friendly.
GOAL: Say clearly that you are resigning, give your last day, and thank her.
SCENARIO: Laura is your manager. You asked for a short meeting, and she does not know why.
PERSONA: You are Laura, a busy but kind manager. Someone on your team asked to meet you, and you do not know why. Wait for them to tell you their news. You will be surprised, ask what made them decide, and try once to change their mind.
SKILLS: Saying difficult news clearly | Explaining a decision | Staying warm and professional"""
ROLES = """Someone wants to practise a conversation. Decide who they play and who the AI plays. They play themselves, doing what they want to practise. The AI is the person they talk to.

Request: I want to practise returning a faulty phone to a shop
USER: a customer with a faulty phone
AI: a shop assistant

Request: I'm a nurse and need to calm a worried patient
USER: a nurse
AI: a worried patient

Request: refuse when my flatmate asks to borrow money
USER: someone who refuses to lend money
AI: their flatmate, who asks to borrow money

Request: """
LABELS = ("title", "partner", "summary", "goal", "scenario", "persona", "skills")


async def draft_scene(ask: Ask, request: str) -> SceneDraft | None:
    """None if the model could not write a usable scene in two tries."""
    wanted = " ".join(request.split())
    roles = read_lines(await ask(SYSTEM, f"{ROLES}{wanted}", 60))
    cast = f"The user is: {roles['user']}\nThe AI is: {roles['ai']}\n" if roles.get("user") and roles.get("ai") else ""
    question = (
        f"{EXAMPLE}\n\nNow do the same for the next request. The user does what the request says. The AI "
        f"plays the person on the other side, who has a first name and never does the user's part. SCENARIO is written to the "
        f"user, who is \"you\". PERSONA is written to the AI, starts with \"You are\" and the first name, and says what "
        f"they know and how they react. Never give the user a name. Give exactly three SKILLS.\n\n"
        f"Request: {wanted}\n{cast}"
    )
    for _ in range(2):
        lines = read_lines(await ask(SYSTEM, question, 420))
        if all(lines.get(label) for label in LABELS):
            man = lines.get("gender", "").lower().startswith(("man", "male"))
            return SceneDraft(
                title=lines["title"][:80],
                partner=lines["partner"][:40],
                voice="am_michael" if man else "af_heart",
                summary=lines["summary"][:200],
                goal=lines["goal"][:400],
                scenario=lines["scenario"][:600],
                persona=lines["persona"][:2000],
                focus=[skill.strip()[:80] for skill in lines["skills"].split("|") if skill.strip()][:5] or ["Speaking clearly"],
            )
        question += "\nUse every label from the example, one per line."
    return None
