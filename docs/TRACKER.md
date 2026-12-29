# Build tracker

Last updated: 30 Dec 2026. Current milestone: **M2 and M3 together** (built, waiting for a real-voice try). Checks marked `[ ]` under M0 are still open.

Status: `[x]` done, `[~]` in progress, `[ ]` not started, `[!]` blocked or needs a decision.

## M0 Voice spike
- [x] Repo, docs, `CLAUDE.md`, `.gitignore`
- [x] Voice engine installed and pinned (main at `b36689b`)
- [x] Models pinned in `models.yaml` and downloaded, including Gemma
- [x] Terminal conversation (`backend/spike/talk.py`): works with a real microphone
- [~] Latency per stage. First simulated run (5 turns, no speaker delay): replies start in 0.98 s median, 1.11 s worst
- [ ] Tune sentence batch, turn grace and interruption (30+ turns per setting)
- [~] Check: interruption within 0.3 s. Simulated: 0.26, 0.28 and 0.37 s, so it can miss the target. Needs tuning
- [ ] Check: echo on laptop speakers, then headphones
- [~] Check: filler words. Parakeet kept every "um" and "uh" with two Mac voices; real voice and Whisper not tried
- [ ] Check: memory over 20 minutes, with and without Gemma
- [x] Check: Gemma does not load in the pinned `mlx-lm` (`gemma4_unified` unsupported). It needs `mlx-vlm` or a newer `mlx-lm`
- [ ] Check: Kokoro 24 kHz against 16 kHz, and against Tiny Voca
- [ ] Check: works with Wi-Fi off
- [ ] `docs/M0-results.md` with go or no-go for M1

### UI design, alongside M0
- [x] AlignUI Base Components working in Vite and Tailwind v4 (six components so far)
- [x] Live session screen design, light and dark (sample data only; run `npm run dev` in `frontend/`)
- [x] Live session design approved

## M1 Session in desktop app
- [x] Local app server: one-time token, voice engine on a private socket (`backend/app/`)
- [x] First run: memory check, model download with progress and resume
- [x] Home with three starter scenes (until M2 workspaces)
- [x] Live session: real audio, transcript, mute, pause, end, interruption
- [x] Loading screen with real progress for each part of the voice engine
- [x] Electron app with bundled Python (`desktop/`)
- [x] Installer: `cd desktop && npm run dist` makes `desktop/out/Akhora-0.1.0-arm64.dmg`
- [x] Tested from the installed app with an empty home folder and recorded speech
- [x] Fixed: the voice engine failed when the app sat in a long folder path (espeak-ng's 160-character limit)
- [x] Language model chosen for the computer: by memory, then by measured speed (`backend/app/model_choice.py`). Settings page to change it
- [x] Fixed: the download bar stood still while large files arrived
- [ ] Model choice tried on Macs with less than 24 GB and with 32 GB or more
- [ ] Interruption and echo tried in the app with a real voice on laptop speakers
- [ ] Tested on a second, clean Mac

## M2 Workspaces (called "scenes" in the app)
- [x] SQLite database in the app's data folder (`backend/app/store.py`)
- [x] Dashboard: scene cards with last score and trend, recent sessions, history
- [x] Every conversation is saved as it happens, with its report. It can be reopened or deleted
- [x] Custom scenes: describe a situation, the model writes the scene, edit and save. Or fill it in by hand
- [ ] Follow-up questions in chat while creating a scene (BRD F2 asks for up to three)
- [ ] Export (BRD F11)

## M3 Feedback (started early, before M2)
- [x] Live score while you talk: pace, long pauses, filler words, and a quick AI rating of each answer
- [x] End-of-session report: overall score, a score with a quote for each of the scene's skills, grammar corrections, summary, next exercise
- [x] Checked on written samples: strong conversations 93, weak ones 30 to 43. Grammar check gave no false alarms on 13 correct sentences and found most planted mistakes
- [x] Reply speed unchanged with live scoring on (0.90 to 1.02 s in a simulated run)
- [ ] Scores tried with a real voice, and thresholds tuned
- [x] Reports saved, with a score trend for each scene
- [x] Learn mode: a spoken lesson about a finished conversation, with the points ticked off
- [x] Pace slider for the AI voice, 0.7 to 1.3 times normal, changeable while talking
- [x] Animated face for the partner and coach: lips follow the sound being played (`frontend/src/components/face.tsx`)
- [ ] Learn mode tried with a real voice
- [ ] Trend for each skill, not only the overall score
- [ ] Compare with the larger Gemma model as the judge

## M4 Open-source release
- [x] README, public repository, script to fetch the build files
- [x] MIT licence for the code
- [x] GPL parts (phonemizer, espeak-ng): notices in the installer, matching source attached to each release
- [x] Public download: GitHub release, linked from the portfolio site. Not signed or notarized
- [ ] Signed and notarized installer
- [ ] Confirm licences for the Qwen and Gemma builds: their model cards don't state one

## Issues to handle later
- Silero and the language files are fetched unpinned by `backend/scripts/fetch_assets.py`. Smart Turn is pinned in `models.yaml`.
- The Mac was already using 22 GB of swap in the first run, so the memory check needs other apps closed.

- A pause in the middle of an answer often ends the turn: the partner starts replying, so it is not counted as a long pause.
- The grammar check misses some mistakes, such as "I am living here since 2019".

- The model sometimes gives the AI the wrong role in a custom scene, mostly when the user plays the professional ("I am the support agent"). The form asks the user to check.
- The live coach can praise a sentence that still has a mistake. Ticking off grammar points does not depend on it.

## Decisions
- 30 Dec 2026: Akhora's own code is under the MIT licence.
- 30 Dec 2026: The face is our own SVG drawing, moved by the loudness and vowel colour of the voice. It needs no extra model, so it doesn't slow replies. Exact lip shapes would need timed phonemes from the engine.
- 30 Dec 2026: The Large model (9B) is for 32 GB and up. It judged answers better (weak 20, strong 93; 4B gave 40 and 90), but on the 24 GB Mac, with other apps open, its live replies took 1.6 to 6.3 s and swap grew by 6 GB.
- 30 Dec 2026: The Light model (2B) needs 12 GB: the voice engine used 6.4 GB with it, mostly for speech.
- 30 Dec 2026: The start-up speed check is doubled to estimate real replies. Slow means over 1.1 s to the first sentence. A slow result is forgotten after 14 days.
- 30 Dec 2026: The app never downloads or switches models by surprise: downloads need a click, and results from a conversation apply the next time the app opens.
- 29 Dec 2026: Transcripts are stored as JSON in the session row, not in a `turns` table as in the TRD: they are always read whole.
- 29 Dec 2026: A session keeps a copy of its scene, so changing or deleting the scene leaves old sessions readable.
- 29 Dec 2026: In Learn mode the app keeps the plan and checks each try in code. Given the whole plan, the small model skipped points.
- 29 Dec 2026: Feedback uses the fast model that is already loaded, so it needs no extra memory. The larger model can replace it later.
- 29 Dec 2026: Grammar mistakes come from comparing speech with a corrected copy, because asking the model to list mistakes made it invent some. No reasons are shown, because some were wrong.
- 29 Dec 2026: AlignUI replaces shadcn/ui. Free Base Components only; the Pro licence bans public repositories.
- 29 Dec 2026: Use an unreleased engine commit, because v1.1.0 has no echo cancellation.
- 29 Dec 2026: Use the `mlx-community` Gemma 4 12B build, not a personal upload.
- 29 Dec 2026: Basic model download moved from M4 to M1, because an installed app is no use without it.

## Needs you
- Try the installed app: talk, cut in, and use laptop speakers without headphones
- An Apple Developer account (paid) before sharing the app with others (M4)
- A spoken test session for tuning and the checks (about an hour), once the terminal conversation runs
