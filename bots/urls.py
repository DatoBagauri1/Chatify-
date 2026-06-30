from django.urls import path

from .views import (
    BotActivateView,
    BotCreateView,
    BotDeleteView,
    BotListView,
    BotUpdateView,
    FaqGenerateView,
    FaqSaveView,
    KnowledgeBulkAddView,
    KnowledgeCreateView,
    KnowledgeDeleteView,
    KnowledgeListView,
    KnowledgeUpdateView,
)

urlpatterns = [
    path("", BotListView.as_view(), name="bot-list"),
    path("create/", BotCreateView.as_view(), name="bot-create"),
    path("<int:pk>/edit/", BotUpdateView.as_view(), name="bot-update"),
    path("<int:pk>/delete/", BotDeleteView.as_view(), name="bot-delete"),
    path("<int:pk>/activate/", BotActivateView.as_view(), name="bot-activate"),
    path("<int:bot_pk>/knowledge/", KnowledgeListView.as_view(), name="knowledge-list"),
    path("<int:bot_pk>/knowledge/add/", KnowledgeCreateView.as_view(), name="knowledge-create"),
    path("<int:bot_pk>/knowledge/bulk-add/", KnowledgeBulkAddView.as_view(), name="knowledge-bulk-add"),
    path("<int:bot_pk>/knowledge/generate/", FaqGenerateView.as_view(), name="faq-generate"),
    path("<int:bot_pk>/knowledge/save-generated/", FaqSaveView.as_view(), name="faq-save"),
    path("<int:bot_pk>/knowledge/<int:pk>/edit/", KnowledgeUpdateView.as_view(), name="knowledge-update"),
    path("<int:bot_pk>/knowledge/<int:pk>/delete/", KnowledgeDeleteView.as_view(), name="knowledge-delete"),
]
