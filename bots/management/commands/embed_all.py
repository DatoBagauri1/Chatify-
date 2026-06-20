from django.core.management.base import BaseCommand

from bots.models import KnowledgeEntry
from engine.service import embed_text


class Command(BaseCommand):
    help = "Compute and persist embeddings for all KnowledgeEntry objects that lack one."

    def handle(self, *args, **options):
        entries = KnowledgeEntry.objects.filter(embedding=None)
        total = entries.count()
        if total == 0:
            self.stdout.write("All entries already have embeddings.")
            return

        self.stdout.write(f"Embedding {total} entries …")
        done = 0
        for entry in entries.iterator():
            embedding = embed_text(entry.question)
            KnowledgeEntry.objects.filter(pk=entry.pk).update(embedding=embedding)
            done += 1
            if done % 10 == 0:
                self.stdout.write(f"  {done}/{total}")

        self.stdout.write(self.style.SUCCESS(f"Done. Embedded {done} entries."))
