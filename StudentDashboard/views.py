from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from HodDashboard.models import Department, Section
from .models import Student, Section
from HodDashboard.models import Section, TimeTable
from django.db.models import Case, When, IntegerField
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.shortcuts import render, redirect
from django.http import HttpResponse
from django.template.loader import get_template
from django.shortcuts import render, get_object_or_404
from .pdf_generator import generate_timetable_pdf
from StudentDashboard.models import Student
from HodDashboard.models import SectionSubjectTeacher
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import get_column_letter

from StudentDashboard.models import Student
from HodDashboard.models import TimeTable


# ======================================================
# STUDENT DASHBOARD
# ======================================================

@login_required(login_url="/account/")
def student_dashboard(request):

    # ==================================================
    # ONLY STUDENTS CAN ACCESS
    # ==================================================

    if request.user.role != "student":

        return redirect(
            "student_login"
        )


    # ==================================================
    # GET LOGGED-IN STUDENT
    #
    # Student
    #   -> Section
    #   -> Program
    #   -> Department
    # ==================================================

    student = (
        Student.objects
        .filter(
            user=request.user
        )
        .select_related(
            "user",
            "section",
            "section__program",
            "section__program__department",
        )
        .first()
    )


    # ==================================================
    # STUDENT PROFILE NOT FOUND
    # ==================================================

    if not student:

        return render(
            request,
            "student_dashboard.html",
            {
                "student": None,
            },
        )


    # ==================================================
    # ACADEMIC INFORMATION
    # ==================================================

    student_section = (
        student.section
    )

    student_program = (
        student_section.program
    )

    student_department = (

        student_program.department

        if student_program

        else None

    )

    student_semester = (
        student_section.semester
    )

    student_year = (
        student_section.year
    )


    # ==================================================
    # NUMBER OF SUBJECTS ACTUALLY ASSIGNED
    # TO THIS STUDENT'S SECTION
    # ==================================================

    total_subjects = (
        SectionSubjectTeacher.objects
        .filter(
            section=student_section
        )
        .values(
            "subject_id"
        )
        .distinct()
        .count()
    )


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "student":
            student,

        "student_section":
            student_section,

        "student_program":
            student_program,

        "student_department":
            student_department,

        "student_semester":
            student_semester,

        "student_year":
            student_year,

        "total_subjects":
            total_subjects,

    }


    return render(
        request,
        "student_dashboard.html",
        context,
    )


# ======================================================
# STUDENT MY SUBJECTS
# ======================================================

@login_required(login_url="/account/")
def student_subjects(request):

    # ==================================================
    # ONLY STUDENTS CAN ACCESS
    # ==================================================

    if request.user.role != "student":

        return redirect(
            "student_login"
        )


    # ==================================================
    # GET LOGGED-IN STUDENT
    # ==================================================

    student = (
        Student.objects
        .filter(
            user=request.user
        )
        .select_related(
            "user",
            "section",
            "section__program",
            "section__program__department",
        )
        .first()
    )


    # ==================================================
    # STUDENT PROFILE NOT FOUND
    # ==================================================

    if not student:

        return render(
            request,
            "student_subjects.html",
            {
                "student": None,
                "subject_assignments": [],
                "total_subjects": 0,
            },
        )


    # ==================================================
    # FETCH SUBJECTS ACTUALLY ASSIGNED
    # TO STUDENT'S SECTION
    #
    # Also fetch:
    #
    # Main Teacher
    # Assistant Teacher
    # ==================================================

    subject_assignments = (
        SectionSubjectTeacher.objects
        .filter(
            section=student.section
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
            "subject__subject_name"
        )
    )


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "student":
            student,

        "subject_assignments":
            subject_assignments,

        "total_subjects":
            subject_assignments.count(),

    }


    return render(
        request,
        "student_subjects.html",
        context,
    )

@login_required(login_url="/account/")
def student_subjects(request):

    if request.user.role != "student":
        return redirect("student_login")

    student = (
        Student.objects
        .filter(user=request.user)
        .select_related(
            "user",
            "section",
            "section__program",
            "section__program__department",
        )
        .first()
    )

    if not student:

        return render(
            request,
            "student_subjects.html",
            {
                "student": None,
                "subject_assignments": [],
            },
        )

    # Only subjects actually assigned
    # to this student's Section
    subject_assignments = (
        SectionSubjectTeacher.objects
        .filter(
            section=student.section
        )
        .select_related(
            "subject",
            "subject__program",
            "teacher",
            "assistant_teacher",
            "section",
        )
        .order_by(
            "subject__subject_name"
        )
    )

    context = {
        "student": student,
        "subject_assignments": subject_assignments,
        "total_subjects": subject_assignments.count(),
    }

    return render(
        request,
        "student_subjects.html",
        context,
    )


def generate_student_timetable_excel(section):

    # ==================================================
    # DAYS
    # ==================================================

    working_days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
    ]

    display_days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]


    # ==================================================
    # GET COMPLETE TIMETABLE
    # ==================================================

    entries = list(

        TimeTable.objects
        .filter(
            section=section
        )
        .select_related(
            "subject",
            "subject__program",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
            "time_slot",
            "section",
            "section__program",
            "section__program__department",
        )

    )


    # ==================================================
    # GET UNIQUE TIME SLOTS
    #
    # SAME LOGIC AS PDF
    # ==================================================

    slot_values = [

        (
            entry.time_slot.start_time,
            entry.time_slot.end_time,
        )

        for entry in entries

        if (
            entry.time_slot
            and
            entry.time_slot.day
            in working_days
        )

    ]


    slots = sorted(

        set(
            slot_values
        ),

        key=lambda slot: (
            slot[0],
            slot[1],
        ),

    )


    # ==================================================
    # CREATE ENTRY MAP
    #
    # KEY:
    #
    # (
    #     day,
    #     start_time,
    #     end_time
    # )
    # ==================================================

    entry_map = {}


    for entry in entries:

        if not entry.time_slot:
            continue

        key = (

            entry.time_slot.day,

            entry.time_slot.start_time,

            entry.time_slot.end_time,

        )

        entry_map[key] = entry


    # ==================================================
    # CREATE WORKBOOK
    # ==================================================

    workbook = Workbook()

    worksheet = workbook.active

    worksheet.title = (
        "Student Timetable"
    )


    # ==================================================
    # TOTAL COLUMNS
    #
    # Day column + time slot columns
    # ==================================================

    total_columns = (

        len(slots)

        + 1

    )


    # If no timetable,
    # keep at least 2 columns.

    if total_columns < 2:

        total_columns = 2


    last_column = (

        get_column_letter(
            total_columns
        )

    )


    # ==================================================
    # COLORS
    # ==================================================

    title_fill = PatternFill(
        fill_type="solid",
        fgColor="312E81",
    )


    info_fill = PatternFill(
        fill_type="solid",
        fgColor="EEF2FF",
    )


    header_fill = PatternFill(
        fill_type="solid",
        fgColor="312E81",
    )


    day_fill = PatternFill(
        fill_type="solid",
        fgColor="EEF2FF",
    )


    lunch_fill = PatternFill(
    fill_type="solid",
    fgColor="FFFFFF",
)


    holiday_fill = PatternFill(
        fill_type="solid",
        fgColor="DC2626",
    )


    free_fill = PatternFill(
        fill_type="solid",
        fgColor="F8FAFC",
    )


    # ==================================================
    # SUBJECT COLORS
    # ==================================================

    subject_fill_colors = [

        "DBEAFE",  # Blue
        "DCFCE7",  # Green
        "FCE7F3",  # Pink
        "FFEDD5",  # Orange
        "FEF9C3",  # Yellow
        "EDE9FE",  # Purple
        "CFFAFE",  # Cyan
        "FFE4E6",  # Rose

    ]


    subject_fills = {}

    subject_color_index = 0


    # ==================================================
    # BORDER
    # ==================================================

    thin_side = Side(
        style="thin",
        color="94A3B8",
    )


    table_border = Border(
        left=thin_side,
        right=thin_side,
        top=thin_side,
        bottom=thin_side,
    )


    # ==================================================
    # TITLE
    # ==================================================

    worksheet.merge_cells(

        start_row=1,

        start_column=1,

        end_row=1,

        end_column=total_columns,

    )


    title_cell = worksheet.cell(
        row=1,
        column=1,
    )


    title_cell.value = (
        "Class Timetable"
    )


    title_cell.fill = (
        title_fill
    )


    title_cell.font = Font(
        bold=True,
        color="FFFFFF",
        size=18,
    )


    title_cell.alignment = Alignment(
        horizontal="center",
        vertical="center",
    )


    worksheet.row_dimensions[
        1
    ].height = 32


    # ==================================================
    # ACADEMIC INFORMATION
    # ==================================================

    department_name = (

        section.program.department.name

        if (
            section.program
            and
            section.program.department
        )

        else "Not Assigned"

    )


    program_name = (

        section.program.name

        if section.program

        else "Not Assigned"

    )


    # ==================================================
    # DEPARTMENT + PROGRAM
    # ==================================================

    worksheet.merge_cells(

        start_row=2,

        start_column=1,

        end_row=2,

        end_column=total_columns,

    )


    info_cell_1 = worksheet.cell(
        row=2,
        column=1,
    )


    info_cell_1.value = (

        f"Department: {department_name}"

        f"    |    "

        f"Program: {program_name}"

    )


    info_cell_1.fill = (
        info_fill
    )


    info_cell_1.font = Font(
        bold=True,
        color="312E81",
        size=11,
    )


    info_cell_1.alignment = Alignment(
        horizontal="center",
        vertical="center",
    )


    worksheet.row_dimensions[
        2
    ].height = 25


    # ==================================================
    # YEAR + SEMESTER + SECTION
    # ==================================================

    worksheet.merge_cells(

        start_row=3,

        start_column=1,

        end_row=3,

        end_column=total_columns,

    )


    info_cell_2 = worksheet.cell(
        row=3,
        column=1,
    )


    info_cell_2.value = (

        f"Year: {section.year}"

        f"    |    "

        f"Semester: {section.semester}"

        f"    |    "

        f"Section: {section.section_name}"

    )


    info_cell_2.fill = (
        info_fill
    )


    info_cell_2.font = Font(
        bold=True,
        color="334155",
        size=11,
    )


    info_cell_2.alignment = Alignment(
        horizontal="center",
        vertical="center",
    )


    worksheet.row_dimensions[
        3
    ].height = 25


    # ==================================================
    # TABLE HEADER ROW
    # ==================================================

    header_row = 5


    # ==================================================
    # DAY HEADER
    # ==================================================

    day_header = worksheet.cell(

        row=header_row,

        column=1,

        value="Day",

    )


    day_header.fill = (
        header_fill
    )


    day_header.font = Font(
        bold=True,
        color="FFFFFF",
    )


    day_header.alignment = Alignment(
        horizontal="center",
        vertical="center",
    )


    day_header.border = (
        table_border
    )


    # ==================================================
    # TIME HEADERS
    # ==================================================

    for column_index, (
        start_time,
        end_time,
    ) in enumerate(

        slots,

        start=2,

    ):

        time_cell = worksheet.cell(

            row=header_row,

            column=column_index,

        )


        time_cell.value = (

            f"{start_time.strftime('%I:%M %p')}"
            f"\n"
            f"-"
            f"\n"
            f"{end_time.strftime('%I:%M %p')}"

        )


        time_cell.fill = (
            header_fill
        )


        time_cell.font = Font(
            bold=True,
            color="FFFFFF",
            size=9,
        )


        time_cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )


        time_cell.border = (
            table_border
        )


    worksheet.row_dimensions[
        header_row
    ].height = 48


    # ==================================================
    # NO TIMETABLE FOUND
    # ==================================================

    if not slots:

        worksheet.merge_cells(

            start_row=6,

            start_column=1,

            end_row=6,

            end_column=total_columns,

        )


        empty_cell = worksheet.cell(
            row=6,
            column=1,
        )


        empty_cell.value = (
            "No timetable has been generated for this section."
        )


        empty_cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )


        empty_cell.font = Font(
            bold=True,
            color="64748B",
        )


        empty_cell.border = (
            table_border
        )


        # ==============================================
        # SAVE
        # ==============================================

        output = BytesIO()

        workbook.save(
            output
        )

        output.seek(0)

        return output.getvalue()


    # ==================================================
    # CREATE DAY ROWS
    # ==================================================

    first_data_row = (
        header_row + 1
    )


    for row_offset, day in enumerate(

        display_days,

    ):

        row_index = (

            first_data_row
            +
            row_offset

        )


        # ==============================================
        # DAY COLUMN
        # ==============================================

        day_cell = worksheet.cell(

            row=row_index,

            column=1,

            value=day,

        )


        day_cell.font = Font(
            bold=True,
            color=(
                "FFFFFF"

                if day == "Saturday"

                else "312E81"
            ),
        )


        day_cell.fill = (

            holiday_fill

            if day == "Saturday"

            else day_fill

        )


        day_cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
        )


        day_cell.border = (
            table_border
        )


        # ==============================================
        # TIME SLOT CELLS
        # ==============================================

        for column_index, (
            start_time,
            end_time,
        ) in enumerate(

            slots,

            start=2,

        ):

            cell = worksheet.cell(

                row=row_index,

                column=column_index,

            )


            cell.border = (
                table_border
            )


            cell.alignment = Alignment(
                horizontal="center",
                vertical="center",
                wrap_text=True,
            )


            # ==========================================
            # SATURDAY HOLIDAY
            # ==========================================

            if day == "Saturday":

                cell.value = (
                    "HOLIDAY"
                )


                cell.fill = (
                    holiday_fill
                )


                cell.font = Font(
                    bold=True,
                    color="FFFFFF",
                )


                continue


            # ==========================================
            # FIND TIMETABLE ENTRY
            # ==========================================

            entry = entry_map.get(

                (

                    day,

                    start_time,

                    end_time,

                )

            )


            # ==========================================
            # FREE PERIOD
            # ==========================================

            if not entry:

                cell.value = (
                    "---"
                )


                cell.fill = (
                    free_fill
                )


                cell.font = Font(
                    italic=True,
                    color="94A3B8",
                    size=9,
                )


                continue


            # ==========================================
            # LUNCH
            # ==========================================

            if entry.is_lunch:

                cell.value = (
                    "LUNCH"
                )


                cell.fill = (
                    lunch_fill
                )


                cell.font = Font(
                    bold=True,
                    color="92400E",
                )


                continue


            # ==========================================
            # SUBJECT
            # ==========================================

            if entry.subject:

                subject_name = (
                    entry.subject.subject_name
                )


                subject_code = (
                    entry.subject.subject_code
                    or ""
                )


                subject_type = (

                    entry
                    .subject
                    .get_subject_type_display()

                )


            else:

                subject_name = "-"

                subject_code = ""

                subject_type = "-"


            # ==========================================
            # MAIN TEACHER
            # ==========================================

            teacher_name = (

                entry.teacher.name

                if entry.teacher

                else "-"

            )


            # ==========================================
            # ASSISTANT TEACHER
            # ==========================================

            assistant_name = (

                entry.assistant_teacher.name

                if entry.assistant_teacher

                else None

            )


            # ==========================================
            # ROOM
            # ==========================================

            room_number = (

                entry.room.room_number

                if entry.room

                else "-"

            )


            # ==========================================
            # BUILDING
            # ==========================================

            building_text = ""


            if (
                entry.room
                and
                entry.room.building
            ):

                building_name = (

                    entry
                    .room
                    .building
                    .building_name

                )


                building_number = (

                    entry
                    .room
                    .building
                    .building_number

                )


                building_text = (

                    f"\n"
                    f"Bldg: "
                    f"{building_name}"

                )


                if building_number:

                    building_text += (

                        f" "
                        f"({building_number})"

                    )


            # ==========================================
            # CELL CONTENT
            #
            # SAME INFORMATION AS PDF
            # ==========================================

            lines = [

                subject_name,

            ]


            if subject_code:

                lines.append(
                    subject_code
                )


            lines.append(
                subject_type
            )


            lines.append(

                f"Faculty: "
                f"{teacher_name}"

            )


            if assistant_name:

                lines.append(

                    f"Asst: "
                    f"{assistant_name}"

                )


            if building_text:

                lines.append(

                    building_text
                    .replace(
                        "\n",
                        ""
                    )

                )


            lines.append(

                f"Room: "
                f"{room_number}"

            )


            cell.value = (

                "\n".join(
                    lines
                )

            )


            cell.font = Font(
                size=9,
                color="0F172A",
            )


            # ==========================================
            # SUBJECT COLOR
            # ==========================================

            if entry.subject:

                subject_key = (
                    entry.subject.id
                )


                if (
                    subject_key
                    not in
                    subject_fills
                ):

                    color_code = (

                        subject_fill_colors[

                            subject_color_index

                            %

                            len(
                                subject_fill_colors
                            )

                        ]

                    )


                    subject_fills[
                        subject_key
                    ] = PatternFill(

                        fill_type="solid",

                        fgColor=color_code,

                    )


                    subject_color_index += 1


                cell.fill = (

                    subject_fills[
                        subject_key
                    ]

                )


        # ==============================================
        # ROW HEIGHT
        # ==============================================

        if day == "Saturday":

            worksheet.row_dimensions[
                row_index
            ].height = 35

        else:

            worksheet.row_dimensions[
                row_index
            ].height = 100


    # ==================================================
    # COLUMN WIDTHS
    # ==================================================

    worksheet.column_dimensions[
        "A"
    ].width = 14


    for column_index in range(

        2,

        len(slots) + 2,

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
    # FREEZE DAY + TIME HEADER
    # ==================================================

    worksheet.freeze_panes = (
        "B6"
    )


    # ==================================================
    # HIDE DEFAULT GRIDLINES
    # ==================================================

    worksheet.sheet_view.showGridLines = (
        False
    )


    # ==================================================
    # PAGE SETUP
    #
    # SAME IDEA AS PDF:
    # LANDSCAPE + FIT ON ONE PAGE
    # ==================================================

    worksheet.page_setup.orientation = (
        "landscape"
    )


    worksheet.page_setup.paperSize = (

        worksheet.PAPERSIZE_A4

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


    # ==================================================
    # CENTER ON PRINTED PAGE
    # ==================================================

    worksheet.print_options.horizontalCentered = (
        True
    )


    worksheet.print_options.verticalCentered = (
        False
    )


    # ==================================================
    # PRINT MARGINS
    # ==================================================

    worksheet.page_margins.left = (
        0.2
    )


    worksheet.page_margins.right = (
        0.2
    )


    worksheet.page_margins.top = (
        0.3
    )


    worksheet.page_margins.bottom = (
        0.3
    )


    # ==================================================
    # PRINT AREA
    # ==================================================

    final_row = (

        header_row

        +

        len(
            display_days
        )

    )


    worksheet.print_area = (

        f"A1:"
        f"{last_column}"
        f"{final_row}"

    )


    # ==================================================
    # SET PRINT TITLES
    # ==================================================

    worksheet.print_title_rows = (
        "1:5"
    )


    # ==================================================
    # SAVE EXCEL FILE
    # ==================================================

    output = BytesIO()


    workbook.save(
        output
    )


    output.seek(
        0
    )


    return output.getvalue()


@login_required(login_url="/account/")
def student_timetable(request):

    # ==================================================
    # ONLY STUDENTS
    # ==================================================

    if request.user.role != "student":

        return redirect(
            "student_login"
        )


    # ==================================================
    # GET LOGGED-IN STUDENT
    # ==================================================

    student = (
        Student.objects
        .filter(
            user=request.user
        )
        .select_related(
            "section",
            "section__program",
            "section__program__department",
        )
        .first()
    )


    if not student:

        return redirect(
            "student_dashboard"
        )


    # ==================================================
    # STUDENT CAN VIEW ONLY THEIR OWN SECTION
    # ==================================================

    section = (
        student.section
    )


    # ==================================================
    # GET TIMETABLE
    # ==================================================

    timetables = (
        TimeTable.objects
        .filter(
            section=section
        )
        .select_related(
            "subject",
            "subject__program",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
            "time_slot",
            "section",
            "section__program",
            "section__program__department",
        )
        .annotate(

            day_order=Case(

                When(
                    time_slot__day="Monday",
                    then=1,
                ),

                When(
                    time_slot__day="Tuesday",
                    then=2,
                ),

                When(
                    time_slot__day="Wednesday",
                    then=3,
                ),

                When(
                    time_slot__day="Thursday",
                    then=4,
                ),

                When(
                    time_slot__day="Friday",
                    then=5,
                ),

                When(
                    time_slot__day="Saturday",
                    then=6,
                ),

                default=99,

                output_field=(
                    IntegerField()
                ),

            )

        )
        .order_by(
            "day_order",
            "time_slot__start_time",
        )
    )


    # ==================================================
    # DOWNLOAD TYPE
    # ==================================================

    download_type = (
        request.GET.get(
            "download"
        )
    )


    # ==================================================
    # DOWNLOAD PDF
    # ==================================================

    if download_type == "pdf":

        pdf = (
            generate_timetable_pdf(
                section
            )
        )


        filename = (

            f"Student_Timetable_"
            f"{section.program.name}_"
            f"Sem_{section.semester}_"
            f"Section_{section.section_name}"
            f".pdf"

        )


        response = HttpResponse(

            pdf,

            content_type=(
                "application/pdf"
            ),

        )


        response[
            "Content-Disposition"
        ] = (

            f'attachment; '
            f'filename="{filename}"'

        )


        return response


    # ==================================================
    # DOWNLOAD EXCEL
    # ==================================================

    if download_type == "excel":

        excel_file = (
            generate_student_timetable_excel(
                section
            )
        )


        filename = (

            f"Student_Timetable_"
            f"{section.program.name}_"
            f"Sem_{section.semester}_"
            f"Section_{section.section_name}"
            f".xlsx"

        )


        response = HttpResponse(

            excel_file,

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


    # ==================================================
    # NORMAL PAGE
    # ==================================================

    context = {

        "student":
            student,

        "section":
            section,

        "timetables":
            timetables,

    }


    return render(

        request,

        "student_timetable.html",

        context,

    )

def password_reset(request):
    if request.method == 'POST':
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if new_password and confirm_password:
            if new_password == confirm_password:
                user = request.user
                user.set_password(new_password)
                user.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Password reset successful!')
                return redirect('student_dashboard')
            else:
                messages.error(request, 'Passwords do not match.')
        else:
            messages.error(request, 'Please fill in all fields.')

    return render(
        request,
        'password_reset.html'
    )