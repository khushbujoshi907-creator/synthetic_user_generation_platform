"""Memory-aware interview orchestration.

Combines Module 5 (rule-based answers and reasoning), Module 3 (SQLite
memory), the optional Claude provider and text analytics:

1. Recall the persona's earlier answers from memory.
2. Detect a previously asked similar question (token Jaccard >= 0.5) so the
   persona stays consistent across sessions.
3. Generate the answer with Claude when available, otherwise with Module 5.
4. Score sentiment and pain points, then persist the exchange to memory.

Every result records its ``source`` ("claude-..." or "rule-based") so
simulated and model-generated outputs are never confused.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from modules import llm
from modules.module3 import UserMemory
from modules.module5 import SyntheticInterviewEngine, detect_topic
from modules.text_analytics import analyze_response, sentiment_score

_STOP = {"what", "would", "you", "your", "the", "a", "an", "do", "is", "this", "to", "of", "how", "for", "in", "it", "make", "about"}


def _tokens(text: str) -> set[str]:
    return {token for token in re.findall(r"[a-z]+", str(text).lower()) if token not in _STOP}


def find_similar(memories: list[dict[str, Any]], question: str, threshold: float = 0.5) -> dict[str, Any] | None:
    target = _tokens(question)
    best, best_score = None, 0.0
    for memory in memories:
        tokens = _tokens(memory.get("questions") or memory.get("question") or "")
        if not tokens or not target:
            continue
        score = len(tokens & target) / len(tokens | target)
        if score > best_score:
            best, best_score = memory, score
    if best is not None and best_score >= threshold:
        return {**best, "similarity": round(best_score, 2)}
    return None


def interview(
    persona: dict[str, Any],
    question: str,
    use_llm: bool = True,
    remember: bool = True,
    db_path: str | None = None,
) -> dict[str, Any]:
    if not isinstance(persona, dict) or not persona.get("user_id"):
        raise ValueError("Persona must be a dictionary with a user_id.")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question cannot be empty.")
    question = question.strip()
    memory = UserMemory(user_id=persona["user_id"], db_path=db_path)
    past = memory.show_memory()
    recall = find_similar(past, question)

    base = SyntheticInterviewEngine().generate_answer(question, persona)
    generated = llm.persona_answer(persona, question, past) if use_llm else None
    if generated:
        answer, source = generated, f"claude ({llm.MODEL})"
    else:
        answer, source = base["answer"], "rule-based"
        if recall:
            first = answer if answer.startswith("I ") else answer[0].lower() + answer[1:]
            answer = f"As I mentioned before, {first}"

    analysis = analyze_response(answer)
    if remember:
        memory.add_memory(question, answer)
    return {
        **base,
        "answer": answer,
        "source": source,
        "memory_used": len(past),
        "memory_recall": recall,
        "sentiment": analysis["sentiment"],
        "sentiment_score": analysis["sentiment_score"],
        "pain_points": analysis["pain_points"],
        "user_name": persona.get("name", "Synthetic user"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def memory_profile(user_id: str, db_path: str | None = None) -> dict[str, Any]:
    """Summarise what a persona has said: topics, sentiment trend and volume."""
    records = UserMemory(user_id=user_id, db_path=db_path).show_memory()
    if not records:
        return {"records": 0, "topics": {}, "average_sentiment": 0.0, "sentiment_trend": [],
                "first_seen": None, "last_seen": None}
    topics = Counter(detect_topic(record["questions"]) for record in records)
    trend = [
        {"created_at": record["created_at"], "sentiment": sentiment_score(record["answer"]),
         "topic": detect_topic(record["questions"])}
        for record in records
    ]
    return {
        "records": len(records),
        "topics": dict(topics.most_common()),
        "average_sentiment": round(sum(item["sentiment"] for item in trend) / len(trend), 3),
        "sentiment_trend": trend,
        "first_seen": records[0]["created_at"],
        "last_seen": records[-1]["created_at"],
    }
