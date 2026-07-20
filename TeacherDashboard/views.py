from datetime import datetime

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db.models import Case, When, IntegerField, Q,Sum
from django.utils import timezone
from django.shortcuts import render, redirect

from HodDashboard.models import SectionSubjectTeacher, TimeTable
from TeacherDashboard.models import Teacher



from io import BytesIO
from xml.sax.saxutils import escape

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.utils.text import slugify

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, A3, landscape
from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import get_column_letter


from TeacherDashboard.models import Teacher

from HodDashboard.models import (
    TimeTable,
    TimeSlot,
)








@login_required(login_url="/account/")
def teacher_dashboard(request):

    # ==================================================
    # GET LOGGED-IN TEACHER
    # ==================================================

    teacher = (
        Teacher.objects
        .filter(
            user=request.user
        )
        .select_related(
            "department"
        )
        .first()
    )


    # ==================================================
    # TEACHER PROFILE NOT FOUND
    # ==================================================

    if not teacher:

        return render(
            request,
            "teacher_dashboard.html",
            {
                "teacher": None,
                "timetables": [],
                "today_classes": 0,
                "eligible_subjects": 0,
                "assigned_weekly_hours": 0,
                "weekly_capacity": 0,
                "remaining_hours": 0,
                "overload_hours": 0,
                "workload_percentage": 0,
                "buildings": [],
                "today": "",
                "today_date": timezone.localdate(),
                "next_class": None,
            }
        )


    # ==================================================
    # CURRENT DAY
    # ==================================================

    today_date = (
        timezone.localdate()
    )

    today = (
        today_date.strftime(
            "%A"
        )
    )

    current_time = (
        timezone.localtime()
        .time()
    )


    # ==================================================
    # TODAY'S TIMETABLE
    #
    # Teacher can be:
    #
    # 1. Main Teacher
    # 2. Assistant Teacher
    # ==================================================

    timetables = list(

        TimeTable.objects.filter(

            Q(
                teacher=teacher
            )
            |
            Q(
                assistant_teacher=teacher
            ),

            time_slot__day=today,

        )
        .select_related(

            "subject",

            "section",

            "section__program",

            "section__program__department",

            "room",

            "room__building",

            "time_slot",

            "teacher",

            "assistant_teacher",

        )
        .order_by(
            "time_slot__start_time"
        )

    )


    # ==================================================
    # TODAY'S CLASS COUNT
    # ==================================================

    today_classes = len(
        timetables
    )


    # ==================================================
    # ELIGIBLE SUBJECTS
    #
    # Subjects teacher is registered to teach.
    # ==================================================

    eligible_subjects = (
        teacher.subjects.count()
    )


    # ==================================================
    # TEACHER ACTUAL SUBJECT ALLOCATIONS
    #
    # Main Teacher OR Assistant Teacher
    # ==================================================

    teacher_assignments = (

        SectionSubjectTeacher.objects.filter(

            Q(
                teacher=teacher
            )
            |
            Q(
                assistant_teacher=teacher
            )

        )

    )


    # ==================================================
    # ASSIGNED WEEKLY HOURS
    # ==================================================

    assigned_weekly_hours = (

        teacher_assignments.aggregate(

            total=Sum(
                "subject__weekly_hours"
            )

        ).get(
            "total"
        )

        or 0

    )


    # ==================================================
    # MAXIMUM WEEKLY CAPACITY
    #
    # Example:
    #
    # 4 hours/day × 5 working days = 20 hours/week
    # ==================================================

    weekly_capacity = (

        (
            teacher.max_hours_per_day
            or 0
        )

        *

        (
            teacher.working_days
            or 0
        )

    )


    # ==================================================
    # REMAINING / OVERLOAD HOURS
    # ==================================================

    capacity_difference = (

        weekly_capacity
        -
        assigned_weekly_hours

    )


    remaining_hours = max(

        capacity_difference,

        0,

    )


    overload_hours = max(

        -capacity_difference,

        0,

    )


    # ==================================================
    # WORKLOAD PERCENTAGE
    # ==================================================

    if weekly_capacity > 0:

        workload_percentage = round(

            (
                assigned_weekly_hours
                /
                weekly_capacity
            )

            * 100

        )

    else:

        workload_percentage = 0


    # Keep progress bar inside 100%
    progress_percentage = min(

        workload_percentage,

        100,

    )


    # ==================================================
    # BUILDINGS USED TODAY
    # ==================================================

    buildings = sorted(
        {
            tt.room.building.building_name

            for tt in timetables

            if (
                tt.room
                and tt.room.building
            )
        }
    )


    # ==================================================
    # NEXT UPCOMING CLASS TODAY
    # ==================================================

    next_class = None


    for timetable in timetables:

        if (
            timetable.time_slot.start_time
            >= current_time
        ):

            next_class = timetable

            break


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "teacher":
            teacher,

        "timetables":
            timetables,

        "today":
            today,

        "today_date":
            today_date,

        "today_classes":
            today_classes,

        "eligible_subjects":
            eligible_subjects,

        "assigned_weekly_hours":
            assigned_weekly_hours,

        "weekly_capacity":
            weekly_capacity,

        "remaining_hours":
            remaining_hours,

        "overload_hours":
            overload_hours,

        "workload_percentage":
            workload_percentage,

        "progress_percentage":
            progress_percentage,

        "buildings":
            buildings,

        "next_class":
            next_class,

    }


    return render(
        request,
        "teacher_dashboard.html",
        context,
    )


@login_required(login_url="/account/")
def view_subjects(request):

    # ==================================================
    # ONLY TEACHER CAN ACCESS
    # ==================================================

    if request.user.role != "teacher":
        return redirect("teacher_login")


    # ==================================================
    # GET TEACHER DIRECTLY FROM LOGGED-IN USER
    #
    # CustomUser -> teacher_profile
    # ==================================================

    try:

        teacher = request.user.teacher_profile

    except Teacher.DoesNotExist:

        teacher = None


    # ==================================================
    # NO TEACHER PROFILE LINKED TO THIS USER
    # ==================================================

    if not teacher:

        return render(
            request,
            "view_subjects.html",
            {
                "teacher": None,
                "subjects": [],
                "total_subjects": 0,
                "total_sections": 0,
                "total_weekly_hours": 0,
            }
        )


    # ==================================================
    # GET ACTUAL TEACHING ASSIGNMENTS
    #
    # This is NOT Teacher.subjects.
    #
    # Teacher.subjects = eligible subjects
    #
    # SectionSubjectTeacher =
    # actual subject + section allocation
    # ==================================================

    assignments = (
        SectionSubjectTeacher.objects
        .filter(
            Q(teacher=teacher)
            |
            Q(assistant_teacher=teacher)
        )
        .select_related(
            "subject",
            "subject__program",
            "section",
            "section__program",
            "teacher",
            "assistant_teacher",
        )
        .order_by(
            "subject__program__name",
            "subject__semester",
            "subject__subject_name",
            "section__section_name",
        )
    )


    # ==================================================
    # GROUP ASSIGNMENTS BY SUBJECT
    # ==================================================

    subject_map = {}


    for assignment in assignments:

        subject = assignment.subject

        section = assignment.section


        if not subject or not section:
            continue


        # ==============================================
        # TEACHER ROLE
        # ==============================================

        if assignment.teacher_id == teacher.id:

            role = "Main Teacher"

        elif (
            assignment.assistant_teacher_id
            == teacher.id
        ):

            role = "Assistant Teacher"

        else:

            continue


        # ==============================================
        # CREATE SUBJECT RECORD
        # ==============================================

        if subject.id not in subject_map:

            subject_map[subject.id] = {

                "subject":
                    subject,

                "program":
                    subject.program,

                "weekly_hours":
                    subject.weekly_hours
                    or 0,

                "sections":
                    {},

            }


        # ==============================================
        # ADD SECTION
        # ==============================================

        subject_map[
            subject.id
        ][
            "sections"
        ][
            section.id
        ] = {

            "id":
                section.id,

            "name":
                section.section_name,

            "year":
                section.year,

            "semester":
                section.semester,

            "program_name":
                (
                    section.program.name
                    if section.program
                    else "Not Assigned"
                ),

            "role":
                role,

        }


    # ==================================================
    # FINAL DATA
    # ==================================================

    subjects = []

    all_section_ids = set()

    total_weekly_hours = 0


    for item in subject_map.values():

        section_list = list(
            item["sections"].values()
        )

        section_count = len(
            section_list
        )


        # Example:
        #
        # Python = 4 hours/week
        # Section A + B
        #
        # Teacher workload = 4 × 2 = 8
        #
        # Same calculation used by your Teacher model.

        total_hours_week = (

            item["weekly_hours"]

            *

            section_count

        )


        item["section_list"] = (
            section_list
        )

        item["section_count"] = (
            section_count
        )

        item["total_hours_week"] = (
            total_hours_week
        )


        total_weekly_hours += (
            total_hours_week
        )


        for section in section_list:

            all_section_ids.add(
                section["id"]
            )


        subjects.append(
            item
        )


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "teacher":
            teacher,

        "subjects":
            subjects,

        "total_subjects":
            len(subjects),

        "total_sections":
            len(all_section_ids),

        "total_weekly_hours":
            total_weekly_hours,

    }


    return render(
        request,
        "view_subjects.html",
        context,
    )




# ======================================================
# TEACHER TIMETABLE DAYS
# ======================================================

TEACHER_TIMETABLE_DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
]


# ======================================================
# GET LOGGED-IN TEACHER
# ======================================================

def get_logged_in_teacher(user):

    try:

        return user.teacher_profile

    except Teacher.DoesNotExist:

        return None


# ======================================================
# BUILD TEACHER TIMETABLE DATA
#
# Used by:
#
# 1. Timetable HTML
# 2. PDF Export
# 3. Excel Export
#
# This keeps all three outputs identical.
# ======================================================

def build_teacher_timetable_data(
    teacher
):

    # ==================================================
    # GET TEACHER TIMETABLE ENTRIES
    #
    # Teacher may be:
    #
    # 1. Main Teacher
    # 2. Assistant Teacher
    # ==================================================

    timetables = list(

        TimeTable.objects.filter(

            Q(
                teacher=teacher
            )
            |
            Q(
                assistant_teacher=teacher
            ),

            is_lunch=False,

        )
        .select_related(

            "subject",

            "subject__program",

            "section",

            "section__program",

            "section__program__department",

            "room",

            "room__building",

            "time_slot",

            "teacher",

            "assistant_teacher",

        )

    )


    # ==================================================
    # GET UNIQUE TIME RANGES
    #
    # IMPORTANT:
    #
    # We use Python set() instead of QuerySet.distinct()
    # to prevent repeated time columns.
    #
    # Example:
    #
    # 08:00 - 09:00 should appear only once,
    # not once for every day.
    # ==================================================

    slot_values = (

        TimeSlot.objects.filter(
            day__in=(
                TEACHER_TIMETABLE_DAYS
            )
        )
        .values_list(
            "start_time",
            "end_time",
        )

    )


    unique_slot_values = sorted(

        set(
            slot_values
        ),

        key=lambda slot: (
            slot[0],
            slot[1],
        ),

    )


    # ==================================================
    # TIME SLOT LIST
    # ==================================================

    time_slots = [

        {
            "start_time":
                start_time,

            "end_time":
                end_time,

            "label": (
                f"{start_time.strftime('%I:%M %p')} - "
                f"{end_time.strftime('%I:%M %p')}"
            ),
        }

        for (
            start_time,
            end_time
        )
        in unique_slot_values

    ]


    # ==================================================
    # CREATE TIMETABLE LOOKUP
    #
    # Key:
    #
    # (
    #     day,
    #     start_time,
    #     end_time
    # )
    #
    # Value:
    #
    # [TimeTable objects]
    # ==================================================

    timetable_map = {}


    for timetable in timetables:

        if not timetable.time_slot:

            continue


        key = (

            timetable.time_slot.day,

            timetable.time_slot.start_time,

            timetable.time_slot.end_time,

        )


        if key not in timetable_map:

            timetable_map[key] = []


        timetable_map[
            key
        ].append(
            timetable
        )


    # ==================================================
    # CREATE ROWS FOR HTML
    # ==================================================

    schedule_rows = []


    for day in TEACHER_TIMETABLE_DAYS:

        cells = []


        for slot in time_slots:

            key = (

                day,

                slot[
                    "start_time"
                ],

                slot[
                    "end_time"
                ],

            )


            entries = (
                timetable_map.get(
                    key,
                    [],
                )
            )


            cells.append(
                {
                    "entries":
                        entries,
                }
            )


        schedule_rows.append(
            {
                "day":
                    day,

                "cells":
                    cells,
            }
        )


    return {

        "timetables":
            timetables,

        "time_slots":
            time_slots,

        "schedule_rows":
            schedule_rows,

    }






@login_required(
    login_url="/account/"
)
def teacher_timetable(
    request
):

    # ==================================================
    # ONLY TEACHER
    # ==================================================

    if request.user.role != "teacher":

        return redirect(
            "teacher_login"
        )


    # ==================================================
    # GET LOGGED-IN TEACHER
    # ==================================================

    teacher = (
        get_logged_in_teacher(
            request.user
        )
    )


    # ==================================================
    # TEACHER NOT FOUND
    # ==================================================

    if not teacher:

        return render(

            request,

            "teacher_timetable.html",

            {

                "teacher":
                    None,

                "time_slots":
                    [],

                "schedule_rows":
                    [],

                "timetables":
                    [],

            },

        )


    # ==================================================
    # BUILD TIMETABLE
    # ==================================================

    timetable_data = (
        build_teacher_timetable_data(
            teacher
        )
    )


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "teacher":
            teacher,

        "time_slots":
            timetable_data[
                "time_slots"
            ],

        "schedule_rows":
            timetable_data[
                "schedule_rows"
            ],

        "timetables":
            timetable_data[
                "timetables"
            ],

    }


    return render(

        request,

        "teacher_timetable.html",

        context,

    )


@login_required(
    login_url="/account/"
)
def download_teacher_timetable_pdf(
    request
):

    # ==================================================
    # ONLY TEACHER
    # ==================================================

    if request.user.role != "teacher":

        return redirect(
            "teacher_login"
        )


    teacher = (
        get_logged_in_teacher(
            request.user
        )
    )


    if not teacher:

        return redirect(
            "teacher_timetable"
        )


    # ==================================================
    # BUILD SAME TIMETABLE DATA
    # ==================================================

    timetable_data = (
        build_teacher_timetable_data(
            teacher
        )
    )


    time_slots = (
        timetable_data[
            "time_slots"
        ]
    )

    schedule_rows = (
        timetable_data[
            "schedule_rows"
        ]
    )


    # ==================================================
    # CHOOSE PAGE SIZE
    #
    # A4 for normal number of time columns.
    # A3 if many time columns exist.
    #
    # Both are landscape and kept on one page.
    # ==================================================

    if len(
        time_slots
    ) > 8:

        page_size = landscape(
            A3
        )

    else:

        page_size = landscape(
            A4
        )


    # ==================================================
    # PDF BUFFER
    # ==================================================

    buffer = BytesIO()


    # ==================================================
    # PDF DOCUMENT
    # ==================================================

    document = SimpleDocTemplate(

        buffer,

        pagesize=page_size,

        rightMargin=8 * mm,

        leftMargin=8 * mm,

        topMargin=8 * mm,

        bottomMargin=8 * mm,

    )


    # ==================================================
    # STYLES
    # ==================================================

    styles = (
        getSampleStyleSheet()
    )


    title_style = ParagraphStyle(

        "TeacherTimetableTitle",

        parent=(
            styles["Title"]
        ),

        fontName=
            "Helvetica-Bold",

        fontSize=16,

        leading=19,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#1E1B4B"
            )
        ),

        spaceAfter=4,

    )


    info_style = ParagraphStyle(

        "TeacherTimetableInfo",

        parent=(
            styles["Normal"]
        ),

        fontName=
            "Helvetica",

        fontSize=8,

        leading=10,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#475569"
            )
        ),

    )


    cell_style = ParagraphStyle(

        "TimetableCell",

        parent=(
            styles["Normal"]
        ),

        fontName=
            "Helvetica",

        fontSize=6,

        leading=7.5,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#0F172A"
            )
        ),

    )


    header_style = ParagraphStyle(

        "TimetableHeader",

        parent=(
            styles["Normal"]
        ),

        fontName=
            "Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=TA_CENTER,

        textColor=colors.white,

    )


    # ==================================================
    # PDF CONTENT
    # ==================================================

    elements = []


    elements.append(

        Paragraph(

            "Teacher Timetable",

            title_style,

        )

    )


    teacher_name = escape(
        teacher.name
    )


    department_name = (

        escape(
            teacher.department.name
        )

        if teacher.department

        else "Not Assigned"

    )


    elements.append(

        Paragraph(

            (
                f"<b>Teacher:</b> "
                f"{teacher_name}"
                f"&nbsp;&nbsp;&nbsp;&nbsp;"
                f"<b>Department:</b> "
                f"{department_name}"
            ),

            info_style,

        )

    )


    elements.append(

        Spacer(
            1,
            6,
        )

    )


    # ==================================================
    # TABLE HEADER
    # ==================================================

    table_data = [

        [

            Paragraph(
                "Day",
                header_style,
            )

        ]

        +

        [

            Paragraph(
                escape(
                    slot["label"]
                ),
                header_style,
            )

            for slot
            in time_slots

        ]

    ]


    # ==================================================
    # TABLE BODY
    # ==================================================

    for row in schedule_rows:

        pdf_row = [

            Paragraph(

                f"<b>{escape(row['day'])}</b>",

                cell_style,

            )

        ]


        for cell in row[
            "cells"
        ]:

            entries = (
                cell["entries"]
            )


            if not entries:

                pdf_row.append(

                    Paragraph(

                        "---",

                        cell_style,

                    )

                )

                continue


            cell_contents = []


            for timetable in entries:

                subject_name = (

                    escape(
                        timetable
                        .subject
                        .subject_name
                    )

                    if timetable.subject

                    else "Not Assigned"

                )


                subject_code = (

                    escape(
                        timetable
                        .subject
                        .subject_code
                    )

                    if (
                        timetable.subject
                        and
                        timetable.subject
                        .subject_code
                    )

                    else ""

                )


                program_name = (

                    escape(
                        timetable
                        .section
                        .program
                        .name
                    )

                    if (
                        timetable.section
                        and
                        timetable.section
                        .program
                    )

                    else "Not Assigned"

                )


                semester = (

                    timetable
                    .section
                    .semester

                    if timetable.section

                    else "-"

                )


                section_name = (

                    escape(
                        timetable
                        .section
                        .section_name
                    )

                    if timetable.section

                    else "-"

                )


                # ======================================
                # ROLE
                # ======================================

                if (
                    timetable.teacher_id
                    ==
                    teacher.id
                ):

                    role = (
                        "Main Teacher"
                    )

                else:

                    role = (
                        "Assistant Teacher"
                    )


                # ======================================
                # ROOM
                # ======================================

                if timetable.room:

                    room_text = (

                        f"Room "
                        f"{escape(timetable.room.room_number)}"

                    )

                else:

                    room_text = (
                        "Room Not Assigned"
                    )


                # ======================================
                # BUILDING
                # ======================================

                if (
                    timetable.room
                    and
                    timetable.room.building
                ):

                    building_text = (

                        escape(
                            timetable
                            .room
                            .building
                            .building_name
                        )

                    )

                else:

                    building_text = (
                        "Building Not Assigned"
                    )


                content = (

                    f"<b>{subject_name}</b>"

                )


                if subject_code:

                    content += (

                        f"<br/>"
                        f"{subject_code}"

                    )


                content += (

                    f"<br/>"
                    f"{program_name}"

                    f"<br/>"
                    f"Sem {semester} | "
                    f"Sec {section_name}"

                    f"<br/>"
                    f"{building_text} | "
                    f"{room_text}"

                    f"<br/>"
                    f"{role}"

                )


                cell_contents.append(
                    content
                )


            final_cell_text = (

                "<br/><br/>".join(
                    cell_contents
                )

            )


            pdf_row.append(

                Paragraph(

                    final_cell_text,

                    cell_style,

                )

            )


        table_data.append(
            pdf_row
        )


    # ==================================================
    # TABLE COLUMN WIDTHS
    # ==================================================

    page_width = (
        page_size[0]
    )


    usable_width = (

        page_width

        -
        (16 * mm)

    )


    day_column_width = (
        20 * mm
    )


    if time_slots:

        time_column_width = (

            usable_width
            -
            day_column_width

        ) / len(
            time_slots
        )

    else:

        time_column_width = (
            30 * mm
        )


    column_widths = [

        day_column_width

    ] + [

        time_column_width

        for _
        in time_slots

    ]


    # ==================================================
    # BUILD PDF TABLE
    # ==================================================

    timetable_table = Table(

        table_data,

        colWidths=(
            column_widths
        ),

        repeatRows=1,

        hAlign="CENTER",

    )


    timetable_table.setStyle(

        TableStyle(

            [

                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor(
                        "#312E81"
                    ),
                ),

                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white,
                ),

                (
                    "BACKGROUND",
                    (0, 1),
                    (0, -1),
                    colors.HexColor(
                        "#EEF2FF"
                    ),
                ),

                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),

                (
                    "ALIGN",
                    (0, 0),
                    (-1, -1),
                    "CENTER",
                ),

                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.HexColor(
                        "#CBD5E1"
                    ),
                ),

                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    3,
                ),

                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    3,
                ),

                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),

                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),

            ]

        )

    )


    elements.append(
        timetable_table
    )


    # ==================================================
    # GENERATE PDF
    # ==================================================

    document.build(
        elements
    )


    pdf = buffer.getvalue()

    buffer.close()


    # ==================================================
    # RESPONSE
    # ==================================================

    filename = (

        f"{slugify(teacher.name)}"
        f"_teacher_timetable.pdf"

    )


    response = HttpResponse(

        pdf,

        content_type=
            "application/pdf",

    )


    response[
        "Content-Disposition"
    ] = (

        f'attachment; '
        f'filename="{filename}"'

    )


    return response

@login_required(
    login_url="/account/"
)
def download_teacher_timetable_excel(
    request
):

    # ==================================================
    # ONLY TEACHER
    # ==================================================

    if request.user.role != "teacher":

        return redirect(
            "teacher_login"
        )


    teacher = (
        get_logged_in_teacher(
            request.user
        )
    )


    if not teacher:

        return redirect(
            "teacher_timetable"
        )


    # ==================================================
    # SAME TIMETABLE DATA
    # ==================================================

    timetable_data = (
        build_teacher_timetable_data(
            teacher
        )
    )


    time_slots = (
        timetable_data[
            "time_slots"
        ]
    )


    schedule_rows = (
        timetable_data[
            "schedule_rows"
        ]
    )


    # ==================================================
    # CREATE WORKBOOK
    # ==================================================

    workbook = Workbook()


    worksheet = (
        workbook.active
    )


    worksheet.title = (
        "Teacher Timetable"
    )


    total_columns = (

        len(
            time_slots
        )

        + 1

    )


    last_column_letter = (

        get_column_letter(
            total_columns
        )

    )


    # ==================================================
    # TITLE
    # ==================================================

    worksheet.merge_cells(

        start_row=1,

        start_column=1,

        end_row=1,

        end_column=(
            total_columns
        ),

    )


    title_cell = (
        worksheet.cell(
            row=1,
            column=1,
        )
    )


    title_cell.value = (
        "Teacher Timetable"
    )


    title_cell.font = Font(

        bold=True,

        size=18,

        color="FFFFFF",

    )


    title_cell.fill = PatternFill(

        fill_type="solid",

        fgColor="312E81",

    )


    title_cell.alignment = Alignment(

        horizontal="center",

        vertical="center",

    )


    worksheet.row_dimensions[
        1
    ].height = 30


    # ==================================================
    # TEACHER INFORMATION
    # ==================================================

    worksheet.merge_cells(

        start_row=2,

        start_column=1,

        end_row=2,

        end_column=(
            total_columns
        ),

    )


    teacher_info_cell = (
        worksheet.cell(
            row=2,
            column=1,
        )
    )


    department_name = (

        teacher.department.name

        if teacher.department

        else "Not Assigned"

    )


    teacher_info_cell.value = (

        f"Teacher: "
        f"{teacher.name}"
        f"    |    "
        f"Department: "
        f"{department_name}"

    )


    teacher_info_cell.font = Font(

        bold=True,

        size=11,

        color="334155",

    )


    teacher_info_cell.alignment = Alignment(

        horizontal="center",

        vertical="center",

    )


    worksheet.row_dimensions[
        2
    ].height = 24


    # ==================================================
    # EMPTY ROW 3
    # TABLE STARTS ROW 4
    # ==================================================

    header_row = 4


    # ==================================================
    # HEADER STYLE
    # ==================================================

    dark_fill = PatternFill(

        fill_type="solid",

        fgColor="0F172A",

    )


    white_font = Font(

        bold=True,

        color="FFFFFF",

    )


    thin_border = Border(

        left=Side(

            style="thin",

            color="CBD5E1",

        ),

        right=Side(

            style="thin",

            color="CBD5E1",

        ),

        top=Side(

            style="thin",

            color="CBD5E1",

        ),

        bottom=Side(

            style="thin",

            color="CBD5E1",

        ),

    )


    # ==================================================
    # DAY HEADER
    # ==================================================

    day_header = (
        worksheet.cell(
            row=header_row,
            column=1,
        )
    )


    day_header.value = "Day"

    day_header.fill = (
        dark_fill
    )

    day_header.font = (
        white_font
    )

    day_header.alignment = Alignment(

        horizontal="center",

        vertical="center",

    )

    day_header.border = (
        thin_border
    )


    # ==================================================
    # TIME HEADERS
    # ==================================================

    for column_index, slot in enumerate(

        time_slots,

        start=2,

    ):

        cell = worksheet.cell(

            row=header_row,

            column=column_index,

        )


        cell.value = (
            slot["label"]
        )


        cell.fill = (
            dark_fill
        )

        cell.font = (
            white_font
        )

        cell.alignment = Alignment(

            horizontal="center",

            vertical="center",

            wrap_text=True,

        )

        cell.border = (
            thin_border
        )


    worksheet.row_dimensions[
        header_row
    ].height = 35


    # ==================================================
    # TIMETABLE DATA
    # ==================================================

    for row_index, schedule_row in enumerate(

        schedule_rows,

        start=(
            header_row
            + 1
        ),

    ):

        # ==============================================
        # DAY
        # ==============================================

        day_cell = worksheet.cell(

            row=row_index,

            column=1,

        )


        day_cell.value = (
            schedule_row[
                "day"
            ]
        )


        day_cell.font = Font(

            bold=True,

            color="312E81",

        )


        day_cell.fill = PatternFill(

            fill_type="solid",

            fgColor="EEF2FF",

        )


        day_cell.alignment = Alignment(

            horizontal="center",

            vertical="center",

        )


        day_cell.border = (
            thin_border
        )


        # ==============================================
        # TIME CELLS
        # ==============================================

        for column_index, timetable_cell in enumerate(

            schedule_row[
                "cells"
            ],

            start=2,

        ):

            excel_cell = (
                worksheet.cell(

                    row=row_index,

                    column=column_index,

                )
            )


            entries = (

                timetable_cell[
                    "entries"
                ]

            )


            if not entries:

                excel_cell.value = (
                    "---"
                )


                excel_cell.font = Font(

                    color="94A3B8",

                    italic=True,

                )


            else:

                entry_texts = []


                for timetable in entries:

                    # ==================================
                    # ROLE
                    # ==================================

                    if (
                        timetable.teacher_id
                        ==
                        teacher.id
                    ):

                        role = (
                            "Main Teacher"
                        )

                    else:

                        role = (
                            "Assistant Teacher"
                        )


                    subject_name = (

                        timetable
                        .subject
                        .subject_name

                        if timetable.subject

                        else "Not Assigned"

                    )


                    subject_code = (

                        timetable
                        .subject
                        .subject_code

                        if (
                            timetable.subject
                            and
                            timetable
                            .subject
                            .subject_code
                        )

                        else ""

                    )


                    program_name = (

                        timetable
                        .section
                        .program
                        .name

                        if (
                            timetable.section
                            and
                            timetable
                            .section
                            .program
                        )

                        else "Not Assigned"

                    )


                    section_name = (

                        timetable
                        .section
                        .section_name

                        if timetable.section

                        else "-"

                    )


                    semester = (

                        timetable
                        .section
                        .semester

                        if timetable.section

                        else "-"

                    )


                    if (
                        timetable.room
                        and
                        timetable
                        .room
                        .building
                    ):

                        location = (

                            f"{timetable.room.building.building_name}"
                            f" - Room "
                            f"{timetable.room.room_number}"

                        )

                    elif timetable.room:

                        location = (

                            f"Room "
                            f"{timetable.room.room_number}"

                        )

                    else:

                        location = (
                            "Room Not Assigned"
                        )


                    entry_text = (

                        f"{subject_name}"

                    )


                    if subject_code:

                        entry_text += (

                            f" ({subject_code})"

                        )


                    entry_text += (

                        f"\n"
                        f"{program_name}"

                        f"\n"
                        f"Semester {semester} | "
                        f"Section {section_name}"

                        f"\n"
                        f"{location}"

                        f"\n"
                        f"{role}"

                    )


                    entry_texts.append(
                        entry_text
                    )


                excel_cell.value = (

                    "\n\n".join(
                        entry_texts
                    )

                )


                excel_cell.font = Font(

                    color="0F172A",

                    size=9,

                )


            excel_cell.alignment = Alignment(

                horizontal="center",

                vertical="center",

                wrap_text=True,

            )


            excel_cell.border = (
                thin_border
            )


        worksheet.row_dimensions[
            row_index
        ].height = 95


    # ==================================================
    # COLUMN WIDTHS
    # ==================================================

    worksheet.column_dimensions[
        "A"
    ].width = 14


    for column_index in range(

        2,

        total_columns + 1,

    ):

        column_letter = (

            get_column_letter(
                column_index
            )

        )


        worksheet.column_dimensions[
            column_letter
        ].width = 24


    # ==================================================
    # FREEZE HEADER
    # ==================================================

    worksheet.freeze_panes = (
        "B5"
    )


    # ==================================================
    # PRINT SETTINGS
    #
    # Fits timetable on one printed page.
    # ==================================================

    worksheet.page_setup.orientation = (
        "landscape"
    )


    worksheet.page_setup.fitToWidth = (
        1
    )


    worksheet.page_setup.fitToHeight = (
        1
    )


    worksheet.sheet_properties.pageSetUpPr.fitToPage = (
        True
    )


    worksheet.print_area = (

        f"A1:"
        f"{last_column_letter}"
        f"{header_row + len(schedule_rows)}"

    )


    worksheet.sheet_view.showGridLines = (
        False
    )


    # ==================================================
    # SAVE TO BUFFER
    # ==================================================

    output = BytesIO()


    workbook.save(
        output
    )


    output.seek(
        0
    )


    # ==================================================
    # RESPONSE
    # ==================================================

    filename = (

        f"{slugify(teacher.name)}"
        f"_teacher_timetable.xlsx"

    )


    response = HttpResponse(

        output.getvalue(),

        content_type=(

            "application/"
            "vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"

        ),

    )


    response[
        "Content-Disposition"
    ] = (

        f'attachment; '
        f'filename="{filename}"'

    )


    return response

@login_required(login_url="/account/")
def teacher_profile(request):

    if request.user.role != "teacher":
        return redirect("teacher_login")

    teacher = (
        Teacher.objects
        .filter(user=request.user)
        .select_related(
            "user",
            "department",
        )
        .prefetch_related(
            "subjects",
            "subjects__program",
        )
        .first()
    )

    if not teacher:
        return render(
            request,
            "teacher_profile.html",
            {
                "teacher": None,
            }
        )

    # ==============================================
    # WEEKLY CAPACITY
    # ==============================================

    weekly_capacity = (
        (teacher.max_hours_per_day or 0)
        *
        (teacher.working_days or 0)
    )

    # ==============================================
    # THIS TEACHER'S ACTUAL ALLOCATIONS
    # ==============================================

    allocations = (
        SectionSubjectTeacher.objects.filter(
            Q(teacher=teacher)
            |
            Q(assistant_teacher=teacher)
        )
    )

    # ==============================================
    # ALLOTTED WEEKLY HOURS
    # ==============================================

    allotted_weekly_hours = (
        allocations.aggregate(
            total=Sum(
                "subject__weekly_hours"
            )
        ).get("total")
        or 0
    )

    # ==============================================
    # REMAINING CAPACITY
    # ==============================================

    remaining_hours = max(
        weekly_capacity
        -
        allotted_weekly_hours,
        0,
    )

    # ==============================================
    # WORKLOAD PERCENTAGE
    # ==============================================

    if weekly_capacity > 0:

        workload_percentage = round(
            (
                allotted_weekly_hours
                /
                weekly_capacity
            )
            * 100
        )

    else:

        workload_percentage = 0

    progress_percentage = min(
        workload_percentage,
        100,
    )

    # ==============================================
    # ELIGIBLE SUBJECTS
    # ==============================================

    eligible_subjects_count = (
        teacher.subjects.count()
    )

    # ==============================================
    # ASSIGNED SECTIONS
    # ==============================================

    assigned_sections_count = (
        allocations
        .values("section_id")
        .distinct()
        .count()
    )

    context = {
        "teacher": teacher,

        "weekly_capacity":
            weekly_capacity,

        "allotted_weekly_hours":
            allotted_weekly_hours,

        "remaining_hours":
            remaining_hours,

        "workload_percentage":
            workload_percentage,

        "progress_percentage":
            progress_percentage,

        "eligible_subjects_count":
            eligible_subjects_count,

        "assigned_sections_count":
            assigned_sections_count,
    }

    return render(
        request,
        "teacher_profile.html",
        context,
    )


@login_required(login_url="/account/")
def password_reset(request):

    if request.method == "POST":

        

        new_password = (
            request.POST.get("new_password1")
            or request.POST.get("new_password")
            or request.POST.get("password")
            or ""
        ).strip()

        confirm_password = (
            request.POST.get("new_password2")
            or request.POST.get("confirm_password")
            or request.POST.get("password_confirm")
            or ""
        ).strip()

        if not new_password or not confirm_password:
            messages.error(request, "Please enter both password fields.")
            return render(request, "password_reset.html")

        if new_password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return render(request, "password_reset.html")

        if len(new_password) < 8:
            messages.error(request, "Password must be at least 8 characters long.")
            return render(request, "password_reset.html")

        user = request.user
        user.set_password(new_password)
        user.save()

        update_session_auth_hash(request, user)

        messages.success(request, "Password changed successfully.")

        return redirect("teacher_dashboard")

    return render(request, "password_reset.html")