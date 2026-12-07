from django.test import TestCase, Client
from unittest.mock import patch
from .services import WeatherService

class WeatherViewTest(TestCase):
    def setUp(self):
        self.client = Client()
    
    @patch('weather.services.WeatherService.get_current_weather')
    @patch('weather.services.WeatherService.get_forecast')
    def test_search_city(self, mock_forecast, mock_current):
        mock_current.return_value = {'city': 'London', 'temp': 15}
        mock_forecast.return_value = []
        
        response = self.client.get('/?city=London')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'London')
    
    def test_missing_city_shows_form(self):
        response = self.client.get('/')
        self.assertNotContains(response, 'London')