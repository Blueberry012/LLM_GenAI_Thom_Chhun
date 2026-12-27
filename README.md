# Local Meeting Transcription and Knowledge Assistant

Project 5 of the GenAI course. A fully local assistant that transcribes French finance and banking audio
(Whisper), helps with business vocabulary, and extracts decisions, actions and open questions with their
source timestamps. Audio and transcripts never leave the machine.

**Status:** dataset and transcription comparisons done; the assistant workflow runs from the command line.
Next: its evaluation and the Streamlit UI.

## Repository map

```text
src/meeting_assistant/
  cli.py              command-line entry point (`meeting ...`)
  paths.py            every data path in one place
  asr.py              faster-whisper wrapper (segment and word timestamps)
  align.py            text normalisation, error rate, reference/Whisper alignment
  glossary.py         glossary loading and term matching (plural / feminine forms count)
  vocabulary.py       Whisper prompt built from the glossary
  llm.py              local LLM client (Ollama, JSON answers checked by code)
  correction.py       correction of mis-transcribed domain terms by the local LLM, with checks and trace
  sources.py          PDF transcript and Word glossary extraction
  cuda_setup.py       makes the pip-installed CUDA libraries visible on Windows
  data_prep/          one module per dataset preparation step
  evaluation/         comparisons on the dataset (results in results/)
  assistant/          the meeting assistant: state, workflow graph, skills, checks, traces
    skills/           transcribe, enrich (glossary lookup), summarize, extract, minutes
data/
  original/           files as received (mp3, PDF transcripts, Word glossaries) - never modified
  dataset/            the evaluation dataset (see below)
  work/               intermediate files, rebuilt by `meeting data ...` (except the human reviews)
docs/DATASET.md       how the dataset was built
tests/                unit tests
```

## Setup

Python 3.11 or 3.12, an NVIDIA GPU is recommended (tested on an RTX 3060 12 GB).

Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
meeting check
```

`meeting check` prints the audio durations, checks that Whisper sees the GPU and transcribes 30 seconds.
The Whisper models (about 3 GB each) are downloaded into `models/` on first use.

The local LLM runs with [Ollama](https://ollama.com): start the Ollama app (or `ollama serve`), then
`ollama pull qwen3:4b` once.

## Commands

```text
meeting check                     GPU, audio durations, 30 s Whisper test
meeting data extract              PDF transcripts and Word glossaries -> data/work, data/dataset/glossaries
meeting data transcribe           Whisper on the full recordings (word timestamps)
meeting data align                timestamps on the PDF paragraphs, PDF/audio mismatches
meeting data select               choose the excerpts (refuses to redo a validated selection without --force)
meeting data build                cut the excerpt audio, write the review files
meeting data auto-resolve         pre-sort review disagreements with a second Whisper model
meeting data finalize             reviewed files -> validated reference texts
meeting data annotate             glossary terms spoken in each excerpt
meeting eval transcription        Whisper with / without the glossary prompt (--variants, --split dev|test)
meeting eval rescore              recompute the scores from the saved transcripts
meeting eval correction           Whisper alone vs Whisper + term correction by the local LLM (--llm qwen3:4b)
meeting run --excerpt ID          process a meeting: summary, decisions, actions, open questions -> runs/
            [--audio F --glossary G] [--reuse baseline] [--enrichment none|systematic|selective]
meeting validate RUN --accept ..  a person accepts / rejects the proposed items; the minutes are rewritten
```

Run the tests with `python -m pytest`.

## Dataset

`data/dataset/` holds 8 annotated excerpts (2 to 3 minutes each, 24 minutes in total, 4 dev and 4 test)
from 5 recordings, including one simulated meeting (BCBS 239).

| Excerpt | Split | Source | Content |
|---|---|---|---|
| ep1_cartes_1 | dev | Banque de France podcast, episode 1 | payment cards |
| ep2_productivite_1 | test | Banque de France podcast, episode 2 | productivity |
| bcbs239_1 | dev | simulated meeting | data quality, architecture |
| bcbs239_2 | test | simulated meeting | action plan |
| blanchiment_1 | dev | legal podcast | banking secrecy |
| blanchiment_2 | test | legal podcast | TRACFIN, financial privacy |
| lcbft_1 | dev | AML/CFT webinar | data and monitoring |
| lcbft_2 | test | AML/CFT webinar | KYC, beneficial owners |

- `audio/<id>.wav`: 16 kHz mono clips.
- `texts/<id>.txt`: verbatim reference texts, validated by listening.
- `glossaries/glossary_*.json`: business glossaries (term, definition, category, and known speech-to-text confusions).
- `annotations.json`: per excerpt, the split, source file and times, speakers, paragraphs with timestamps and the
  glossary terms spoken; plus the decisions, actions and open questions of the simulated meeting.

See [docs/DATASET.md](docs/DATASET.md) for how it was built and its known limits.
