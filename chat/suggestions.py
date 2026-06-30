"""Suggestion-chip sampling for the public chat — pure local data, no AI calls.

The pool for a bot is its AI-drafted ``suggested_questions`` UNION every
``KnowledgeEntry.question``, deduplicated case-insensitively. Sampling never
contacts Gemini or any external service; it only reads rows already stored.
"""
import random

from bots.models import KnowledgeEntry

# Cap on a chip row (the established maximum) and the minimum needed to bother
# showing one — fewer than this and we hide the row gracefully instead of
# rendering a lone, sparse chip.
CHIP_LIMIT = 6
CHIP_MINIMUM = 2


def build_pool(bot):
    """Deduped (case-insensitive) suggestion pool for ``bot``.

    AI ``suggested_questions`` come first, then KnowledgeEntry questions fill
    in — the same ordering the initial chip row has always used.
    """
    pool = []
    seen = set()
    candidates = list(bot.suggested_questions or [])
    candidates += list(
        KnowledgeEntry.objects.filter(bot=bot).values_list("question", flat=True)
    )
    for question in candidates:
        text = (question or "").strip()
        key = text.lower()
        if key and key not in seen:
            seen.add(key)
            pool.append(text)
    return pool


def initial_chips(bot, limit=CHIP_LIMIT):
    """Ordered, capped chip list for first paint (suggested → knowledge)."""
    return build_pool(bot)[:limit]


def sample_chips(bot, asked_lower, limit=CHIP_LIMIT, minimum=CHIP_MINIMUM):
    """A freshly shuffled chip set for an in-progress conversation.

    ``asked_lower`` is the set of already-asked question texts (lowercased) for
    this session; matching pool items are excluded so a question the visitor
    just asked doesn't immediately reappear as a "suggestion". If excluding
    asked questions empties the pool, we fall back to the full pool rather than
    showing nothing. If the result is too small to be meaningful (< ``minimum``)
    we return an empty list so the caller hides the row gracefully.
    """
    pool = build_pool(bot)
    remaining = [q for q in pool if q.strip().lower() not in asked_lower]
    if not remaining:
        # Everything's been asked — fall back to the full pool.
        remaining = pool
    random.shuffle(remaining)
    chosen = remaining[:limit]
    if len(chosen) < minimum:
        return []
    return chosen
