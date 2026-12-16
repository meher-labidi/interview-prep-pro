from django.urls import path

from . import views

urlpatterns = [
    path("", views.InterviewListCreateView.as_view()),
    path("<int:pk>/", views.InterviewDetailView.as_view()),
    path("<int:pk>/answer/", views.AnswerView.as_view()),
    path("<int:pk>/finish/", views.FinishView.as_view()),
]
