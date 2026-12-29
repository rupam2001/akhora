"""Conversations to practise: three starters, plus the ones the user makes."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, field_validator

RULES = (
    "This is a live spoken rehearsal. Stay in character the whole time. "
    "Reply in one to three short sentences of plain spoken English, with no lists, headings, emoji or stage directions. "
    "Ask one question at a time and react to what the other person actually said."
)


VOICES = {
    "af_heart": "Woman, warm",
    "af_bella": "Woman, lively",
    "af_nova": "Woman, calm",
    "af_sarah": "Woman, clear",
    "am_michael": "Man, warm",
    "am_fenrir": "Man, firm",
    "am_puck": "Man, lively",
    "am_adam": "Man, deep",
}


def text(limit: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)]


class SceneDraft(BaseModel):
    title: text(80)
    partner: text(40)
    voice: str
    summary: text(200)
    goal: text(400)
    scenario: text(600)
    persona: text(2000)
    focus: list[text(80)] = Field(min_length=1, max_length=5)

    @field_validator("voice")
    @classmethod
    def known_voice(cls, voice: str) -> str:
        if voice not in VOICES:
            raise ValueError("unknown voice")
        return voice


class Scene(SceneDraft):
    id: str
    custom: bool = False

    def instructions(self) -> str:
        # The scenario is written to the user ("Priya is your manager"). Shown to the model,
        # it reads as if the user were Priya, so only the persona goes in.
        return f"{self.persona}\n\n{RULES}"

    def public(self) -> dict:
        return self.model_dump(exclude=None if self.custom else {"persona", "voice"})


SCENES = {
    scene.id: scene
    for scene in (
        Scene(
            id="job-interview",
            title="Job interview",
            partner="Sam",
            voice="am_michael",
            summary="Answer a hiring manager who asks for detail.",
            goal="Answer with one clear example, and say what changed because of your work.",
            scenario="Sam is a hiring manager holding a second-round interview, and presses for detail.",
            focus=["Clear structure", "Specific examples", "Handling follow-up questions"],
            persona=(
                "You are Sam, a friendly but probing hiring manager holding a second-round interview with a candidate. "
                "First ask which role they are applying for, then ask interview questions that suit it."
            ),
        ),
        Scene(
            id="small-talk",
            title="Everyday conversation",
            partner="Maya",
            voice="af_heart",
            summary="Chat with a new neighbour in relaxed spoken English.",
            goal="Keep the conversation going: answer, add a detail, then ask something back.",
            scenario="Maya has just moved in next door, and you have met in the hallway.",
            focus=["Natural replies", "Asking questions back", "Speaking without long pauses"],
            persona=(
                "You are Maya, warm and curious. You have just moved into the building and met a neighbour in the hallway for the first time. "
                "Use everyday words and keep a relaxed pace. Share small details about yourself too."
            ),
        ),
        Scene(
            id="salary-talk",
            title="Asking for a raise",
            partner="Priya",
            voice="af_bella",
            summary="Make your case to a manager with a tight budget.",
            goal="Name a number, back it with results, and stay calm when you hear no.",
            scenario="Priya is your manager. She respects your work, but her budget is tight this year.",
            focus=["Making a clear ask", "Backing it with results", "Responding to objections"],
            persona=(
                # No name here: the model starts calling the user by it.
                "You are a fair but cautious manager in a one-to-one with someone on your team. "
                "They asked for this meeting and will ask you for a raise. You respect their work, but your budget is tight. "
                "Raise realistic objections about budget and timing. Agree to something only if they make a good case."
            ),
        ),
    )
}
