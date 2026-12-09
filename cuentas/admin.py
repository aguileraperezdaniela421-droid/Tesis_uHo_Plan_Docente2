from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Institucional', {'fields': ('aga_id', 'debe_cambiar_clave')}),
    )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.debe_cambiar_clave = True
        super().save_model(request, obj, form, change)
