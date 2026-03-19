from django.urls import path
from . import views

app_name = "elections"

urlpatterns = [
    path("", views.election_list, name="list"),
    path("create/", views.election_create, name="create"),
    path("<int:pk>/", views.election_detail, name="detail"),
    path("<int:pk>/edit/", views.election_edit, name="edit"),
    path("<int:pk>/delete/", views.election_delete, name="delete"),
    path("<int:pk>/candidates/add/", views.add_candidate, name="add-candidate"),
    path("<int:pk>/candidates/<int:candidacy_pk>/remove/", views.remove_candidate, name="remove-candidate"),
    path("<int:pk>/candidates/<int:candidacy_pk>/result/", views.update_result, name="update-result"),
]
