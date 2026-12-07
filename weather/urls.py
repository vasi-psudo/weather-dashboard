from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.weather_view, name='weather'),       
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', auth_views.LogoutView.as_view(next_page='/login/'), name='logout'),
    path('profile/', views.profile, name='profile'),
    path('weather-by-coords/', views.weather_by_coords, name='weather_by_coords'),
    path('weather-from-coords/', views.weather_from_coords, name='weather_from_coords'),
    path('add-favorite/', views.add_favorite, name='add_favorite'),
    path('remove-favorite/', views.remove_favorite, name='remove_favorite'),
    path('list-favorites/', views.list_favorites, name='list_favorites'),
]