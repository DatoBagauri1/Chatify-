"""
engine/service.py

Public interface:
    answer(bot, query: str) -> tuple[reply_text, matched_entry | None, score_float]

Modes (controlled by settings.BOT_ENGINE):
    "embeddings"  — sentence-transformers all-MiniLM-L6-v2, cosine similarity
    "tfidf"       — scikit-learn TfidfVectorizer, cosine similarity

Module-level cache: the model / TF-IDF matrices are loaded once per worker process,
never once per request. Do not reload at request time.

RAM notes:
    embeddings mode: ~1–2 GB recommended (model ~90 MB per worker).
    tfidf mode:      negligible.
"""
from __future__ import annotations

import logging

import numpy as np
from django.conf import settings

logger = logging.getLogger("engine")

# ── Module-level singletons ────────────────────────────────────────────────

_st_model = None
_tfidf_cache: dict = {}  # {bot.pk: (vectorizer, matrix, entry_list) | None}

THRESHOLD: float = getattr(settings, "EMBEDDING_THRESHOLD", 0.45)


def _get_st_model():
    global _st_model
    if _st_model is None:
        logger.info("Loading sentence-transformers model all-MiniLM-L6-v2 …")
        from sentence_transformers import SentenceTransformer
        _st_model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Model loaded.")
    return _st_model


# ── Helpers ────────────────────────────────────────────────────────────────

def _cosine(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


# ── Embeddings mode ────────────────────────────────────────────────────────

def embed_text(text: str) -> list[float]:
    """Return an embedding vector (list of floats) for the given text."""
    model = _get_st_model()
    return model.encode(text).tolist()


def _answer_embeddings(bot, query: str):
    from bots.models import KnowledgeEntry

    entries = list(KnowledgeEntry.objects.filter(bot=bot).exclude(embedding=None))
    if not entries:
        return bot.fallback_with_contact(), None, 0.0

    model = _get_st_model()
    query_vec = model.encode(query)

    best_score = -1.0
    best_entry = None
    for entry in entries:
        entry_vec = np.array(entry.embedding, dtype=np.float32)
        score = _cosine(query_vec, entry_vec)
        if score > best_score:
            best_score = score
            best_entry = entry

    if best_score >= THRESHOLD:
        return best_entry.answer, best_entry, best_score
    return bot.fallback_with_contact(), None, best_score


# ── TF-IDF mode ────────────────────────────────────────────────────────────

def _rebuild_tfidf(bot):
    from bots.models import KnowledgeEntry
    from sklearn.feature_extraction.text import TfidfVectorizer

    entries = list(KnowledgeEntry.objects.filter(bot=bot))
    if not entries:
        _tfidf_cache[bot.pk] = None
        return

    corpus = [e.question for e in entries]
    vectorizer = TfidfVectorizer()
    matrix = vectorizer.fit_transform(corpus)
    _tfidf_cache[bot.pk] = (vectorizer, matrix, entries)
    logger.debug("TF-IDF cache rebuilt for bot %s (%d entries)", bot.pk, len(entries))


def invalidate_tfidf_cache(bot_pk: int) -> None:
    _tfidf_cache.pop(bot_pk, None)


def _answer_tfidf(bot, query: str):
    from sklearn.metrics.pairwise import cosine_similarity

    if bot.pk not in _tfidf_cache:
        _rebuild_tfidf(bot)

    cached = _tfidf_cache.get(bot.pk)
    if not cached:
        return bot.fallback_with_contact(), None, 0.0

    vectorizer, matrix, entries = cached
    query_vec = vectorizer.transform([query])
    scores = cosine_similarity(query_vec, matrix).flatten()
    best_idx = int(np.argmax(scores))
    best_score = float(scores[best_idx])

    if best_score >= THRESHOLD:
        return entries[best_idx].answer, entries[best_idx], best_score
    return bot.fallback_with_contact(), None, best_score


# ── Public API ─────────────────────────────────────────────────────────────

def answer(bot, query: str) -> tuple:
    """
    Resolve the best answer for `query` from `bot`'s knowledge base.

    Returns:
        (reply_text: str, matched_entry: KnowledgeEntry | None, score: float)

    If no entry scores above EMBEDDING_THRESHOLD, returns bot.fallback_message,
    None, and the top score encountered.
    """
    mode = getattr(settings, "BOT_ENGINE", "embeddings")
    if mode == "tfidf":
        return _answer_tfidf(bot, query)
    return _answer_embeddings(bot, query)
