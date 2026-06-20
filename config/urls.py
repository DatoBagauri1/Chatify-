from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("businesses/", include("businesses.urls")),
    path("bots/", include("bots.urls")),
    path("b/", include("chat.urls")),
]
