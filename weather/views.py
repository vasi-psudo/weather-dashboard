import requests
from django.shortcuts import render, redirect
from django.contrib.auth import login as auth_login, authenticate
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods, require_POST
from django.contrib import messages
from .models import UserFavorite
import json
import logging

logger = logging.getLogger(__name__)

# ---------- AUTHENTICATION VIEWS ----------
def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            return redirect('weather')
    else:
        form = AuthenticationForm()
    return render(request, 'registration/login.html', {'form': form})

def register_view(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            auth_login(request, user)  # auto-login after registration
            return redirect('weather')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

@login_required
def profile(request):
    return render(request, 'registration/profile.html')

# ---------- WEATHER VIEWS ----------
@login_required
@require_http_methods(['GET'])
def weather_view(request):
    city = request.GET.get('city', '')
    unit = request.GET.get('unit', request.session.get('unit', 'metric'))
    request.session['unit'] = unit

    weather_data = None
    forecast_data = None
    error_message = None

    if city:
        api_key = settings.OPENWEATHER_API_KEY
        current_url = f'https://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric'
        forecast_url = f'https://api.openweathermap.org/data/2.5/forecast?q={city}&appid={api_key}&units=metric'

        try:
            # Current weather
            current_resp = requests.get(current_url)
            current_resp.raise_for_status()
            current_data = current_resp.json()

            weather_data = {
                'city': current_data['name'],
                'country': current_data['sys']['country'],
                'temp': round(current_data['main']['temp']),
                'feels_like': round(current_data['main']['feels_like']),
                'humidity': current_data['main']['humidity'],
                'wind_speed': current_data['wind']['speed'],
                'pressure': current_data['main']['pressure'],
                'description': current_data['weather'][0]['description'],
                'icon': current_data['weather'][0]['icon'],
            }

            # Forecast processing
            forecast_resp = requests.get(forecast_url)
            forecast_resp.raise_for_status()
            forecast_data_raw = forecast_resp.json()

            daily_forecasts = {}
            for item in forecast_data_raw['list']:
                date_str = item['dt_txt'].split()[0]
                if date_str not in daily_forecasts:
                    daily_forecasts[date_str] = {
                        'temps': [], 'icons': [], 'descriptions': [], 'date': date_str
                    }
                daily_forecasts[date_str]['temps'].append(item['main']['temp'])
                daily_forecasts[date_str]['icons'].append(item['weather'][0]['icon'])
                daily_forecasts[date_str]['descriptions'].append(item['weather'][0]['description'])

            forecast_list = []
            for idx, (date, values) in enumerate(sorted(daily_forecasts.items())):
                if idx >= 5:
                    break
                forecast_list.append({
                    'date': date,
                    'min_temp': round(min(values['temps'])),
                    'max_temp': round(max(values['temps'])),
                    'icon': values['icons'][len(values['icons']) // 2],
                    'description': values['descriptions'][0],
                })
            forecast_data = forecast_list

            # Unit conversion
            def celsius_to_fahrenheit(c):
                return round(c * 9/5 + 32)

            if unit == 'imperial' and weather_data:
                weather_data['temp'] = celsius_to_fahrenheit(weather_data['temp'])
                weather_data['feels_like'] = celsius_to_fahrenheit(weather_data['feels_like'])
                for day in forecast_data:
                    day['min_temp'] = celsius_to_fahrenheit(day['min_temp'])
                    day['max_temp'] = celsius_to_fahrenheit(day['max_temp'])

            # Recent cities
            recent = request.session.get('recent_cities', [])
            if city not in recent:
                recent.insert(0, city)
                if len(recent) > 5:
                    recent.pop()
                request.session['recent_cities'] = recent

        except requests.exceptions.RequestException as e:
            error_message = f"Could not retrieve weather data. Please check city name or API key. ({e})"
            logger.exception(f"API error for city '{city}': {e}")

    context = {
        'city': city,
        'weather': weather_data,
        'forecast': forecast_data,
        'error': error_message,
        'unit': unit,
        'recent_cities': request.session.get('recent_cities', []),
    }

    if forecast_data:
        context['forecast_dates'] = [day['date'] for day in forecast_data]
        context['max_temps'] = [day['max_temp'] for day in forecast_data]
        context['min_temps'] = [day['min_temp'] for day in forecast_data]

    # Favourites list for the authenticated user
    if request.user.is_authenticated:
        context['favorite_cities'] = list(UserFavorite.objects.filter(user=request.user).values_list('city_name', flat=True))
    else:
        context['favorite_cities'] = []

    return render(request, 'weather/index.html', context)

# ---------- FAVOURITES API ----------
@login_required
@require_POST
def add_favorite(request):
    try:
        data = json.loads(request.body)
        city = data.get('city')
        if not city:
            return JsonResponse({'error': 'City name required'}, status=400)
        obj, created = UserFavorite.objects.get_or_create(user=request.user, city_name=city)
        return JsonResponse({'status': 'added' if created else 'already exists'})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
@require_POST
def remove_favorite(request):
    try:
        data = json.loads(request.body)
        city = data.get('city')
        if not city:
            return JsonResponse({'error': 'City name required'}, status=400)
        UserFavorite.objects.filter(user=request.user, city_name=city).delete()
        return JsonResponse({'status': 'removed'})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

@login_required
def list_favorites(request):
    favorites = UserFavorite.objects.filter(user=request.user).values_list('city_name', flat=True)
    return JsonResponse({'favorites': list(favorites)})

# ---------- COORDINATE WEATHER ENDPOINTS ----------
@login_required
def weather_from_coords(request):
    lat = request.GET.get('lat')
    lon = request.GET.get('lon')
    if not lat or not lon:
        return JsonResponse({'error': 'Missing coordinates'}, status=400)

    api_key = settings.OPENWEATHER_API_KEY
    geo_url = f'http://api.openweathermap.org/geo/1.0/reverse?lat={lat}&lon={lon}&limit=1&appid={api_key}'
    city_name = "Unknown Location"
    try:
        geo_resp = requests.get(geo_url, timeout=5)
        if geo_resp.ok:
            geo_data = geo_resp.json()
            if geo_data:
                city_name = geo_data[0].get('name', 'Unknown Location')
    except Exception:
        pass

    weather_url = f'https://api.openweathermap.org/data/2.5/weather?lat={lat}&lon={lon}&appid={api_key}&units=metric'
    try:
        weather_resp = requests.get(weather_url, timeout=10)
        weather_resp.raise_for_status()
        weather_data = weather_resp.json()

        formatted_data = {
            'city': city_name,
            'country': weather_data['sys']['country'],
            'temp': round(weather_data['main']['temp']),
            'feels_like': round(weather_data['main']['feels_like']),
            'humidity': weather_data['main']['humidity'],
            'wind_speed': weather_data['wind']['speed'],
            'pressure': weather_data['main']['pressure'],
            'description': weather_data['weather'][0]['description'],
            'icon': weather_data['weather'][0]['icon'],
        }
        return JsonResponse(formatted_data)
    except requests.exceptions.RequestException as e:
        return JsonResponse({'error': f'Failed to fetch weather: {e}'}, status=500)

@login_required
def weather_by_coords(request):
    lat = request.GET.get('lat')
    lon = request.GET.get('lon')
    if not lat or not lon:
        return JsonResponse({'error': 'Missing lat/lon'}, status=400)

    api_key = settings.OPENWEATHER_API_KEY
    geo_url = f'http://api.openweathermap.org/geo/1.0/reverse?lat={lat}&lon={lon}&limit=1&appid={api_key}'
    try:
        resp = requests.get(geo_url, timeout=5)
        resp.raise_for_status()
        data = resp.json()
        if data:
            city = data[0].get('name')
            return JsonResponse({'city': city})
        else:
            return JsonResponse({'error': 'No city found'}, status=404)
    except Exception as e:
        logger.exception(f"Reverse geocoding error: {e}")
        return JsonResponse({'error': str(e)}, status=500)