# review_core/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Web interface (optional)
    path('', views.home, name='home'),
    path('result/<int:review_id>/', views.result_page, name='result_page'),
    
    # API endpoints for React frontend
    path('api/reviews/', views.api_reviews_list, name='api_reviews_list'),
    path('api/review/', views.api_review, name='api_review'),
    path('api/review/<int:review_id>/', views.api_review_status, name='api_review_status'),
    path('api/review/<int:review_id>/delete/', views.api_review_delete, name='api_review_delete'),
    path('api/review/<int:review_id>/re-evaluate/', views.api_review_reevaluate, name='api_review_reevaluate'),
]