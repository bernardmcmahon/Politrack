from django.urls import path
from . import views

app_name = "politician"

urlpatterns = [
    path("", views.home, name="home"),
    path("htmx/politicians/", views.politician_list, name="politician-list"),
]
