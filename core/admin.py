from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Contact,
    CustomUser,
    Department,
    Program,
)


# ======================================================
# ADMIN SITE CONFIGURATION
# Keep this only in one admin.py file.
# ======================================================

admin.site.site_header = "Timetable Scheduler Admin"
admin.site.site_title = "Timetable Scheduler Admin Portal"
admin.site.index_title = "Welcome to Timetable Scheduler Admin"


# ======================================================
# DEPARTMENT ADMIN
# ======================================================

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "name",
    )

    search_fields = (
        "name",
    )

    ordering = (
        "name",
    )

    list_per_page = 25


# ======================================================
# PROGRAM ADMIN
#
# Program code is not used.
# ======================================================

@admin.register(Program)
class ProgramAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "name",
        "department",
        "duration_years",
        "is_active",
    )

    list_filter = (
        "department",
        "duration_years",
        "is_active",
    )

    search_fields = (
        "name",
        "department__name",
    )

    ordering = (
        "department__name",
        "name",
    )

    list_select_related = (
        "department",
    )

    list_editable = (
        "is_active",
    )

    list_per_page = 25


# ======================================================
# CUSTOM USER ADMIN
# ======================================================

@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):

    model = CustomUser

    list_display = (
        "username",
        "first_name",
        "last_name",
        "email",
        "role",
        "department",
        "is_staff",
        "is_active",
    )

    list_filter = (
        "role",
        "department",
        "is_staff",
        "is_active",
    )

    search_fields = (
        "username",
        "first_name",
        "last_name",
        "email",
        "department__name",
    )

    ordering = (
        "username",
    )

    list_select_related = (
        "department",
    )

    list_per_page = 25


    # ==================================================
    # EDIT EXISTING USER
    # ==================================================

    fieldsets = UserAdmin.fieldsets + (

        (
            "Extra Information",
            {
                "fields": (
                    "role",
                    "department",
                )
            },
        ),

    )


    # ==================================================
    # ADD NEW USER
    #
    # Name is entered here.
    # ==================================================

    add_fieldsets = UserAdmin.add_fieldsets + (

        (
            "Personal & Role Information",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                    "department",
                )
            },
        ),

    )


# ======================================================
# CONTACT ADMIN
# ======================================================

@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):

    list_display = (
        "full_name",
        "email",
        "subject",
        "created_at",
    )

    list_filter = (
        "created_at",
    )

    search_fields = (
        "full_name",
        "email",
        "subject",
        "message",
    )

    ordering = (
        "-created_at",
    )

    date_hierarchy = "created_at"

    list_per_page = 25