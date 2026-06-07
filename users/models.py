from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    photo = models.ImageField(upload_to='users/%Y/%m/%d/', blank=True, null=True, verbose_name='Фотография')
    date_birth = models.DateField(blank=True, null=True, verbose_name='Дата рождения')
    is_social_auth_user = models.BooleanField(default=False, verbose_name='Авторизация через соцсети')

    class Meta:
        permissions = [
            ('social_auth', 'Может помечать пользователей как вошедших через соц сети'),
        ]
