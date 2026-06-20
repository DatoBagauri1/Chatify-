from django.urls import path

from .views import BotMessageView, BotPageView

urlpatterns = [
    path("<slug:slug>/", BotPageView.as_view(), name="bot-page"),
    path("<slug:slug>/message/", BotMessageView.as_view(), name="bot-message"),
]
