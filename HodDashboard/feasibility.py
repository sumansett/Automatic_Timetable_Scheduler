import math
from datetime import time

from TeacherDashboard.models import Teacher
from StudentDashboard.models import Student

from .models import (
    Subject,
    Section,
    Room,
    TimeSlot,
    SectionSubjectTeacher
)

# ======================================================
# CONSTANTS
# ======================================================

DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday"
]

CLASS_START_TIME = time(8, 0)
CLASS_END_TIME = time(17, 0)

LAB_DURATION = 3

MAX_TEACHING_HOURS_PER_DAY = 6


# ======================================================
# HELPERS
# ======================================================

def normalize_type(value):

    if value is None:
        return ""

    return str(value).strip().lower()


def get_lab_required_hours(subject):

    """
    Lab must always be in 3-hour continuous blocks.
    If lab weekly_hours is 3, it gives 3.
    If lab weekly_hours is 6, it gives 6.
    If lab weekly_hours is less than 3, it still gives 3.
    """

    weekly_hours = subject.weekly_hours or LAB_DURATION

    lab_blocks = math.ceil(
        weekly_hours / LAB_DURATION
    )

    if lab_blocks <= 0:
        lab_blocks = 1

    return lab_blocks * LAB_DURATION


def get_usable_weekly_slots():

    """
    Counts only usable teaching slots.
    Even if a day has more TimeSlot rows,
    maximum teaching hours/day is 6.
    Lunch is not counted here.
    """

    total = 0

    for day in DAYS:

        day_slot_count = TimeSlot.objects.filter(
            day=day,
            start_time__gte=CLASS_START_TIME,
            end_time__lte=CLASS_END_TIME
        ).count()

        total += min(
            day_slot_count,
            MAX_TEACHING_HOURS_PER_DAY
        )

    return total


# ======================================================
# FEASIBILITY CHECK
# ======================================================

def calculate_requirements(department, year, semester):

    # ==========================================
    # SUBJECTS
    # ==========================================
    subjects = Subject.objects.filter(
        department=department,
        year=year,
        semester=semester
    )

    # ==========================================
    # SECTIONS
    # IMPORTANT: semester must be included
    # ==========================================
    sections = Section.objects.filter(
        department=department,
        year=year,
        semester=semester
    )

    possible = True
    reasons = []

    if not subjects.exists():
        possible = False
        reasons.append(
            "No subjects found for this year and semester."
        )

    if not sections.exists():
        possible = False
        reasons.append(
            "No sections found for this year and semester."
        )

    # ==========================================
    # USABLE WEEKLY SLOTS
    # ==========================================
    usable_weekly_slots = get_usable_weekly_slots()

    if usable_weekly_slots == 0:
        possible = False
        reasons.append(
            "No valid time slots found between 08:00 and 17:00."
        )

        usable_weekly_slots = 1

    # ==========================================
    # TOTAL REQUIRED HOURS
    # ==========================================
    total_theory_hours = 0
    total_lab_hours = 0

    for section in sections:

        section_required_hours = 0

        for subject in subjects:

            subject_type = normalize_type(
                subject.subject_type
            )

            if subject_type == "lab":

                lab_hours = get_lab_required_hours(
                    subject
                )

                total_lab_hours += lab_hours
                section_required_hours += lab_hours

            else:

                total_theory_hours += subject.weekly_hours
                section_required_hours += subject.weekly_hours

        # Section weekly capacity check
        section_weekly_capacity = (
            MAX_TEACHING_HOURS_PER_DAY * len(DAYS)
        )

        if section_required_hours > section_weekly_capacity:
            possible = False
            reasons.append(
                f"{section.section_name} needs {section_required_hours} hours, "
                f"but maximum weekly teaching capacity is "
                f"{section_weekly_capacity} hours."
            )

        if section_required_hours > section.max_weekly_hours:
            possible = False
            reasons.append(
                f"{section.section_name} needs {section_required_hours} hours, "
                f"but section max_weekly_hours is {section.max_weekly_hours}."
            )

    total_required_hours = (
        total_theory_hours + total_lab_hours
    )

    # ==========================================
    # TEACHER CAPACITY
    # ==========================================
    teachers = Teacher.objects.filter(
        department=department
    )

    available_teachers = teachers.count()

    total_teacher_capacity = 0

    for teacher in teachers:

        working_days = getattr(
            teacher,
            "working_days",
            5
        ) or 5

        max_hours_per_day = getattr(
            teacher,
            "max_hours_per_day",
            4
        ) or 4

        total_teacher_capacity += (
            max_hours_per_day * working_days
        )

    # Required teachers = unique teachers assigned to subjects
    assigned_teacher_ids = SectionSubjectTeacher.objects.filter(
        section__in=sections,
        subject__in=subjects,
        teacher__isnull=False
    ).values_list(
        "teacher_id",
        flat=True
    ).distinct()

    minimum_teachers_required = assigned_teacher_ids.count()

    if available_teachers == 0:
        possible = False
        reasons.append(
            "No teachers found in this department."
        )

    if minimum_teachers_required == 0:
        possible = False
        reasons.append(
            "No teachers assigned for this year, semester and section."
        )

    if total_required_hours > total_teacher_capacity:
        possible = False
        reasons.append(
            f"Total required hours are {total_required_hours}, "
            f"but teacher capacity is only {total_teacher_capacity} hours."
    )    # ==========================================
    # SUBJECT-WISE TEACHER ASSIGNMENT CHECK
    # ==========================================
    for section in sections:

        for subject in subjects:

            has_assignment = SectionSubjectTeacher.objects.filter(
                section=section,
                subject=subject,
                teacher__isnull=False
            ).exists()

            if not has_assignment:
                possible = False
                reasons.append(
                    f"No teacher assigned for {subject.subject_name} "
                    f"in section {section.section_name}."
                )

    # ==========================================
    # ROOM REQUIREMENTS
    # ==========================================
    minimum_theory_rooms_required = math.ceil(
        total_theory_hours / usable_weekly_slots
    )

    minimum_lab_rooms_required = math.ceil(
        total_lab_hours / usable_weekly_slots
    )

    available_theory_rooms = Room.objects.filter(
        room_type__iexact="theory",
        is_active=True
    ).count()

    available_lab_rooms = Room.objects.filter(
        room_type__iexact="lab",
        is_active=True
    ).count()

    if available_theory_rooms < minimum_theory_rooms_required:
        possible = False
        reasons.append(
            f"Need minimum {minimum_theory_rooms_required} theory rooms, "
            f"but only {available_theory_rooms} available."
        )

    if available_lab_rooms < minimum_lab_rooms_required:
        possible = False
        reasons.append(
            f"Need minimum {minimum_lab_rooms_required} lab rooms, "
            f"but only {available_lab_rooms} available."
        )

    # ==========================================
    # ROOM CAPACITY CHECK SECTION-WISE
    # ==========================================
    for section in sections:

        student_count = Student.objects.filter(
            section=section
        ).count()

        has_theory_room = Room.objects.filter(
            room_type__iexact="theory",
            capacity__gte=student_count,
            is_active=True
        ).exists()

        has_lab_room = Room.objects.filter(
            room_type__iexact="lab",
            capacity__gte=student_count,
            is_active=True
        ).exists()

        has_theory_subject = subjects.exclude(
            subject_type__iexact="lab"
        ).exists()

        has_lab_subject = subjects.filter(
            subject_type__iexact="lab"
        ).exists()

        if has_theory_subject and not has_theory_room:
            possible = False
            reasons.append(
                f"No theory room has enough capacity for "
                f"{section.section_name} with {student_count} students."
            )

        if has_lab_subject and not has_lab_room:
            possible = False
            reasons.append(
                f"No lab room has enough capacity for "
                f"{section.section_name} with {student_count} students."
            )

    # ==========================================
    # RESULT
    # ==========================================
    return {
        "possible": possible,

        "total_required_hours": total_required_hours,
        "total_theory_hours": total_theory_hours,
        "total_lab_hours": total_lab_hours,

        "usable_weekly_slots": usable_weekly_slots,

        "minimum_teachers_required": minimum_teachers_required,
        "minimum_theory_rooms_required": minimum_theory_rooms_required,
        "minimum_lab_rooms_required": minimum_lab_rooms_required,

        "available_teachers": available_teachers,
        "available_theory_rooms": available_theory_rooms,
        "available_lab_rooms": available_lab_rooms,

        "total_teacher_capacity": total_teacher_capacity,

        "reasons": reasons
    }