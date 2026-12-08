from django.urls import path
from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("api/analisar", views.analisar_api, name="analisar_api"),
]