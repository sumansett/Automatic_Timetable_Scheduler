# HodDashboard/scheduler.py

from collections import defaultdict
from datetime import time

from django.db.models import Q

from TeacherDashboard.models import Teacher
from StudentDashboard.models import Student

from .models import (
    Subject,
    Room,
    TimeSlot,
    TimeTable,
    SectionSubjectTeacher
)

from .lunch import allocate_lunch_for_section


# ======================================================
# CONSTANTS
# ======================================================

DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
]

CLASS_START_TIME = time(8, 0)
CLASS_END_TIME = time(17, 0)

LAB_DURATION = 3

MAX_TEACHING_HOURS_PER_DAY = 6

MAX_THEORY_SUBJECT_PER_DAY = 2

MAX_LABS_PER_DAY_PER_SECTION = 1


# ======================================================
# GLOBAL CONFLICT TRACKERS
# ======================================================

teacher_schedule = set()

room_schedule = set()

section_schedule = set()

teacher_daily_load = defaultdict(int)
section_daily_load = defaultdict(int)

subject_daily_count = defaultdict(int)
subject_weekly_count = defaultdict(int)

lunch_slots = set()


# ======================================================
# BASIC HELPERS
# ======================================================

def normalize_type(value):

    if value is None:
        return ""

    return str(value).strip().lower()


def get_physical_room_key(room):

    if room is None:
        return None

    return (
        room.building_id,
        str(room.room_number).strip().lower()
    )


def get_day_order(day):

    try:
        return DAYS.index(day)

    except ValueError:
        return 99


def get_all_slots():

    slots = list(
        TimeSlot.objects.filter(
            day__in=DAYS,
            start_time__gte=CLASS_START_TIME,
            end_time__lte=CLASS_END_TIME
        )
    )

    slots.sort(
        key=lambda slot: (
            get_day_order(slot.day),
            slot.start_time
        )
    )

    return slots


def get_balanced_slots(section):

    slots = get_all_slots()

    slots.sort(
        key=lambda slot: (
            section_daily_load.get(
                (
                    section.id,
                    slot.day
                ),
                0
            ),
            get_day_order(slot.day),
            slot.start_time
        )
    )

    return slots


def get_day_slots(day):

    return list(
        TimeSlot.objects.filter(
            day=day,
            start_time__gte=CLASS_START_TIME,
            end_time__lte=CLASS_END_TIME
        ).order_by(
            "start_time"
        )
    )


def get_section_daily_limit(section):

    return MAX_TEACHING_HOURS_PER_DAY


# ======================================================
# PRELOAD EXISTING TIMETABLE
# ======================================================

def preload_existing_schedule():

    teacher_schedule.clear()
    room_schedule.clear()
    section_schedule.clear()

    teacher_daily_load.clear()
    section_daily_load.clear()

    subject_daily_count.clear()
    subject_weekly_count.clear()

    lunch_slots.clear()

    existing_entries = TimeTable.objects.select_related(
        "teacher",
        "assistant_teacher",
        "room",
        "room__building",
        "section",
        "time_slot",
        "subject"
    )

    for entry in existing_entries:

        section_schedule.add(
            (
                entry.section.id,
                entry.time_slot.id
            )
        )

        if entry.is_lunch:

            lunch_slots.add(
                (
                    entry.section.id,
                    entry.time_slot.id
                )
            )

            continue

        section_daily_load[
            (
                entry.section.id,
                entry.time_slot.day
            )
        ] += 1

        if entry.teacher:

            teacher_schedule.add(
                (
                    entry.teacher.id,
                    entry.time_slot.id
                )
            )

            teacher_daily_load[
                (
                    entry.teacher.id,
                    entry.time_slot.day
                )
            ] += 1

        if entry.assistant_teacher:

            teacher_schedule.add(
                (
                    entry.assistant_teacher.id,
                    entry.time_slot.id
                )
            )

            teacher_daily_load[
                (
                    entry.assistant_teacher.id,
                    entry.time_slot.day
                )
            ] += 1

        if entry.room:

            physical_room_key = get_physical_room_key(
                entry.room
            )

            room_schedule.add(
                (
                    physical_room_key,
                    entry.time_slot.id
                )
            )

        if entry.subject:

            subject_daily_count[
                (
                    entry.section.id,
                    entry.subject.id,
                    entry.time_slot.day
                )
            ] += 1

            subject_weekly_count[
                (
                    entry.section.id,
                    entry.subject.id
                )
            ] += 1


# ======================================================
# TEACHER REMAINING HOURS
# ======================================================

def get_teacher_used_hours(teacher):

    total = 0

    for key, value in teacher_daily_load.items():

        teacher_id, day = key

        if teacher_id == teacher.id:
            total += value

    return total


def get_remaining_hours(teacher):

    working_days = getattr(
        teacher,
        "working_days",
        5
    )

    total_hours = teacher.max_hours_per_day * working_days

    used_hours = get_teacher_used_hours(
        teacher
    )

    return total_hours - used_hours


def teacher_can_take_hours_on_day(teacher, day, hours):

    if teacher is None:
        return False

    current_day_load = teacher_daily_load.get(
        (
            teacher.id,
            day
        ),
        0
    )

    if current_day_load + hours > teacher.max_hours_per_day:
        return False

    if get_remaining_hours(teacher) < hours:
        return False

    return True


# ======================================================
# DATABASE CHECK HELPERS
# ======================================================

def is_teacher_busy_in_db(teacher, slot, section):

    if teacher is None:
        return False

    return TimeTable.objects.filter(
        Q(teacher=teacher) |
        Q(assistant_teacher=teacher),
        time_slot=slot
    ).exclude(
        section=section
    ).exists()


def is_physical_room_busy_in_db(room, slot, section):

    if room is None:
        return False

    physical_room_key = get_physical_room_key(
        room
    )

    return TimeTable.objects.filter(
        room__building_id=physical_room_key[0],
        room__room_number__iexact=physical_room_key[1],
        time_slot=slot
    ).exclude(
        section=section
    ).exists()


# ======================================================
# CREATE TASKS
# ======================================================

def create_tasks(section, year, semester):

    tasks = []

    subjects = Subject.objects.filter(
        program=section.program,
        year=year,
        semester=semester
    ).order_by(
        "subject_type",
        "subject_name"
    )

    total_hours = 0

    for subject in subjects:

        if total_hours >= section.max_weekly_hours:
            break

        remaining_weekly_hours = section.max_weekly_hours - total_hours

        subject_type = normalize_type(
            subject.subject_type
        )

        if subject_type == "lab":

            if remaining_weekly_hours < LAB_DURATION:
                continue

            lab_blocks = subject.weekly_hours // LAB_DURATION

            if lab_blocks <= 0:
                lab_blocks = 1

            for _ in range(lab_blocks):

                if total_hours + LAB_DURATION > section.max_weekly_hours:
                    break

                tasks.append(
                    {
                        "section": section,
                        "subject": subject,
                        "hours": LAB_DURATION
                    }
                )

                total_hours += LAB_DURATION

        else:

            subject_hours = min(
                subject.weekly_hours,
                remaining_weekly_hours
            )

            for _ in range(subject_hours):

                if total_hours >= section.max_weekly_hours:
                    break

                tasks.append(
                    {
                        "section": section,
                        "subject": subject,
                        "hours": 1
                    }
                )

                total_hours += 1

    return tasks


# ======================================================
# SORT TASKS
# ======================================================

def sort_tasks(tasks):

    def difficulty(task):

        subject = task["subject"]
        section = task["section"]

        teacher_count = Teacher.objects.filter(
            subjects=subject
        ).count()

        student_count = Student.objects.filter(
            section=section
        ).count()

        subject_type = normalize_type(
            subject.subject_type
        )

        subject_weight = 0 if subject_type == "lab" else 1

        return (
            subject_weight,
            teacher_count,
            -student_count
        )

    tasks.sort(
        key=difficulty
    )

    return tasks


# ======================================================
# VALIDITY CHECK
# ======================================================

def is_valid_assignment(
    teacher,
    room,
    section,
    slot,
    subject
):

    if teacher is None:
        return False

    if room is None:
        return False

    if subject is None:
        return False

    subject_type = normalize_type(
        subject.subject_type
    )

    room_type = normalize_type(
        room.room_type
    )

    if (
        section.id,
        slot.id
    ) in lunch_slots:
        return False

    if (
        teacher.id,
        slot.id
    ) in teacher_schedule:
        return False

    physical_room_key = get_physical_room_key(
        room
    )

    if (
        physical_room_key,
        slot.id
    ) in room_schedule:
        return False

    if (
        section.id,
        slot.id
    ) in section_schedule:
        return False

    student_count = Student.objects.filter(
        section=section
    ).count()

    if room.capacity < student_count:
        return False

    if room_type != subject_type:
        return False

    if teacher_daily_load.get(
        (
            teacher.id,
            slot.day
        ),
        0
    ) + 1 > teacher.max_hours_per_day:
        return False

    if section_daily_load.get(
        (
            section.id,
            slot.day
        ),
        0
    ) + 1 > get_section_daily_limit(section):
        return False

    if subject_type != "lab":

        key = (
            section.id,
            subject.id,
            slot.day
        )

        if subject_daily_count.get(
            key,
            0
        ) >= MAX_THEORY_SUBJECT_PER_DAY:
            return False

    return True


# ======================================================
# ASSIGN
# ======================================================

def assign(
    teacher,
    room,
    section,
    slot,
    subject=None
):

    if teacher:

        teacher_schedule.add(
            (
                teacher.id,
                slot.id
            )
        )

        teacher_daily_load[
            (
                teacher.id,
                slot.day
            )
        ] += 1

    if room:

        physical_room_key = get_physical_room_key(
            room
        )

        room_schedule.add(
            (
                physical_room_key,
                slot.id
            )
        )

    section_schedule.add(
        (
            section.id,
            slot.id
        )
    )

    section_daily_load[
        (
            section.id,
            slot.day
        )
    ] += 1

    if subject:

        subject_daily_count[
            (
                section.id,
                subject.id,
                slot.day
            )
        ] += 1

        subject_weekly_count[
            (
                section.id,
                subject.id
            )
        ] += 1


# ======================================================
# UNASSIGN
# ======================================================

def unassign(
    teacher,
    room,
    section,
    slot,
    subject=None
):

    if teacher:

        teacher_schedule.discard(
            (
                teacher.id,
                slot.id
            )
        )

        teacher_daily_load[
            (
                teacher.id,
                slot.day
            )
        ] -= 1

    if room:

        physical_room_key = get_physical_room_key(
            room
        )

        room_schedule.discard(
            (
                physical_room_key,
                slot.id
            )
        )

    section_schedule.discard(
        (
            section.id,
            slot.id
        )
    )

    section_daily_load[
        (
            section.id,
            slot.day
        )
    ] -= 1

    if subject:

        subject_daily_count[
            (
                section.id,
                subject.id,
                slot.day
            )
        ] -= 1

        subject_weekly_count[
            (
                section.id,
                subject.id
            )
        ] -= 1


# ======================================================
# CONSECUTIVE LAB SLOTS
# ======================================================

def get_consecutive_slots(slot):

    slots = get_day_slots(
        slot.day
    )

    index = None

    for i, current_slot in enumerate(slots):

        if current_slot.id == slot.id:
            index = i
            break

    if index is None:
        return []

    consecutive_slots = slots[
        index:index + LAB_DURATION
    ]

    if len(consecutive_slots) != LAB_DURATION:
        return []

    for i in range(
        len(consecutive_slots) - 1
    ):

        if consecutive_slots[i].end_time != consecutive_slots[i + 1].start_time:
            return []

    return consecutive_slots


# ======================================================
# LAB CHECKS
# ======================================================

def get_lab_count_on_day(section, day):

    return TimeTable.objects.filter(
        section=section,
        time_slot__day=day,
        subject__subject_type__iexact="lab",
        is_lunch=False
    ).values(
        "subject"
    ).distinct().count()


def verify_lab_continuity(section, subject):

    lab_entries = list(
        TimeTable.objects.filter(
            section=section,
            subject=subject,
            is_lunch=False
        ).select_related(
            "time_slot"
        ).order_by(
            "time_slot__day",
            "time_slot__start_time"
        )
    )

    if not lab_entries:
        return False

    day_map = defaultdict(list)

    for entry in lab_entries:

        day_map[
            entry.time_slot.day
        ].append(entry)

    for day, entries in day_map.items():

        if len(entries) % LAB_DURATION != 0:
            return False

        slots = [
            entry.time_slot
            for entry in entries
        ]

        slots.sort(
            key=lambda s: s.start_time
        )

        for i in range(
            0,
            len(slots),
            LAB_DURATION
        ):

            block = slots[
                i:i + LAB_DURATION
            ]

            if len(block) != LAB_DURATION:
                return False

            for j in range(
                len(block) - 1
            ):

                if block[j].end_time != block[j + 1].start_time:
                    return False

    return True


# ======================================================
# FAST RESOURCE CHECKER
# ======================================================

def check_timetable_resources(section, year, semester):

    problems = []
    recommendations = []
    resource_rows = []

    subjects = Subject.objects.filter(
        program=section.program,
        year=year,
        semester=semester
    ).order_by(
        "subject_type",
        "subject_name"
    )

    student_count = Student.objects.filter(
        section=section
    ).count()

    if not subjects.exists():

        problems.append(
            "No subjects found for this department, year, and semester."
        )

        recommendations.append(
            {
                "title": "Add subjects",
                "details": "Go to Manage Subjects and add subjects for this department, year, and semester."
            }
        )

    if student_count == 0:

        problems.append(
            "No students found in this section."
        )

        recommendations.append(
            {
                "title": "Upload students",
                "details": "Upload or assign students to this section before generating the timetable."
            }
        )

    total_weekly_hours = 0

    for subject in subjects:

        subject_type = normalize_type(
            subject.subject_type
        )

        total_weekly_hours += subject.weekly_hours

        assignments = SectionSubjectTeacher.objects.filter(
            section=section,
            subject=subject
        ).select_related(
            "teacher",
            "assistant_teacher"
        )

        teacher_count = assignments.filter(
            teacher__isnull=False
        ).count()

        teacher_names = []

        for assignment in assignments:

            if assignment.teacher:

                teacher_names.append(
                    assignment.teacher.name
                )

        rooms = Room.objects.filter(
            departments=section.program.department,
            capacity__gte=student_count,
            room_type__iexact=subject_type,
            is_active=True
        ).select_related(
            "building"
        )

        room_count = rooms.count()

        room_names = []

        for room in rooms[:5]:

            room_names.append(
                f"{room.room_number} ({room.capacity})"
            )

        status = "OK"
        subject_problems = []
        subject_solutions = []
        quick_fix_steps = []

        # ==================================================
        # PROBLEM 1: NO TEACHER
        # ==================================================
        if teacher_count == 0:

            status = "PROBLEM"

            subject_problems.append(
                "No teacher assigned for this subject."
            )

            subject_solutions.append(
                "Assign at least one teacher for this subject and section."
            )

            quick_fix_steps.append(
                "Open Assign Teachers page."
            )

            quick_fix_steps.append(
                f"Select Section {section.section_name}."
            )

            quick_fix_steps.append(
                f"Assign a teacher for {subject.subject_name}."
            )

        # ==================================================
        # PROBLEM 2: NO ROOM
        # ==================================================
        if room_count == 0:

            status = "PROBLEM"

            subject_problems.append(
                f"No active {subject_type} room found with enough capacity."
            )

            subject_solutions.append(
                (
                    f"Add or activate a {subject_type} room for this department. "
                    f"The room capacity must be at least {student_count}."
                )
            )

            quick_fix_steps.append(
                "Open Manage Rooms page."
            )

            quick_fix_steps.append(
                f"Add or activate a {subject_type} room."
            )

            quick_fix_steps.append(
                f"Set room capacity at least {student_count}."
            )

        # ==================================================
        # PROBLEM 3: LAB HOURS WRONG
        # ==================================================
        if subject_type == "lab":

            if subject.weekly_hours < LAB_DURATION:

                status = "PROBLEM"

                subject_problems.append(
                    "Lab weekly hours are less than 3."
                )

                subject_solutions.append(
                    "Set lab weekly hours to at least 3 because one lab needs 3 continuous classes."
                )

                quick_fix_steps.append(
                    "Open Manage Subjects page."
                )

                quick_fix_steps.append(
                    f"Edit {subject.subject_name} weekly hours to 3 or more."
                )

            elif subject.weekly_hours % LAB_DURATION != 0:

                status = "PROBLEM"

                subject_problems.append(
                    "Lab weekly hours are not a multiple of 3."
                )

                subject_solutions.append(
                    "Use lab weekly hours like 3, 6, or 9 because labs are scheduled in 3-hour blocks."
                )

                quick_fix_steps.append(
                    "Open Manage Subjects page."
                )

                quick_fix_steps.append(
                    f"Change {subject.subject_name} weekly hours to 3, 6, or 9."
                )

        if not subject_problems:

            subject_problems.append(
                "No problem found."
            )

            subject_solutions.append(
                "No action needed."
            )

            quick_fix_steps.append(
                "No action needed."
            )

        resource_rows.append(
            {
                "subject": subject.subject_name,
                "subject_type": subject_type,
                "weekly_hours": subject.weekly_hours,
                "assigned_teachers": teacher_count,
                "teacher_names": teacher_names,
                "available_rooms": room_count,
                "room_names": room_names,
                "status": status,
                "problems": subject_problems,
                "solutions": subject_solutions,
                "quick_fix_steps": quick_fix_steps,
            }
        )

    # ==================================================
    # SECTION LEVEL CHECKS
    # ==================================================
    if total_weekly_hours < len(DAYS):

        problems.append(
            "Total weekly classes are fewer than working days."
        )

        recommendations.append(
            {
                "title": "Increase weekly hours",
                "details": (
                    f"This section has {total_weekly_hours} weekly classes but {len(DAYS)} working days. "
                    f"Add more weekly hours or remove the rule that every day must have at least one class."
                )
            }
        )

    if total_weekly_hours > section.max_weekly_hours:

        problems.append(
            (
                f"Total weekly hours ({total_weekly_hours}) are greater than "
                f"section maximum weekly hours ({section.max_weekly_hours})."
            )
        )

        recommendations.append(
            {
                "title": "Fix weekly hour limit",
                "details": "Reduce subject weekly hours or increase section max weekly hours."
            }
        )

    problem_resources = []

    for row in resource_rows:

        if row["status"] != "OK":

            problem_resources.append(row)

    problem_subject_count = len(problem_resources)

    ok = (
        len(problems) == 0
        and problem_subject_count == 0
    )

    if ok:

        final_message = (
            "No problems found."
        )

    else:

        final_message = (
            "Some problems are blocking timetable generation. Fix the subjects shown below, then generate again."
        )

    return {
        "section": section,
        "student_count": student_count,
        "total_weekly_hours": total_weekly_hours,
        "max_weekly_hours": section.max_weekly_hours,
        "working_days": len(DAYS),
        "ok": ok,
        "problems": problems,
        "recommendations": recommendations,
        "resources": resource_rows,
        "problem_resources": problem_resources,
        "problem_subject_count": problem_subject_count,
        "final_message": final_message,
    }


# ======================================================
# BACKTRACKING ENGINE
# ======================================================

def backtrack(tasks, index=0):

    if index >= len(tasks):
        return True

    task = tasks[index]

    section = task["section"]
    subject = task["subject"]

    subject_type = normalize_type(
        subject.subject_type
    )

    assignments = SectionSubjectTeacher.objects.filter(
        section=section,
        subject=subject
    ).select_related(
        "teacher",
        "assistant_teacher"
    )

    if not assignments.exists():

        print(
            "NO TEACHER FOUND:",
            subject.subject_name
        )

        return False

    student_count = Student.objects.filter(
        section=section
    ).count()

    rooms = list(
        Room.objects.filter(
            departments=section.program.department,
            capacity__gte=student_count,
            room_type__iexact=subject_type,
            is_active=True
        ).select_related(
            "building"
        ).order_by(
            "capacity"
        )
    )

    if not rooms:

        print(
            "NO ROOM FOUND:",
            subject.subject_name
        )

        return False

    slots = get_balanced_slots(
        section
    )

    for assignment in assignments:

        teacher = assignment.teacher
        assistant_teacher = assignment.assistant_teacher

        if teacher is None:
            continue

        if assistant_teacher and assistant_teacher.id == teacher.id:
            continue

        required_hours = LAB_DURATION if subject_type == "lab" else 1

        if get_remaining_hours(
            teacher
        ) < required_hours:
            continue

        for slot in slots:

            if (
                section.id,
                slot.id
            ) in lunch_slots:
                continue

            if section_daily_load.get(
                (
                    section.id,
                    slot.day
                ),
                0
            ) >= get_section_daily_limit(section):
                continue

            for room in rooms:

                if subject_type == "lab":

                    if get_lab_count_on_day(
                        section,
                        slot.day
                    ) >= MAX_LABS_PER_DAY_PER_SECTION:
                        continue

                    consecutive_slots = get_consecutive_slots(
                        slot
                    )

                    if len(consecutive_slots) != LAB_DURATION:
                        continue

                    if section_daily_load.get(
                        (
                            section.id,
                            slot.day
                        ),
                        0
                    ) + LAB_DURATION > get_section_daily_limit(section):
                        continue

                    if not teacher_can_take_hours_on_day(
                        teacher,
                        slot.day,
                        LAB_DURATION
                    ):
                        continue

                    if assistant_teacher:

                        if not teacher_can_take_hours_on_day(
                            assistant_teacher,
                            slot.day,
                            LAB_DURATION
                        ):
                            continue

                    valid_lab = True

                    for lab_slot in consecutive_slots:

                        if not is_valid_assignment(
                            teacher,
                            room,
                            section,
                            lab_slot,
                            subject
                        ):
                            valid_lab = False
                            break

                        if assistant_teacher:

                            if (
                                assistant_teacher.id,
                                lab_slot.id
                            ) in teacher_schedule:
                                valid_lab = False
                                break

                    if not valid_lab:
                        continue

                    created_entries = []

                    for lab_slot in consecutive_slots:

                        assign(
                            teacher,
                            room,
                            section,
                            lab_slot,
                            subject
                        )

                        if assistant_teacher:

                            teacher_schedule.add(
                                (
                                    assistant_teacher.id,
                                    lab_slot.id
                                )
                            )

                            teacher_daily_load[
                                (
                                    assistant_teacher.id,
                                    lab_slot.day
                                )
                            ] += 1

                        timetable = TimeTable.objects.create(
                            section=section,
                            time_slot=lab_slot,
                            subject=subject,
                            teacher=teacher,
                            assistant_teacher=assistant_teacher,
                            room=room,
                            is_lunch=False
                        )

                        created_entries.append(
                            timetable
                        )

                    if backtrack(
                        tasks,
                        index + 1
                    ):
                        return True

                    for timetable in created_entries:

                        unassign(
                            teacher,
                            room,
                            section,
                            timetable.time_slot,
                            subject
                        )

                        if assistant_teacher:

                            teacher_schedule.discard(
                                (
                                    assistant_teacher.id,
                                    timetable.time_slot.id
                                )
                            )

                            teacher_daily_load[
                                (
                                    assistant_teacher.id,
                                    timetable.time_slot.day
                                )
                            ] -= 1

                        timetable.delete()

                else:

                    key = (
                        section.id,
                        subject.id,
                        slot.day
                    )

                    if subject_daily_count.get(
                        key,
                        0
                    ) >= MAX_THEORY_SUBJECT_PER_DAY:
                        continue

                    if not teacher_can_take_hours_on_day(
                        teacher,
                        slot.day,
                        1
                    ):
                        continue

                    if is_valid_assignment(
                        teacher,
                        room,
                        section,
                        slot,
                        subject
                    ):

                        assign(
                            teacher,
                            room,
                            section,
                            slot,
                            subject
                        )

                        timetable = TimeTable.objects.create(
                            section=section,
                            time_slot=slot,
                            subject=subject,
                            teacher=teacher,
                            assistant_teacher=None,
                            room=room,
                            is_lunch=False
                        )

                        if backtrack(
                            tasks,
                            index + 1
                        ):
                            return True

                        timetable.delete()

                        unassign(
                            teacher,
                            room,
                            section,
                            slot,
                            subject
                        )

    print(
        "FAILED:",
        section,
        subject.subject_name
    )

    return False


# ======================================================
# MAIN GENERATOR
# ======================================================

def generate_timetable(section, year, semester):

    TimeTable.objects.filter(
        section=section
    ).delete()

    preload_existing_schedule()

    tasks = create_tasks(
        section,
        year,
        semester
    )

    tasks = sort_tasks(
        tasks
    )

    if not tasks:

        return {
            "status": "failed",
            "message": (
                f"No subjects found for "
                f"{section.program.department.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}."
            )
        }

    if len(tasks) < len(DAYS):

        return {
            "status": "failed",
            "message": (
                f"Not enough weekly classes to allot at least one class "
                f"on every working day for "
                f"{section.program.department.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}."
            )
        }

    expected_lab_hours = defaultdict(int)

    for task in tasks:

        subject = task["subject"]

        if normalize_type(
            subject.subject_type
        ) == "lab":

            expected_lab_hours[
                subject.id
            ] += LAB_DURATION

    success = backtrack(
        tasks
    )

    if not success:

        TimeTable.objects.filter(
            section=section
        ).delete()

        preload_existing_schedule()

        resource_data = check_timetable_resources(
            section,
            year,
            semester
        )

        problem_lines = []

        for row in resource_data["resources"]:

            if row["status"] == "PROBLEM":

                problem_lines.append(
                    f"{row['subject']}: "
                    + ", ".join(row["problems"])
                )

        problem_text = " | ".join(problem_lines)

        if not problem_text:
            problem_text = (
                "Resources exist, but scheduler could not satisfy "
                "combined constraints like teacher clash, room clash, "
                "lab continuity, daily limit, or every-day class rule."
            )

        return {
            "status": "failed",
            "message": (
                f"No valid timetable found for "
                f"{section.program.department.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}. "
                f"Reason: {problem_text}"
            )
        }

    for day in DAYS:

        teaching_count = TimeTable.objects.filter(
            section=section,
            time_slot__day=day,
            is_lunch=False
        ).count()

        if teaching_count > MAX_TEACHING_HOURS_PER_DAY:

            TimeTable.objects.filter(
                section=section
            ).delete()

            preload_existing_schedule()

            return {
                "status": "failed",
                "message": (
                    f"{day} has more than "
                    f"{MAX_TEACHING_HOURS_PER_DAY} teaching hours for "
                    f"{section.program.department.name} - "
                    f"Year {section.year} - "
                    f"Semester {section.semester} - "
                    f"Section {section.section_name}."
                )
            }

    for subject_id, expected_hours in expected_lab_hours.items():

        subject = Subject.objects.get(
            id=subject_id
        )

        actual_hours = TimeTable.objects.filter(
            section=section,
            subject=subject,
            is_lunch=False
        ).count()

        if actual_hours != expected_hours:

            TimeTable.objects.filter(
                section=section
            ).delete()

            preload_existing_schedule()

            return {
                "status": "failed",
                "message": (
                    f"{subject.subject_name} could not be allocated "
                    f"for {expected_hours} lab hours in "
                    f"{section.program.department.name} - "
                    f"Year {section.year} - "
                    f"Semester {section.semester} - "
                    f"Section {section.section_name}."
                )
            }

        if not verify_lab_continuity(
            section,
            subject
        ):

            TimeTable.objects.filter(
                section=section
            ).delete()

            preload_existing_schedule()

            return {
                "status": "failed",
                "message": (
                    f"{subject.subject_name} lab is not continuous in "
                    f"{section.program.department.name} - "
                    f"Year {section.year} - "
                    f"Semester {section.semester} - "
                    f"Section {section.section_name}."
                )
            }

    lunch_result = allocate_lunch_for_section(
        section
    )

    print(
        "LUNCH RESULT:",
        section.section_name,
        lunch_result
    )

    if lunch_result["skipped"]:

        TimeTable.objects.filter(
            section=section
        ).delete()

        preload_existing_schedule()

        return {
            "status": "failed",
            "message": (
                f"Lunch/layout could not be completed for "
                f"{section.program.department.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}. "
                + ", ".join(lunch_result["skipped"])
            )
        }

    for day in DAYS:

        day_class_count = TimeTable.objects.filter(
            section=section,
            time_slot__day=day,
            is_lunch=False
        ).count()

        if day_class_count == 0:

            TimeTable.objects.filter(
                section=section
            ).delete()

            preload_existing_schedule()

            return {
                "status": "failed",
                "message": (
                    f"No class allotted on {day} for "
                    f"{section.program.department.name} - "
                    f"Year {section.year} - "
                    f"Semester {section.semester} - "
                    f"Section {section.section_name}. "
                    f"Every working day must have at least one class."
                )
            }

    preload_existing_schedule()

    return {
        "status": "success",
        "message": (
            f"Timetable generated successfully for "
            f"{section.program.department.name} - "
            f"Year {section.year} - "
            f"Semester {section.semester} - "
            f"Section {section.section_name}."
        )
    }