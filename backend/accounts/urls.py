from django.urls import path

from . import views

urlpatterns = [
    path("me/", views.MeView.as_view()),
    path("register/", views.RegisterView.as_view()),
    path("login/", views.LoginView.as_view()),
    path("logout/", views.LogoutView.as_view()),
    path("settings/", views.SettingsView.as_view()),
    path("settings/test-key/", views.KeyTestView.as_view()),
    path("delete-account/", views.DeleteAccountView.as_view()),
]
