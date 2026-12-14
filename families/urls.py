from django.urls import path
from . import views

urlpatterns = [
    path("family/", views.family_page, name="family"),
    path("api/family/save/", views.save_member),
    path("api/family/<int:pk>/save/", views.save_member),
    path("api/family/<int:pk>/delete/", views.delete_member),
]
