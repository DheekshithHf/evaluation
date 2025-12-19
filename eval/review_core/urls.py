# review_core/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Web interface (optional)
    path('', views.home, name='home'),
    path('result/<int:review_id>/', views.result_page, name='result_page'),
    
    # API endpoints for React frontend
    path('api/review/', views.api_review, name='api_review'),
    path('api/review/<int:review_id>/', views.api_review_status, name='api_review_status'),
]