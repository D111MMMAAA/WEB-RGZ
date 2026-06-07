from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from users.models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'is_social_auth_user')
    list_filter = UserAdmin.list_filter + ('is_social_auth_user',)
    actions = ('mark_as_social_auth_users',)

    fieldsets = UserAdmin.fieldsets + (
        (
            'Дополнительно',
            {
                'fields': ('photo', 'date_birth', 'is_social_auth_user'),
            },
        ),
    )

    @admin.action(description='Пометить как пользователей с социальной авторизацией', permissions=['social_auth'])
    def mark_as_social_auth_users(self, request, queryset):
        updated = queryset.update(is_social_auth_user=True)
        self.message_user(request, f'Обновлено пользователей: {updated}')

    def has_social_auth_permission(self, request):
        return request.user.has_perm('users.social_auth')
