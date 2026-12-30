"""URL configuration for Kararsızım project."""
from django.contrib import admin
from django.urls import include, path

from polls.views import poll_list

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", poll_list, name="home"),
    path("", include("polls.urls")),
    path("", include("accounts.urls")),
]
