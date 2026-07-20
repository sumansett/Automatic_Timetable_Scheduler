from django.db import models
from django.db.models import Q

from core.models import CustomUser, Department
from HodDashboard.models import Subject, SectionSubjectTeacher


# ======================================================
# TEACHER
# ======================================================

class Teacher(models.Model):

    name = models.CharField(
        max_length=100
    )

    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="teacher_profile"
    )

    # Teacher belongs to a department.
    # A teacher may teach subjects from multiple programs
    # under the same department.
    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        related_name="teachers"
    )

    # Subjects are selected from Admin-created subjects.
    #
    # A teacher may teach subjects belonging to
    # different programs within the same department.
    subjects = models.ManyToManyField(
        Subject,
        related_name="teachers",
        blank=True
    )

    max_hours_per_day = models.PositiveIntegerField(
        default=6
    )

    working_days = models.PositiveIntegerField(
        default=5
    )

    role = models.CharField(
        default="teacher",
        max_length=20
    )


    # ==================================================
    # MAXIMUM WEEKLY HOURS
    # ==================================================

    def max_weekly_hours(self):

        return (
            self.max_hours_per_day
            * self.working_days
        )


    # ==================================================
    # ALLOTTED WEEKLY HOURS
    # ==================================================

    def allotted_weekly_hours(self):

        assignments = SectionSubjectTeacher.objects.filter(
            Q(teacher=self)
            | Q(assistant_teacher=self)
        ).select_related(
            "subject"
        )

        total = sum(
            assignment.subject.weekly_hours
            for assignment in assignments
        )

        return total


    # ==================================================
    # REMAINING HOURS
    # ==================================================

    def remaining_hours(self):

        remaining = (
            self.max_weekly_hours()
            - self.allotted_weekly_hours()
        )

        return max(remaining, 0)


    def __str__(self):

        return (
            f"{self.name} - "
            f"{self.department.name}"
        )