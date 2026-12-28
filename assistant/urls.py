from django.urls import path

from . import views

app_name = "assistant"
urlpatterns = [
    path("<str:role>/", views.index, name="index"),
    path("<str:role>/send/", views.send, name="send"),
    path("<str:role>/<int:pk>/", views.detail, name="detail"),
]
