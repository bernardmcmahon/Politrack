from django.urls import path
from . import views

app_name = "politician"

urlpatterns = [
    path("", views.home, name="home"),
    path("politicians/", views.politician_list, name="politician-list"),
    path("politicians/create/", views.politician_create, name="create"),
    path("politicians/<int:pk>/", views.politician_detail, name="detail"),
    path("politicians/<int:pk>/edit/", views.politician_edit, name="edit"),
    path("politicians/<int:pk>/delete/", views.politician_delete, name="delete"),
    # Parliamentary sessions
    path("parliaments/", views.parliament_list, name="parliament-list"),
    path("parliaments/<str:house_code>/<int:house_no>/", views.parliament_detail, name="parliament-detail"),
    # Committees
    path("committees/", views.committee_list, name="committee-list"),
    path("committees/<str:house_code>/<int:house_no>/<str:committee_code>/", views.committee_detail, name="committee-detail"),
]
