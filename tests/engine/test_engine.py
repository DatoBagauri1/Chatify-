"""
Engine tests avoid downloading the real sentence-transformers model by
mocking _get_st_model(). TF-IDF tests run with no mocking (scikit-learn only).
"""
import numpy as np
import pytest
from unittest.mock import MagicMock, patch

from bots.models import KnowledgeEntry


@pytest.mark.django_db
class TestEngineEmbeddingsMode:
    """Test the embeddings code path with a mocked sentence-transformers model."""

    def _inject_embedding(self, entry, vec):
        KnowledgeEntry.objects.filter(pk=entry.pk).update(embedding=vec)
        entry.refresh_from_db()

    def test_returns_correct_answer_above_threshold(self, settings, bot_a, knowledge_entry):
        settings.BOT_ENGINE = "embeddings"
        settings.EMBEDDING_THRESHOLD = 0.45

        # Give the entry an all-ones vector
        ones = [1.0] * 384
        self._inject_embedding(knowledge_entry, ones)

        with patch("engine.service._get_st_model") as mock_model_fn:
            mock_model = MagicMock()
            # Query vector identical to entry → cosine = 1.0
            mock_model.encode.return_value = np.array(ones, dtype=np.float32)
            mock_model_fn.return_value = mock_model

            import importlib
            import engine.service as svc
            # Reset cached model so our mock takes effect
            svc._st_model = None

            from engine.service import answer
            reply, entry, score = answer(bot_a, "opening hours")

        assert score >= 0.45
        assert entry is not None
        assert reply == knowledge_entry.answer

    def test_returns_fallback_below_threshold(self, settings, bot_a, knowledge_entry):
        settings.BOT_ENGINE = "embeddings"
        settings.EMBEDDING_THRESHOLD = 0.45

        ones = [1.0] * 384
        self._inject_embedding(knowledge_entry, ones)

        with patch("engine.service._get_st_model") as mock_model_fn:
            mock_model = MagicMock()
            # Orthogonal vector → cosine = 0
            ortho = [0.0] * 384
            ortho[0] = 1.0  # entry is all-1s, query is e_0 → dot = 1, but norm(entry)=sqrt(384)
            # Force actual zero cosine by making dot product zero
            # entry = [1]*384, query = [1,0,0,...,0,-1,0,...,0] won't work cleanly.
            # Simplest: use a zero vector (norm=0 → cosine returns 0.0)
            mock_model.encode.return_value = np.zeros(384, dtype=np.float32)
            mock_model_fn.return_value = mock_model

            import engine.service as svc
            svc._st_model = None

            from engine.service import answer
            reply, entry, score = answer(bot_a, "zzzzz unrelated")

        assert reply == bot_a.fallback_message
        assert entry is None

    def test_no_entries_returns_fallback(self, settings, bot_a):
        settings.BOT_ENGINE = "embeddings"
        # bot_a has no entries (knowledge_entry fixture not used here)

        import engine.service as svc
        svc._st_model = None

        with patch("engine.service._get_st_model"):
            from engine.service import answer
            reply, entry, score = answer(bot_a, "anything")

        assert reply == bot_a.fallback_message
        assert entry is None
        assert score == 0.0


@pytest.mark.django_db
class TestEngineTfidfMode:
    """TF-IDF tests use no mocks — scikit-learn is ultra-light."""

    def test_tfidf_returns_matching_answer(self, settings, bot_a, knowledge_entry):
        settings.BOT_ENGINE = "tfidf"
        settings.EMBEDDING_THRESHOLD = 0.01  # low threshold for TF-IDF keyword match

        from engine.service import _tfidf_cache, answer
        _tfidf_cache.clear()

        reply, entry, score = answer(bot_a, "opening hours")
        assert entry is not None
        assert reply == knowledge_entry.answer

    def test_tfidf_returns_fallback_for_unrelated_query(self, settings, bot_a, knowledge_entry):
        settings.BOT_ENGINE = "tfidf"
        settings.EMBEDDING_THRESHOLD = 0.45

        from engine.service import _tfidf_cache, answer
        _tfidf_cache.clear()

        reply, entry, score = answer(bot_a, "xyzzy foobar qwerty")
        assert reply == bot_a.fallback_message

    def test_tfidf_fallback_when_no_entries(self, settings, bot_a):
        settings.BOT_ENGINE = "tfidf"

        from engine.service import _tfidf_cache, answer
        _tfidf_cache.clear()

        reply, entry, score = answer(bot_a, "anything")
        assert reply == bot_a.fallback_message
        assert entry is None
