from django.urls import path
from . import views

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("medicines/", views.medicines_page, name="medicines"),
    path("history/", views.history_page, name="history"),
    path("refills/", views.refills_page, name="refills"),
    path("adherence/", views.adherence_page, name="adherence"),
    path("reports/", views.reports_page, name="reports"),
    path("api/reports/", views.reports_api),
    path("api/doses/<int:pk>/respond/", views.respond_api),
    path("api/medicines/save/", views.save_medicine),
    path("api/medicines/<int:pk>/save/", views.save_medicine),
    path("api/medicines/<int:pk>/toggle/", views.toggle_medicine),
    path("api/medicines/<int:pk>/delete/", views.delete_medicine),
]
