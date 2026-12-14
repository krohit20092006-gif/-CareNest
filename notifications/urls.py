from django.urls import path
from . import views

urlpatterns = [
    path("notifications/", views.notifications_page, name="notifications"),
    path("alerts/", views.alerts_page, name="alerts"),
    path("sos/", views.sos_page, name="sos"),
    path("api/notifications/poll/", views.poll),
    path("api/push/key/", views.vapid_public_key),
    path("api/push/register/", views.register_push),
    path("api/doses/pending/", views.pending_dose),
    path("carenest-sw.js", views.service_worker),
    path("api/notifications/read-all/", views.read_all),
    path("api/notifications/<int:pk>/read/", views.read_one),
    path("api/sos/", views.send_sos),
    path("api/sos/<int:pk>/resolve/", views.resolve_sos),
]
