from django.core.exceptions import ValidationError
from django.db import models

from core.models import Department, Program


# ======================================================
# SUBJECT
# Created and managed by Admin
# ======================================================

class Subject(models.Model):

    YEAR_CHOICES = (
        (1, "1st Year"),
        (2, "2nd Year"),
        (3, "3rd Year"),
        (4, "4th Year"),
    )

    SEMESTER_CHOICES = (
        (1, "Semester 1"),
        (2, "Semester 2"),
        (3, "Semester 3"),
        (4, "Semester 4"),
        (5, "Semester 5"),
        (6, "Semester 6"),
        (7, "Semester 7"),
        (8, "Semester 8"),
    )

    SUBJECT_TYPE_CHOICES = (
        ("theory", "Theory"),
        ("lab", "Lab"),
    )

    # Temporarily nullable for existing database records.
    # Later, after all existing subjects get a program,
    # null=True and blank=True can be removed.
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name="subjects",
        null=True,
        blank=True,
    )

    year = models.IntegerField(
        choices=YEAR_CHOICES,
    )

    semester = models.IntegerField(
        choices=SEMESTER_CHOICES,
    )

    subject_code = models.CharField(
        max_length=20,
    )

    subject_name = models.CharField(
        max_length=150,
    )

    total_hours_in_semester = models.PositiveIntegerField()

    weekly_hours = models.PositiveIntegerField()

    subject_type = models.CharField(
        max_length=10,
        choices=SUBJECT_TYPE_CHOICES,
    )

    def clean(self):

        super().clean()

        # ==============================================
        # YEAR AND SEMESTER VALIDATION
        #
        # Sem 1, 2 -> Year 1
        # Sem 3, 4 -> Year 2
        # Sem 5, 6 -> Year 3
        # Sem 7, 8 -> Year 4
        # ==============================================

        if self.year and self.semester:

            expected_year = (
                self.semester + 1
            ) // 2

            if self.year != expected_year:

                raise ValidationError({
                    "semester": (
                        f"Semester {self.semester} belongs to "
                        f"Year {expected_year}."
                    )
                })

    def __str__(self):

        program_name = (
            self.program.name
            if self.program
            else "No Program Assigned"
        )

        return (
            f"{self.subject_name} - "
            f"{self.subject_code} - "
            f"{program_name} - "
            f"Year {self.year} Sem {self.semester}"
        )

    class Meta:

        constraints = [

            # Same subject code cannot be repeated
            # within the same Program.
            models.UniqueConstraint(
                fields=[
                    "program",
                    "subject_code",
                ],
                name="unique_subject_code_per_program",
            ),

            # Same subject name cannot be repeated
            # in the same Program and Semester.
            models.UniqueConstraint(
                fields=[
                    "program",
                    "semester",
                    "subject_name",
                ],
                name=(
                    "unique_subject_name_per_program_semester"
                ),
            ),
        ]

        ordering = [
            "program__name",
            "year",
            "semester",
            "subject_name",
        ]


# ======================================================
# BUILDING
# Created and managed by Admin
# ======================================================

class Building(models.Model):

    building_number = models.CharField(
        max_length=20,
        unique=True,
    )

    building_name = models.CharField(
        max_length=100,
    )

    is_active = models.BooleanField(
        default=True,
    )

    def __str__(self):

        return (
            f"{self.building_name} "
            f"({self.building_number})"
        )

    class Meta:

        ordering = [
            "building_name",
            "building_number",
        ]


# ======================================================
# ROOM
# Created and managed by Admin
#
# FINAL RULES:
#
# Same Building + Same Room Number:
# Only one physical Room record.
#
# Exclusive:
# Exactly one Department.
#
# Shared:
# Two or more Departments.
# ======================================================

class Room(models.Model):

    ROOM_TYPE_CHOICES = (
        ("theory", "Theory Classroom"),
        ("lab", "Laboratory"),
        ("seminar", "Seminar Hall"),
    )

    ACCESS_TYPE_CHOICES = (
        ("exclusive", "Exclusive"),
        ("shared", "Shared"),
    )

    building = models.ForeignKey(
        Building,
        related_name="rooms",
        on_delete=models.CASCADE,
    )

    room_number = models.CharField(
        max_length=20,
    )

    capacity = models.PositiveIntegerField()

    room_type = models.CharField(
        max_length=20,
        choices=ROOM_TYPE_CHOICES,
    )

    access_type = models.CharField(
        max_length=20,
        choices=ACCESS_TYPE_CHOICES,
        default="exclusive",
    )

    # ==============================================
    # DEPARTMENT ALLOCATION
    #
    # Exclusive:
    # Exactly one Department.
    #
    # Shared:
    # Two or more Departments.
    # ==============================================

    departments = models.ManyToManyField(
        Department,
        related_name="available_rooms",
        blank=True,
    )

    is_active = models.BooleanField(
        default=True,
    )

    # ==================================================
    # MODEL VALIDATION
    #
    # Prevent duplicate physical Room.
    #
    # Example:
    #
    # Building 4 + Room 101
    #
    # Can exist only once.
    # ==================================================

    def clean(self):

        super().clean()

        # ==============================================
        # NORMALIZE ROOM NUMBER
        #
        # " 101 " -> "101"
        # "a101"  -> "A101"
        # ==============================================

        if self.room_number:

            self.room_number = (
                self.room_number
                .strip()
                .upper()
            )

        # ==============================================
        # DUPLICATE PHYSICAL ROOM CHECK
        # ==============================================

        if (
            self.building_id
            and self.room_number
        ):

            duplicate_rooms = Room.objects.filter(
                building_id=self.building_id,
                room_number__iexact=self.room_number,
            )

            # While editing an existing Room,
            # ignore the same record itself.
            if self.pk:

                duplicate_rooms = (
                    duplicate_rooms.exclude(
                        pk=self.pk
                    )
                )

            if duplicate_rooms.exists():

                existing_room = (
                    duplicate_rooms.first()
                )

                existing_departments = list(
                    existing_room
                    .departments
                    .order_by("name")
                    .values_list(
                        "name",
                        flat=True,
                    )
                )

                department_names = (
                    ", ".join(
                        existing_departments
                    )
                    or
                    "No department assigned"
                )

                # --------------------------------------
                # EXISTING EXCLUSIVE ROOM
                # --------------------------------------

                if (
                    existing_room.access_type
                    == "exclusive"
                ):

                    raise ValidationError({
                        "room_number": (
                            f"Room {self.room_number} of "
                            f"{self.building.building_name} "
                            f"is already allocated to "
                            f"{department_names} "
                            f"as an Exclusive room. "
                            f"Edit the existing room to modify "
                            f"its department allocation."
                        )
                    })

                # --------------------------------------
                # EXISTING SHARED ROOM
                # --------------------------------------

                raise ValidationError({
                    "room_number": (
                        f"Room {self.room_number} of "
                        f"{self.building.building_name} "
                        f"is already allocated to "
                        f"{department_names} "
                        f"as a Shared room. "
                        f"Edit the existing room to modify "
                        f"its department allocation."
                    )
                })

    # ==================================================
    # SAVE
    #
    # Always normalize Room Number before saving.
    # ==================================================

    def save(self, *args, **kwargs):

        if self.room_number:

            self.room_number = (
                self.room_number
                .strip()
                .upper()
            )

        super().save(
            *args,
            **kwargs,
        )

    # ==================================================
    # DEPARTMENT ACCESS VALIDATION
    #
    # Note:
    # ManyToMany departments are saved after the Room
    # record itself, so this method should be called
    # where necessary after department assignment.
    #
    # Your Admin form already performs this validation.
    # ==================================================

    def validate_department_access(self):

        if not self.pk:
            return

        department_count = (
            self.departments.count()
        )

        # ----------------------------------------------
        # EXCLUSIVE
        # Exactly one Department.
        # ----------------------------------------------

        if (
            self.access_type == "exclusive"
            and department_count != 1
        ):

            raise ValidationError(
                "An Exclusive room must be assigned "
                "to exactly one department."
            )

        # ----------------------------------------------
        # SHARED
        # At least two Departments.
        # ----------------------------------------------

        if (
            self.access_type == "shared"
            and department_count < 2
        ):

            raise ValidationError(
                "A Shared room must be assigned "
                "to at least two departments."
            )

    def __str__(self):

        return (
            f"{self.building.building_name} - "
            f"{self.building.building_number} - "
            f"Room {self.room_number} - "
            f"{self.get_access_type_display()}"
        )

    class Meta:

        # ==============================================
        # DATABASE-LEVEL SECURITY
        #
        # Same Building + Same Room Number
        # can exist only once.
        # ==============================================

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "building",
                    "room_number",
                ],
                name="unique_room_number_per_building",
            ),
        ]

        ordering = [
            "building__building_name",
            "room_number",
        ]


# ======================================================
# SECTION
# Created and managed by Admin
# ======================================================

class Section(models.Model):

    YEAR_CHOICES = (
        (1, "1st Year"),
        (2, "2nd Year"),
        (3, "3rd Year"),
        (4, "4th Year"),
    )

    SEMESTER_CHOICES = (
        (1, "Sem 1"),
        (2, "Sem 2"),
        (3, "Sem 3"),
        (4, "Sem 4"),
        (5, "Sem 5"),
        (6, "Sem 6"),
        (7, "Sem 7"),
        (8, "Sem 8"),
    )

    # Temporarily nullable for existing database records.
    # Later, after every Section gets a Program,
    # null=True and blank=True can be removed.
    program = models.ForeignKey(
        Program,
        on_delete=models.CASCADE,
        related_name="sections",
        null=True,
        blank=True,
    )

    year = models.IntegerField(
        choices=YEAR_CHOICES,
    )

    semester = models.IntegerField(
        choices=SEMESTER_CHOICES,
    )

    section_name = models.CharField(
        max_length=10,
    )

    max_weekly_hours = models.PositiveIntegerField(
        default=30,
    )

    # Maximum teaching hours per day.
    # Lunch is not counted.
    max_daily_hours = models.PositiveIntegerField(
        default=6,
    )

    is_active = models.BooleanField(
        default=True,
    )

    def clean(self):

        super().clean()

        # ==============================================
        # YEAR AND SEMESTER VALIDATION
        # ==============================================

        if self.year and self.semester:

            expected_year = (
                self.semester + 1
            ) // 2

            if self.year != expected_year:

                raise ValidationError({
                    "semester": (
                        f"Semester {self.semester} belongs to "
                        f"Year {expected_year}."
                    )
                })

    def __str__(self):

        program_name = (
            self.program.name
            if self.program
            else "No Program Assigned"
        )

        return (
            f"{program_name} - "
            f"Year {self.year} - "
            f"Sem {self.semester} - "
            f"Section {self.section_name}"
        )

    class Meta:

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "program",
                    "year",
                    "semester",
                    "section_name",
                ],
                name=(
                    "unique_program_year_semester_section"
                ),
            ),
        ]

        ordering = [
            "program__name",
            "year",
            "semester",
            "section_name",
        ]


# ======================================================
# TIME SLOT
# ======================================================

class TimeSlot(models.Model):

    DAYS_OF_WEEK = (
        ("Monday", "Monday"),
        ("Tuesday", "Tuesday"),
        ("Wednesday", "Wednesday"),
        ("Thursday", "Thursday"),
        ("Friday", "Friday"),
        ("Saturday", "Saturday"),
    )

    DAY_ORDER = {
        "Monday": 1,
        "Tuesday": 2,
        "Wednesday": 3,
        "Thursday": 4,
        "Friday": 5,
        "Saturday": 6,
    }

    day = models.CharField(
        max_length=10,
        choices=DAYS_OF_WEEK,
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    def clean(self):

        super().clean()

        if (
            self.start_time
            and self.end_time
            and self.end_time <= self.start_time
        ):

            raise ValidationError({
                "end_time": (
                    "End time must be later than start time."
                )
            })

    def __str__(self):

        return (
            f"{self.day} "
            f"{self.start_time.strftime('%H:%M')} - "
            f"{self.end_time.strftime('%H:%M')}"
        )

    class Meta:

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "day",
                    "start_time",
                    "end_time",
                ],
                name="unique_day_start_end_timeslot",
            ),
        ]

        ordering = [
            "day",
            "start_time",
        ]


# ======================================================
# TIMETABLE
# ======================================================

class TimeTable(models.Model):

    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
    )

    time_slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.CASCADE,
        related_name="timetable_entries",
    )

    # Nullable because Lunch has no Subject.
    subject = models.ForeignKey(
        Subject,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="timetable_entries",
    )

    # Nullable because Lunch has no Teacher.
    teacher = models.ForeignKey(
        "TeacherDashboard.Teacher",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="main_timetable_entries",
    )

    assistant_teacher = models.ForeignKey(
        "TeacherDashboard.Teacher",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assistant_timetable_entries",
    )

    # Nullable because Lunch has no Room.
    room = models.ForeignKey(
        Room,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="timetable_entries",
    )

    is_lunch = models.BooleanField(
        default=False,
    )

    def clean(self):

        super().clean()

        # ==============================================
        # LUNCH VALIDATION
        # ==============================================

        if self.is_lunch:

            if self.subject_id:

                raise ValidationError({
                    "subject": (
                        "Lunch cannot have a subject."
                    )
                })

            if self.teacher_id:

                raise ValidationError({
                    "teacher": (
                        "Lunch cannot have a teacher."
                    )
                })

            if self.assistant_teacher_id:

                raise ValidationError({
                    "assistant_teacher": (
                        "Lunch cannot have an assistant teacher."
                    )
                })

            if self.room_id:

                raise ValidationError({
                    "room": (
                        "Lunch cannot have a room."
                    )
                })

            return

        # ==============================================
        # NORMAL TIMETABLE ENTRY VALIDATION
        # ==============================================

        if not self.subject_id:

            raise ValidationError({
                "subject": (
                    "A normal timetable entry requires a subject."
                )
            })

        if not self.teacher_id:

            raise ValidationError({
                "teacher": (
                    "A normal timetable entry requires a teacher."
                )
            })

        if not self.room_id:

            raise ValidationError({
                "room": (
                    "A normal timetable entry requires a room."
                )
            })

        # ==============================================
        # SECTION AND SUBJECT PROGRAM VALIDATION
        # ==============================================

        if (
            self.section_id
            and self.subject_id
            and self.section.program_id
            and self.subject.program_id
            and self.section.program_id
            != self.subject.program_id
        ):

            raise ValidationError({
                "subject": (
                    "The selected subject does not belong "
                    "to the section's program."
                )
            })

        # ==============================================
        # ROOM DEPARTMENT VALIDATION
        #
        # Room must be allocated to the Department
        # of the Section's Program.
        # ==============================================

        if (
            self.section_id
            and self.section.program_id
            and self.room_id
            and self.room.pk
        ):

            section_department = (
                self.section.program.department
            )

            if not self.room.departments.filter(
                id=section_department.id
            ).exists():

                raise ValidationError({
                    "room": (
                        "The selected room is not assigned "
                        "to this section's department."
                    )
                })

    def __str__(self):

        if self.is_lunch:

            return (
                f"{self.section} - "
                f"Lunch - "
                f"{self.time_slot}"
            )

        return (
            f"{self.subject} - "
            f"{self.section.section_name} - "
            f"{self.time_slot}"
        )

    class Meta:

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "section",
                    "time_slot",
                ],
                name="unique_section_timeslot",
            ),
        ]

        ordering = [
            "section",
            "time_slot",
        ]


# ======================================================
# SECTION SUBJECT TEACHER
#
# HOD selects:
#
# Section
# Subject
# Main Teacher
# Assistant Teacher (optional)
# ======================================================

class SectionSubjectTeacher(models.Model):

    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE,
        related_name="subject_teacher_assignments",
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="section_teacher_assignments",
    )

    teacher = models.ForeignKey(
        "TeacherDashboard.Teacher",
        on_delete=models.CASCADE,
        related_name="main_teacher_subjects",
    )

    assistant_teacher = models.ForeignKey(
        "TeacherDashboard.Teacher",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assistant_teacher_subjects",
    )

    def clean(self):

        super().clean()

        # ==============================================
        # PROGRAM VALIDATION
        #
        # Subject and Section must belong to
        # the same Program.
        # ==============================================

        if (
            self.section_id
            and self.subject_id
            and self.section.program_id
            and self.subject.program_id
            and self.section.program_id
            != self.subject.program_id
        ):

            raise ValidationError({
                "subject": (
                    "The selected subject does not belong "
                    "to the section's program."
                )
            })

        # ==============================================
        # YEAR AND SEMESTER VALIDATION
        # ==============================================

        if (
            self.section_id
            and self.subject_id
            and (
                self.section.year
                != self.subject.year
                or
                self.section.semester
                != self.subject.semester
            )
        ):

            raise ValidationError({
                "subject": (
                    "The subject year and semester must match "
                    "the selected section."
                )
            })

        # ==============================================
        # MAIN AND ASSISTANT TEACHER
        #
        # Cannot be the same Teacher.
        # ==============================================

        if (
            self.teacher_id
            and self.assistant_teacher_id
            and self.teacher_id
            == self.assistant_teacher_id
        ):

            raise ValidationError({
                "assistant_teacher": (
                    "Main teacher and assistant teacher "
                    "cannot be the same."
                )
            })

        # ==============================================
        # MAIN TEACHER DEPARTMENT VALIDATION
        #
        # Teacher belongs to Department.
        # Teacher may teach across Programs
        # of the same Department.
        # ==============================================

        if (
            self.section_id
            and self.section.program_id
            and self.teacher_id
        ):

            section_department_id = (
                self.section.program.department_id
            )

            if (
                self.teacher.department_id
                != section_department_id
            ):

                raise ValidationError({
                    "teacher": (
                        "The selected teacher does not belong "
                        "to the section's department."
                    )
                })

        # ==============================================
        # ASSISTANT TEACHER DEPARTMENT VALIDATION
        # ==============================================

        if (
            self.section_id
            and self.section.program_id
            and self.assistant_teacher_id
        ):

            section_department_id = (
                self.section.program.department_id
            )

            if (
                self.assistant_teacher.department_id
                != section_department_id
            ):

                raise ValidationError({
                    "assistant_teacher": (
                        "The assistant teacher does not belong "
                        "to the section's department."
                    )
                })

    # ==================================================
    # SAVE WITH VALIDATION
    # ==================================================

    def save(self, *args, **kwargs):

        self.full_clean()

        super().save(
            *args,
            **kwargs,
        )

    def __str__(self):

        return (
            f"{self.section} - "
            f"{self.subject.subject_name} - "
            f"{self.teacher.name}"
        )

    class Meta:

        constraints = [

            models.UniqueConstraint(
                fields=[
                    "section",
                    "subject",
                ],
                name=(
                    "unique_subject_teacher_assignment_per_section"
                ),
            ),
        ]

        ordering = [
            "section",
            "subject__subject_name",
        ]