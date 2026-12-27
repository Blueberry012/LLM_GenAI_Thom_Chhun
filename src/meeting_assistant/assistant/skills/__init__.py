"""The assistant's skills. Each module has `name`, `description` and `run(state, runtime)`."""
from meeting_assistant.assistant.skills import enrich, extract, minutes, summarize, transcribe

SKILLS = {m.name: m for m in (transcribe, enrich, summarize, extract, minutes)}
