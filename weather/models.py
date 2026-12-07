from django.db import models
from django.contrib.auth.models import User

class UserFavorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='favorites')
    city_name = models.CharField(max_length=100)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'city_name')  # one city per user once

    def __str__(self):
        return f"{self.user.username} - {self.city_name}"