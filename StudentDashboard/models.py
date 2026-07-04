from django.db import models
from django.contrib.auth.models import User
from HodDashboard.models import Section 
# Create your models here.
from django.conf import settings
from core.models import CustomUser
class Student(models.Model):

    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE
    )

    student_name = models.CharField(
        max_length=100
    )

    student_code = models.CharField(
        max_length=50,
        unique=True
    )

    course = models.CharField(
        max_length=100
    )

    password_text = models.CharField(
        max_length=100,
        blank=True
    )
    role = models.CharField(
        max_length=20,
        default='student'
    )


    def __str__(self):
        return self.student_name