"""One-time, onboarding-only AI FAQ drafting via Google Gemini.

This module is invoked ONLY when a business owner clicks "Generate FAQs with
AI". It is never called on the public per-message chat path — visitor messages
are answered entirely by the local engine in ``engine.service`` at zero cost.

The owner reviews and approves the drafted pairs before anything is persisted;
this module only *returns* parsed pairs, it never writes to the database.
"""

import json
import logging
import re

from django.conf import settings

logger = logging.getLogger("engine")

MAX_PAIRS = 25
MAX_QUESTION_LEN = 500  # matches KnowledgeEntry.question max_length
MAX_SUGGESTIONS = 3
MAX_SUGGESTION_LEN = 200

PROMPT_TEMPLATE = """You are helping a business build a customer-support FAQ for an automated chat assistant.

{business_type_line}Read the business description below and produce two things:

1. "faqs": a comprehensive set of question-and-answer pairs covering the realistic range of things a customer might ask. Consider these categories where relevant, plus anything specific to this business:
- Hours and availability
- Location and directions
- Pricing and fees
- Products or services offered
- Policies (returns, cancellations, refunds, warranties)
- Payment methods accepted
- Delivery, shipping, or booking
- How to get in touch (phone, email, etc.)

2. "suggested_questions": exactly 3 starter questions — the most likely/useful questions a real customer of THIS specific business would ask first. Phrase them casually, the way a customer would actually type them into a chat box (short, natural). These will appear as clickable chips.

Guidelines:
- Write each answer in the business's voice, grounded ONLY in the description. Do not invent specific facts (prices, addresses, phone numbers) that are not stated; if a detail is implied but not given, phrase the answer so the customer is guided to ask or check, rather than fabricating it.
- Aim for {target} high-value FAQ pairs. Prefer fewer, genuinely useful questions over padding with filler.
- Keep answers concise (1-3 sentences).

Business description:
\"\"\"
{description}
\"\"\"

Return ONLY a valid JSON object, with no markdown fences and no commentary, in exactly this shape:
{{"faqs": [{{"question": "...", "answer": "..."}}, ...], "suggested_questions": ["...", "...", "..."]}}
"""


class FaqGenerationError(Exception):
    """Raised when generation fails for any reason (config, network, quota,
    or an unparseable response). The message is safe to show to the owner."""


def generate_faqs(description, business_type=""):
    """Call Gemini once and return ``{"faqs": [...], "suggested_questions": [...]}``.

    ``faqs`` is a list of ``{"question", "answer"}`` dicts; ``suggested_questions``
    is a list of up to 3 strings. ``business_type`` (the business's saved
    industry, e.g. "Retail") tailors the questions when provided. Raises
    FaqGenerationError (with an owner-friendly message) on any failure. Never
    persists anything.
    """
    api_key = getattr(settings, "GEMINI_API_KEY", "") or ""
    if not api_key:
        raise FaqGenerationError(
            "AI FAQ generation isn't configured on this server. "
            "You can still add FAQs manually below."
        )

    target = "8-12" if len(description) < 400 else "12-20"
    business_type = (business_type or "").strip()
    business_type_line = ""
    if business_type:
        business_type_line = (
            f'This business operates in the "{business_type}" industry — tailor the '
            f"questions and answers to what customers of a {business_type.lower()} "
            f"business most commonly ask.\n\n"
        )
    prompt = PROMPT_TEMPLATE.format(
        description=description, target=target, business_type_line=business_type_line
    )

    # Missing dependency is a configuration problem, not a network failure —
    # surface it distinctly so it doesn't masquerade as "AI service unreachable".
    try:
        from google import genai
    except ImportError as exc:
        logger.error("google-genai is not installed; cannot generate FAQs.")
        raise FaqGenerationError(
            "AI FAQ generation isn't available on this server "
            "(the google-genai package isn't installed). You can add FAQs manually below."
        ) from exc

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=getattr(settings, "GEMINI_MODEL", "gemini-2.5-flash"),
            contents=prompt,
        )
        raw = getattr(response, "text", None)
    except Exception as exc:  # network, auth, quota/rate-limit, SDK errors
        # Logged (not swallowed) so the real cause is visible in server logs.
        logger.warning("Gemini FAQ generation call failed: %r", exc)
        raise FaqGenerationError(
            "Couldn't reach the AI service right now (it may be busy or rate-limited). "
            "Please try again in a few minutes, or add FAQs manually below."
        ) from exc

    parsed = _parse_response(raw)
    if not parsed["faqs"]:
        logger.warning("Gemini FAQ response could not be parsed into pairs: %r", raw)
        raise FaqGenerationError(
            "The AI returned a response we couldn't read. "
            "Please try again, or add FAQs manually below."
        )
    return parsed


def _try_json(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def _extract_json(text):
    """Pull a JSON value out of model output.

    Handles raw JSON, markdown-fenced JSON (```json ... ```), and JSON embedded
    in surrounding prose (slicing to the outermost object or array). Returns the
    decoded Python value, or None if nothing usable is found.
    """
    if not text or not isinstance(text, str):
        return None

    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()

    data = _try_json(cleaned)
    if data is not None:
        return data

    # Fallback: slice to the outermost JSON structure embedded in prose. Build
    # both object/array candidates and try the one that OPENS earliest first,
    # so a bare array `[{...}]` isn't mistaken for its inner object `{...}`.
    candidates = []
    for open_ch, close_ch in (("[", "]"), ("{", "}")):
        start, end = cleaned.find(open_ch), cleaned.rfind(close_ch)
        if start != -1 and end != -1 and end > start:
            candidates.append((start, cleaned[start : end + 1]))
    for _start, snippet in sorted(candidates, key=lambda c: c[0]):
        data = _try_json(snippet)
        if data is not None:
            return data
    return None


def _coerce_pairs(data):
    """Validate a value into a list of {question, answer} dicts, de-duplicated
    case-insensitively by question (the model occasionally repeats a question)."""
    if not isinstance(data, list):
        return []
    pairs = []
    seen = set()
    for item in data:
        if not isinstance(item, dict):
            continue
        question = str(item.get("question", "")).strip()
        answer = str(item.get("answer", "")).strip()
        if not question or not answer:
            continue
        key = question.lower()
        if key in seen:
            continue
        seen.add(key)
        pairs.append({"question": question[:MAX_QUESTION_LEN], "answer": answer})
    return pairs[:MAX_PAIRS]


def _coerce_suggestions(data):
    """Validate a value into a list of up to 3 unique, non-empty question strings."""
    if not isinstance(data, list):
        return []
    out = []
    seen = set()
    for item in data:
        if isinstance(item, dict):  # tolerate [{"question": "..."}] shape
            item = item.get("question") or item.get("text") or ""
        text = str(item).strip()
        if not text or text.lower() in seen:
            continue
        seen.add(text.lower())
        out.append(text[:MAX_SUGGESTION_LEN])
    return out[:MAX_SUGGESTIONS]


def _parse_response(text):
    """Parse the model output into ``{"faqs": [...], "suggested_questions": [...]}``.

    Accepts the new object shape and, defensively, a bare array of pairs
    (treated as faqs with no suggestions).
    """
    data = _extract_json(text)
    if isinstance(data, dict):
        return {
            "faqs": _coerce_pairs(data.get("faqs")),
            "suggested_questions": _coerce_suggestions(data.get("suggested_questions")),
        }
    return {"faqs": _coerce_pairs(data), "suggested_questions": []}


def _parse_pairs(text):
    """Back-compat helper: parse just the FAQ pairs from model output."""
    return _coerce_pairs(_extract_json(text))
