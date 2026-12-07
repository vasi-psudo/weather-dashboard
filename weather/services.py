# weather/services.py
import requests
from django.core.cache import cache
from django.conf import settings
import logging

logger = logging.getLogger(__name__)

class WeatherService:
    BASE_URL = "https://api.openweathermap.org/data/2.5"
    
    def __init__(self, api_key=None):
        self.api_key = api_key or settings.OPENWEATHER_API_KEY
    
    def get_current_weather(self, city):
        cache_key = f"current_{city.lower()}"
        cached = cache.get(cache_key)
        if cached:
            return cached
        
        url = f"{self.BASE_URL}/weather"
        params = {
            'q': city,
            'appid': self.api_key,
            'units': 'metric'
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            # Transform to a simpler dict
            result = {
                'city': data['name'],
                'country': data['sys']['country'],
                'temp': round(data['main']['temp']),
                'feels_like': round(data['main']['feels_like']),
                'humidity': data['main']['humidity'],
                'wind_speed': data['wind']['speed'],
                'pressure': data['main']['pressure'],
                'description': data['weather'][0]['description'],
                'icon': data['weather'][0]['icon'],
            }
            cache.set(cache_key, result, 600)  # cache for 10 minutes
            return result
        except requests.exceptions.RequestException as e:
            logger.error(f"Current weather error for {city}: {e}")
            raise
    
    def get_forecast(self, city):
        cache_key = f"forecast_{city.lower()}"
        cached = cache.get(cache_key)
        if cached:
            return cached
        
        url = f"{self.BASE_URL}/forecast"
        params = {
            'q': city,
            'appid': self.api_key,
            'units': 'metric'
        }
        try:
            resp = requests.get(url, params=params, timeout=10)
            resp.raise_for_status()
            data = resp.json()
            # Process daily aggregates (noon temp, min/max)
            daily = {}
            for item in data['list']:
                date = item['dt_txt'].split()[0]
                if date not in daily:
                    daily[date] = {
                        'temps': [],
                        'icons': [],
                        'descriptions': []
                    }
                daily[date]['temps'].append(item['main']['temp'])
                daily[date]['icons'].append(item['weather'][0]['icon'])
                daily[date]['descriptions'].append(item['weather'][0]['description'])
            
            forecast_list = []
            for idx, (date, values) in enumerate(sorted(daily.items())):
                if idx >= 5:
                    break
                forecast_list.append({
                    'date': date,
                    'min_temp': round(min(values['temps'])),
                    'max_temp': round(max(values['temps'])),
                    'icon': values['icons'][len(values['icons'])//2],
                    'description': values['descriptions'][0],
                })
            cache.set(cache_key, forecast_list, 600)
            return forecast_list
        except requests.exceptions.RequestException as e:
            logger.error(f"Forecast error for {city}: {e}")
            raise