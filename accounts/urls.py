from django.urls import path
from . import views

urlpatterns = [
    path("", views.landing, name="landing"),
    path("login/", views.login_page, name="login"),
    path("verify/", views.otp_page, name="verify"),
    path("profile-setup/", views.profile_setup, name="profile_setup"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_page, name="profile"),
    path("settings/", views.settings_page, name="settings"),
    path("api/otp/send/", views.send_otp),
    path("api/otp/verify/", views.verify_otp),
    path("api/profile/", views.update_profile),
]
