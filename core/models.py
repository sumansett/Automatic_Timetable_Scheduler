from django.db import models
from django.contrib.auth.models import AbstractUser


# ======================================================
# DEPARTMENT
# Created and managed by Admin only
# ======================================================

class Department(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
    )

    def __str__(self):
        return self.name

    class Meta:
        ordering = [
            "name"
        ]


# ======================================================
# PROGRAM
# Created and managed by Admin only
#
# Examples:
# Department: Computer Science and Engineering
#
# Programs:
# - B.Tech Data Science
# - B.Tech Cyber Security
# - B.Tech Computer Science
# ======================================================

class Program(models.Model):

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="programs"
    )

    name = models.CharField(
        max_length=150
    )

    duration_years = models.PositiveIntegerField(
        default=4
    )

    is_active = models.BooleanField(
        default=True
    )

    def __str__(self):
        return (
            f"{self.name} - "
            f"{self.department.name}"
        )

    class Meta:

        constraints = [
            models.UniqueConstraint(
                fields=[
                    "department",
                    "name"
                ],
                name="unique_program_name_per_department"
            )
        ]

        ordering = [
            "department__name",
            "name"
        ]

# ======================================================
# CUSTOM USER
# ======================================================

class CustomUser(AbstractUser):

    ROLE_CHOICES = (
        ("superadmin", "Super Admin"),
        ("hod", "HOD"),
        ("teacher", "Teacher"),
        ("student", "Student"),
    )

    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users"
    )

    def __str__(self):
        return self.username


# ======================================================
# CONTACT
# ======================================================

class Contact(models.Model):

    full_name = models.CharField(
        max_length=100
    )

    email = models.EmailField()

    subject = models.CharField(
        max_length=200
    )

    message = models.TextField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def __str__(self):
        return (
            f"{self.full_name} - "
            f"{self.subject}"
        )

    class Meta:
        ordering = [
            "-created_at"
        ]