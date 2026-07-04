from django.db import models
from django.db.models import Q
from core.models import Department
from HodDashboard.models import Subject
from HodDashboard.models import SectionSubjectTeacher
from core.models import CustomUser
# Create your models here.

class Teacher(models.Model):

    name = models.CharField(max_length=100)

    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE
    )

    subjects = models.ManyToManyField(
        Subject
    )

    max_hours_per_day = models.IntegerField(
        default=6
    )

    working_days = models.IntegerField(
        default=5
    )

    role = models.CharField(
        default='teacher',
        max_length=20
    )

    def remaining_hours(self):
        total_allowed_hours = (
            self.max_hours_per_day * self.working_days
        )

        assignments = SectionSubjectTeacher.objects.filter(
            Q(teacher=self) | Q(assistant_teacher=self)
        )

        assigned_hours = sum(
            assignment.subject.weekly_hours
            for assignment in assignments
        )

        return total_allowed_hours - assigned_hours

    def max_weekly_hours(self):
        return self.max_hours_per_day * self.working_days

    def allotted_weekly_hours(self):
        assignments = SectionSubjectTeacher.objects.filter(
            Q(teacher=self) | Q(assistant_teacher=self)
        )

        total = sum(
            assignment.subject.weekly_hours
            for assignment in assignments
        )

        return total

    def __str__(self):
        return self.name