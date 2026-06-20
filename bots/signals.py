import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger("engine")


@receiver(post_save, sender="bots.KnowledgeEntry")
def reembed_on_save(sender, instance, **kwargs):
    """Re-embed a KnowledgeEntry whenever it is saved.

    Uses queryset.update() (not instance.save()) so this signal is not
    re-triggered — avoids infinite recursion without boolean guards.

    For tfidf mode, invalidates the per-bot cache so it is rebuilt on the
    next query.
    """
    from django.conf import settings

    mode = getattr(settings, "BOT_ENGINE", "embeddings")

    if mode == "tfidf":
        from engine.service import invalidate_tfidf_cache
        invalidate_tfidf_cache(instance.bot_id)
        return

    try:
        from engine.service import embed_text
        from bots.models import KnowledgeEntry

        embedding = embed_text(instance.question)
        KnowledgeEntry.objects.filter(pk=instance.pk).update(embedding=embedding)
    except Exception:
        logger.exception(
            "Failed to embed KnowledgeEntry pk=%s; entry saved without embedding.",
            instance.pk,
        )
