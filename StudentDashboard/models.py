from django.db import models

from core.models import CustomUser
from HodDashboard.models import Section


class Student(models.Model):

    user = models.OneToOneField(
        CustomUser,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="student_profile",
    )

    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        related_name="students",
    )

    student_name = models.CharField(
        max_length=100,
    )

    # Automatically kept the same as username.
    student_code = models.CharField(
        max_length=150,
        unique=True,
    )

    password_text = models.CharField(
        max_length=100,
        blank=True,
    )

    role = models.CharField(
        max_length=20,
        default="student",
    )


    # ==================================================
    # SAVE
    #
    # Automatically synchronize:
    #
    # student_code = user.username
    # student_name = user's full name
    # role = student
    # ==================================================

    def save(self, *args, **kwargs):

        if self.user_id:

            # Username and Student Code are always same.
            self.student_code = self.user.username


            # Take Student Name from CustomUser.
            full_name = (
                self.user.get_full_name().strip()
            )

            if full_name:

                self.student_name = full_name

            else:

                self.student_name = self.user.username


            # Keep correct role.
            self.role = "student"


        super().save(*args, **kwargs)


    def __str__(self):

        program_name = (

            self.section.program.name

            if (
                self.section
                and self.section.program
            )

            else "No Program Assigned"
        )


        section_name = (

            self.section.section_name

            if self.section

            else "No Section Assigned"
        )


        return (

            f"{self.student_name} - "
            f"{self.student_code} - "
            f"{program_name} - "
            f"Section {section_name}"

        )


    class Meta:

        ordering = (
            "student_name",
            "student_code",
        )