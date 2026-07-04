from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import Contact, CustomUser, Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['id', 'name']


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
   
    model = CustomUser

    list_display = ['username', 'email', 'role', 'department', 'is_staff', 'is_active']
    list_filter = ['role', 'is_staff', 'is_active', 'department']

    fieldsets = UserAdmin.fieldsets + (
        ('Extra Information', {'fields': ('role', 'department')}),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('Extra Information', {'fields': ('role', 'department')}),
    )



#register contact model

admin.site.register(Contact)