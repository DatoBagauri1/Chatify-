from django.urls import path

from .views import BusinessCreateView, BusinessDeleteView, BusinessListView, BusinessUpdateView

urlpatterns = [
    path("", BusinessListView.as_view(), name="business-list"),
    path("create/", BusinessCreateView.as_view(), name="business-create"),
    path("<int:pk>/edit/", BusinessUpdateView.as_view(), name="business-update"),
    path("<int:pk>/delete/", BusinessDeleteView.as_view(), name="business-delete"),
]
