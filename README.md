# Akhora

**Rehearse interviews and spoken English out loud, with a voice partner that runs entirely on your Mac.**

*Akhora* is Assamese for "rehearsal". Pick a scene, talk naturally, interrupt whenever you like, then go through how you did with a spoken coach. There is no account, no API key and no cloud: your voice and your conversations stay on your computer.

![The Akhora dashboard, with scene cards and score trends](docs/screenshots/dashboard.png)

*Screenshots use sample data and a computer-generated voice.*

## What it does

**Talk it through.** A spoken conversation with a partner who stays in character, with a live transcript. A live score follows your answers, grammar, pace, long pauses and filler words.

![A live interview with the transcript and live score](docs/screenshots/conversation.png)

**See how you did.** Each session ends with a report: an overall score, the skills that matter for that scene with a quote from what you said, grammar corrections and one exercise to try next.

![A session report](docs/screenshots/report.png)

**Learn from it.** A voice coach takes you through your weak spots one at a time and asks you to try each one again, aloud.

![A spoken lesson with a list of points being ticked off](docs/screenshots/lesson.png)

Also:

- **Your own scenes.** Describe a situation ("I need to ask my landlord for money off the rent") and the model writes the scene for you to edit.
- **History.** Every conversation is saved with its report, and can be reopened or deleted.
- **Pace slider.** Slow the AI's voice down or speed it up, even mid-conversation.
- **A face to talk to.** Your partner has an animated face whose lips follow their voice, and who blinks, nods and thinks. Each voice has its own.
- **Fits your Mac.** Akhora picks a language model to suit your memory, times it, and moves to a smaller one if replies are slow. You can also choose one yourself.
- **Three starter scenes:** a job interview, a chat with a new neighbour and asking for a raise.

## Status

Akhora is young. It has been built and tested on one Apple Silicon Mac with 24 GB of memory, mostly with recorded computer speech.

- **[Download for Mac](https://github.com/rupam2001/akhora/releases/latest/download/Akhora.dmg)** (740 MB), or build it yourself. It isn’t signed with a paid Apple certificate, so the first time you open it, macOS blocks it: click **Done**, then **Open Anyway** in System Settings, Privacy & Security.
- Scores come from a small local model and simple rules. Treat them as a guide, not a verdict.
- The coach sometimes praises a sentence that still has a mistake, and a custom scene sometimes gives the AI the wrong role.

The full list is in the [build tracker](docs/TRACKER.md).

## Requirements

- A Mac with Apple Silicon, macOS 14 or later
- 16 GB of memory or more recommended
- 5 to 9 GB of model downloads on first launch, depending on the language model

| Language model | For | Download | Voice engine memory | First sentence\* |
| --- | --- | --- | --- | --- |
| Light (Qwen3.5 2B) | 12 GB or more | 1.8 GB | 6.4 GB | 0.27 s |
| Standard (Qwen3.5 4B) | 16 GB or more | 3.1 GB | 7.8 GB | 0.38 s |
| Large (Qwen3.5 9B) | 32 GB or more | 6.0 GB | 9.9 GB | 0.81 s |

\*The language model alone, measured on an M5 Pro with 24 GB. Real replies also need time for hearing and speaking. Only this one computer has been tested. Speech models add 2.9 GB to the download.

To build it you also need [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) (tested with Node 24). uv installs the right Python for you.

## Build and run

```bash
git clone https://github.com/rupam2001/akhora.git
cd akhora

# Backend, plus the small turn-detection and language files
cd backend
uv sync
uv run python -m scripts.fetch_assets

# Interface
cd ../frontend
npm ci
npm run build

# Desktop app
cd ../desktop
npm ci
npm start          # run from source
npm run dist       # or build desktop/out/Akhora-0.1.0-arm64.dmg
```

On first launch Akhora downloads its models and shows the progress. After that it works offline.

## How it works

```mermaid
flowchart LR
    mic([Your voice]) --> vad[Silero VAD<br/>+ Smart Turn]
    vad --> stt[Parakeet TDT<br/>speech to text]
    stt --> llm[Qwen3.5<br/>conversation and feedback]
    llm --> tts[Kokoro 82M<br/>text to speech]
    tts --> out([Partner's voice])
```

| Part | Built with |
| --- | --- |
| Voice pipeline | [speech-to-speech](https://github.com/huggingface/speech-to-speech) by Hugging Face, pinned |
| Model runtime | [MLX](https://github.com/ml-explore/mlx) |
| Backend | Python 3.11, FastAPI, SQLite |
| Interface | React, TypeScript, Vite, Tailwind, [AlignUI](https://alignui.com) base components |
| Desktop | Electron |

Model names and pinned revisions are all in [`models.yaml`](models.yaml).

## Privacy

- Speech recognition, the language model and the voice all run on your Mac.
- The internet is used to download models. No conversation data is sent anywhere.
- Conversations are saved in `~/Library/Application Support/Akhora/akhora.db`. The file is readable only by your user account and is **not encrypted**.
- Transcripts are never written to logs.

## Development

```bash
cd backend && uv run pytest
cd frontend && npm test
```

Product and technical notes are in [`docs/BRD.md`](docs/BRD.md) and [`docs/TRD.md`](docs/TRD.md).

## Licences

Akhora's own code is under the [MIT licence](LICENSE).

The installer also contains software under other licences. Two parts that turn text into speech sounds, phonemizer and espeak-ng, are under the GPL version 3, so the installer as a whole is shared under those terms. Their source is attached to each release, and [the full notice](desktop/licences/THIRD-PARTY.md) is inside the app.

The interface uses AlignUI's free base components under the MIT licence ([notice](frontend/src/components/ui/LICENSE-AlignUI)). The models have their own licences, listed in [`models.yaml`](models.yaml); two of the builds don't state one.
