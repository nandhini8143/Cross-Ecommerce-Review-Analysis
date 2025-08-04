from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('analyze/', views.analyze_reviews, name='analyze_reviews'),
    path('visualize/', views.visualize_reviews, name='visualize_reviews'),
]