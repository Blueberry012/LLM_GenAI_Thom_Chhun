"""Command-line entry point: `meeting <command>`."""
from __future__ import annotations

import argparse
import importlib

# step name -> module in meeting_assistant.data_prep, in pipeline order
DATA_STEPS = {
    "extract": ("extract", "read the PDF transcripts and Word glossaries from data/original"),
    "transcribe": ("transcribe", "Whisper on the full recordings (word timestamps)"),
    "align": ("align_refs", "put timestamps on the PDF paragraphs, list PDF/audio mismatches"),
    "select": ("select", "choose the evaluation excerpts (refuses to redo a validated selection)"),
    "build": ("build", "cut the excerpt audio and write the review files"),
    "auto-resolve": ("auto_resolve", "pre-sort review disagreements with a second Whisper model"),
    "finalize": ("finalize", "turn reviewed files into the validated reference texts"),
    "annotate": ("annotate", "list the glossary terms spoken in each excerpt"),
}


def _data_step(step: str):
    return importlib.import_module(f"meeting_assistant.data_prep.{DATA_STEPS[step][0]}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="meeting", description="Local meeting transcription and knowledge assistant")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="check the GPU, the audio durations and Whisper")
    check.add_argument("--model", default="large-v3")
    check.add_argument("--seconds", type=int, default=30)

    data = sub.add_parser("data", help="dataset preparation steps")
    steps = data.add_subparsers(dest="step", required=True)
    for name, (_, help_text) in DATA_STEPS.items():
        p = steps.add_parser(name, help=help_text)
        if name == "transcribe":
            p.add_argument("--model", default="large-v3")
            p.add_argument("--only", nargs="*", help="recording ids, e.g. bcbs239")
            p.add_argument("--force", action="store_true", help="redo recordings already transcribed")
        elif name == "auto-resolve":
            p.add_argument("--model", default="large-v2")
        elif name in ("select", "build"):
            p.add_argument("--force", action="store_true")

    ev = sub.add_parser("eval", help="evaluation on the annotated excerpts")
    evs = ev.add_subparsers(dest="name", required=True)
    tr = evs.add_parser("transcription", help="unadapted vs vocabulary-adapted Whisper")
    tr.add_argument("--variants", nargs="*", help="baseline prompt_glossary prompt_priority hotwords_priority")
    tr.add_argument("--split", choices=["dev", "test", "all"], default="all")
    tr.add_argument("--model", default="large-v3")
    evs.add_parser("rescore", help="recompute the scores from the saved transcripts (no Whisper)")
    co = evs.add_parser("correction", help="Whisper alone vs Whisper + term correction by the local LLM")
    co.add_argument("--llm", default="qwen3:4b", help="Ollama model")
    co.add_argument("--split", choices=["dev", "test", "all"], default="all")

    asst = evs.add_parser("assistant", help="item extraction and enrichment: none vs systematic vs selective")
    asst.add_argument("--split", choices=["dev", "test", "all"], default="dev")
    asst.add_argument("--modes", nargs="*", choices=["none", "systematic", "selective"])
    asst.add_argument("--llm", default="qwen3:4b")

    run = sub.add_parser("run", help="process one meeting: transcript, summary, decisions / actions / questions")
    src = run.add_mutually_exclusive_group(required=True)
    src.add_argument("--excerpt", help="an excerpt of the dataset, e.g. bcbs239_2")
    src.add_argument("--audio", help="any audio file (then give --glossary)")
    run.add_argument("--glossary", help="glossary JSON (default: the excerpt's)")
    run.add_argument("--reuse", metavar="VARIANT",
                     help="reuse a saved transcript of results/transcription/VARIANT instead of running Whisper")
    run.add_argument("--enrichment", choices=["none", "systematic", "selective"], default="selective")
    run.add_argument("--llm", default="qwen3:4b")
    run.add_argument("--passage-seconds", type=float, default=90.0)
    run.add_argument("--name", help="run folder name in runs/ (default: <meeting>_<enrichment>)")

    val = sub.add_parser("validate", help="accept / reject proposed items, then rewrite the minutes")
    val.add_argument("run_dir", help="e.g. runs/bcbs239_2_selective")
    val.add_argument("--accept", nargs="*", default=[], help="item ids, e.g. A1 A2 D1, or 'all'")
    val.add_argument("--reject", nargs="*", default=[])

    args = parser.parse_args()
    if args.command == "run":
        from meeting_assistant.assistant.commands import run_command
        code = run_command(args)
    elif args.command == "validate":
        from meeting_assistant.assistant.commands import validate_command
        code = validate_command(args)
    elif args.command == "eval":
        from meeting_assistant.evaluation import transcription
        if args.name == "transcription":
            code = transcription.run(variants=args.variants, split=args.split, model_name=args.model)
        elif args.name == "rescore":
            code = transcription.rescore()
        elif args.name == "assistant":
            from meeting_assistant.evaluation import assistant
            code = assistant.run(split=args.split, modes=args.modes, llm=args.llm)
        else:
            from meeting_assistant.evaluation import correction
            code = correction.run(split=args.split, llm=args.llm)
    elif args.command == "check":
        from meeting_assistant.data_prep import check_env
        code = check_env.run(model_name=args.model, seconds=args.seconds)
    else:
        mod = _data_step(args.step)
        kwargs = {}
        if args.step == "transcribe":
            kwargs = {"model_name": args.model, "only": args.only, "force": args.force}
        elif args.step == "auto-resolve":
            kwargs = {"model_name": args.model}
        elif args.step in ("select", "build"):
            kwargs = {"force": args.force}
        code = mod.run(**kwargs)
    raise SystemExit(code or 0)


if __name__ == "__main__":
    main()
