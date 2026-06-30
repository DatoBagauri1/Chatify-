from django.urls import path

from .views import BotEmbedView, BotMessageView, BotPageView, ConversationListView

urlpatterns = [
    # conversations/ must come before <slug:slug>/ to avoid slug matching "conversations"
    path("conversations/", ConversationListView.as_view(), name="conversation-list"),
    path("<slug:slug>/", BotPageView.as_view(), name="bot-page"),
    path("<slug:slug>/embed/", BotEmbedView.as_view(), name="bot-embed"),
    path("<slug:slug>/message/", BotMessageView.as_view(), name="bot-message"),
]
