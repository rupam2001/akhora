# Voice practice assistant BRD

29 Dec 2026 · @Rupam Jyoti Das

## Problem, goals and users

People can rehearse interviews and spoken English with an AI that runs entirely on their own computer. It needs no account, no API key and no separate model app. The project is open source.

Existing open-source coaches such as [SpeakHired](https://github.com/sathyalog/speakhired) and [YourSpeakReps](https://github.com/iamrishavraj1/yourspeakreps) target interviews and workplace or spoken English. This product lets a user describe any practice situation in chat and get a tailored workspace.

Goals for version 1:

- Hold a natural, interruptible voice conversation on a 24 GB Apple Silicon Mac.
- Create a practice workspace by chatting, with no forms to learn.
- Give useful feedback after each session and show progress over time.

Primary users are job seekers preparing for interviews and people improving spoken English. Secondary users are anyone rehearsing a scenario such as a negotiation or a difficult conversation.

## Scope and user flows

1. **First run.** The app checks memory, downloads suitable models and tests the microphone.
2. **Create a workspace.** The user types or says what they want to practise. The assistant asks up to three questions, then shows an editable setup: persona, goal, scenario, difficulty, voice and scoring criteria.
3. **Practise.** The user holds a live voice session with a transcript and can interrupt at any time.
4. **Review.** The app scores the session, quotes moments to improve and suggests the next drill.
5. **Return.** The workspace keeps past sessions and a trend for each criterion.

Not in version 1: accounts, cloud sync, mobile apps, video, voice cloning, pronunciation scoring at sound level, and languages other than English.

## Requirements

| ID | Requirement | Accepted when | Priority |
| --- | --- | --- | --- |
| F1 | Guided first run | A user installs from one file (.dmg first; .exe and .AppImage after version 1) and reaches a first conversation without LM Studio, Ollama or Python | Must |
| F2 | Workspace creation by chat | A plain request produces a setup the user can edit and save | Must |
| F3 | Live voice session | Hands-free turns with live transcript, mute, pause and end | Must |
| F4 | Interruption | Assistant audio stops within 0.3 s of the user speaking over it | Must |
| F5 | Deeper answers | A spoken acknowledgement plays while a slower reasoning model works, then the answer follows | Must |
| F6 | Session feedback | Score per criterion, each backed by a quote from the transcript | Must |
| F7 | Speech habits | Words per minute, long pauses and filler words per session | Should |
| F8 | History and progress | Past sessions and criterion trends per workspace | Should |
| F9 | Voice choice | At least one female and one male voice, with preview | Should |
| F10 | External endpoint | Any OpenAI-compatible server can replace the built-in model | Could |
| F11 | Data control | Everything stays on the machine; a workspace can be exported or deleted | Must |

After the one-time model download, the app works with the network off.

## Success measures, milestones and risks

Proposed targets, to be measured on the 24 GB MacBook Pro:

- Reply audio starts within 1.5 s of the user finishing, at the median. Stretch target: 1.0 s.
- A 20-minute session runs without a crash or heavy memory swapping.
- A new workspace is ready in under 2 minutes.

| Milestone | Done when |
| --- | --- |
| M0 Voice spike | A terminal conversation meets the latency target |
| M1 Session in desktop app | Live voice screen with transcript and interruption |
| M2 Workspaces | Chat setup, save and reuse |
| M3 Feedback | Report and progress screens |
| M4 Open-source release | Signed .dmg installer, README, licence notices |

| Risk | Response |
| --- | --- |
| Speech recognition drops fillers such as “um” | Test in M0; report filler counts only if recognition is reliable |
| The assistant hears itself on speakers | Echo cancellation, with headphones as the fallback |
| A small model gives shallow feedback | Score after the session with the larger model |
| Model licences differ | Record each model’s licence before release |

## Future requirements

These come after version 1 and are not part of the current build.

| ID | Requirement | Notes |
| --- | --- | --- |
| FR1 | Windows (.exe) and Linux (.AppImage) desktop apps | Need the llama.cpp runtime; test speed on machines without an NVIDIA GPU |
| FR2 | Mobile app that works fully offline | Same workspaces and design as desktop. Start with recent phones with about 8 to 12 GB of RAM, a 1 to 3B model, small speech recognition and a light voice such as Tiny Voca. Expect weaker feedback; confirm on real devices |
| FR3 | Optional cloud mode on desktop and mobile | Local stays the default. A user can subscribe and pick a stronger model inside the app, with no third-party API key |
| FR4 | Accounts, billing and model routing service | Needed for FR3. Price against the real cost of each minute of use |

For cloud mode, the app asks for consent first and shows clearly when audio or text leaves the device. Turning it off returns to local processing.
