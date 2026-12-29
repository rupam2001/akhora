# Voice practice assistant TRD

29 Dec 2026 · @Rupam Jyoti Das

## Architecture and stack

The app is an Electron desktop app. It starts a bundled Python backend, bound to 127.0.0.1 only, and shows the React interface in its own window.

![Diagram: One local app runs voice, models and data (system architecture)](images/chart-649bbcfb0d9bf57a.png)

+ Desktop app window · mic, speaker, screens
+ Voice engine (highlighted) · VAD, speech to text, text to speech
+ App server · workspaces, sessions, feedback
+ Model service · fast model and deep model
+ SQLite · stored on this machine
+ Desktop app window ↔ Voice engine
+ Desktop app window ↔ App server
+ Voice engine ↔ Model service
+ App server ↔ SQLite
+ App server → Model service

| Part | Choice |
| --- | --- |
| Voice engine | [Hugging Face speech-to-speech](https://github.com/huggingface/speech-to-speech), Apache-2.0, pinned version |
| Turn detection | Silero VAD with Smart Turn |
| Speech to text | Parakeet TDT by default; Whisper as the alternative |
| Text to speech | Kokoro-82M; Tiny Voca as an experimental adapter |
| Model runtime | MLX on Mac; llama.cpp later for Windows and Linux |
| Backend | Python 3.11, FastAPI, SQLite |
| Frontend | React, TypeScript, Vite, Tailwind v4, AlignUI Base Components |

The voice engine already provides the pipeline, interruption, echo cancellation and an OpenAI Realtime-style server. Build on it instead of writing those parts again. Kokoro on macOS needs Python 3.11 or 3.12.

## Desktop packaging

| Platform | Installer | When | Model runtime |
| --- | --- | --- | --- |
| macOS, Apple Silicon | `.dmg` | Version 1 | MLX |
| Windows | `.exe` | After version 1 | llama.cpp |
| Linux | `.AppImage` | After version 1 | llama.cpp |

- Build installers with `electron-builder`.
- Ship a standalone Python 3.11 runtime and locked dependencies inside the app. The user installs nothing else.
- Electron starts the backend on a free port with a per-launch token, waits for a health check and stops it on quit.
- Download models on first launch into the app’s data folder, with progress and resume. They are not in the installer.
- Request microphone access in the Mac build.
- Public Mac releases need signing and notarization through a paid Apple Developer account. Otherwise macOS warns or blocks on first open.
- Windows is not covered by the voice engine’s compatibility tests, and speech speed without an NVIDIA GPU is untested. Test both before promising an `.exe`.

## Voice pipeline and latency

Every stage streams. Speech synthesis starts on the first complete clause, not on the whole reply.

| Stage | Budget (target, not yet measured) |
| --- | --- |
| End-of-turn detection | 500 ms |
| Speech to text | 200 ms |
| First clause from the fast model | 500 ms |
| First audio from text to speech | 200 ms |
| Total | 1.4 s |

- On interruption, cancel generation, clear queued audio and store only what the user heard.
- The fast model calls a `think_deeper(question)` tool for hard requests. It first speaks a short acknowledgement.
- The app server runs the deep model in the background and returns the result to the conversation. A newer user turn takes priority.
- Reasoning output is off for the fast model and is never spoken.
- Test echo cancellation on laptop speakers in the browser. If it fails, ask for headphones.
- The engine plays 16 kHz audio. Check in M0 whether that loses noticeable voice quality.

[Tiny Voca](https://huggingface.co/n4ze3m/tiny-voca) has two English voices, about 4.5M parameters and no streaming. Compare it with Kokoro by ear on the same sentences before choosing a default.

## Models, data and API

| Role | Starting model | Approximate size |
| --- | --- | --- |
| Fast, always loaded | [Qwen3.5-4B 4-bit](https://huggingface.co/mlx-community/Qwen3.5-4B-MLX-4bit) | 2.9 GB |
| Deep reasoning and scoring | [Gemma 4 12B 4-bit](https://huggingface.co/TyKaoz/gemma-4-12B-it-4bit) | 6.3 to 7 GB |

Keep model names in `models.yaml`, never in code. Gemma 4 12B may need `mlx-vlm` instead of `mlx-lm`; confirm in M0. Choose the official or `mlx-community` build and pin its revision. On machines under 24 GB, use the fast model for both roles. The fast model itself comes in three sizes, chosen by memory and measured speed; see `models.yaml`.

| Table | Main fields |
| --- | --- |
| workspaces | id, name, type, persona, goal, scenario, difficulty, voice, rubric (JSON) |
| sessions | id, workspace\_id, started\_at, duration\_s |
| turns | id, session\_id, speaker, text, start\_ms, end\_ms, interrupted |
| reports | session\_id, scores (JSON), evidence, habits, next\_drill |

| Endpoint | Purpose |
| --- | --- |
| `POST /api/setup-chat` | Workspace builder conversation; returns a validated setup |
| `GET, POST, PATCH, DELETE /api/workspaces` | Manage workspaces |
| `POST /api/sessions` | Start a session and return the voice connection details |
| `POST /api/sessions/{id}/end` | End and queue the report |
| `GET /api/sessions/{id}/report` | Scores and evidence |
| `GET /api/system` | Memory, model download and readiness |

Validate model-written JSON with Pydantic and retry once on failure. Do not write transcripts to logs.

## UI, repository and build order

Screens: Home, New workspace chat, Live session, Session report, Settings. Follow the accompanying UI design and use AlignUI Base Components (free, MIT; no Pro blocks or templates). Support light and dark themes and keyboard control.

```text
backend/app/{api,voice,llm,workspaces,feedback,db}
backend/tests
frontend/src/{routes,components,lib}
desktop/{main,preload,build}
models.yaml
CLAUDE.md
docs/{BRD.md,TRD.md}
```

Put these rules in `CLAUDE.md`: build one milestone at a time, run tests before finishing, keep every model behind an interface, send no user data off the machine.

- [ ] M0: run speech-to-speech with Kokoro; log latency per stage; check memory, fillers and echo
- [ ] M1: Electron shell, FastAPI backend and live session screen; a test .dmg with bundled Python runs on a clean Mac; interruption works
- [ ] M2: database, workspace builder chat, workspace screens
- [ ] M3: deep model tool, scoring, report and progress
- [ ] M4: model downloader, signed and notarized .dmg, README, licence notices

Start Claude Code with: “Read docs/BRD.md and docs/TRD.md. Plan milestone M0 only, then wait for my approval.”
