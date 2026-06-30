from django.contrib import admin
from django.urls import path, include

from accounts.views import DocsView, LandingView, PricingView, ProductView

urlpatterns = [
    path("", LandingView.as_view(), name="landing"),
    path("product/", ProductView.as_view(), name="product"),
    path("pricing/", PricingView.as_view(), name="pricing"),
    path("docs/", DocsView.as_view(), name="docs"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("businesses/", include("businesses.urls")),
    path("bots/", include("bots.urls")),
    path("b/", include("chat.urls")),
]
