"""Summarization service.

Two interchangeable backends:
  * heuristic: no network or API key needed. Extractive summary + rule-based action items.
  * llm: asks an Anthropic model for a JSON summary. Falls back to heuristic on any failure.
"""
import json
import logging
import re
from dataclasses import dataclass, field

from django.conf import settings

logger = logging.getLogger(__name__)

ACTION_PATTERNS = [
    re.compile(r"^\s*(?:action(?: item)?|todo|to-do|to do)\s*[:\-]\s*(?P<task>.+)$", re.I),
    re.compile(r"^\s*(?:(?P<who>[A-Z][a-zA-Z]+))\s+(?:will|to|should|needs to|has to)\s+(?P<task>.+)$"),
]


@dataclass
class SummaryResult:
    summary: str
    action_items: list = field(default_factory=list)  # [{"description": str, "assignee": str}]


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


NON_NAMES = {"we", "i", "they", "it", "he", "she", "you", "this", "that", "there", "everyone", "someone", "team"}
SPEAKER_LABEL = re.compile(r"^[A-Z][\w ]{0,20}:\s+(?=[A-Z])")


def heuristic_summarize(text: str, max_sentences: int = 3) -> SummaryResult:
    action_items, seen, narrative = [], set(), []
    for sentence in _split_sentences(text):
        explicit = ACTION_PATTERNS[0].match(sentence)
        content = sentence if explicit else SPEAKER_LABEL.sub("", sentence)
        match = explicit or ACTION_PATTERNS[1].match(content)
        if not match:
            narrative.append(SPEAKER_LABEL.sub("", sentence))
            continue
        task = match.group("task").strip().rstrip(".")
        who = (match.groupdict().get("who") or "").strip()
        assignee = "" if who.lower() in NON_NAMES else who
        description = task if explicit else content.rstrip(".")
        key = description.lower()
        if len(task) > 3 and key not in seen:
            seen.add(key)
            action_items.append({"description": description[:500], "assignee": assignee})

    summary = " ".join(narrative[:max_sentences]) if narrative else "No content to summarize."
    return SummaryResult(summary=summary, action_items=action_items)


def _call_llm(text: str) -> str:
    import anthropic  # imported lazily so the app runs without the package/key in heuristic mode

    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    prompt = (
        "Summarize this meeting transcript. Reply with ONLY a JSON object with keys "
        '"summary" (2-4 sentences) and "action_items" (list of objects with "description" and "assignee"; '
        'use "" if no assignee).\n\nTranscript:\n' + text
    )
    msg = client.messages.create(
        model=settings.SUMMARIZER_MODEL,
        max_tokens=1000,
        messages=[{"role": "user", "content": prompt}],
    )
    return "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")


def llm_summarize(text: str) -> SummaryResult:
    raw = _call_llm(text).strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    data = json.loads(raw)
    items = [
        {"description": str(i.get("description", ""))[:500], "assignee": str(i.get("assignee", ""))[:100]}
        for i in data.get("action_items", [])
        if i.get("description")
    ]
    return SummaryResult(summary=str(data["summary"]), action_items=items)


def summarize(text: str) -> SummaryResult:
    if settings.SUMMARIZER_BACKEND == "llm" and settings.ANTHROPIC_API_KEY:
        try:
            return llm_summarize(text)
        except Exception:  # network, auth, bad JSON: never fail the request because of the LLM
            logger.exception("LLM summarization failed, falling back to heuristic summarizer")
    return heuristic_summarize(text)
