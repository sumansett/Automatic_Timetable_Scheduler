from django.db import models
from core.models import Department


# ======================================================
# SUBJECT
# ======================================================

class Subject(models.Model):

    YEAR_CHOICES = (
        (1, '1st Year'),
        (2, '2nd Year'),
        (3, '3rd Year'),
        (4, '4th Year'),
    )

    SEMESTER_CHOICES = (
        (1, 'Semester 1'),
        (2, 'Semester 2'),
        (3, 'Semester 3'),
        (4, 'Semester 4'),
        (5, 'Semester 5'),
        (6, 'Semester 6'),
        (7, 'Semester 7'),
        (8, 'Semester 8'),
    )

    SUBJECT_TYPE_CHOICES = (
        ('theory', 'Theory'),
        ('lab', 'Lab'),
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE
    )

    department_name = models.CharField(
        max_length=100,
        blank=True
    )

    year = models.IntegerField(
        choices=YEAR_CHOICES
    )

    semester = models.IntegerField(
        choices=SEMESTER_CHOICES
    )

    subject_code = models.CharField(
        max_length=20,
        unique=True
    )

    subject_name = models.CharField(
        max_length=150
    )

    total_hours_in_semester = models.PositiveIntegerField()

    weekly_hours = models.PositiveIntegerField()

    subject_type = models.CharField(
        max_length=10,
        choices=SUBJECT_TYPE_CHOICES
    )

    def __str__(self):
        return (
            f"{self.subject_name} - "
            f"{self.subject_code} - "
            f"{self.department.name} - "
            f"Year {self.year} Sem {self.semester}"
        )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['department', 'semester', 'subject_name'],
                name='unique_subject_name_per_department_semester'
            )
        ]

# ======================================================
# BUILDING
# ======================================================

class Building(models.Model):

    building_number = models.CharField(
        max_length=20,
        unique=True
    )

    building_name = models.CharField(
        max_length=100
    )

    def __str__(self):
        return f"{self.building_name} ({self.building_number})"


class Room(models.Model):

    ROOM_TYPE_CHOICES = (
        ('theory', 'Theory'),
        ('lab', 'Lab'),
        ('seminar', 'Seminar Hall'),
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        null=True,
        blank=True
    )

    building = models.ForeignKey(
        Building,
        related_name='rooms',
        on_delete=models.CASCADE
    )

    room_number = models.CharField(
        max_length=20
    )

    capacity = models.PositiveIntegerField()

    room_type = models.CharField(
        max_length=20,
        choices=ROOM_TYPE_CHOICES
    )

    is_active = models.BooleanField(
        default=True
    )

    def __str__(self):
        return (
            f"{self.department.name} - "
            f"{self.building.building_name} - "
            f"{self.room_number} ({self.get_room_type_display()})"
        )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['department', 'building', 'room_number'],
                name='unique_room_number_per_department_building'
            )
        ]

# ======================================================
# SECTION
# ======================================================

class Section(models.Model):

    YEAR_CHOICES = (
        (1, '1st Year'),
        (2, '2nd Year'),
        (3, '3rd Year'),
        (4, '4th Year'),
    )

    SEMESTER_CHOICES = (
        (1, 'Sem 1'),
        (2, 'Sem 2'),
        (3, 'Sem 3'),
        (4, 'Sem 4'),
        (5, 'Sem 5'),
        (6, 'Sem 6'),
        (7, 'Sem 7'),
        (8, 'Sem 8'),
    )

    department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE
    )

    year = models.IntegerField(
        choices=YEAR_CHOICES
    )

    semester = models.IntegerField(
        choices=SEMESTER_CHOICES
    )

    section_name = models.CharField(
        max_length=10
    )

    max_weekly_hours = models.PositiveIntegerField(
        default=30
    )

    # maximum teaching hours per day
    # lunch is not counted in this
    max_daily_hours = models.PositiveIntegerField(
        default=6
    )

    def __str__(self):
        return (
            f"{self.department.name} - "
            f"Year {self.year} "
            f"Sem {self.semester} - "
            f"{self.section_name}"
        )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    'department',
                    'year',
                    'semester',
                    'section_name'
                ],
                name='unique_department_year_semester_section'
            )
        ]


# ======================================================
# TIME SLOT
# ======================================================

class TimeSlot(models.Model):

    DAYS_OF_WEEK = (
        ('Monday', 'Monday'),
        ('Tuesday', 'Tuesday'),
        ('Wednesday', 'Wednesday'),
        ('Thursday', 'Thursday'),
        ('Friday', 'Friday'),
        ('Saturday', 'Saturday'),
    )

    day = models.CharField(
        max_length=10,
        choices=DAYS_OF_WEEK
    )

    start_time = models.TimeField()

    end_time = models.TimeField()

    def __str__(self):
        return (
            f"{self.day} "
            f"{self.start_time.strftime('%H:%M')} - "
            f"{self.end_time.strftime('%H:%M')}"
        )

    class Meta:
        unique_together = (
            'day',
            'start_time',
            'end_time'
        )

        ordering = [
            'day',
            'start_time'
        ]


# ======================================================
# TIMETABLE
# ======================================================

class TimeTable(models.Model):

    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE
    )

    time_slot = models.ForeignKey(
        TimeSlot,
        on_delete=models.CASCADE
    )

    # nullable because lunch has no subject
    subject = models.ForeignKey(
        Subject,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    # nullable because lunch has no teacher
    teacher = models.ForeignKey(
        'TeacherDashboard.Teacher',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='main_timetable_entries'
    )

    assistant_teacher = models.ForeignKey(
        'TeacherDashboard.Teacher',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assistant_timetable_entries'
    )

    # nullable because lunch has no room
    room = models.ForeignKey(
        Room,
        null=True,
        blank=True,
        on_delete=models.SET_NULL
    )

    is_lunch = models.BooleanField(
        default=False
    )

    def __str__(self):

        if self.is_lunch:
            return f"{self.section} - Lunch - {self.time_slot}"

        return (
            f"{self.section} - "
            f"{self.subject} - "
            f"{self.time_slot}"
        )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=[
                    'section',
                    'time_slot'
                ],
                name='unique_section_timeslot'
            )
        ]


# ======================================================
# SECTION SUBJECT TEACHER
# ======================================================

class SectionSubjectTeacher(models.Model):

    section = models.ForeignKey(
        Section,
        on_delete=models.CASCADE
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE
    )

    teacher = models.ForeignKey(
        'TeacherDashboard.Teacher',
        on_delete=models.CASCADE,
        related_name='main_teacher_subjects'
    )

    assistant_teacher = models.ForeignKey(
        'TeacherDashboard.Teacher',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assistant_teacher_subjects'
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
                    'section',
                    'subject'
                ],
                name='unique_subject_teacher_assignment_per_section'
            )
        ]