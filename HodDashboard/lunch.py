import random
from datetime import time

from django.db import transaction
from django.db.models import Q

from StudentDashboard.models import Student

from .models import (
    Section,
    Room,
    TimeSlot,
    TimeTable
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
]

MAX_TEACHING_HOURS_PER_DAY = 6

# Lunch is allowed only in these middle slots
ALLOWED_LUNCH_WINDOWS = [
    (time(10, 0), time(11, 0)),
    (time(11, 0), time(12, 0)),
    (time(12, 0), time(13, 0)),
    (time(13, 0), time(14, 0)),
    (time(14, 0), time(15, 0)),
]

# Same department + year + semester + day:
# maximum 2 sections should share the same lunch slot.
MAX_SECTIONS_PER_LUNCH_SLOT = 2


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


def get_day_slots(day):

    return list(
        TimeSlot.objects.filter(
            day=day,
            start_time__gte=time(8, 0),
            end_time__lte=time(17, 0)
        ).order_by(
            "start_time"
        )
    )


def get_allowed_lunch_slots(day):

    slots = []

    for start, end in ALLOWED_LUNCH_WINDOWS:

        slot = TimeSlot.objects.filter(
            day=day,
            start_time=start,
            end_time=end
        ).first()

        if slot:
            slots.append(slot)

    return slots


def get_day_class_entries(section, day):

    return list(
        TimeTable.objects.filter(
            section=section,
            time_slot__day=day,
            is_lunch=False
        ).select_related(
            "subject",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
            "time_slot"
        ).order_by(
            "time_slot__start_time"
        )
    )


# ======================================================
# LUNCH POSITION RULE
# ======================================================

def get_lunch_positions_by_class_count(class_count):

    """
    Rules:

    4 or fewer classes -> no lunch
    5 classes          -> lunch after 2 or 3 classes
    6 classes          -> lunch after 2, 3, or 4 classes
    """

    if class_count <= 4:
        return []

    if class_count == 5:

        positions = [2, 3]

        random.shuffle(
            positions
        )

        return positions

    if class_count == 6:

        positions = [2, 3, 4]

        random.shuffle(
            positions
        )

        return positions

    return []


# ======================================================
# LUNCH SLOT CIRCULATION
# ======================================================

def get_lunch_load_for_slot(section, lunch_slot):

    return TimeTable.objects.filter(
        is_lunch=True,
        time_slot=lunch_slot,
        section__program__department=section.program.department,
        section__year=section.year,
        section__semester=section.semester
    ).exclude(
        section=section
    ).count()


def get_circulated_lunch_slots(section, day):

    allowed_slots = get_allowed_lunch_slots(day)

    candidates = []

    for slot in allowed_slots:

        load = get_lunch_load_for_slot(
            section,
            slot
        )

        if load < MAX_SECTIONS_PER_LUNCH_SLOT:

            candidates.append(
                (
                    load,
                    random.randint(1, 1000),
                    slot
                )
            )

    candidates.sort(
        key=lambda item: (
            item[0],
            item[1]
        )
    )

    selected_slots = [
        item[2]
        for item in candidates
    ]

    # Fallback:
    # Lunch is mandatory only for 5 or 6 classes.
    # If all lunch slots already have 2 sections,
    # still try all allowed lunch slots.
    if not selected_slots:

        fallback_slots = allowed_slots[:]

        random.shuffle(
            fallback_slots
        )

        return fallback_slots

    return selected_slots


# ======================================================
# LAB SAFETY
# ======================================================

def is_lab_entry(entry):

    if entry.subject is None:
        return False

    return normalize_type(
        entry.subject.subject_type
    ) == "lab"


def is_lunch_position_breaking_lab(class_entries, lunch_position):

    """
    lunch_position = number of classes before lunch.

    Example:
    lunch_position = 2

    Class 1
    Class 2
    Lunch
    Class 3
    Class 4

    If Class 2 and Class 3 are part of the same lab block,
    lunch would break the 3-hour lab.
    """

    if lunch_position <= 0:
        return False

    if lunch_position >= len(class_entries):
        return False

    previous_entry = class_entries[lunch_position - 1]
    next_entry = class_entries[lunch_position]

    if not is_lab_entry(previous_entry):
        return False

    if not is_lab_entry(next_entry):
        return False

    same_subject = previous_entry.subject_id == next_entry.subject_id
    same_teacher = previous_entry.teacher_id == next_entry.teacher_id

    previous_room_key = get_physical_room_key(
        previous_entry.room
    )

    next_room_key = get_physical_room_key(
        next_entry.room
    )

    same_room = previous_room_key == next_room_key

    return same_subject and same_teacher and same_room


# ======================================================
# BUSY CHECKS
# ======================================================

def is_teacher_busy(teacher, slot, exclude_ids):

    if teacher is None:
        return False

    return TimeTable.objects.filter(
        Q(teacher=teacher) |
        Q(assistant_teacher=teacher),
        time_slot=slot
    ).exclude(
        id__in=exclude_ids
    ).exists()


def is_section_busy(section, slot, exclude_ids):

    return TimeTable.objects.filter(
        section=section,
        time_slot=slot
    ).exclude(
        id__in=exclude_ids
    ).exists()


def is_physical_room_busy(room, slot, exclude_ids):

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
        id__in=exclude_ids
    ).exists()


def get_available_room(entry, target_slot, exclude_ids):

    if entry.subject is None:
        return None

    subject_type = normalize_type(
        entry.subject.subject_type
    )

    student_count = Student.objects.filter(
        section=entry.section
    ).count()

    # Prefer same room first
    if entry.room:

        same_room_busy = is_physical_room_busy(
            entry.room,
            target_slot,
            exclude_ids
        )

        if (
            not same_room_busy and
            normalize_type(entry.room.room_type) == subject_type and
            entry.room.capacity >= student_count and
            entry.room.is_active and
            entry.room.departments.filter(
                id=entry.section.program.department_id
            ).exists()
        ):
            return entry.room

    # Otherwise find another room from same department
    rooms = Room.objects.filter(
        departments=entry.section.program.department,
        room_type__iexact=subject_type,
        capacity__gte=student_count,
        is_active=True
    ).select_related(
        "building"
    ).order_by(
        "capacity"
    )

    for room in rooms:

        room_busy = is_physical_room_busy(
            room,
            target_slot,
            exclude_ids
        )

        if not room_busy:
            return room

    return None


def can_place_entry_at_slot(entry, target_slot, exclude_ids):

    if is_section_busy(
        entry.section,
        target_slot,
        exclude_ids
    ):
        return False, None

    if is_teacher_busy(
        entry.teacher,
        target_slot,
        exclude_ids
    ):
        return False, None

    if is_teacher_busy(
        entry.assistant_teacher,
        target_slot,
        exclude_ids
    ):
        return False, None

    new_room = get_available_room(
        entry,
        target_slot,
        exclude_ids
    )

    if new_room is None:
        return False, None

    return True, new_room


# ======================================================
# RANDOM LAYOUT WITHOUT LUNCH
# ======================================================

def get_random_slots_without_lunch(day, class_count):

    """
    For 1, 2, 3, or 4 classes:
    lunch is not required.
    Classes can start randomly.
    Classes must be continuous.
    """

    day_slots = get_day_slots(day)

    possible_layouts = []

    for i in range(
        0,
        len(day_slots) - class_count + 1
    ):

        selected_slots = day_slots[
            i:i + class_count
        ]

        valid = True

        for j in range(
            len(selected_slots) - 1
        ):

            if selected_slots[j].end_time != selected_slots[j + 1].start_time:
                valid = False
                break

        if valid:

            possible_layouts.append(
                selected_slots
            )

    random.shuffle(
        possible_layouts
    )

    return possible_layouts


def apply_layout_without_lunch(section, day, class_entries, plan):

    with transaction.atomic():

        entry_ids = [
            entry.id
            for entry in class_entries
        ]

        TimeTable.objects.filter(
            id__in=entry_ids
        ).delete()

        TimeTable.objects.filter(
            section=section,
            time_slot__day=day,
            is_lunch=True
        ).delete()

        for entry, target_slot, new_room in plan:

            TimeTable.objects.create(
                section=section,
                time_slot=target_slot,
                subject=entry.subject,
                teacher=entry.teacher,
                assistant_teacher=entry.assistant_teacher,
                room=new_room,
                is_lunch=False
            )

    return True


# ======================================================
# FLEXIBLE LAYOUT WITH LUNCH
# ======================================================

def get_slots_around_lunch(day, lunch_slot, lunch_position, class_count):

    """
    This function does NOT force classes to start from 8 AM.

    It places classes compactly around the selected lunch slot.
    """

    day_slots = get_day_slots(day)

    before_slots = [
        slot for slot in day_slots
        if slot.end_time <= lunch_slot.start_time
    ]

    after_slots = [
        slot for slot in day_slots
        if slot.start_time >= lunch_slot.end_time
    ]

    before_needed = lunch_position
    after_needed = class_count - lunch_position

    if len(before_slots) < before_needed:
        return []

    if len(after_slots) < after_needed:
        return []

    selected_before = before_slots[-before_needed:]
    selected_after = after_slots[:after_needed]

    final_slots = selected_before + selected_after

    if len(final_slots) != class_count:
        return []

    return final_slots


def can_apply_layout(section, class_entries, final_slots):

    moving_ids = [
        entry.id
        for entry in class_entries
    ]

    plan = []

    for entry, target_slot in zip(
        class_entries,
        final_slots
    ):

        can_place, new_room = can_place_entry_at_slot(
            entry,
            target_slot,
            moving_ids
        )

        if not can_place:
            return False, []

        plan.append(
            (
                entry,
                target_slot,
                new_room
            )
        )

    return True, plan


def apply_layout_with_lunch(section, day, class_entries, lunch_slot, plan):

    with transaction.atomic():

        entry_ids = [
            entry.id
            for entry in class_entries
        ]

        TimeTable.objects.filter(
            id__in=entry_ids
        ).delete()

        TimeTable.objects.filter(
            section=section,
            time_slot__day=day,
            is_lunch=True
        ).delete()

        for entry, target_slot, new_room in plan:

            TimeTable.objects.create(
                section=section,
                time_slot=target_slot,
                subject=entry.subject,
                teacher=entry.teacher,
                assistant_teacher=entry.assistant_teacher,
                room=new_room,
                is_lunch=False
            )

        TimeTable.objects.create(
            section=section,
            time_slot=lunch_slot,
            subject=None,
            teacher=None,
            assistant_teacher=None,
            room=None,
            is_lunch=True
        )

    return True


# ======================================================
# INSERT LUNCH FOR ONE DAY
# ======================================================

def try_insert_lunch_for_day(section, day, class_entries):

    class_count = len(class_entries)

    lunch_positions = get_lunch_positions_by_class_count(
        class_count
    )

    if not lunch_positions:
        return False, None, None

    lunch_slots = get_circulated_lunch_slots(
        section,
        day
    )

    for lunch_position in lunch_positions:

        if is_lunch_position_breaking_lab(
            class_entries,
            lunch_position
        ):
            continue

        for lunch_slot in lunch_slots:

            final_slots = get_slots_around_lunch(
                day,
                lunch_slot,
                lunch_position,
                class_count
            )

            if not final_slots:
                continue

            can_apply, plan = can_apply_layout(
                section,
                class_entries,
                final_slots
            )

            if not can_apply:
                continue

            apply_layout_with_lunch(
                section,
                day,
                class_entries,
                lunch_slot,
                plan
            )

            return True, lunch_slot, lunch_position

    return False, None, None


# ======================================================
# ALLOCATE LUNCH FOR ONE SECTION
# ======================================================

def allocate_lunch_for_section(section):

    result = {
        "section": section.section_name,
        "inserted": [],
        "not_needed": [],
        "skipped": []
    }

    for day in DAYS:

        TimeTable.objects.filter(
            section=section,
            time_slot__day=day,
            is_lunch=True
        ).delete()

        class_entries = get_day_class_entries(
            section,
            day
        )

        class_count = len(class_entries)

        # ==================================
        # 0 CLASS
        # ==================================
        if class_count == 0:

            result["not_needed"].append(
                day
            )
            continue

        # ==================================
        # 1, 2, 3, 4 CLASSES
        # No lunch needed.
        # Start time can be random.
        # ==================================
        if class_count <= 4:

            possible_layouts = get_random_slots_without_lunch(
                day,
                class_count
            )

            applied = False

            for final_slots in possible_layouts:

                can_apply, plan = can_apply_layout(
                    section,
                    class_entries,
                    final_slots
                )

                if can_apply:

                    apply_layout_without_lunch(
                        section,
                        day,
                        class_entries,
                        plan
                    )

                    result["not_needed"].append(
                        (
                            f"{day} no lunch needed, "
                            f"{class_count} classes placed continuously"
                        )
                    )

                    applied = True
                    break

            if not applied:

                result["skipped"].append(
                    (
                        f"{day} has {class_count} classes "
                        f"but could not place them continuously"
                    )
                )

            continue

        # ==================================
        # MORE THAN 6 CLASSES
        # ==================================
        if class_count > MAX_TEACHING_HOURS_PER_DAY:

            result["skipped"].append(
                f"{day} has more than 6 teaching classes"
            )
            continue

        # ==================================
        # 5, 6 CLASSES
        # Lunch is mandatory.
        # ==================================
        success, lunch_slot, lunch_position = try_insert_lunch_for_day(
            section,
            day,
            class_entries
        )

        if success:

            result["inserted"].append(
                (
                    f"{day} after {lunch_position} classes "
                    f"({lunch_slot.start_time.strftime('%I:%M %p')} - "
                    f"{lunch_slot.end_time.strftime('%I:%M %p')})"
                )
            )

        else:

            result["skipped"].append(
                (
                    f"{day} could not satisfy lunch rule "
                    f"for {class_count} classes"
                )
            )

    return result


# ======================================================
# ALLOCATE LUNCH FOR ALL SECTIONS
# ======================================================

def allocate_lunch_for_all_sections(
    department=None,
    year=None,
    semester=None
):

    sections = Section.objects.all()

    if department:

        sections = sections.filter(
            program__department=department
        )

    if year:

        sections = sections.filter(
            year=year
        )

    if semester:

        sections = sections.filter(
            semester=semester
        )

    final_result = []

    for section in sections.order_by(
        "year",
        "semester",
        "section_name"
    ):

        result = allocate_lunch_for_section(
            section
        )

        final_result.append(
            result
        )

    return final_result