"""Lightweight NLP for interview responses: sentiment, themes and pain points.

* Sentiment: lexicon-based polarity in [-1, 1] with negation handling.
* Themes: TF-IDF keyword extraction over the response corpus (scikit-learn),
  falling back to term frequency for very small corpora.
* Pain points: sentences that contain friction/blocker cues.

Works on both rule-based and LLM-generated answers. No external service.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

_POSITIVE = {
    "good", "great", "useful", "happy", "happily", "love", "like", "prefer", "interested",
    "willing", "trust", "trusted", "reliable", "easy", "simple", "smooth", "valuable",
    "value", "convenient", "comfortable", "recommend", "advanced", "quality", "reassuring",
    "attractive", "consistent", "fast", "personalised", "personalized", "excited", "enjoy",
}
_NEGATIVE = {
    "expensive", "slow", "complicated", "difficult", "hard", "cautious", "worried", "worry",
    "concern", "concerned", "risk", "risky", "confusing", "frustrating", "annoying", "bad",
    "poor", "unreliable", "distrust", "abandon", "unsafe", "hidden", "spam", "costly",
    "resist", "annoyed", "disappointed", "waste",
}
_NEGATIONS = {"not", "no", "never", "don't", "dont", "won't", "wouldn't", "isn't", "rather"}
_PAIN_CUES = (
    "give up", "too many", "slow", "expensive", "cautious", "complicated", "hidden",
    "difficult", "worried", "concern", "not pay", "only recommend", "essential before",
    "need clear", "rather than", "would not",
)
_STOPWORDS = {
    "i", "me", "my", "a", "an", "the", "and", "or", "if", "it", "is", "are", "to", "of",
    "in", "for", "on", "with", "be", "would", "will", "that", "this", "as", "at", "so",
    "but", "by", "from", "about", "much", "more", "very", "can", "do", "usually", "what",
    "before", "after", "have", "has", "they", "them", "their", "its", "am", "was", "than",
    "some", "any", "make", "makes", "making", "also", "just", "while", "little", "long",
    "lot", "means", "prefer", "product", "products", "experience", "using",
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z']+", str(text).lower())


def sentiment_score(text: str) -> float:
    """Polarity in [-1, 1]; negation flips the next sentiment word."""
    tokens = _tokens(text)
    score = 0
    hits = 0
    negate = False
    for token in tokens:
        if token in _NEGATIONS:
            negate = True
            continue
        polarity = 1 if token in _POSITIVE else -1 if token in _NEGATIVE else 0
        if polarity:
            score += -polarity if negate else polarity
            hits += 1
            negate = False
    if not hits:
        return 0.0
    return round(max(-1.0, min(1.0, score / hits)), 3)


def sentiment_label(score: float) -> str:
    if score >= 0.25:
        return "Positive"
    if score <= -0.25:
        return "Negative"
    return "Neutral"


def pain_points(text: str) -> list[str]:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", str(text)) if part.strip()]
    lowered = [(sentence, sentence.lower()) for sentence in sentences]
    return [sentence for sentence, low in lowered if any(cue in low for cue in _PAIN_CUES)]


def extract_themes(texts: list[str], top_n: int = 10) -> list[dict[str, Any]]:
    """Top keywords/phrases across the corpus with their document frequency."""
    corpus = [str(text) for text in texts if str(text).strip()]
    if not corpus:
        return []
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer

        if len(corpus) < 3:
            raise ValueError("corpus too small for TF-IDF")
        vectorizer = TfidfVectorizer(
            stop_words=list(_STOPWORDS), ngram_range=(1, 2), min_df=1, max_features=500,
            token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b",
        )
        matrix = vectorizer.fit_transform(corpus)
        weights = matrix.sum(axis=0).A1
        terms = vectorizer.get_feature_names_out()
        doc_freq = (matrix > 0).sum(axis=0).A1
        ranked = sorted(zip(terms, weights, doc_freq), key=lambda item: item[1], reverse=True)
        return [
            {"theme": term, "weight": round(float(weight), 3), "mentions": int(freq)}
            for term, weight, freq in ranked[:top_n]
        ]
    except (ImportError, ValueError):
        counts = Counter(
            token for text in corpus for token in set(_tokens(text))
            if token not in _STOPWORDS and len(token) > 2
        )
        return [
            {"theme": term, "weight": float(count), "mentions": count}
            for term, count in counts.most_common(top_n)
        ]


def analyze_response(text: str) -> dict[str, Any]:
    score = sentiment_score(text)
    return {"sentiment_score": score, "sentiment": sentiment_label(score), "pain_points": pain_points(text)}


def analyze_corpus(responses: list[dict[str, Any]], text_key: str = "answer") -> dict[str, Any]:
    """Aggregate sentiment, themes and pain points across interview responses."""
    texts = [str(item.get(text_key, "")) for item in responses]
    analyses = [analyze_response(text) for text in texts]
    labels = Counter(item["sentiment"] for item in analyses)
    pains = Counter(point for item in analyses for point in item["pain_points"])
    scores = [item["sentiment_score"] for item in analyses]
    return {
        "responses": len(texts),
        "average_sentiment": round(sum(scores) / len(scores), 3) if scores else 0.0,
        "sentiment_distribution": dict(labels),
        "themes": extract_themes(texts),
        "top_pain_points": [{"pain_point": text, "mentions": count} for text, count in pains.most_common(8)],
        "per_response": analyses,
    }
