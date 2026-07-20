import pandas as pd

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render, redirect
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from HodDashboard.lunch import allocate_lunch_for_section
from core.models import Department, CustomUser
from TeacherDashboard.models import Teacher
from StudentDashboard.models import Student
from .models import (
    Building,
    Room,
    Section,
    Subject,
    TimeSlot,
    TimeTable,
    SectionSubjectTeacher
)
from .feasibility import calculate_requirements
from .pdf_generator import generate_timetable_pdf
from django.db.models import Sum
from .scheduler import generate_timetable, check_timetable_resources
from django.views.decorators.http import require_POST

from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from core.models import Program
from TeacherDashboard.models import Teacher
from StudentDashboard.models import Student

from .models import (
    Subject,
    Section,
    Room,
)

from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect

from openpyxl import Workbook
from openpyxl.styles import (
    Alignment,
    Border,
    Font,
    PatternFill,
    Side,
)
from openpyxl.utils import get_column_letter

from HodDashboard.models import (
    Section,
    TimeTable,
)


@login_required(login_url="/account/")
def hod_dashboard(request):

    # --------------------------------------------------
    # ROLE CHECK
    # --------------------------------------------------

    if request.user.role != "hod":
        return redirect("hod_login")

    department = request.user.department


    # --------------------------------------------------
    # DEFAULT VALUES
    # --------------------------------------------------

    programs = Program.objects.none()

    total_programs = 0
    total_teachers = 0
    total_students = 0
    total_rooms = 0
    total_subjects = 0
    total_sections = 0


    # --------------------------------------------------
    # DEPARTMENT-WISE DATA
    # --------------------------------------------------

    if department:

        # Programs belonging to HOD department
        programs = (
            Program.objects.filter(
                department=department,
                is_active=True,
            )
            .order_by("name")
        )

        total_programs = programs.count()


        # Teachers belonging to HOD department
        total_teachers = Teacher.objects.filter(
            department=department
        ).count()


        # Student -> Section -> Program -> Department
        total_students = Student.objects.filter(
            section__program__department=department
        ).count()


        # Subject -> Program -> Department
        total_subjects = Subject.objects.filter(
            program__department=department
        ).count()


        # Section -> Program -> Department
        total_sections = Section.objects.filter(
            program__department=department,
            is_active=True,
        ).count()


        # Exclusive and shared rooms
        total_rooms = (
            Room.objects.filter(
                departments=department,
                is_active=True,
            )
            .distinct()
            .count()
        )


    # --------------------------------------------------
    # LOGIN SESSION DETAILS
    # --------------------------------------------------

    login_time = None
    session_duration = "0h 0m"

    login_time_str = request.session.get(
        "login_time"
    )

    if login_time_str:

        login_time = parse_datetime(
            login_time_str
        )

        if login_time:

            duration = (
                timezone.now()
                - login_time
            )

            total_seconds = int(
                duration.total_seconds()
            )

            hours = total_seconds // 3600

            minutes = (
                total_seconds % 3600
            ) // 60

            session_duration = (
                f"{hours}h {minutes}m"
            )


    # --------------------------------------------------
    # CONTEXT
    # --------------------------------------------------

    context = {
        "department": department,

        "programs": programs,
        "total_programs": total_programs,

        "total_teachers": total_teachers,
        "total_students": total_students,
        "total_rooms": total_rooms,
        "total_subjects": total_subjects,
        "total_sections": total_sections,

        "login_time": login_time,
        "session_duration": session_duration,
    }


    return render(
        request,
        "hod_dashboard.html",
        context,
    )



@login_required(login_url="/account/")
def add_subject(request):

    # ==================================================
    # ONLY HOD CAN ACCESS
    # ==================================================

    if request.user.role != "hod":
        return redirect("hod_login")


    department = request.user.department

    programs = Program.objects.none()

    subjects = []

    selected_program = None

    selected_program_id = request.GET.get(
        "program",
        "",
    ).strip()

    selected_semester = request.GET.get(
        "semester",
        "",
    ).strip()

    total_subjects = 0


    # ==================================================
    # HOD MUST HAVE DEPARTMENT
    # ==================================================

    if department:

        # ==================================================
        # PROGRAMS UNDER HOD DEPARTMENT
        # ==================================================

        programs = (
            Program.objects.filter(
                department=department,
                is_active=True,
            )
            .order_by(
                "name"
            )
        )


        # ==================================================
        # PROGRAM + SEMESTER SELECTED
        # ==================================================

        if (
            selected_program_id
            and selected_semester
        ):

            # Selected program must belong
            # to HOD Department
            selected_program = (
                programs.filter(
                    pk=selected_program_id
                )
                .first()
            )


            valid_semesters = {
                "1",
                "2",
                "3",
                "4",
                "5",
                "6",
                "7",
                "8",
            }


            if (
                selected_program
                and selected_semester
                in valid_semesters
            ):

                semester_int = int(
                    selected_semester
                )


                # ==================================================
                # GET SUBJECTS OF EXACT PROGRAM + SEMESTER
                # ==================================================

                subjects = list(

                    Subject.objects.filter(

                        program=selected_program,

                        semester=semester_int,

                    )
                    .select_related(

                        "program",

                        "program__department",

                    )
                    .order_by(

                        "year",

                        "subject_name",

                    )

                )


                total_subjects = len(
                    subjects
                )


                # ==================================================
                # FETCH ELIGIBLE TEACHERS FOR EACH EXACT SUBJECT
                #
                # IMPORTANT:
                #
                # We are NOT checking:
                #
                # SectionSubjectTeacher
                #
                # We are checking only:
                #
                # Teacher.subjects
                #
                # This is the actual eligibility relationship.
                # ==================================================

                for subject in subjects:

                    eligible_teachers = (

                        Teacher.objects.filter(

                            # Teacher belongs to HOD Department
                            department=department,

                            # Teacher is eligible for
                            # this exact Subject record
                            subjects=subject,

                        )
                        .distinct()
                        .order_by(
                            "name"
                        )

                    )


                    # ==============================================
                    # ATTACH TO SUBJECT
                    #
                    # HTML uses:
                    #
                    # sub.teachers_list
                    # ==============================================

                    subject.teachers_list = list(
                        eligible_teachers
                    )


            else:

                selected_program = None

                selected_program_id = ""

                selected_semester = ""


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "department":
            department,

        "programs":
            programs,

        "subjects":
            subjects,

        "selected_program":
            selected_program,

        "selected_program_id":
            selected_program_id,

        "selected_semester":
            selected_semester,

        "total_subjects":
            total_subjects,

    }


    return render(

        request,

        "add_subject.html",

        context,

    )


@login_required(login_url="/account/")
def add_room(request):

    # ==================================================
    # ONLY HOD CAN ACCESS THIS PAGE
    # ==================================================

    if request.user.role != "hod":
        return redirect("hod_login")


    # ==================================================
    # GET HOD DEPARTMENT
    # ==================================================

    department = request.user.department


    # ==================================================
    # DEFAULT EMPTY QUERYSETS
    # ==================================================

    rooms = Room.objects.none()

    total_rooms = 0

    total_exclusive_rooms = 0

    total_shared_rooms = 0

    total_active_rooms = 0


    # ==================================================
    # LOAD ROOMS AVAILABLE TO HOD DEPARTMENT
    #
    # Because Room.departments is ManyToMany:
    #
    # Exclusive:
    # Room belongs only to this Department.
    #
    # Shared:
    # Room may belong to multiple Departments,
    # including this HOD's Department.
    # ==================================================

    if department:

        rooms = (
            Room.objects.filter(
                departments=department
            )
            .select_related(
                "building"
            )
            .prefetch_related(
                "departments"
            )
            .distinct()
            .order_by(
                "building__building_name",
                "building__building_number",
                "room_number",
            )
        )


        # ==============================================
        # COUNTS
        # ==============================================

        total_rooms = rooms.count()


        total_exclusive_rooms = rooms.filter(
            access_type="exclusive"
        ).count()


        total_shared_rooms = rooms.filter(
            access_type="shared"
        ).count()


        total_active_rooms = rooms.filter(
            is_active=True
        ).count()


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "department": department,

        "rooms": rooms,

        "total_rooms": total_rooms,

        "total_exclusive_rooms": (
            total_exclusive_rooms
        ),

        "total_shared_rooms": (
            total_shared_rooms
        ),

        "total_active_rooms": (
            total_active_rooms
        ),
    }


    return render(
        request,
        "add_rooms.html",
        context,
    )



@login_required(login_url="/account/")
def add_section(request):

    # ==================================================
    # ONLY HOD CAN ACCESS
    # ==================================================

    if request.user.role != "hod":
        return redirect("hod_login")


    # ==================================================
    # HOD DEPARTMENT
    # ==================================================

    department = request.user.department


    # ==================================================
    # DEFAULT VALUES
    # ==================================================

    programs = Program.objects.none()

    sections = Section.objects.none()

    selected_program = None

    selected_program_id = request.GET.get(
        "program"
    )


    total_programs = 0

    total_sections = 0

    total_active_sections = 0


    # ==================================================
    # LOAD DEPARTMENT DATA
    # ==================================================

    if department:

        # ==============================================
        # PROGRAMS OF HOD DEPARTMENT
        # ==============================================

        programs = (
            Program.objects.filter(
                department=department,
                is_active=True,
            )
            .order_by(
                "name"
            )
        )


        # ==============================================
        # ALL SECTIONS UNDER PROGRAMS OF HOD DEPARTMENT
        # ==============================================

        sections = (
            Section.objects.filter(
                program__department=department
            )
            .select_related(
                "program",
                "program__department",
            )
            .order_by(
                "program__name",
                "year",
                "semester",
                "section_name",
            )
        )


        # ==============================================
        # OPTIONAL PROGRAM FILTER
        # ==============================================

        if selected_program_id:

            selected_program = (
                programs.filter(
                    id=selected_program_id
                )
                .first()
            )


            # Only apply filter if Program really
            # belongs to HOD Department.
            if selected_program:

                sections = sections.filter(
                    program=selected_program
                )


        # ==============================================
        # COUNTS
        # ==============================================

        total_programs = programs.count()

        total_sections = sections.count()

        total_active_sections = (
            sections.filter(
                is_active=True
            )
            .count()
        )


    # ==================================================
    # CONTEXT
    # ==================================================

    context = {

        "department": department,

        "programs": programs,

        "sections": sections,

        "selected_program": selected_program,

        "selected_program_id": (
            str(selected_program.id)
            if selected_program
            else ""
        ),

        "total_programs": total_programs,

        "total_sections": total_sections,

        "total_active_sections": (
            total_active_sections
        ),
    }


    return render(
        request,
        "add_section.html",
        context,
    )

# ======================================================
# CLEAN STUDENT EXCEL VALUE
#
# Examples:
# 1001.0 -> 1001
# NaN    -> ""
# ======================================================

def _clean_student_excel_value(value):

    if value is None:
        return ""

    try:

        if pd.isna(value):
            return ""

    except (TypeError, ValueError):

        pass

    if (
        isinstance(value, float)
        and value.is_integer()
    ):

        return str(
            int(value)
        )

    return str(value).strip()


# ======================================================
# STUDENT MANAGEMENT
#
# Final relationship:
#
# HOD Department
#       ↓
# Program
#       ↓
# Section
#       ↓
# Student
#
# Manual fields:
#
# Student Name
# Student Code / Username
# Email
# Password
# Program
# Section
#
# Excel columns:
#
# student_name
# student_code
# email
# password
# ======================================================

@login_required(login_url="/account/")
def upload_students(request):

    # ==================================================
    # ONLY HOD CAN ACCESS
    # ==================================================

    if request.user.role != "hod":

        return redirect(
            "hod_login"
        )


    # ==================================================
    # LOGGED-IN HOD DEPARTMENT
    # ==================================================

    department = request.user.department


    if not department:

        messages.error(
            request,
            (
                "Your HOD account does not have "
                "a Department assigned."
            ),
        )

        return render(
            request,
            "upload_students.html",
            {
                "department": None,

                "programs": (
                    Program.objects.none()
                ),

                "sections": (
                    Section.objects.none()
                ),

                "students": (
                    Student.objects.none()
                ),

                "selected_program": "",

                "selected_section": "",

                "search_query": "",

                "manual_form": {
                    "student_name": "",
                    "student_code": "",
                    "email": "",
                    "program": "",
                    "section": "",
                },

                "excel_form": {
                    "program": "",
                    "section": "",
                },
            },
        )


    # ==================================================
    # ACTIVE PROGRAMS OF HOD DEPARTMENT
    # ==================================================

    programs = (
        Program.objects.filter(
            department=department,
            is_active=True,
        )
        .order_by(
            "name"
        )
    )


    # ==================================================
    # SECTIONS OF ALL PROGRAMS UNDER HOD DEPARTMENT
    #
    # JavaScript filters these by selected Program.
    # ==================================================

    sections = (
        Section.objects.filter(
            program__department=department,
        )
        .select_related(
            "program",
            "program__department",
        )
        .order_by(
            "program__name",
            "year",
            "semester",
            "section_name",
        )
    )


    # ==================================================
    # DEFAULT FORM VALUES
    # ==================================================

    manual_form = {
        "student_name": "",
        "student_code": "",
        "email": "",
        "program": "",
        "section": "",
    }


    excel_form = {
        "program": "",
        "section": "",
    }


    # ==================================================
    # STUDENT RECORD FILTER VALUES
    # ==================================================

    selected_program = request.GET.get(
        "program",
        "",
    ).strip()


    selected_section = request.GET.get(
        "section",
        "",
    ).strip()


    search_query = request.GET.get(
        "search",
        "",
    ).strip()


    students = Student.objects.none()


    # ==================================================
    # SHOW STUDENTS
    # ==================================================

    if selected_program and selected_section:

        students = (
            Student.objects.filter(
                section_id=selected_section,

                section__program_id=(
                    selected_program
                ),

                section__program__department=(
                    department
                ),
            )
            .select_related(
                "user",
                "section",
                "section__program",
                "section__program__department",
            )
            .order_by(
                "student_name",
                "student_code",
            )
        )


        # ==============================================
        # SEARCH STUDENTS
        #
        # Searches:
        # Student Name
        # Student Code
        # Username
        # Email
        # ==============================================

        if search_query:

            students = students.filter(
                Q(
                    student_name__icontains=(
                        search_query
                    )
                )
                |
                Q(
                    student_code__icontains=(
                        search_query
                    )
                )
                |
                Q(
                    user__username__icontains=(
                        search_query
                    )
                )
                |
                Q(
                    user__email__icontains=(
                        search_query
                    )
                )
            )


    # ==================================================
    # POST REQUEST
    # ==================================================

    if request.method == "POST":

        form_type = request.POST.get(
            "form_type",
            "",
        ).strip()


        # ==================================================
        # MANUAL STUDENT ADD
        # ==================================================

        if form_type == "manual":

            student_name = request.POST.get(
                "student_name",
                "",
            ).strip()


            student_code = request.POST.get(
                "student_code",
                "",
            ).strip()


            email = request.POST.get(
                "email",
                "",
            ).strip().lower()


            password = request.POST.get(
                "password",
                "",
            )


            program_id = request.POST.get(
                "manual_program",
                "",
            ).strip()


            section_id = request.POST.get(
                "manual_section",
                "",
            ).strip()


            manual_form = {
                "student_name": student_name,
                "student_code": student_code,
                "email": email,
                "program": program_id,
                "section": section_id,
            }


            errors = []


            # ==============================================
            # STUDENT NAME VALIDATION
            # ==============================================

            if not student_name:

                errors.append(
                    "Student name is required."
                )


            # ==============================================
            # STUDENT CODE VALIDATION
            # ==============================================

            if not student_code:

                errors.append(
                    "Student Code is required."
                )


            # ==============================================
            # EMAIL VALIDATION
            # ==============================================

            if not email:

                errors.append(
                    "Student email address is required."
                )

            else:

                try:

                    validate_email(
                        email
                    )

                except ValidationError:

                    errors.append(
                        (
                            "Enter a valid student "
                            "email address."
                        )
                    )


            # ==============================================
            # PASSWORD VALIDATION
            # ==============================================

            if not password:

                errors.append(
                    "Student password is required."
                )

            elif len(password) < 6:

                errors.append(
                    (
                        "Password must contain at least "
                        "6 characters."
                    )
                )


            # ==============================================
            # PROGRAM AND SECTION REQUIRED
            # ==============================================

            if not program_id:

                errors.append(
                    "Please select a Program."
                )


            if not section_id:

                errors.append(
                    "Please select a Section."
                )


            # ==============================================
            # DUPLICATE STUDENT CODE
            # ==============================================

            if (
                student_code
                and Student.objects.filter(
                    student_code__iexact=(
                        student_code
                    )
                ).exists()
            ):

                errors.append(
                    (
                        f"Student Code '{student_code}' "
                        f"already exists."
                    )
                )


            # ==============================================
            # DUPLICATE USERNAME
            #
            # Student Code is also the Username.
            # ==============================================

            if (
                student_code
                and CustomUser.objects.filter(
                    username__iexact=(
                        student_code
                    )
                ).exists()
            ):

                errors.append(
                    (
                        f"Username '{student_code}' "
                        f"already exists."
                    )
                )


            # ==============================================
            # DUPLICATE EMAIL
            # ==============================================

            if (
                email
                and CustomUser.objects.filter(
                    email__iexact=email
                ).exists()
            ):

                errors.append(
                    (
                        f"Email address '{email}' "
                        f"already exists."
                    )
                )


            # ==============================================
            # VALIDATE SECTION
            #
            # Section must belong to:
            #
            # 1. Selected Program
            # 2. Logged-in HOD Department
            # ==============================================

            section = None


            if program_id and section_id:

                section = (
                    Section.objects.filter(
                        id=section_id,

                        program_id=program_id,

                        program__department=(
                            department
                        ),
                    )
                    .select_related(
                        "program",
                        "program__department",
                    )
                    .first()
                )


                if not section:

                    errors.append(
                        (
                            "The selected Section does not "
                            "belong to the selected Program "
                            "and Department."
                        )
                    )


            # ==============================================
            # DISPLAY MANUAL FORM ERRORS
            # ==============================================

            if errors:

                for error in errors:

                    messages.error(
                        request,
                        error,
                    )


                return render(
                    request,
                    "upload_students.html",
                    {
                        "department": department,

                        "programs": programs,

                        "sections": sections,

                        "students": students,

                        "selected_program": (
                            selected_program
                        ),

                        "selected_section": (
                            selected_section
                        ),

                        "search_query": (
                            search_query
                        ),

                        "manual_form": (
                            manual_form
                        ),

                        "excel_form": (
                            excel_form
                        ),
                    },
                )


            # ==============================================
            # CREATE STUDENT
            #
            # Student Code = Username
            #
            # Password is securely hashed by Django.
            # The real password is not saved in
            # password_text.
            # ==============================================

            try:

                with transaction.atomic():

                    user = (
                        CustomUser.objects.create_user(
                            username=student_code,

                            email=email,

                            password=password,

                            first_name=student_name,

                            role="student",

                            department=department,
                        )
                    )


                    Student.objects.create(
                        user=user,

                        section=section,

                        student_name=(
                            student_name
                        ),

                        student_code=(
                            student_code
                        ),

                        password_text="",

                        role="student",
                    )


                messages.success(
                    request,
                    (
                        f"Student '{student_name}' "
                        f"was added successfully."
                    ),
                )


                return redirect(
                    "upload_students"
                )


            except Exception as error:

                messages.error(
                    request,
                    (
                        "Student could not be added. "
                        f"Reason: {error}"
                    ),
                )


                return render(
                    request,
                    "upload_students.html",
                    {
                        "department": department,

                        "programs": programs,

                        "sections": sections,

                        "students": students,

                        "selected_program": (
                            selected_program
                        ),

                        "selected_section": (
                            selected_section
                        ),

                        "search_query": (
                            search_query
                        ),

                        "manual_form": (
                            manual_form
                        ),

                        "excel_form": (
                            excel_form
                        ),
                    },
                )


        # ==================================================
        # EXCEL STUDENT UPLOAD
        # ==================================================

        elif form_type == "excel":

            program_id = request.POST.get(
                "excel_program",
                "",
            ).strip()


            section_id = request.POST.get(
                "excel_section",
                "",
            ).strip()


            excel_file = request.FILES.get(
                "excel_file"
            )


            excel_form = {
                "program": program_id,
                "section": section_id,
            }


            # ==============================================
            # EXCEL FORM VALIDATION
            # ==============================================

            if not program_id:

                messages.error(
                    request,
                    "Please select a Program.",
                )


            if not section_id:

                messages.error(
                    request,
                    "Please select a Section.",
                )


            if not excel_file:

                messages.error(
                    request,
                    "Please upload an Excel file.",
                )


            if (
                not program_id
                or not section_id
                or not excel_file
            ):

                return render(
                    request,
                    "upload_students.html",
                    {
                        "department": department,

                        "programs": programs,

                        "sections": sections,

                        "students": students,

                        "selected_program": (
                            selected_program
                        ),

                        "selected_section": (
                            selected_section
                        ),

                        "search_query": (
                            search_query
                        ),

                        "manual_form": (
                            manual_form
                        ),

                        "excel_form": (
                            excel_form
                        ),
                    },
                )


            # ==============================================
            # VALIDATE EXCEL SECTION
            # ==============================================

            section = (
                Section.objects.filter(
                    id=section_id,

                    program_id=program_id,

                    program__department=(
                        department
                    ),
                )
                .select_related(
                    "program",
                    "program__department",
                )
                .first()
            )


            if not section:

                messages.error(
                    request,
                    (
                        "The selected Section does not "
                        "belong to the selected Program "
                        "and Department."
                    ),
                )


                return render(
                    request,
                    "upload_students.html",
                    {
                        "department": department,

                        "programs": programs,

                        "sections": sections,

                        "students": students,

                        "selected_program": (
                            selected_program
                        ),

                        "selected_section": (
                            selected_section
                        ),

                        "search_query": (
                            search_query
                        ),

                        "manual_form": (
                            manual_form
                        ),

                        "excel_form": (
                            excel_form
                        ),
                    },
                )


            # ==============================================
            # READ EXCEL FILE
            # ==============================================

            try:

                dataframe = pd.read_excel(
                    excel_file
                )


                dataframe.columns = [
                    str(column).strip().lower()
                    for column in dataframe.columns
                ]


            except Exception as error:

                messages.error(
                    request,
                    f"Excel Error: {error}",
                )


                return render(
                    request,
                    "upload_students.html",
                    {
                        "department": department,

                        "programs": programs,

                        "sections": sections,

                        "students": students,

                        "selected_program": (
                            selected_program
                        ),

                        "selected_section": (
                            selected_section
                        ),

                        "search_query": (
                            search_query
                        ),

                        "manual_form": (
                            manual_form
                        ),

                        "excel_form": (
                            excel_form
                        ),
                    },
                )


            # ==============================================
            # REQUIRED EXCEL COLUMNS
            # ==============================================

            required_columns = [
                "student_name",
                "student_code",
                "email",
                "password",
            ]


            missing_columns = [
                column
                for column in required_columns
                if column not in dataframe.columns
            ]


            if missing_columns:

                messages.error(
                    request,
                    (
                        "Missing Excel column(s): "
                        + ", ".join(
                            missing_columns
                        )
                    ),
                )


                return render(
                    request,
                    "upload_students.html",
                    {
                        "department": department,

                        "programs": programs,

                        "sections": sections,

                        "students": students,

                        "selected_program": (
                            selected_program
                        ),

                        "selected_section": (
                            selected_section
                        ),

                        "search_query": (
                            search_query
                        ),

                        "manual_form": (
                            manual_form
                        ),

                        "excel_form": (
                            excel_form
                        ),
                    },
                )


            # ==============================================
            # PROCESS EXCEL ROWS
            # ==============================================

            created_count = 0

            error_list = []

            uploaded_codes = set()

            uploaded_emails = set()


            for index, row in dataframe.iterrows():

                row_number = index + 2


                student_name = (
                    _clean_student_excel_value(
                        row.get(
                            "student_name"
                        )
                    )
                )


                student_code = (
                    _clean_student_excel_value(
                        row.get(
                            "student_code"
                        )
                    )
                )


                email = (
                    _clean_student_excel_value(
                        row.get(
                            "email"
                        )
                    )
                    .lower()
                )


                password = (
                    _clean_student_excel_value(
                        row.get(
                            "password"
                        )
                    )
                )


                row_errors = []


                # ------------------------------------------
                # STUDENT NAME
                # ------------------------------------------

                if not student_name:

                    row_errors.append(
                        "Student name is empty"
                    )


                # ------------------------------------------
                # STUDENT CODE
                # ------------------------------------------

                if not student_code:

                    row_errors.append(
                        "Student Code is empty"
                    )


                # ------------------------------------------
                # EMAIL
                # ------------------------------------------

                if not email:

                    row_errors.append(
                        "Email is empty"
                    )

                else:

                    try:

                        validate_email(
                            email
                        )

                    except ValidationError:

                        row_errors.append(
                            (
                                f"Email '{email}' "
                                f"is invalid"
                            )
                        )


                # ------------------------------------------
                # PASSWORD
                # ------------------------------------------

                if not password:

                    row_errors.append(
                        "Password is empty"
                    )

                elif len(password) < 6:

                    row_errors.append(
                        (
                            "Password must contain at "
                            "least 6 characters"
                        )
                    )


                normalized_code = (
                    student_code.casefold()
                    if student_code
                    else ""
                )


                normalized_email = (
                    email.casefold()
                    if email
                    else ""
                )


                # ------------------------------------------
                # DUPLICATE CODE INSIDE EXCEL
                # ------------------------------------------

                if (
                    normalized_code
                    and normalized_code
                    in uploaded_codes
                ):

                    row_errors.append(
                        (
                            f"Duplicate Student Code "
                            f"'{student_code}' "
                            f"in the Excel file"
                        )
                    )


                if normalized_code:

                    uploaded_codes.add(
                        normalized_code
                    )


                # ------------------------------------------
                # DUPLICATE EMAIL INSIDE EXCEL
                # ------------------------------------------

                if (
                    normalized_email
                    and normalized_email
                    in uploaded_emails
                ):

                    row_errors.append(
                        (
                            f"Duplicate email "
                            f"'{email}' "
                            f"in the Excel file"
                        )
                    )


                if normalized_email:

                    uploaded_emails.add(
                        normalized_email
                    )


                # ------------------------------------------
                # DUPLICATE STUDENT CODE IN DATABASE
                # ------------------------------------------

                if (
                    student_code
                    and Student.objects.filter(
                        student_code__iexact=(
                            student_code
                        )
                    ).exists()
                ):

                    row_errors.append(
                        (
                            f"Student Code "
                            f"'{student_code}' "
                            f"already exists"
                        )
                    )


                # ------------------------------------------
                # DUPLICATE USERNAME IN DATABASE
                # ------------------------------------------

                if (
                    student_code
                    and CustomUser.objects.filter(
                        username__iexact=(
                            student_code
                        )
                    ).exists()
                ):

                    row_errors.append(
                        (
                            f"Username "
                            f"'{student_code}' "
                            f"already exists"
                        )
                    )


                # ------------------------------------------
                # DUPLICATE EMAIL IN DATABASE
                # ------------------------------------------

                if (
                    email
                    and CustomUser.objects.filter(
                        email__iexact=email
                    ).exists()
                ):

                    row_errors.append(
                        (
                            f"Email '{email}' "
                            f"already exists"
                        )
                    )


                # ------------------------------------------
                # SAVE ROW ERRORS
                # ------------------------------------------

                if row_errors:

                    error_list.append(
                        (
                            f"Row {row_number}: "
                            + "; ".join(
                                row_errors
                            )
                        )
                    )

                    continue


                # ------------------------------------------
                # CREATE STUDENT
                # ------------------------------------------

                try:

                    with transaction.atomic():

                        user = (
                            CustomUser.objects.create_user(
                                username=student_code,

                                email=email,

                                password=password,

                                first_name=(
                                    student_name
                                ),

                                role="student",

                                department=(
                                    department
                                ),
                            )
                        )


                        Student.objects.create(
                            user=user,

                            section=section,

                            student_name=(
                                student_name
                            ),

                            student_code=(
                                student_code
                            ),

                            password_text="",

                            role="student",
                        )


                    created_count += 1


                except Exception as error:

                    error_list.append(
                        (
                            f"Row {row_number}: "
                            f"{error}"
                        )
                    )


            # ==============================================
            # DISPLAY EXCEL ERRORS
            # ==============================================

            for error in error_list[:15]:

                messages.error(
                    request,
                    error,
                )


            if len(error_list) > 15:

                messages.error(
                    request,
                    (
                        f"And "
                        f"{len(error_list) - 15} "
                        f"more errors..."
                    ),
                )


            # ==============================================
            # EXCEL SUCCESS MESSAGE
            # ==============================================

            if created_count:

                messages.success(
                    request,
                    (
                        f"{created_count} "
                        f"student(s) uploaded "
                        f"successfully."
                    ),
                )


            elif not error_list:

                messages.info(
                    request,
                    (
                        "No student records were "
                        "found in the Excel file."
                    ),
                )


            return redirect(
                "upload_students"
            )


        # ==================================================
        # INVALID FORM SUBMISSION
        # ==================================================

        else:

            messages.error(
                request,
                "Invalid student form submission.",
            )


            return redirect(
                "upload_students"
            )


    # ==================================================
    # PAGE LOAD
    # ==================================================

    return render(
        request,
        "upload_students.html",
        {
            "department": department,

            "programs": programs,

            "sections": sections,

            "students": students,

            "selected_program": (
                selected_program
            ),

            "selected_section": (
                selected_section
            ),

            "search_query": (
                search_query
            ),

            "manual_form": (
                manual_form
            ),

            "excel_form": (
                excel_form
            ),
        },
    )


@login_required(login_url="/account/")
@require_POST
def delete_student(request, id):

    # Only HOD can delete students
    if request.user.role != "hod":
        return redirect("hod_login")

    department = request.user.department

    if not department:

        messages.error(
            request,
            "Your HOD account does not have a Department assigned.",
        )

        return redirect(
            "upload_students"
        )

    # Correct relationship:
    # Student → Section → Program → Department
    student = get_object_or_404(
        Student.objects.select_related(
            "user",
            "section",
            "section__program",
            "section__program__department",
        ),
        id=id,
        section__program__department=department,
    )

    student_name = student.student_name
    linked_user = student.user

    # Deleting the linked user also deletes the Student
    # when Student.user uses on_delete=models.CASCADE.
    if linked_user:

        linked_user.delete()

    else:

        student.delete()

    messages.success(
        request,
        f"Student '{student_name}' deleted successfully.",
    )

    return redirect(
        "upload_students"
    )


def get_teacher_hours(teacher):

    total_hours = (
        SectionSubjectTeacher.objects.filter(
            Q(teacher=teacher)
            | Q(assistant_teacher=teacher),

            section__program__department=teacher.department,
        )
        .aggregate(
            total=Sum("subject__weekly_hours")
        )
        .get("total")
        or 0
    )

    return total_hours


def _assignment_hours_text(value):

    try:

        value = float(value or 0)

        if value.is_integer():
            return str(int(value))

        return str(round(value, 2))

    except (TypeError, ValueError):

        return "0"




@login_required(login_url="/account/")
def assign_teachers(request):

    # ==================================================
    # ONLY HOD CAN ACCESS
    # ==================================================

    if request.user.role != "hod":

        return redirect(
            "hod_login"
        )


    # ==================================================
    # HOD DEPARTMENT
    # ==================================================

    department = request.user.department


    if not department:

        messages.error(
            request,
            (
                "Your HOD account does not have "
                "a Department assigned."
            ),
        )

        return redirect(
            "hod_dashboard"
        )


    # ==================================================
    # ACTIVE PROGRAMS OF HOD DEPARTMENT
    # ==================================================

    programs = (
        Program.objects.filter(
            department=department,
            is_active=True,
        )
        .order_by(
            "name"
        )
    )


    # ==================================================
    # SECTIONS OF HOD DEPARTMENT
    #
    # Section belongs to Program.
    # Program belongs to Department.
    # ==================================================

    sections = (
        Section.objects.filter(
            program__department=department,
            program__is_active=True,
        )
        .select_related(
            "program",
            "program__department",
        )
        .order_by(
            "program__name",
            "year",
            "semester",
            "section_name",
        )
    )


    # ==================================================
    # SUBJECTS OF HOD DEPARTMENT
    #
    # Subject belongs to Program.
    # Program belongs to Department.
    # ==================================================

    subjects = (
        Subject.objects.filter(
            program__department=department,
            program__is_active=True,
        )
        .select_related(
            "program",
            "program__department",
        )
        .order_by(
            "program__name",
            "year",
            "semester",
            "subject_name",
        )
    )


    # ==================================================
    # TEACHERS OF HOD DEPARTMENT
    # ==================================================

    all_teachers = (
        Teacher.objects.filter(
            department=department
        )
        .select_related(
            "user",
            "department",
        )
        .prefetch_related(
            "subjects",
            "subjects__program",
        )
        .order_by(
            "name"
        )
    )


    # ==================================================
    # CALCULATE TEACHER AVAILABILITY
    # ==================================================

    available_teachers = []


    for teacher in all_teachers:

        total_hours = get_teacher_hours(
            teacher
        )


        max_weekly_hours = (
            float(teacher.max_hours_per_day or 0)
            *
            float(teacher.working_days or 0)
        )


        remaining_hours = max(
            max_weekly_hours - total_hours,
            0,
        )


        teacher.total_hours = (
            _assignment_hours_text(
                total_hours
            )
        )


        teacher.max_weekly_hours = (
            _assignment_hours_text(
                max_weekly_hours
            )
        )


        teacher.remaining_hours = (
            _assignment_hours_text(
                remaining_hours
            )
        )


        teacher.remaining_hours_value = (
            remaining_hours
        )


        if remaining_hours > 0:

            available_teachers.append(
                teacher
            )


    # ==================================================
    # CURRENT ASSIGNMENTS
    # ==================================================

    assignments = (
        SectionSubjectTeacher.objects.filter(
            section__program__department=department
        )
        .select_related(
            "section",
            "section__program",
            "section__program__department",
            "subject",
            "subject__program",
            "teacher",
            "assistant_teacher",
        )
        .order_by(
            "section__program__name",
            "section__year",
            "section__semester",
            "section__section_name",
            "subject__subject_name",
        )
    )


    # ==================================================
    # POST ASSIGNMENT
    # ==================================================

    if request.method == "POST":

        program_id = request.POST.get(
            "program",
            "",
        ).strip()


        section_id = request.POST.get(
            "section",
            "",
        ).strip()


        subject_id = request.POST.get(
            "subject",
            "",
        ).strip()


        teacher_id = request.POST.get(
            "teacher",
            "",
        ).strip()


        assistant_teacher_id = request.POST.get(
            "assistant_teacher",
            "",
        ).strip()


        # ==============================================
        # REQUIRED FIELD VALIDATION
        # ==============================================

        if not program_id:

            messages.error(
                request,
                "Please select a Program.",
            )

            return redirect(
                "assign_teachers"
            )


        if not section_id:

            messages.error(
                request,
                "Please select a Section.",
            )

            return redirect(
                "assign_teachers"
            )


        if not subject_id:

            messages.error(
                request,
                "Please select a Subject.",
            )

            return redirect(
                "assign_teachers"
            )


        if not teacher_id:

            messages.error(
                request,
                "Please select a Main Teacher.",
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # VALIDATE PROGRAM
        # ==============================================

        program = (
            Program.objects.filter(
                id=program_id,
                department=department,
                is_active=True,
            )
            .first()
        )


        if not program:

            messages.error(
                request,
                "Invalid Program selected.",
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # VALIDATE SECTION
        #
        # Section must belong to:
        #
        # 1. Selected Program
        # 2. HOD Department
        # ==============================================

        section = (
            Section.objects.filter(
                id=section_id,
                program=program,
                program__department=department,
            )
            .select_related(
                "program",
                "program__department",
            )
            .first()
        )


        if not section:

            messages.error(
                request,
                (
                    "Invalid Section selected. "
                    "The Section must belong to the "
                    "selected Program."
                ),
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # VALIDATE SUBJECT
        #
        # Subject must have the same:
        #
        # 1. Program
        # 2. Year
        # 3. Semester
        #
        # as the selected Section.
        # ==============================================

        subject = (
            Subject.objects.filter(
                id=subject_id,
                program=program,
                program__department=department,
                year=section.year,
                semester=section.semester,
            )
            .select_related(
                "program",
                "program__department",
            )
            .first()
        )


        if not subject:

            messages.error(
                request,
                (
                    "Invalid Subject selected. "
                    "The Subject must belong to the same "
                    "Program, Year and Semester as the "
                    "selected Section."
                ),
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # VALIDATE MAIN TEACHER
        # ==============================================

        teacher = (
            Teacher.objects.filter(
                id=teacher_id,
                department=department,
            )
            .prefetch_related(
                "subjects"
            )
            .first()
        )


        if not teacher:

            messages.error(
                request,
                "Invalid Main Teacher selected.",
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # CHECK MAIN TEACHER SUBJECT ELIGIBILITY
        # ==============================================

        if not teacher.subjects.filter(
            id=subject.id
        ).exists():

            messages.error(
                request,
                (
                    f"{teacher.name} is not eligible "
                    f"to teach {subject.subject_name}."
                ),
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # ASSISTANT TEACHER
        # ==============================================

        assistant_teacher = None


        if assistant_teacher_id:

            assistant_teacher = (
                Teacher.objects.filter(
                    id=assistant_teacher_id,
                    department=department,
                )
                .prefetch_related(
                    "subjects"
                )
                .first()
            )


            if not assistant_teacher:

                messages.error(
                    request,
                    "Invalid Assistant Teacher selected.",
                )

                return redirect(
                    "assign_teachers"
                )


            if not assistant_teacher.subjects.filter(
                id=subject.id
            ).exists():

                messages.error(
                    request,
                    (
                        f"{assistant_teacher.name} is not "
                        f"eligible to teach "
                        f"{subject.subject_name}."
                    ),
                )

                return redirect(
                    "assign_teachers"
                )


        # ==============================================
        # SUBJECT TYPE
        #
        # Assistant Teacher is allowed only for Lab.
        # ==============================================

        subject_type = str(
            subject.subject_type or ""
        ).strip().lower()


        if subject_type != "lab":

            assistant_teacher = None


        # ==============================================
        # MAIN AND ASSISTANT CANNOT BE SAME
        # ==============================================

        if (
            assistant_teacher
            and assistant_teacher.id == teacher.id
        ):

            messages.error(
                request,
                (
                    "Main Teacher and Assistant Teacher "
                    "cannot be the same."
                ),
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # DUPLICATE ASSIGNMENT CHECK
        #
        # One Subject can be assigned only once
        # for one Section.
        # ==============================================

        if SectionSubjectTeacher.objects.filter(
            section=section,
            subject=subject,
        ).exists():

            messages.error(
                request,
                (
                    "This Subject is already assigned "
                    "for the selected Section."
                ),
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # SUBJECT WEEKLY HOURS
        # ==============================================

        subject_weekly_hours = float(
            subject.weekly_hours or 0
        )


        # ==============================================
        # MAIN TEACHER CAPACITY
        # ==============================================

        teacher_hours = get_teacher_hours(
            teacher
        )


        teacher_max_hours = (
            float(teacher.max_hours_per_day or 0)
            *
            float(teacher.working_days or 0)
        )


        teacher_remaining_hours = max(
            teacher_max_hours - teacher_hours,
            0,
        )


        if (
            teacher_hours
            + subject_weekly_hours
            >
            teacher_max_hours
        ):

            messages.error(
                request,
                (
                    f"{teacher.name} is overloaded. "
                    f"Remaining capacity is "
                    f"{_assignment_hours_text(teacher_remaining_hours)} "
                    f"hour(s), but the Subject requires "
                    f"{_assignment_hours_text(subject_weekly_hours)} "
                    f"hour(s)."
                ),
            )

            return redirect(
                "assign_teachers"
            )


        # ==============================================
        # ASSISTANT TEACHER CAPACITY
        # ==============================================

        if assistant_teacher:

            assistant_hours = get_teacher_hours(
                assistant_teacher
            )


            assistant_max_hours = (
                float(
                    assistant_teacher.max_hours_per_day
                    or 0
                )
                *
                float(
                    assistant_teacher.working_days
                    or 0
                )
            )


            assistant_remaining_hours = max(
                assistant_max_hours
                - assistant_hours,
                0,
            )


            if (
                assistant_hours
                + subject_weekly_hours
                >
                assistant_max_hours
            ):

                messages.error(
                    request,
                    (
                        f"{assistant_teacher.name} is "
                        f"overloaded. Remaining capacity is "
                        f"{_assignment_hours_text(assistant_remaining_hours)} "
                        f"hour(s), but the Subject requires "
                        f"{_assignment_hours_text(subject_weekly_hours)} "
                        f"hour(s)."
                    ),
                )

                return redirect(
                    "assign_teachers"
                )


        # ==============================================
        # CREATE ASSIGNMENT
        # ==============================================

        SectionSubjectTeacher.objects.create(
            section=section,
            subject=subject,
            teacher=teacher,
            assistant_teacher=assistant_teacher,
        )


        messages.success(
            request,
            (
                f"{teacher.name} was assigned to "
                f"{subject.subject_name} for "
                f"{program.name} — "
                f"Semester {section.semester} — "
                f"Section {section.section_name}."
            ),
        )


        return redirect(
            "assign_teachers"
        )


    # ==================================================
    # PAGE RENDER
    # ==================================================

    return render(
        request,
        "assign_teachers.html",
        {
            "department": department,
            "programs": programs,
            "sections": sections,
            "subjects": subjects,
            "teachers": available_teachers,
            "assignments": assignments,
        },
    )


# ======================================================
# DELETE TEACHER ASSIGNMENT
# ======================================================

@login_required(login_url="/account/")
@require_POST
def delete_assignment(
    request,
    assignment_id,
):

    # ==================================================
    # ONLY HOD CAN DELETE
    # ==================================================

    if request.user.role != "hod":

        return redirect(
            "hod_login"
        )


    department = request.user.department


    if not department:

        messages.error(
            request,
            (
                "Your HOD account does not have "
                "a Department assigned."
            ),
        )

        return redirect(
            "assign_teachers"
        )


    # ==================================================
    # HOD CAN DELETE ONLY THEIR DEPARTMENT ASSIGNMENTS
    # ==================================================

    assignment = get_object_or_404(
        SectionSubjectTeacher.objects.select_related(
            "section",
            "section__program",
            "subject",
            "teacher",
        ),
        id=assignment_id,
        section__program__department=department,
    )


    subject_name = assignment.subject.subject_name

    section_name = assignment.section.section_name


    assignment.delete()


    messages.success(
        request,
        (
            f"Assignment for {subject_name}, "
            f"Section {section_name}, "
            f"was deleted successfully."
        ),
    )


    return redirect(
        "assign_teachers"
    )


def make_unique_username(username):
    base_username = username
    counter = 1

    while CustomUser.objects.filter(username=username).exists():
        username = f"{base_username}{counter}"
        counter += 1

    return username



from collections import OrderedDict
from datetime import datetime
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from core.models import CustomUser, Program
from TeacherDashboard.models import Teacher

from .models import (
    SectionSubjectTeacher,
    Subject,
    TimeSlot,
    TimeTable,
)


# ======================================================
# COMMON HELPERS
# ======================================================


def _clean_text(value):
    """Safely convert normal or Excel values into stripped text."""

    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return str(value).strip()



def _hours_text(value):
    """Display 4.0 as 4 and 1.5 as 1.5."""

    value = round(float(value or 0), 2)

    if value.is_integer():
        return str(int(value))

    return str(value)



def _time_slot_duration_hours(time_slot):
    """Calculate the real duration of one configured TimeSlot."""

    start_minutes = (
        time_slot.start_time.hour * 60
        + time_slot.start_time.minute
    )

    end_minutes = (
        time_slot.end_time.hour * 60
        + time_slot.end_time.minute
    )

    return max((end_minutes - start_minutes) / 60, 0)



def _group_subjects(subjects):
    """Group eligible subjects as Program -> Semester -> Subjects."""

    grouped = OrderedDict()

    for subject in subjects:
        if not subject.program_id:
            continue

        program_key = subject.program_id

        if program_key not in grouped:
            grouped[program_key] = {
                "program": subject.program,
                "semesters": OrderedDict(),
            }

        semester_group = grouped[program_key]["semesters"].setdefault(
            subject.semester,
            [],
        )

        semester_group.append(subject)

    result = []

    for program_group in grouped.values():
        semester_rows = []

        for semester, semester_subjects in program_group[
            "semesters"
        ].items():
            semester_rows.append(
                {
                    "semester": semester,
                    "subjects": semester_subjects,
                }
            )

        result.append(
            {
                "program": program_group["program"],
                "semesters": semester_rows,
            }
        )

    return result



def _valid_subject_queryset(department):
    """All selectable subjects belonging to Programs of the HOD Department."""

    if not department:
        return Subject.objects.none()

    return (
        Subject.objects.filter(
            program__isnull=False,
            program__department=department,
            program__is_active=True,
        )
        .select_related(
            "program",
            "program__department",
        )
        .order_by(
            "program__name",
            "semester",
            "subject_name",
        )
    )



def _validate_subject_ids(subject_ids, department):
    """Return a safe queryset only when every submitted subject is valid."""

    cleaned_ids = {
        int(subject_id)
        for subject_id in subject_ids
        if str(subject_id).isdigit()
    }

    if not cleaned_ids:
        return Subject.objects.none(), False

    selected_subjects = _valid_subject_queryset(department).filter(
        id__in=cleaned_ids
    )

    return selected_subjects, (
        selected_subjects.count() == len(cleaned_ids)
    )



def _initial_subject_filter(selected_subject_ids, subjects):
    """Open the first selected Program/Semester after a validation error/edit."""

    selected_ids = {
        int(value)
        for value in selected_subject_ids
        if str(value).isdigit()
    }

    for subject in subjects:
        if subject.id in selected_ids:
            return str(subject.program_id), str(subject.semester)

    return "", ""



def _teacher_list_rows(teachers):
    rows = []

    for teacher in teachers:
        eligible_subjects = list(
            teacher.subjects.all()
        )

        weekly_capacity = (
            teacher.max_hours_per_day
            * teacher.working_days
        )

        rows.append(
            {
                "teacher": teacher,
                "weekly_capacity": weekly_capacity,
                "subject_groups": _group_subjects(
                    eligible_subjects
                ),
            }
        )

    return rows



def _build_teacher_profile_data(teacher):
    """Build all profile, workload, class and routine information."""

    eligible_subjects = list(
        teacher.subjects.filter(
            program__isnull=False,
            program__department=teacher.department,
        )
        .select_related("program")
        .order_by(
            "program__name",
            "semester",
            "subject_name",
        )
    )

    eligible_subject_groups = _group_subjects(
        eligible_subjects
    )

    assignments = list(
        SectionSubjectTeacher.objects.filter(
            Q(teacher=teacher)
            | Q(assistant_teacher=teacher),
            section__program__department=teacher.department,
        )
        .select_related(
            "section",
            "section__program",
            "subject",
            "teacher",
            "assistant_teacher",
        )
        .order_by(
            "section__program__name",
            "section__semester",
            "section__section_name",
            "subject__subject_name",
        )
    )

    assignment_rows = []
    main_allocated_hours = 0
    assistant_allocated_hours = 0
    workload_map = OrderedDict()

    for assignment in assignments:
        is_main = assignment.teacher_id == teacher.id
        role = "Main Teacher" if is_main else "Assistant Teacher"
        weekly_hours = assignment.subject.weekly_hours

        if is_main:
            main_allocated_hours += weekly_hours
        else:
            assistant_allocated_hours += weekly_hours

        assignment_rows.append(
            {
                "assignment": assignment,
                "role": role,
                "weekly_hours": weekly_hours,
            }
        )

        workload_key = (
            assignment.section.program_id,
            assignment.subject_id,
            role,
        )

        if workload_key not in workload_map:
            workload_map[workload_key] = {
                "program": assignment.section.program,
                "semester": assignment.section.semester,
                "subject": assignment.subject,
                "role": role,
                "sections": [],
                "hours": 0,
            }

        section_name = assignment.section.section_name

        if section_name not in workload_map[workload_key]["sections"]:
            workload_map[workload_key]["sections"].append(
                section_name
            )

        workload_map[workload_key]["hours"] += weekly_hours

    workload_rows = []

    for row in workload_map.values():
        row["section_names"] = ", ".join(row["sections"])
        workload_rows.append(row)

    timetable_entries = list(
        TimeTable.objects.filter(
            Q(teacher=teacher)
            | Q(assistant_teacher=teacher),
            is_lunch=False,
            section__program__department=teacher.department,
        )
        .select_related(
            "time_slot",
            "section",
            "section__program",
            "subject",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
        )
    )

    timetable_entries.sort(
        key=lambda entry: (
            TimeSlot.DAY_ORDER.get(
                entry.time_slot.day,
                99,
            ),
            entry.time_slot.start_time,
            entry.time_slot.end_time,
        )
    )

    routine_list = []
    scheduled_hours = 0
    entry_map = {}

    for entry in timetable_entries:
        duration = _time_slot_duration_hours(
            entry.time_slot
        )

        scheduled_hours += duration

        role = (
            "Main Teacher"
            if entry.teacher_id == teacher.id
            else "Assistant Teacher"
        )

        routine_item = {
            "entry": entry,
            "role": role,
            "duration": duration,
            "duration_text": _hours_text(duration),
        }

        routine_list.append(routine_item)

        entry_map[
            (
                entry.time_slot.day,
                entry.time_slot.start_time,
                entry.time_slot.end_time,
            )
        ] = routine_item

    days = [
        day_value
        for day_value, _day_label in TimeSlot.DAYS_OF_WEEK
    ]

    configured_slots = list(
        TimeSlot.objects.all().order_by(
            "start_time",
            "end_time",
        )
    )

    time_ranges = sorted(
        {
            (slot.start_time, slot.end_time)
            for slot in configured_slots
        },
        key=lambda item: (item[0], item[1]),
    )

    routine_rows = []

    for start_time, end_time in time_ranges:
        cells = []

        for day in days:
            cells.append(
                entry_map.get(
                    (day, start_time, end_time)
                )
            )

        routine_rows.append(
            {
                "time_label": (
                    f"{start_time.strftime('%I:%M %p')} - "
                    f"{end_time.strftime('%I:%M %p')}"
                ),
                "cells": cells,
            }
        )

    weekly_capacity = (
        teacher.max_hours_per_day
        * teacher.working_days
    )

    allocated_hours = (
        main_allocated_hours
        + assistant_allocated_hours
    )

    remaining_hours = max(
        weekly_capacity - allocated_hours,
        0,
    )

    overload_hours = max(
        allocated_hours - weekly_capacity,
        0,
    )

    allocation_percentage = (
        round((allocated_hours / weekly_capacity) * 100)
        if weekly_capacity
        else 0
    )

    return {
        "teacher": teacher,
        "eligible_subjects": eligible_subjects,
        "eligible_subject_groups": eligible_subject_groups,
        "assignment_rows": assignment_rows,
        "workload_rows": workload_rows,
        "routine_list": routine_list,
        "routine_rows": routine_rows,
        "routine_days": days,
        "weekly_capacity": weekly_capacity,
        "main_allocated_hours": main_allocated_hours,
        "assistant_allocated_hours": assistant_allocated_hours,
        "allocated_hours": allocated_hours,
        "scheduled_hours": round(scheduled_hours, 2),
        "scheduled_hours_text": _hours_text(scheduled_hours),
        "remaining_hours": remaining_hours,
        "overload_hours": overload_hours,
        "allocation_percentage": allocation_percentage,
        "allocation_bar_percentage": min(allocation_percentage, 100),
    }


# ======================================================
# ADD / UPLOAD / LIST TEACHERS
# ======================================================


@login_required(login_url="/account/")
def upload_teachers(request):
    if request.user.role != "hod":
        return redirect("hod_login")

    department = request.user.department

    if not department:
        messages.error(
            request,
            "Your HOD account does not have a Department assigned.",
        )

        return render(
            request,
            "upload_teachers.html",
            {
                "department": None,
                "programs": Program.objects.none(),
                "subjects": Subject.objects.none(),
                "teacher_rows": [],
                "form_data": {},
                "selected_subject_ids": [],
                "initial_program_id": "",
                "initial_semester": "",
            },
        )

    programs = (
        Program.objects.filter(
            department=department,
            is_active=True,
        )
        .order_by("name")
    )

    subjects = _valid_subject_queryset(department)

    teachers = list(
        Teacher.objects.filter(
            department=department
        )
        .select_related(
            "user",
            "department",
        )
        .prefetch_related(
            "subjects",
            "subjects__program",
        )
        .order_by("name")
    )

    form_data = {
        "teacher_name": "",
        "email": "",
        "username": "",
        "max_hours_per_day": "6",
        "working_days": "5",
    }

    selected_subject_ids = []

    if request.method == "POST":
        form_type = request.POST.get("form_type", "").strip()

        # --------------------------------------------------
        # MANUAL ADD
        # --------------------------------------------------
        if form_type == "manual_add":
            teacher_name = request.POST.get(
                "teacher_name",
                "",
            ).strip()

            email = request.POST.get(
                "email",
                "",
            ).strip().lower()

            username = request.POST.get(
                "username",
                "",
            ).strip()

            password = request.POST.get(
                "password",
                "",
            )

            max_hours_value = request.POST.get(
                "max_hours_per_day",
                "",
            ).strip()

            working_days_value = request.POST.get(
                "working_days",
                "",
            ).strip()

            selected_subject_ids = request.POST.getlist(
                "subjects"
            )

            form_data = {
                "teacher_name": teacher_name,
                "email": email,
                "username": username,
                "max_hours_per_day": max_hours_value,
                "working_days": working_days_value,
            }

            errors = []

            if not teacher_name:
                errors.append("Teacher name is required.")

            if not email:
                errors.append("Teacher email address is required.")
            else:
                try:
                    validate_email(email)
                except ValidationError:
                    errors.append("Enter a valid email address.")

            if not username:
                errors.append("Username is required.")

            if not password:
                errors.append("Password is required.")

            try:
                max_hours_per_day = int(max_hours_value)
            except (TypeError, ValueError):
                max_hours_per_day = 0

            try:
                working_days = int(working_days_value)
            except (TypeError, ValueError):
                working_days = 0

            if not 1 <= max_hours_per_day <= 12:
                errors.append(
                    "Maximum hours per day must be between 1 and 12."
                )

            if not 1 <= working_days <= 7:
                errors.append(
                    "Working days must be between 1 and 7."
                )

            if CustomUser.objects.filter(
                username__iexact=username
            ).exists():
                errors.append("Username already exists.")

            if email and CustomUser.objects.filter(
                email__iexact=email
            ).exists():
                errors.append(
                    "Email address already belongs to another user."
                )

            selected_subjects, valid_subjects = (
                _validate_subject_ids(
                    selected_subject_ids,
                    department,
                )
            )

            if not selected_subject_ids:
                errors.append(
                    "Select at least one eligible subject."
                )
            elif not valid_subjects:
                errors.append(
                    "One or more selected subjects are invalid or "
                    "do not belong to your Department."
                )

            if errors:
                for error in errors:
                    messages.error(request, error)
            else:
                with transaction.atomic():
                    user = CustomUser.objects.create_user(
                        username=username,
                        email=email,
                        password=password,
                        first_name=teacher_name,
                        role="teacher",
                        department=department,
                    )

                    teacher = Teacher.objects.create(
                        user=user,
                        name=teacher_name,
                        department=department,
                        max_hours_per_day=max_hours_per_day,
                        working_days=working_days,
                        role="teacher",
                    )

                    teacher.subjects.set(
                        selected_subjects
                    )

                messages.success(
                    request,
                    "Teacher added successfully.",
                )

                return redirect("upload_teachers")

        # --------------------------------------------------
        # EXCEL UPLOAD
        # --------------------------------------------------
        elif form_type == "upload_excel":
            excel_file = request.FILES.get("excel_file")

            if not excel_file:
                messages.error(
                    request,
                    "Please upload an Excel file.",
                )
                return redirect("upload_teachers")

            try:
                dataframe = pd.read_excel(excel_file)
                dataframe.columns = [
                    str(column).strip().lower()
                    for column in dataframe.columns
                ]
            except Exception as exc:
                messages.error(
                    request,
                    f"Excel Error: {exc}",
                )
                return redirect("upload_teachers")

            required_columns = [
                "teacher_name",
                "email",
                "username",
                "password",
                "max_hours_per_day",
                "working_days",
                "subjects",
            ]

            missing_columns = [
                column
                for column in required_columns
                if column not in dataframe.columns
            ]

            if missing_columns:
                messages.error(
                    request,
                    "Missing column(s): "
                    + ", ".join(missing_columns),
                )
                return redirect("upload_teachers")

            created_count = 0
            error_list = []

            for index, row in dataframe.iterrows():
                row_number = index + 2

                teacher_name = _clean_text(
                    row["teacher_name"]
                )
                email = _clean_text(
                    row["email"]
                ).lower()
                username = _clean_text(
                    row["username"]
                )
                password = _clean_text(
                    row["password"]
                )
                max_hours_text = _clean_text(
                    row["max_hours_per_day"]
                )
                working_days_text = _clean_text(
                    row["working_days"]
                )
                subject_specification = _clean_text(
                    row["subjects"]
                )

                row_errors = []

                if not teacher_name:
                    row_errors.append("Teacher name is empty")

                if not email:
                    row_errors.append("Email is empty")
                else:
                    try:
                        validate_email(email)
                    except ValidationError:
                        row_errors.append("Email is invalid")

                if not username:
                    row_errors.append("Username is empty")

                if not password:
                    row_errors.append("Password is empty")

                try:
                    max_hours_per_day = int(
                        float(max_hours_text)
                    )
                except (TypeError, ValueError):
                    max_hours_per_day = 0

                try:
                    working_days = int(
                        float(working_days_text)
                    )
                except (TypeError, ValueError):
                    working_days = 0

                if not 1 <= max_hours_per_day <= 12:
                    row_errors.append(
                        "Maximum hours per day must be 1-12"
                    )

                if not 1 <= working_days <= 7:
                    row_errors.append(
                        "Working days must be 1-7"
                    )

                if CustomUser.objects.filter(
                    username__iexact=username
                ).exists():
                    row_errors.append(
                        f"Username '{username}' already exists"
                    )

                if email and CustomUser.objects.filter(
                    email__iexact=email
                ).exists():
                    row_errors.append(
                        f"Email '{email}' already exists"
                    )

                # Expected format:
                # Program|Semester|SubjectCode;
                # Program|Semester|SubjectCode
                subject_entries = [
                    entry.strip()
                    for entry in subject_specification.replace(
                        "\n",
                        ";",
                    ).split(";")
                    if entry.strip()
                ]

                selected_subject_objects = []

                if not subject_entries:
                    row_errors.append(
                        "At least one subject is required"
                    )

                for subject_entry in subject_entries:
                    parts = [
                        part.strip()
                        for part in subject_entry.split("|")
                    ]

                    if len(parts) != 3:
                        row_errors.append(
                            f"Invalid subject format '{subject_entry}'"
                        )
                        continue

                    program_name, semester_text, subject_code = parts

                    try:
                        semester = int(semester_text)
                    except ValueError:
                        row_errors.append(
                            f"Invalid Semester in '{subject_entry}'"
                        )
                        continue

                    subject_object = Subject.objects.filter(
                        program__department=department,
                        program__name__iexact=program_name,
                        semester=semester,
                        subject_code__iexact=subject_code,
                    ).select_related("program").first()

                    if not subject_object:
                        row_errors.append(
                            f"Subject not found: '{subject_entry}'"
                        )
                        continue

                    selected_subject_objects.append(
                        subject_object
                    )

                if row_errors:
                    error_list.append(
                        f"Row {row_number}: "
                        + "; ".join(row_errors)
                    )
                    continue

                try:
                    with transaction.atomic():
                        user = CustomUser.objects.create_user(
                            username=username,
                            email=email,
                            password=password,
                            first_name=teacher_name,
                            role="teacher",
                            department=department,
                        )

                        teacher = Teacher.objects.create(
                            user=user,
                            name=teacher_name,
                            department=department,
                            max_hours_per_day=max_hours_per_day,
                            working_days=working_days,
                            role="teacher",
                        )

                        teacher.subjects.set(
                            selected_subject_objects
                        )

                    created_count += 1

                except Exception as exc:
                    error_list.append(
                        f"Row {row_number}: {exc}"
                    )

            for error in error_list[:15]:
                messages.error(request, error)

            if len(error_list) > 15:
                messages.error(
                    request,
                    f"And {len(error_list) - 15} more errors...",
                )

            if created_count:
                messages.success(
                    request,
                    f"{created_count} teacher(s) uploaded successfully.",
                )

            return redirect("upload_teachers")

    # Refresh the list after any non-redirecting validation error.
    teachers = list(
        Teacher.objects.filter(
            department=department
        )
        .select_related("user", "department")
        .prefetch_related("subjects", "subjects__program")
        .order_by("name")
    )

    initial_program_id, initial_semester = (
        _initial_subject_filter(
            selected_subject_ids,
            subjects,
        )
    )

    return render(
        request,
        "upload_teachers.html",
        {
            "department": department,
            "programs": programs,
            "subjects": subjects,
            "teacher_rows": _teacher_list_rows(teachers),
            "form_data": form_data,
            "selected_subject_ids": [
                int(value)
                for value in selected_subject_ids
                if str(value).isdigit()
            ],
            "initial_program_id": initial_program_id,
            "initial_semester": initial_semester,
        },
    )


# ======================================================
# EDIT TEACHER
# ======================================================


@login_required(login_url="/account/")
def edit_teacher(request, teacher_id):
    if request.user.role != "hod":
        return redirect("hod_login")

    department = request.user.department

    teacher = get_object_or_404(
        Teacher.objects.select_related(
            "user",
            "department",
        ).prefetch_related(
            "subjects",
            "subjects__program",
        ),
        id=teacher_id,
        department=department,
    )

    programs = (
        Program.objects.filter(
            department=department,
            is_active=True,
        )
        .order_by("name")
    )

    subjects = _valid_subject_queryset(department)

    user = teacher.user

    form_data = {
        "teacher_name": teacher.name,
        "email": user.email if user else "",
        "username": user.username if user else "",
        "max_hours_per_day": str(teacher.max_hours_per_day),
        "working_days": str(teacher.working_days),
    }

    selected_subject_ids = list(
        teacher.subjects.values_list(
            "id",
            flat=True,
        )
    )

    if request.method == "POST":
        teacher_name = request.POST.get(
            "teacher_name",
            "",
        ).strip()

        email = request.POST.get(
            "email",
            "",
        ).strip().lower()

        username = request.POST.get(
            "username",
            "",
        ).strip()

        password = request.POST.get(
            "password",
            "",
        )

        max_hours_value = request.POST.get(
            "max_hours_per_day",
            "",
        ).strip()

        working_days_value = request.POST.get(
            "working_days",
            "",
        ).strip()

        selected_subject_ids = request.POST.getlist(
            "subjects"
        )

        form_data = {
            "teacher_name": teacher_name,
            "email": email,
            "username": username,
            "max_hours_per_day": max_hours_value,
            "working_days": working_days_value,
        }

        errors = []

        if not teacher_name:
            errors.append("Teacher name is required.")

        if not email:
            errors.append("Teacher email address is required.")
        else:
            try:
                validate_email(email)
            except ValidationError:
                errors.append("Enter a valid email address.")

        if not username:
            errors.append("Username is required.")

        if not user and not password:
            errors.append(
                "Password is required because this Teacher has no linked User."
            )

        try:
            max_hours_per_day = int(max_hours_value)
        except (TypeError, ValueError):
            max_hours_per_day = 0

        try:
            working_days = int(working_days_value)
        except (TypeError, ValueError):
            working_days = 0

        if not 1 <= max_hours_per_day <= 12:
            errors.append(
                "Maximum hours per day must be between 1 and 12."
            )

        if not 1 <= working_days <= 7:
            errors.append(
                "Working days must be between 1 and 7."
            )

        duplicate_username = CustomUser.objects.filter(
            username__iexact=username
        )

        duplicate_email = CustomUser.objects.filter(
            email__iexact=email
        )

        if user:
            duplicate_username = duplicate_username.exclude(
                id=user.id
            )
            duplicate_email = duplicate_email.exclude(
                id=user.id
            )

        if username and duplicate_username.exists():
            errors.append("Username already exists.")

        if email and duplicate_email.exists():
            errors.append(
                "Email address already belongs to another user."
            )

        selected_subjects, valid_subjects = (
            _validate_subject_ids(
                selected_subject_ids,
                department,
            )
        )

        if not selected_subject_ids:
            errors.append(
                "Select at least one eligible subject."
            )
        elif not valid_subjects:
            errors.append(
                "One or more selected subjects are invalid or "
                "do not belong to your Department."
            )

        if errors:
            for error in errors:
                messages.error(request, error)
        else:
            with transaction.atomic():
                if not user:
                    user = CustomUser.objects.create_user(
                        username=username,
                        email=email,
                        password=password,
                        first_name=teacher_name,
                        role="teacher",
                        department=department,
                    )
                    teacher.user = user
                else:
                    user.username = username
                    user.email = email
                    user.first_name = teacher_name
                    user.role = "teacher"
                    user.department = department

                    if password:
                        user.set_password(password)

                    user.save()

                teacher.name = teacher_name
                teacher.department = department
                teacher.max_hours_per_day = max_hours_per_day
                teacher.working_days = working_days
                teacher.role = "teacher"
                teacher.save()

                teacher.subjects.set(selected_subjects)

            messages.success(
                request,
                "Teacher updated successfully.",
            )

            return redirect("upload_teachers")

    initial_program_id, initial_semester = (
        _initial_subject_filter(
            selected_subject_ids,
            subjects,
        )
    )

    return render(
        request,
        "edit_teacher.html",
        {
            "teacher": teacher,
            "department": department,
            "programs": programs,
            "subjects": subjects,
            "form_data": form_data,
            "selected_subject_ids": [
                int(value)
                for value in selected_subject_ids
                if str(value).isdigit()
            ],
            "initial_program_id": initial_program_id,
            "initial_semester": initial_semester,
        },
    )


# ======================================================
# DELETE TEACHER
# ======================================================


@login_required(login_url="/account/")
@require_POST
def delete_teacher(request, teacher_id):
    if request.user.role != "hod":
        return redirect("hod_login")

    teacher = get_object_or_404(
        Teacher.objects.select_related("user"),
        id=teacher_id,
        department=request.user.department,
    )

    teacher_name = teacher.name
    linked_user = teacher.user

    # Teacher.user uses on_delete=models.CASCADE.
    # Therefore deleting the linked CustomUser also deletes Teacher.
    if linked_user:
        linked_user.delete()
    else:
        teacher.delete()

    messages.success(
        request,
        f"{teacher_name} was deleted successfully.",
    )

    return redirect("upload_teachers")




@login_required(login_url="/account/")
def hod_teacher_profile(request, teacher_id):

    # ==================================================
    # ONLY HOD CAN ACCESS
    # ==================================================

    if request.user.role != "hod":
        return redirect("hod_login")


    # ==================================================
    # GET TEACHER
    #
    # HOD can open only teachers belonging to their
    # own Department.
    # ==================================================

    teacher = get_object_or_404(
        Teacher.objects.select_related(
            "user",
            "department",
        ).prefetch_related(
            "subjects",
            "subjects__program",
        ),
        id=teacher_id,
        department=request.user.department,
    )


    # ==================================================
    # LOAD EXISTING PROFILE DATA
    #
    # This contains:
    #
    # Teacher details
    # Eligible subjects
    # Assigned classes
    # Workload
    # Allocated hours
    # Remaining hours
    # ==================================================

    context = _build_teacher_profile_data(
        teacher
    )


    # ==================================================
    # GET TEACHER TIMETABLE ENTRIES
    # ==================================================

    timetable_entries = list(
        TimeTable.objects.filter(
            Q(teacher=teacher)
            | Q(assistant_teacher=teacher),
            is_lunch=False,
            section__program__department=(
                request.user.department
            ),
        )
        .select_related(
            "time_slot",
            "section",
            "section__program",
            "section__program__department",
            "subject",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
        )
    )


    # ==================================================
    # DAY ORDER
    # ==================================================

    all_days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]


    # Normally show Monday-Friday.
    routine_days = all_days[:5]


    # Show Saturday when:
    #
    # 1. Teacher has six working days, or
    # 2. Teacher has a Saturday class.
    # ==================================================

    has_saturday_class = any(
        entry.time_slot.day == "Saturday"
        for entry in timetable_entries
    )


    if (
        teacher.working_days >= 6
        or has_saturday_class
    ):

        routine_days.append(
            "Saturday"
        )


    # ==================================================
    # SORT TIMETABLE ENTRIES
    # ==================================================

    timetable_entries.sort(
        key=lambda entry: (
            TimeSlot.DAY_ORDER.get(
                entry.time_slot.day,
                99,
            ),
            entry.time_slot.start_time,
            entry.time_slot.end_time,
        )
    )


    # ==================================================
    # GET UNIQUE TIME RANGES
    #
    # Example:
    #
    # 08:00 AM - 09:00 AM
    # 09:00 AM - 10:00 AM
    # 10:00 AM - 11:00 AM
    # ==================================================

    configured_time_slots = list(
        TimeSlot.objects.filter(
            day__in=routine_days
        )
        .order_by(
            "start_time",
            "end_time",
        )
    )


    time_range_set = {
        (
            slot.start_time,
            slot.end_time,
        )
        for slot in configured_time_slots
    }


    # Also include timetable times even when an old
    # TimeSlot is not present in configured_time_slots.
    for entry in timetable_entries:

        time_range_set.add(
            (
                entry.time_slot.start_time,
                entry.time_slot.end_time,
            )
        )


    time_ranges = sorted(
        time_range_set,
        key=lambda time_range: (
            time_range[0],
            time_range[1],
        ),
    )


    # ==================================================
    # TIME HEADERS
    #
    # Used as table columns.
    # ==================================================

    time_headers = []

    for start_time, end_time in time_ranges:

        time_headers.append(
            {
                "start_time": start_time,
                "end_time": end_time,
                "label": (
                    f"{start_time.strftime('%I:%M %p')} - "
                    f"{end_time.strftime('%I:%M %p')}"
                ),
            }
        )


    # ==================================================
    # CREATE ENTRY MAP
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
    # Timetable entries for that day and time.
    # ==================================================

    entry_map = {}


    for entry in timetable_entries:

        entry_key = (
            entry.time_slot.day,
            entry.time_slot.start_time,
            entry.time_slot.end_time,
        )


        if entry_key not in entry_map:

            entry_map[entry_key] = []


        entry_map[entry_key].append(
            entry
        )


    # ==================================================
    # BUILD INVERTED ROUTINE MATRIX
    #
    # Day is the row.
    # Time is the column.
    # ==================================================

    routine_rows = []


    for day in routine_days:

        cells = []


        for start_time, end_time in time_ranges:

            cell_entries = entry_map.get(
                (
                    day,
                    start_time,
                    end_time,
                ),
                [],
            )


            cells.append(
                {
                    "start_time": start_time,
                    "end_time": end_time,
                    "entries": cell_entries,
                }
            )


        routine_rows.append(
            {
                "day": day,
                "cells": cells,
            }
        )


    # ==================================================
    # UPDATE CONTEXT
    #
    # This replaces the previous routine orientation.
    # ==================================================

    context.update(
        {
            "time_headers": time_headers,
            "routine_days": routine_days,
            "routine_rows": routine_rows,
            "timetable_entries": timetable_entries,
        }
    )


    # ==================================================
    # RENDER PROFILE PAGE
    # ==================================================

    return render(
        request,
        "teacher_profile_hod.html",
        context,
    )

# ======================================================
# IMPORTS
# ======================================================

from io import BytesIO
from html import escape

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import (
    get_object_or_404,
    redirect,
)
from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.enums import (
    TA_CENTER,
    TA_LEFT,
)
from reportlab.lib.pagesizes import (
    A4,
    A3,
    landscape,
)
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
    LongTable,
    PageBreak,
)

from HodDashboard.models import (
    TimeTable,
    TimeSlot,
)

from TeacherDashboard.models import (
    Teacher,
)


# ======================================================
# TEACHER PDF COLORS
#
# Professional Navy + Teal color palette
# ======================================================

TEACHER_PDF_NAVY = colors.HexColor(
    "#334E68"
)

TEACHER_PDF_TEAL = colors.HexColor(
    "#3E7C78"
)

TEACHER_PDF_TEXT = colors.HexColor(
    "#243B53"
)

TEACHER_PDF_MUTED = colors.HexColor(
    "#627D98"
)

TEACHER_PDF_BORDER = colors.HexColor(
    "#D9E2EC"
)

TEACHER_PDF_ALT_ROW = colors.HexColor(
    "#F8FAFC"
)

TEACHER_PDF_LIGHT_BLUE = colors.HexColor(
    "#F0F4F8"
)

TEACHER_PDF_LIGHT_TEAL = colors.HexColor(
    "#E6F3F2"
)

TEACHER_PDF_LIGHT_GREEN = colors.HexColor(
    "#EDF7F0"
)

TEACHER_PDF_LIGHT_AMBER = colors.HexColor(
    "#FFF8E7"
)

TEACHER_PDF_PAGE = colors.HexColor(
    "#FCFDFD"
)


# ======================================================
# SOFT ROUTINE SUBJECT COLORS
# ======================================================

TEACHER_ROUTINE_SUBJECT_COLORS = [

    colors.HexColor(
        "#EAF2F8"
    ),

    colors.HexColor(
        "#E8F5F2"
    ),

    colors.HexColor(
        "#EDF7F0"
    ),

    colors.HexColor(
        "#FFF6E5"
    ),

    colors.HexColor(
        "#F3EEFA"
    ),

    colors.HexColor(
        "#FCEEF2"
    ),

    colors.HexColor(
        "#E8F4F8"
    ),

    colors.HexColor(
        "#F5F1E8"
    ),

]


# ======================================================
# DAY ORDER
# ======================================================

TEACHER_PDF_DAY_ORDER = {

    "Monday": 1,

    "Tuesday": 2,

    "Wednesday": 3,

    "Thursday": 4,

    "Friday": 5,

    "Saturday": 6,

}


# ======================================================
# SAFE TEXT
# ======================================================

def _teacher_pdf_safe_text(
    value,
    fallback="Not Assigned",
):

    if value is None:

        return escape(
            fallback
        )


    text = str(
        value
    ).strip()


    if not text:

        return escape(
            fallback
        )


    return escape(
        text
    )


# ======================================================
# FORMAT HOURS
# ======================================================

def _teacher_pdf_hours(
    value,
):

    if value in (
        None,
        "",
    ):

        return "0"


    try:

        number = float(
            value
        )


        if number.is_integer():

            return str(
                int(number)
            )


        return (

            f"{number:.2f}"
            .rstrip("0")
            .rstrip(".")

        )


    except (
        TypeError,
        ValueError,
    ):

        return str(
            value
        )


# ======================================================
# CREATE SAFE PARAGRAPH
# ======================================================

def _teacher_pdf_paragraph(
    value,
    style,
    fallback="Not Assigned",
):

    return Paragraph(

        _teacher_pdf_safe_text(
            value,
            fallback,
        ),

        style,

    )


# ======================================================
# ALTERNATING TABLE ROWS
# ======================================================

def _teacher_pdf_add_alternating_rows(
    style_commands,
    row_count,
    start_row=1,
):

    for row_index in range(
        start_row,
        row_count,
    ):

        if row_index % 2 == 0:

            style_commands.append(

                (

                    "BACKGROUND",

                    (
                        0,
                        row_index,
                    ),

                    (
                        -1,
                        row_index,
                    ),

                    TEACHER_PDF_ALT_ROW,

                )

            )


# ======================================================
# ROOM TEXT
# ======================================================

def _teacher_pdf_room_text(
    entry,
):

    if not entry.room:

        return "Not Assigned"


    room_number = (

        entry.room.room_number

        if entry.room.room_number

        else "Not Assigned"

    )


    building = getattr(

        entry.room,

        "building",

        None,

    )


    building_name = (

        building.building_name

        if (
            building
            and
            building.building_name
        )

        else ""

    )


    building_number = (

        building.building_number

        if (
            building
            and
            building.building_number
        )

        else ""

    )


    if building_name:


        if building_number:


            return (

                f"{building_name} "
                f"({building_number}) "
                f"- Room {room_number}"

            )


        return (

            f"{building_name} "
            f"- Room {room_number}"

        )


    return (

        f"Room {room_number}"

    )


# ======================================================
# TEACHER ROLE
# ======================================================

def _teacher_pdf_role(
    entry,
    teacher,
):

    if (
        entry.teacher_id
        ==
        teacher.id
    ):

        return (
            "Main Teacher"
        )


    if (
        entry.assistant_teacher_id
        ==
        teacher.id
    ):

        return (
            "Assistant Teacher"
        )


    return "Teacher"


# ======================================================
# BUILD TEACHER ROUTINE DATA
# ======================================================

def _build_teacher_pdf_routine_data(
    teacher,
    department,
):

    # ==================================================
    # GET TEACHER TIMETABLE
    # ==================================================

    timetable_entries = list(

        TimeTable.objects

        .filter(

            Q(
                teacher=teacher
            )

            |

            Q(
                assistant_teacher=teacher
            ),

            is_lunch=False,

            section__program__department=(
                department
            ),

        )

        .select_related(

            "time_slot",

            "section",

            "section__program",

            "section__program__department",

            "subject",

            "teacher",

            "assistant_teacher",

            "room",

            "room__building",

        )

    )


    # ==================================================
    # SORT ENTRIES
    # ==================================================

    timetable_entries.sort(

        key=lambda entry: (

            TEACHER_PDF_DAY_ORDER.get(

                entry.time_slot.day,

                99,

            ),

            entry.time_slot.start_time,

            entry.time_slot.end_time,

        )

    )


    # ==================================================
    # ROUTINE DAYS
    # ==================================================

    routine_days = [

        "Monday",

        "Tuesday",

        "Wednesday",

        "Thursday",

        "Friday",

    ]


    has_saturday_class = any(

        entry.time_slot.day
        ==
        "Saturday"

        for entry
        in timetable_entries

    )


    if (

        (
            teacher.working_days
            or 5
        ) >= 6

        or

        has_saturday_class

    ):

        routine_days.append(
            "Saturday"
        )


    # ==================================================
    # GET CONFIGURED TIME SLOTS
    #
    # All time slots will remain in ONE routine table.
    # ==================================================

    configured_slots = list(

        TimeSlot.objects

        .filter(
            day__in=routine_days
        )

        .order_by(
            "start_time",
            "end_time",
        )

    )


    # ==================================================
    # UNIQUE TIME RANGES
    # ==================================================

    time_range_set = {

        (

            slot.start_time,

            slot.end_time,

        )

        for slot
        in configured_slots

    }


    # Make sure actual teacher timetable slots
    # are always included.

    for entry in timetable_entries:


        time_range_set.add(

            (

                entry.time_slot.start_time,

                entry.time_slot.end_time,

            )

        )


    time_ranges = sorted(

        time_range_set,

        key=lambda item: (

            item[0],

            item[1],

        ),

    )


    # ==================================================
    # ENTRY MAP
    # ==================================================

    entry_map = {}


    for entry in timetable_entries:


        entry_key = (

            entry.time_slot.day,

            entry.time_slot.start_time,

            entry.time_slot.end_time,

        )


        entry_map.setdefault(

            entry_key,

            [],

        ).append(
            entry
        )


    return {

        "timetable_entries":
            timetable_entries,

        "routine_days":
            routine_days,

        "time_ranges":
            time_ranges,

        "entry_map":
            entry_map,

    }


# ======================================================
# SECTION HEADING BAR
# ======================================================

def _teacher_pdf_section_bar(
    title,
    content_width,
    style,
):

    table = Table(

        [

            [

                Paragraph(

                    escape(
                        title
                    ),

                    style,

                )

            ]

        ],

        colWidths=[
            content_width
        ],

    )


    table.setStyle(

        TableStyle(

            [

                (
                    "BACKGROUND",

                    (0, 0),

                    (-1, -1),

                    TEACHER_PDF_LIGHT_TEAL,
                ),

                (
                    "BOX",

                    (0, 0),

                    (-1, -1),

                    0.6,

                    TEACHER_PDF_BORDER,
                ),

                (
                    "LINEBEFORE",

                    (0, 0),

                    (0, -1),

                    4,

                    TEACHER_PDF_TEAL,
                ),

                (
                    "LEFTPADDING",

                    (0, 0),

                    (-1, -1),

                    10,
                ),

                (
                    "RIGHTPADDING",

                    (0, 0),

                    (-1, -1),

                    8,
                ),

                (
                    "TOPPADDING",

                    (0, 0),

                    (-1, -1),

                    7,
                ),

                (
                    "BOTTOMPADDING",

                    (0, 0),

                    (-1, -1),

                    7,
                ),

            ]

        )

    )


    return table


# ======================================================
# ROUTINE CELL
# ======================================================

def _teacher_pdf_routine_cell(
    entries,
    teacher,
    cell_style,
    empty_style,
):

    # ==================================================
    # EMPTY SLOT
    # ==================================================

    if not entries:

        return Paragraph(

            "—",

            empty_style,

        )


    blocks = []


    # ==================================================
    # ONE OR MORE CLASSES IN SAME SLOT
    # ==================================================

    for entry in entries:


        section = (
            entry.section
        )


        program = (

            section.program

            if section

            else None

        )


        subject = (
            entry.subject
        )


        subject_code = (

            subject.subject_code

            if (
                subject
                and
                subject.subject_code
            )

            else ""

        )


        subject_name = (

            subject.subject_name

            if (
                subject
                and
                subject.subject_name
            )

            else "Subject Not Assigned"

        )


        program_name = (

            program.name

            if (
                program
                and
                program.name
            )

            else "Program Not Assigned"

        )


        semester = (

            section.semester

            if section

            else ""

        )


        section_name = (

            section.section_name

            if (
                section
                and
                section.section_name
            )

            else ""

        )


        room_text = (
            _teacher_pdf_room_text(
                entry
            )
        )


        role_text = (
            _teacher_pdf_role(
                entry,
                teacher,
            )
        )


        # ==============================================
        # SUBJECT CODE
        # ==============================================

        first_line = ""


        if subject_code:


            first_line = (

                f"<b>"

                f"{escape(str(subject_code))}"

                f"</b>"

                f"<br/>"

            )


        # ==============================================
        # PROGRAM / SEMESTER / SECTION
        # ==============================================

        academic_text = (

            escape(
                str(program_name)
            )

        )


        if semester not in (
            None,
            "",
        ):


            academic_text += (

                f" · Sem "

                f"{escape(str(semester))}"

            )


        if section_name:


            academic_text += (

                f" · Sec "

                f"{escape(str(section_name))}"

            )


        # ==============================================
        # FINAL CELL BLOCK
        # ==============================================

        blocks.append(

            (

                f"{first_line}"

                f"<b>"

                f"{escape(str(subject_name))}"

                f"</b>"

                f"<br/>"

                f"<font color='#627D98'>"

                f"{academic_text}"

                f"</font>"

                f"<br/>"

                f"<font color='#3E7C78'>"

                f"{escape(room_text)}"

                f"</font>"

                f"<br/>"

                f"<font color='#526D82'>"

                f"{escape(role_text)}"

                f"</font>"

            )

        )


    return Paragraph(

        "<br/><br/>".join(
            blocks
        ),

        cell_style,

    )


# ======================================================
# HOD TEACHER REPORT PDF
# ======================================================

@login_required(
    login_url="/account/"
)
def hod_teacher_report_pdf(
    request,
    teacher_id,
):

    # ==================================================
    # HOD ACCESS ONLY
    # ==================================================

    if (
        request.user.role
        !=
        "hod"
    ):

        return redirect(
            "hod_login"
        )


    # ==================================================
    # GET TEACHER
    # ==================================================

    teacher = get_object_or_404(

        Teacher.objects

        .select_related(

            "user",

            "department",

        )

        .prefetch_related(

            "subjects",

            "subjects__program",

            "subjects__program__department",

        ),

        id=teacher_id,

        department=(
            request.user.department
        ),

    )


    # ==================================================
    # EXISTING PROFILE DATA FUNCTION
    # ==================================================

    data = (

        _build_teacher_profile_data(
            teacher
        )

    )


    # ==================================================
    # ROUTINE DATA
    # ==================================================

    routine_data = (

        _build_teacher_pdf_routine_data(

            teacher,

            request.user.department,

        )

    )


    timetable_entries = (

        routine_data[
            "timetable_entries"
        ]

    )


    routine_days = (

        routine_data[
            "routine_days"
        ]

    )


    time_ranges = (

        routine_data[
            "time_ranges"
        ]

    )


    entry_map = (

        routine_data[
            "entry_map"
        ]

    )


    # ==================================================
    # PDF RESPONSE
    # ==================================================

    response = HttpResponse(

        content_type=(
            "application/pdf"
        )

    )


    raw_filename = (

        teacher.name

        or

        f"Teacher_{teacher.id}"

    )


    safe_teacher_name = "".join(

        character

        if (

            character.isalnum()

            or

            character in (
                "-",
                "_",
            )

        )

        else "_"

        for character
        in raw_filename

    ).strip("_")


    if not safe_teacher_name:


        safe_teacher_name = (

            f"Teacher_{teacher.id}"

        )


    response[
        "Content-Disposition"
    ] = (

        f'attachment; filename="'

        f'{safe_teacher_name}'

        f'_Teacher_Report.pdf"'

    )


    # ==================================================
    # BUFFER
    # ==================================================

    buffer = BytesIO()


    # ==================================================
    # PAGE SIZE
    #
    # One continuous routine:
    #
    # <= 8 slots -> Landscape A4
    # > 8 slots  -> Landscape A3
    #
    # This prevents 2 PM / 3 PM routine splitting.
    # ==================================================

    if len(
        time_ranges
    ) > 8:


        page_size = landscape(
            A3
        )


    else:


        page_size = landscape(
            A4
        )


    page_width = (
        page_size[0]
    )


    page_height = (
        page_size[1]
    )


    # ==================================================
    # MARGINS
    # ==================================================

    left_margin = (
        12 * mm
    )


    right_margin = (
        12 * mm
    )


    top_margin = (
        18 * mm
    )


    bottom_margin = (
        16 * mm
    )


    content_width = (

        page_width

        -

        left_margin

        -

        right_margin

    )


    # ==================================================
    # DOCUMENT
    # ==================================================

    document = SimpleDocTemplate(

        buffer,

        pagesize=page_size,

        leftMargin=(
            left_margin
        ),

        rightMargin=(
            right_margin
        ),

        topMargin=(
            top_margin
        ),

        bottomMargin=(
            bottom_margin
        ),

        title=(

            f"Teacher Report - "
            f"{teacher.name}"

        ),

        author=(

            "Automatic Timetable Scheduler"

        ),

        subject=(

            "Teacher profile, workload, "
            "assignment and routine report"

        ),

        allowSplitting=0,

    )


    # ==================================================
    # BASE STYLES
    # ==================================================

    styles = (
        getSampleStyleSheet()
    )


    title_style = ParagraphStyle(

        "TeacherPDFTitle",

        parent=styles[
            "Title"
        ],

        fontName=(
            "Helvetica-Bold"
        ),

        fontSize=19,

        leading=23,

        textColor=(
            colors.white
        ),

        alignment=(
            TA_CENTER
        ),

        spaceAfter=0,

    )


    subtitle_style = ParagraphStyle(

        "TeacherPDFSubtitle",

        parent=styles[
            "BodyText"
        ],

        fontName=(
            "Helvetica"
        ),

        fontSize=9.5,

        leading=12,

        textColor=(

            colors.HexColor(
                "#D9EAF0"
            )

        ),

        alignment=(
            TA_CENTER
        ),

    )


    section_heading_style = ParagraphStyle(

        "TeacherPDFSectionHeading",

        parent=styles[
            "Heading2"
        ],

        fontName=(
            "Helvetica-Bold"
        ),

        fontSize=11.5,

        leading=14,

        textColor=(
            TEACHER_PDF_NAVY
        ),

        alignment=(
            TA_LEFT
        ),

    )


    table_header_style = ParagraphStyle(

        "TeacherPDFTableHeader",

        parent=styles[
            "BodyText"
        ],

        fontName=(
            "Helvetica-Bold"
        ),

        fontSize=7.5,

        leading=9,

        textColor=(
            colors.white
        ),

        alignment=(
            TA_CENTER
        ),

    )


    body_style = ParagraphStyle(

        "TeacherPDFBody",

        parent=styles[
            "BodyText"
        ],

        fontName=(
            "Helvetica"
        ),

        fontSize=8,

        leading=10.5,

        textColor=(
            TEACHER_PDF_TEXT
        ),

        alignment=(
            TA_LEFT
        ),

    )


    body_center_style = ParagraphStyle(

        "TeacherPDFBodyCenter",

        parent=body_style,

        alignment=(
            TA_CENTER
        ),

    )


    label_style = ParagraphStyle(

        "TeacherPDFLabel",

        parent=body_style,

        fontName=(
            "Helvetica-Bold"
        ),

        textColor=(
            TEACHER_PDF_NAVY
        ),

    )


    small_style = ParagraphStyle(

        "TeacherPDFSmall",

        parent=body_style,

        fontSize=7.2,

        leading=9.2,

    )


    small_center_style = ParagraphStyle(

        "TeacherPDFSmallCenter",

        parent=small_style,

        alignment=(
            TA_CENTER
        ),

    )


    summary_label_style = ParagraphStyle(

        "TeacherPDFSummaryLabel",

        parent=body_style,

        fontName=(
            "Helvetica-Bold"
        ),

        fontSize=7.5,

        leading=9,

        textColor=(
            TEACHER_PDF_MUTED
        ),

        alignment=(
            TA_CENTER
        ),

    )


    summary_value_style = ParagraphStyle(

        "TeacherPDFSummaryValue",

        parent=body_style,

        fontName=(
            "Helvetica-Bold"
        ),

        fontSize=13,

        leading=16,

        textColor=(
            TEACHER_PDF_NAVY
        ),

        alignment=(
            TA_CENTER
        ),

    )


    # ==================================================
    # DYNAMIC ROUTINE FONT
    #
    # More columns -> smaller font
    # But all remain in ONE table.
    # ==================================================

    total_routine_slots = len(
        time_ranges
    )


    if total_routine_slots <= 6:


        routine_header_font_size = (
            6.8
        )


        routine_cell_font_size = (
            6.3
        )


        routine_cell_leading = (
            7.8
        )


    elif total_routine_slots <= 8:


        routine_header_font_size = (
            6.2
        )


        routine_cell_font_size = (
            5.6
        )


        routine_cell_leading = (
            7
        )


    elif total_routine_slots <= 10:


        routine_header_font_size = (
            5.8
        )


        routine_cell_font_size = (
            5.1
        )


        routine_cell_leading = (
            6.4
        )


    else:


        routine_header_font_size = (
            5.2
        )


        routine_cell_font_size = (
            4.6
        )


        routine_cell_leading = (
            5.8
        )


    routine_header_style = ParagraphStyle(

        "TeacherPDFRoutineHeader",

        parent=(
            table_header_style
        ),

        fontSize=(
            routine_header_font_size
        ),

        leading=(

            routine_header_font_size

            +

            1.2

        ),

    )


    routine_cell_style = ParagraphStyle(

        "TeacherPDFRoutineCell",

        parent=body_style,

        fontSize=(
            routine_cell_font_size
        ),

        leading=(
            routine_cell_leading
        ),

        alignment=(
            TA_CENTER
        ),

    )


    routine_empty_style = ParagraphStyle(

        "TeacherPDFRoutineEmpty",

        parent=(
            routine_cell_style
        ),

        textColor=(
            TEACHER_PDF_MUTED
        ),

    )


    empty_message_style = ParagraphStyle(

        "TeacherPDFEmptyMessage",

        parent=body_style,

        fontSize=8.5,

        leading=11,

        textColor=(
            TEACHER_PDF_MUTED
        ),

        alignment=(
            TA_CENTER
        ),

    )


    # ==================================================
    # GENERATED DATE
    # ==================================================

    generated_at = (

        timezone.localtime()

        .strftime(
            "%d %B %Y, %I:%M %p"
        )

    )


    department_name = (

        teacher.department.name

        if teacher.department

        else "Department Not Assigned"

    )


    story = []


    # ==================================================
    # TITLE BANNER
    # ==================================================

    title_banner = Table(

        [

            [

                Paragraph(

                    (
                        "Teacher Profile "
                        "and Workload Report"
                    ),

                    title_style,

                )

            ],

            [

                Paragraph(

                    (

                        f"{escape(department_name)}"

                        f"<br/>"

                        f"Generated on "

                        f"{escape(generated_at)}"

                    ),

                    subtitle_style,

                )

            ],

        ],

        colWidths=[
            content_width
        ],

    )


    title_banner.setStyle(

        TableStyle(

            [

                (
                    "BACKGROUND",

                    (0, 0),

                    (-1, -1),

                    TEACHER_PDF_NAVY,
                ),

                (
                    "TOPPADDING",

                    (0, 0),

                    (-1, 0),

                    11,
                ),

                (
                    "BOTTOMPADDING",

                    (0, 0),

                    (-1, 0),

                    3,
                ),

                (
                    "TOPPADDING",

                    (0, 1),

                    (-1, 1),

                    2,
                ),

                (
                    "BOTTOMPADDING",

                    (0, 1),

                    (-1, 1),

                    10,
                ),

                (
                    "LEFTPADDING",

                    (0, 0),

                    (-1, -1),

                    10,
                ),

                (
                    "RIGHTPADDING",

                    (0, 0),

                    (-1, -1),

                    10,
                ),

                (
                    "BOX",

                    (0, 0),

                    (-1, -1),

                    0.7,

                    TEACHER_PDF_NAVY,
                ),

            ]

        )

    )


    story.append(
        title_banner
    )


    story.append(

        Spacer(
            1,
            9,
        )

    )


    # ==================================================
    # TEACHER INFORMATION
    # ==================================================

    story.append(

        _teacher_pdf_section_bar(

            "Teacher Information",

            content_width,

            section_heading_style,

        )

    )


    story.append(

        Spacer(
            1,
            5,
        )

    )


    user = (
        teacher.user
    )


    personal_rows = [

        [

            Paragraph(
                "Teacher Name",
                label_style,
            ),

            _teacher_pdf_paragraph(
                teacher.name,
                body_style,
            ),

            Paragraph(
                "Username",
                label_style,
            ),

            _teacher_pdf_paragraph(

                user.username

                if user

                else None,

                body_style,

            ),

        ],

        [

            Paragraph(
                "Email",
                label_style,
            ),

            _teacher_pdf_paragraph(

                user.email

                if user

                else None,

                body_style,

                "Not Provided",

            ),

            Paragraph(
                "Department",
                label_style,
            ),

            _teacher_pdf_paragraph(

                department_name,

                body_style,

            ),

        ],

        [

            Paragraph(

                "Maximum Hours / Day",

                label_style,

            ),

            _teacher_pdf_paragraph(

                teacher.max_hours_per_day,

                body_style,

                "0",

            ),

            Paragraph(

                "Working Days",

                label_style,

            ),

            _teacher_pdf_paragraph(

                teacher.working_days,

                body_style,

                "0",

            ),

        ],

    ]


    personal_table = Table(

        personal_rows,

        colWidths=[

            36 * mm,

            94 * mm,

            36 * mm,

            content_width

            -

            36 * mm

            -

            94 * mm

            -

            36 * mm,

        ],

    )


    personal_table.setStyle(

        TableStyle(

            [

                (
                    "BACKGROUND",

                    (0, 0),

                    (0, -1),

                    TEACHER_PDF_LIGHT_BLUE,
                ),

                (
                    "BACKGROUND",

                    (2, 0),

                    (2, -1),

                    TEACHER_PDF_LIGHT_BLUE,
                ),

                (
                    "GRID",

                    (0, 0),

                    (-1, -1),

                    0.45,

                    TEACHER_PDF_BORDER,
                ),

                (
                    "VALIGN",

                    (0, 0),

                    (-1, -1),

                    "MIDDLE",
                ),

                (
                    "LEFTPADDING",

                    (0, 0),

                    (-1, -1),

                    7,
                ),

                (
                    "RIGHTPADDING",

                    (0, 0),

                    (-1, -1),

                    7,
                ),

                (
                    "TOPPADDING",

                    (0, 0),

                    (-1, -1),

                    6,
                ),

                (
                    "BOTTOMPADDING",

                    (0, 0),

                    (-1, -1),

                    6,
                ),

            ]

        )

    )


    story.append(
        personal_table
    )


    story.append(

        Spacer(
            1,
            8,
        )

    )


    # ==================================================
    # WEEKLY WORKLOAD SUMMARY
    # ==================================================

    story.append(

        _teacher_pdf_section_bar(

            "Weekly Workload Summary",

            content_width,

            section_heading_style,

        )

    )


    story.append(

        Spacer(
            1,
            5,
        )

    )


    weekly_capacity = (

        _teacher_pdf_hours(

            data.get(
                "weekly_capacity",
                0,
            )

        )

    )


    allocated_hours = (

        _teacher_pdf_hours(

            data.get(
                "allocated_hours",
                0,
            )

        )

    )


    scheduled_hours = (

        _teacher_pdf_hours(

            data.get(

                "scheduled_hours_text",

                data.get(
                    "scheduled_hours",
                    0,
                ),

            )

        )

    )


    remaining_hours = (

        _teacher_pdf_hours(

            data.get(
                "remaining_hours",
                0,
            )

        )

    )


    summary_rows = [

        [

            Paragraph(

                "WEEKLY CAPACITY",

                summary_label_style,

            ),

            Paragraph(

                "ALLOCATED HOURS",

                summary_label_style,

            ),

            Paragraph(

                "SCHEDULED HOURS",

                summary_label_style,

            ),

            Paragraph(

                "REMAINING CAPACITY",

                summary_label_style,

            ),

        ],

        [

            Paragraph(

                f"{weekly_capacity} hrs",

                summary_value_style,

            ),

            Paragraph(

                f"{allocated_hours} hrs",

                summary_value_style,

            ),

            Paragraph(

                f"{scheduled_hours} hrs",

                summary_value_style,

            ),

            Paragraph(

                f"{remaining_hours} hrs",

                summary_value_style,

            ),

        ],

    ]


    summary_table = Table(

        summary_rows,

        colWidths=[

            content_width / 4

        ] * 4,

    )


    summary_table.setStyle(

        TableStyle(

            [

                (
                    "BACKGROUND",

                    (0, 0),

                    (-1, 0),

                    TEACHER_PDF_LIGHT_BLUE,
                ),

                (
                    "BACKGROUND",

                    (0, 1),

                    (0, 1),

                    colors.white,
                ),

                (
                    "BACKGROUND",

                    (1, 1),

                    (1, 1),

                    TEACHER_PDF_LIGHT_AMBER,
                ),

                (
                    "BACKGROUND",

                    (2, 1),

                    (2, 1),

                    TEACHER_PDF_LIGHT_TEAL,
                ),

                (
                    "BACKGROUND",

                    (3, 1),

                    (3, 1),

                    TEACHER_PDF_LIGHT_GREEN,
                ),

                (
                    "GRID",

                    (0, 0),

                    (-1, -1),

                    0.5,

                    TEACHER_PDF_BORDER,
                ),

                (
                    "VALIGN",

                    (0, 0),

                    (-1, -1),

                    "MIDDLE",
                ),

                (
                    "TOPPADDING",

                    (0, 0),

                    (-1, 0),

                    5,
                ),

                (
                    "BOTTOMPADDING",

                    (0, 0),

                    (-1, 0),

                    4,
                ),

                (
                    "TOPPADDING",

                    (0, 1),

                    (-1, 1),

                    7,
                ),

                (
                    "BOTTOMPADDING",

                    (0, 1),

                    (-1, 1),

                    8,
                ),

            ]

        )

    )


    story.append(
        summary_table
    )


    # ==================================================
    # OVERLOAD WARNING
    # ==================================================

    if data.get(
        "overload_hours",
        0,
    ):


        story.append(

            Spacer(
                1,
                5,
            )

        )


        story.append(

            Paragraph(

                (

                    "<b>Workload warning:</b> "

                    f"This teacher is overloaded by "

                    f"{escape(_teacher_pdf_hours(data['overload_hours']))} "

                    f"hour(s) per week."

                ),

                ParagraphStyle(

                    "TeacherPDFOverloadWarning",

                    parent=body_style,

                    textColor=(

                        colors.HexColor(
                            "#8A5A00"
                        )

                    ),

                    backColor=(
                        TEACHER_PDF_LIGHT_AMBER
                    ),

                    borderColor=(

                        colors.HexColor(
                            "#E7C46A"
                        )

                    ),

                    borderWidth=0.5,

                    borderPadding=6,

                ),

            )

        )


    story.append(

        Spacer(
            1,
            9,
        )

    )


    # ==================================================
    # ELIGIBLE SUBJECTS
    # ==================================================

    story.append(

        _teacher_pdf_section_bar(

            "Eligible Teaching Subjects",

            content_width,

            section_heading_style,

        )

    )


    story.append(

        Spacer(
            1,
            5,
        )

    )


    eligible_subjects = list(

        data.get(
            "eligible_subjects",
            [],
        )

    )


    eligible_rows = [

        [

            Paragraph(
                "Program",
                table_header_style,
            ),

            Paragraph(
                "Semester",
                table_header_style,
            ),

            Paragraph(
                "Subject Code",
                table_header_style,
            ),

            Paragraph(
                "Subject Name",
                table_header_style,
            ),

            Paragraph(
                "Type",
                table_header_style,
            ),

        ]

    ]


    for subject in eligible_subjects:


        program = getattr(

            subject,

            "program",

            None,

        )


        subject_type_method = getattr(

            subject,

            "get_subject_type_display",

            None,

        )


        subject_type = (

            subject_type_method()

            if callable(
                subject_type_method
            )

            else getattr(

                subject,

                "subject_type",

                "Not Assigned",

            )

        )


        eligible_rows.append(

            [

                _teacher_pdf_paragraph(

                    program.name

                    if program

                    else None,

                    small_style,

                ),

                _teacher_pdf_paragraph(

                    getattr(
                        subject,
                        "semester",
                        None,
                    ),

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    getattr(
                        subject,
                        "subject_code",
                        None,
                    ),

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    getattr(
                        subject,
                        "subject_name",
                        None,
                    ),

                    small_style,

                ),

                _teacher_pdf_paragraph(

                    subject_type,

                    small_center_style,

                ),

            ]

        )


    if not eligible_subjects:


        eligible_rows.append(

            [

                Paragraph(

                    (

                        "No eligible teaching subjects "
                        "have been selected."

                    ),

                    empty_message_style,

                ),

                "",

                "",

                "",

                "",

            ]

        )


    eligible_table = LongTable(

        eligible_rows,

        colWidths=[

            50 * mm,

            20 * mm,

            30 * mm,

            128 * mm,

            content_width

            -

            50 * mm

            -

            20 * mm

            -

            30 * mm

            -

            128 * mm,

        ],

        repeatRows=1,

        splitByRow=1,

    )


    eligible_commands = [

        (
            "BACKGROUND",

            (0, 0),

            (-1, 0),

            TEACHER_PDF_NAVY,
        ),

        (
            "TEXTCOLOR",

            (0, 0),

            (-1, 0),

            colors.white,
        ),

        (
            "GRID",

            (0, 0),

            (-1, -1),

            0.4,

            TEACHER_PDF_BORDER,
        ),

        (
            "VALIGN",

            (0, 0),

            (-1, -1),

            "TOP",
        ),

        (
            "LEFTPADDING",

            (0, 0),

            (-1, -1),

            6,
        ),

        (
            "RIGHTPADDING",

            (0, 0),

            (-1, -1),

            6,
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


    if not eligible_subjects:


        eligible_commands.append(

            (
                "SPAN",

                (0, 1),

                (-1, 1),

            )

        )


    _teacher_pdf_add_alternating_rows(

        eligible_commands,

        len(
            eligible_rows
        ),

    )


    eligible_table.setStyle(

        TableStyle(
            eligible_commands
        )

    )


    story.append(
        eligible_table
    )


    story.append(

        Spacer(
            1,
            10,
        )

    )


    # ==================================================
    # ACTUAL ASSIGNED CLASSES
    # ==================================================

    story.append(

        _teacher_pdf_section_bar(

            "Actual Assigned Classes",

            content_width,

            section_heading_style,

        )

    )


    story.append(

        Spacer(
            1,
            5,
        )

    )


    assignment_rows = list(

        data.get(
            "assignment_rows",
            [],
        )

    )


    assignment_table_rows = [

        [

            Paragraph(
                "Program",
                table_header_style,
            ),

            Paragraph(
                "Year",
                table_header_style,
            ),

            Paragraph(
                "Semester",
                table_header_style,
            ),

            Paragraph(
                "Section",
                table_header_style,
            ),

            Paragraph(
                "Subject",
                table_header_style,
            ),

            Paragraph(
                "Role",
                table_header_style,
            ),

            Paragraph(
                "Weekly Hours",
                table_header_style,
            ),

        ]

    ]


    for assignment_row in assignment_rows:


        assignment = (

            assignment_row.get(
                "assignment"
            )

        )


        if not assignment:

            continue


        section = getattr(

            assignment,

            "section",

            None,

        )


        program = (

            section.program

            if section

            else None

        )


        subject = getattr(

            assignment,

            "subject",

            None,

        )


        subject_text = (

            subject.subject_name

            if subject

            else "Not Assigned"

        )


        if (
            subject
            and
            subject.subject_code
        ):


            subject_text = (

                f"{subject.subject_name} "

                f"({subject.subject_code})"

            )


        assignment_table_rows.append(

            [

                _teacher_pdf_paragraph(

                    program.name

                    if program

                    else None,

                    small_style,

                ),

                _teacher_pdf_paragraph(

                    section.year

                    if section

                    else None,

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    section.semester

                    if section

                    else None,

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    section.section_name

                    if section

                    else None,

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    subject_text,

                    small_style,

                ),

                _teacher_pdf_paragraph(

                    assignment_row.get(

                        "role",

                        "Teacher",

                    ),

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    _teacher_pdf_hours(

                        assignment_row.get(

                            "weekly_hours",

                            0,

                        )

                    ),

                    small_center_style,

                    "0",

                ),

            ]

        )


    if len(
        assignment_table_rows
    ) == 1:


        assignment_table_rows.append(

            [

                Paragraph(

                    (

                        "No classes are currently "
                        "assigned to this teacher."

                    ),

                    empty_message_style,

                ),

                "",

                "",

                "",

                "",

                "",

                "",

            ]

        )


    assignment_table = LongTable(

        assignment_table_rows,

        colWidths=[

            48 * mm,

            15 * mm,

            19 * mm,

            18 * mm,

            105 * mm,

            39 * mm,

            content_width

            -

            48 * mm

            -

            15 * mm

            -

            19 * mm

            -

            18 * mm

            -

            105 * mm

            -

            39 * mm,

        ],

        repeatRows=1,

        splitByRow=1,

    )


    assignment_commands = [

        (
            "BACKGROUND",

            (0, 0),

            (-1, 0),

            TEACHER_PDF_NAVY,
        ),

        (
            "TEXTCOLOR",

            (0, 0),

            (-1, 0),

            colors.white,
        ),

        (
            "GRID",

            (0, 0),

            (-1, -1),

            0.4,

            TEACHER_PDF_BORDER,
        ),

        (
            "VALIGN",

            (0, 0),

            (-1, -1),

            "TOP",
        ),

        (
            "LEFTPADDING",

            (0, 0),

            (-1, -1),

            6,
        ),

        (
            "RIGHTPADDING",

            (0, 0),

            (-1, -1),

            6,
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


    if (

        len(
            assignment_table_rows
        ) == 2

        and

        not assignment_rows

    ):


        assignment_commands.append(

            (
                "SPAN",

                (0, 1),

                (-1, 1),

            )

        )


    _teacher_pdf_add_alternating_rows(

        assignment_commands,

        len(
            assignment_table_rows
        ),

    )


    assignment_table.setStyle(

        TableStyle(
            assignment_commands
        )

    )


    story.append(
        assignment_table
    )


    story.append(

        Spacer(
            1,
            10,
        )

    )


    # ==================================================
    # WORKLOAD BREAKDOWN
    # ==================================================

    story.append(

        _teacher_pdf_section_bar(

            "Workload Breakdown",

            content_width,

            section_heading_style,

        )

    )


    story.append(

        Spacer(
            1,
            5,
        )

    )


    workload_rows = list(

        data.get(
            "workload_rows",
            [],
        )

    )


    workload_table_rows = [

        [

            Paragraph(
                "Program",
                table_header_style,
            ),

            Paragraph(
                "Semester",
                table_header_style,
            ),

            Paragraph(
                "Subject",
                table_header_style,
            ),

            Paragraph(
                "Role",
                table_header_style,
            ),

            Paragraph(
                "Sections",
                table_header_style,
            ),

            Paragraph(
                "Hours",
                table_header_style,
            ),

        ]

    ]


    for workload_row in workload_rows:


        program = (
            workload_row.get(
                "program"
            )
        )


        subject = (
            workload_row.get(
                "subject"
            )
        )


        subject_text = (

            subject.subject_name

            if subject

            else "Not Assigned"

        )


        if (
            subject
            and
            subject.subject_code
        ):


            subject_text = (

                f"{subject.subject_name} "

                f"({subject.subject_code})"

            )


        workload_table_rows.append(

            [

                _teacher_pdf_paragraph(

                    program.name

                    if program

                    else None,

                    small_style,

                ),

                _teacher_pdf_paragraph(

                    workload_row.get(
                        "semester"
                    ),

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    subject_text,

                    small_style,

                ),

                _teacher_pdf_paragraph(

                    workload_row.get(

                        "role",

                        "Teacher",

                    ),

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    workload_row.get(

                        "section_names",

                        "",

                    ),

                    small_center_style,

                ),

                _teacher_pdf_paragraph(

                    _teacher_pdf_hours(

                        workload_row.get(

                            "hours",

                            0,

                        )

                    ),

                    small_center_style,

                    "0",

                ),

            ]

        )


    if len(
        workload_table_rows
    ) == 1:


        workload_table_rows.append(

            [

                Paragraph(

                    (

                        "No workload data is "
                        "currently available."

                    ),

                    empty_message_style,

                ),

                "",

                "",

                "",

                "",

                "",

            ]

        )


    workload_table = LongTable(

        workload_table_rows,

        colWidths=[

            50 * mm,

            20 * mm,

            98 * mm,

            38 * mm,

            42 * mm,

            content_width

            -

            50 * mm

            -

            20 * mm

            -

            98 * mm

            -

            38 * mm

            -

            42 * mm,

        ],

        repeatRows=1,

        splitByRow=1,

    )


    workload_commands = [

        (
            "BACKGROUND",

            (0, 0),

            (-1, 0),

            TEACHER_PDF_NAVY,
        ),

        (
            "TEXTCOLOR",

            (0, 0),

            (-1, 0),

            colors.white,
        ),

        (
            "GRID",

            (0, 0),

            (-1, -1),

            0.4,

            TEACHER_PDF_BORDER,
        ),

        (
            "VALIGN",

            (0, 0),

            (-1, -1),

            "TOP",
        ),

        (
            "LEFTPADDING",

            (0, 0),

            (-1, -1),

            6,
        ),

        (
            "RIGHTPADDING",

            (0, 0),

            (-1, -1),

            6,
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


    if (

        len(
            workload_table_rows
        ) == 2

        and

        not workload_rows

    ):


        workload_commands.append(

            (
                "SPAN",

                (0, 1),

                (-1, 1),

            )

        )


    _teacher_pdf_add_alternating_rows(

        workload_commands,

        len(
            workload_table_rows
        ),

    )


    workload_table.setStyle(

        TableStyle(
            workload_commands
        )

    )


    story.append(
        workload_table
    )


    # ==================================================
    # WEEKLY TEACHER ROUTINE
    #
    # ONE CONTINUOUS TABLE
    #
    # NO TIME BLOCK 1
    # NO TIME BLOCK 2
    # ==================================================

    story.append(
        PageBreak()
    )


    story.append(

        _teacher_pdf_section_bar(

            "Weekly Teacher Routine",

            content_width,

            section_heading_style,

        )

    )


    story.append(

        Spacer(
            1,
            6,
        )

    )


    # ==================================================
    # NO ROUTINE
    # ==================================================

    if (

        not timetable_entries

        or

        not time_ranges

    ):


        no_routine_table = Table(

            [

                [

                    Paragraph(

                        (

                            "No generated timetable is "
                            "currently available for "
                            "this teacher."

                        ),

                        empty_message_style,

                    )

                ]

            ],

            colWidths=[
                content_width
            ],

        )


        no_routine_table.setStyle(

            TableStyle(

                [

                    (
                        "BACKGROUND",

                        (0, 0),

                        (-1, -1),

                        TEACHER_PDF_LIGHT_BLUE,
                    ),

                    (
                        "BOX",

                        (0, 0),

                        (-1, -1),

                        0.5,

                        TEACHER_PDF_BORDER,
                    ),

                    (
                        "TOPPADDING",

                        (0, 0),

                        (-1, -1),

                        16,
                    ),

                    (
                        "BOTTOMPADDING",

                        (0, 0),

                        (-1, -1),

                        16,
                    ),

                ]

            )

        )


        story.append(
            no_routine_table
        )


    # ==================================================
    # ROUTINE AVAILABLE
    # ==================================================

    else:


        # ==============================================
        # COLUMN WIDTH
        # ==============================================

        day_column_width = (
            18 * mm
        )


        time_column_width = (

            content_width

            -

            day_column_width

        ) / len(
            time_ranges
        )


        # ==============================================
        # HEADER
        # ==============================================

        routine_table_rows = [

            [

                Paragraph(

                    "Day",

                    routine_header_style,

                )

            ]

        ]


        # ==============================================
        # ALL TIMES IN ONE HEADER
        # ==============================================

        for (

            start_time,

            end_time,

        ) in time_ranges:


            routine_table_rows[
                0
            ].append(

                Paragraph(

                    (

                        f"<b>"

                        f"{start_time.strftime('%I:%M %p')}"

                        f"</b>"

                        f"<br/>"

                        f"-"

                        f"<br/>"

                        f"{end_time.strftime('%I:%M %p')}"

                    ),

                    routine_header_style,

                )

            )


        # ==============================================
        # DAYS
        # ==============================================

        for day in routine_days:


            row = [

                Paragraph(

                    f"<b>"

                    f"{escape(day)}"

                    f"</b>",

                    body_center_style,

                )

            ]


            # ==========================================
            # ALL TIME SLOTS
            # ==========================================

            for (

                start_time,

                end_time,

            ) in time_ranges:


                slot_entries = (

                    entry_map.get(

                        (

                            day,

                            start_time,

                            end_time,

                        ),

                        [],

                    )

                )


                row.append(

                    _teacher_pdf_routine_cell(

                        slot_entries,

                        teacher,

                        routine_cell_style,

                        routine_empty_style,

                    )

                )


            routine_table_rows.append(
                row
            )


        # ==============================================
        # CREATE TABLE
        # ==============================================

        routine_table = Table(

            routine_table_rows,

            colWidths=(

                [

                    day_column_width

                ]

                +

                [

                    time_column_width

                ] * len(
                    time_ranges
                )

            ),

            repeatRows=1,

            hAlign="CENTER",

        )


        # ==============================================
        # BASE ROUTINE STYLE
        # ==============================================

        routine_commands = [

            # Header

            (
                "BACKGROUND",

                (0, 0),

                (-1, 0),

                TEACHER_PDF_NAVY,
            ),

            (
                "TEXTCOLOR",

                (0, 0),

                (-1, 0),

                colors.white,
            ),


            # Day column

            (
                "BACKGROUND",

                (0, 1),

                (0, -1),

                TEACHER_PDF_LIGHT_TEAL,
            ),


            # Default cells white

            (
                "BACKGROUND",

                (1, 1),

                (-1, -1),

                colors.white,
            ),


            # Grid

            (
                "GRID",

                (0, 0),

                (-1, -1),

                0.45,

                TEACHER_PDF_BORDER,
            ),


            # Alignment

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


            # Padding

            (
                "LEFTPADDING",

                (0, 0),

                (-1, -1),

                2.5,
            ),

            (
                "RIGHTPADDING",

                (0, 0),

                (-1, -1),

                2.5,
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


        # ==============================================
        # SUBJECT COLOR MAP
        # ==============================================

        routine_subject_colors = {}


        routine_color_index = 0


        # ==============================================
        # APPLY SOFT SUBJECT COLORS
        # ==============================================

        for row_index, day in enumerate(

            routine_days,

            start=1,

        ):


            for column_index, (

                start_time,

                end_time,

            ) in enumerate(

                time_ranges,

                start=1,

            ):


                slot_entries = (

                    entry_map.get(

                        (

                            day,

                            start_time,

                            end_time,

                        ),

                        [],

                    )

                )


                # ======================================
                # EMPTY SLOT -> WHITE
                # ======================================

                if not slot_entries:


                    routine_commands.append(

                        (

                            "BACKGROUND",

                            (
                                column_index,
                                row_index,
                            ),

                            (
                                column_index,
                                row_index,
                            ),

                            colors.white,

                        )

                    )


                    continue


                # ======================================
                # FIND SUBJECT
                # ======================================

                subject = None


                for timetable_entry in slot_entries:


                    if timetable_entry.subject:


                        subject = (

                            timetable_entry.subject

                        )


                        break


                # ======================================
                # NO SUBJECT -> WHITE
                # ======================================

                if not subject:


                    routine_commands.append(

                        (

                            "BACKGROUND",

                            (
                                column_index,
                                row_index,
                            ),

                            (
                                column_index,
                                row_index,
                            ),

                            colors.white,

                        )

                    )


                    continue


                # ======================================
                # SUBJECT COLOR
                # ======================================

                subject_key = (
                    subject.id
                )


                if (

                    subject_key

                    not in

                    routine_subject_colors

                ):


                    routine_subject_colors[
                        subject_key
                    ] = (

                        TEACHER_ROUTINE_SUBJECT_COLORS[

                            routine_color_index

                            %

                            len(

                                TEACHER_ROUTINE_SUBJECT_COLORS

                            )

                        ]

                    )


                    routine_color_index += 1


                routine_commands.append(

                    (

                        "BACKGROUND",

                        (
                            column_index,
                            row_index,
                        ),

                        (
                            column_index,
                            row_index,
                        ),

                        routine_subject_colors[
                            subject_key
                        ],

                    )

                )


        # ==============================================
        # APPLY ROUTINE STYLE
        # ==============================================

        routine_table.setStyle(

            TableStyle(
                routine_commands
            )

        )


        # ==============================================
        # ADD ONE COMPLETE ROUTINE
        # ==============================================

        story.append(
            routine_table
        )


    # ==================================================
    # PAGE HEADER / FOOTER
    # ==================================================

    def draw_teacher_pdf_page(
        canvas,
        doc,
    ):


        canvas.saveState()


        # ==============================================
        # PAGE BACKGROUND
        # ==============================================

        canvas.setFillColor(
            TEACHER_PDF_PAGE
        )


        canvas.rect(

            0,

            0,

            page_width,

            page_height,

            fill=1,

            stroke=0,

        )


        # ==============================================
        # TOP LINE
        # ==============================================

        canvas.setStrokeColor(
            TEACHER_PDF_BORDER
        )


        canvas.setLineWidth(
            0.5
        )


        canvas.line(

            left_margin,

            page_height
            -
            10 * mm,

            page_width
            -
            right_margin,

            page_height
            -
            10 * mm,

        )


        # ==============================================
        # TOP HEADER
        # ==============================================

        canvas.setFillColor(
            TEACHER_PDF_MUTED
        )


        canvas.setFont(

            "Helvetica-Bold",

            7,

        )


        canvas.drawString(

            left_margin,

            page_height
            -
            7.5 * mm,

            (
                "AUTOMATIC TIMETABLE "
                "SCHEDULER"
            ),

        )


        canvas.setFont(

            "Helvetica",

            7,

        )


        canvas.drawRightString(

            page_width
            -
            right_margin,

            page_height
            -
            7.5 * mm,

            (

                f"{teacher.name} "

                f"· "

                f"{department_name}"

            ),

        )


        # ==============================================
        # FOOTER LINE
        # ==============================================

        canvas.line(

            left_margin,

            11 * mm,

            page_width
            -
            right_margin,

            11 * mm,

        )


        # ==============================================
        # FOOTER
        # ==============================================

        canvas.drawString(

            left_margin,

            7.5 * mm,

            (

                f"Generated: "

                f"{generated_at}"

            ),

        )


        canvas.drawRightString(

            page_width
            -
            right_margin,

            7.5 * mm,

            f"Page {doc.page}",

        )


        canvas.restoreState()


    # ==================================================
    # BUILD PDF
    # ==================================================

    document.build(

        story,

        onFirstPage=(
            draw_teacher_pdf_page
        ),

        onLaterPages=(
            draw_teacher_pdf_page
        ),

    )


    # ==================================================
    # WRITE RESPONSE
    # ==================================================

    response.write(

        buffer.getvalue()

    )


    buffer.close()


    return response


@login_required(login_url="/account/")
def generate_timetable_view(request):

    # ==================================================
    # ONLY HOD CAN ACCESS
    # ==================================================

    if request.user.role != "hod":
        return redirect("hod_login")

    hod_department = request.user.department

    # ==================================================
    # HOD MUST HAVE A DEPARTMENT
    # ==================================================

    if not hod_department:

        messages.error(
            request,
            "Your HOD account does not have a Department assigned.",
        )

        return redirect("hod_dashboard")

    # ==================================================
    # INITIAL DATA
    # ==================================================

    programs = (
        Program.objects.filter(
            department=hod_department,
            is_active=True,
        )
        .order_by("name")
    )

    sections = Section.objects.none()

    resource_data = None
    generation_error = None

    selected_program = ""
    selected_year = ""
    selected_semester = ""
    selected_section = ""

    # ==================================================
    # COMMON PAGE CONTEXT
    # ==================================================

    def page_context():

        return {
            "department": hod_department,
            "programs": programs,
            "sections": sections,
            "resource_data": resource_data,
            "generation_error": generation_error,
            "selected_program": selected_program,
            "selected_year": selected_year,
            "selected_semester": selected_semester,
            "selected_section": selected_section,
        }

    # ==================================================
    # POST REQUEST
    # ==================================================

    if request.method == "POST":

        selected_program = request.POST.get(
            "program",
            "",
        ).strip()

        selected_year = request.POST.get(
            "year",
            "",
        ).strip()

        selected_semester = request.POST.get(
            "semester",
            "",
        ).strip()

        selected_section = request.POST.get(
            "section",
            "",
        ).strip()

        action = request.POST.get(
            "action",
            "",
        ).strip()

        # ==============================================
        # CONVERT YEAR AND SEMESTER
        # ==============================================

        try:

            year_int = (
                int(selected_year)
                if selected_year
                else None
            )

            semester_int = (
                int(selected_semester)
                if selected_semester
                else None
            )

        except (TypeError, ValueError):

            messages.error(
                request,
                "Invalid Year or Semester selected.",
            )

            return render(
                request,
                "generate_timetable.html",
                page_context(),
            )

        # ==============================================
        # VALIDATE PROGRAM
        # ==============================================

        selected_program_object = None

        if selected_program:

            selected_program_object = (
                programs.filter(
                    id=selected_program,
                )
                .first()
            )

            if not selected_program_object:

                messages.error(
                    request,
                    "Invalid Program selected.",
                )

                return render(
                    request,
                    "generate_timetable.html",
                    page_context(),
                )

        # ==============================================
        # LOAD MATCHING SECTIONS
        # ==============================================

        if (
            selected_program_object
            and year_int
            and semester_int
        ):

            sections = (
                Section.objects.filter(
                    program=selected_program_object,
                    program__department=hod_department,
                    program__is_active=True,
                    year=year_int,
                    semester=semester_int,
                    is_active=True,
                )
                .select_related(
                    "program",
                    "program__department",
                )
                .order_by("section_name")
            )

        # ==============================================
        # LOAD SECTIONS BUTTON
        # ==============================================

        if action == "load":

            if (
                not selected_program_object
                or not year_int
                or not semester_int
            ):

                messages.error(
                    request,
                    (
                        "Please select Program, Year and "
                        "Semester before loading Sections."
                    ),
                )

            elif not sections.exists():

                messages.warning(
                    request,
                    (
                        "No active Section was found for the selected "
                        "Program, Year and Semester."
                    ),
                )

            return render(
                request,
                "generate_timetable.html",
                page_context(),
            )

        # ==============================================
        # CHECK / GENERATE REQUIRED VALIDATION
        # ==============================================

        if (
            not selected_program_object
            or not year_int
            or not semester_int
            or not selected_section
        ):

            messages.error(
                request,
                (
                    "Please select Program, Year, Semester "
                    "and Section."
                ),
            )

            return render(
                request,
                "generate_timetable.html",
                page_context(),
            )

        # ==============================================
        # GET SECTION SAFELY
        #
        # The selected Section must belong to:
        #
        # 1. Selected Program
        # 2. HOD Department
        # 3. Selected Year
        # 4. Selected Semester
        # ==============================================

        section = (
            Section.objects.filter(
                id=selected_section,
                program=selected_program_object,
                program__department=hod_department,
                year=year_int,
                semester=semester_int,
                is_active=True,
            )
            .select_related(
                "program",
                "program__department",
            )
            .first()
        )

        if not section:

            messages.error(
                request,
                (
                    "Invalid Section selected. The Section must belong "
                    "to the selected Program, Year and Semester."
                ),
            )

            return render(
                request,
                "generate_timetable.html",
                page_context(),
            )

        section_label = (
            f"{section.program.department.name} - "
            f"{section.program.name} - "
            f"Year {section.year} - "
            f"Semester {section.semester} - "
            f"Section {section.section_name}"
        )

        # ==================================================
        # CHECK RESOURCES BUTTON
        # ==================================================

        if action == "check":

            resource_data = check_timetable_resources(
                section,
                year_int,
                semester_int,
            )

            return render(
                request,
                "generate_timetable.html",
                page_context(),
            )

        # ==================================================
        # GENERATE TIMETABLE BUTTON
        # ==================================================

        if action == "generate":

            # ------------------------------------------
            # PREVIOUS TIMETABLE CHECK
            # ------------------------------------------

            if TimeTable.objects.filter(
                section=section,
            ).exists():

                messages.error(
                    request,
                    (
                        f"{section_label} already has a timetable. "
                        "Delete the previous timetable before "
                        "generating it again."
                    ),
                )

                return render(
                    request,
                    "generate_timetable.html",
                    page_context(),
                )

            # ------------------------------------------
            # SUBJECTS REQUIRED FOR THIS PROGRAM
            # ------------------------------------------

            required_subjects = (
                Subject.objects.filter(
                    program=section.program,
                    year=year_int,
                    semester=semester_int,
                )
                .select_related(
                    "program",
                    "program__department",
                )
                .order_by(
                    "subject_type",
                    "subject_name",
                )
            )

            if not required_subjects.exists():

                generation_error = {
                    "status": "failed",
                    "message": "No Subjects found.",
                    "problem": (
                        f"No Subjects were found for {section_label}."
                    ),
                    "possible_reasons": [
                        (
                            "Subjects were not added for this Program, "
                            "Year and Semester."
                        ),
                        (
                            "The Subject Program, Year or Semester "
                            "may be incorrect."
                        ),
                    ],
                    "solutions": [
                        "Open Manage Subjects in the Admin panel.",
                        (
                            "Add all Subjects under the selected Program, "
                            "Year and Semester."
                        ),
                        (
                            "Confirm that every Subject belongs to "
                            f"{section.program.name}."
                        ),
                    ],
                }

                messages.error(
                    request,
                    generation_error["problem"],
                )

                return render(
                    request,
                    "generate_timetable.html",
                    page_context(),
                )

            # ------------------------------------------
            # EVERY SUBJECT MUST HAVE A MAIN TEACHER
            # ------------------------------------------

            assigned_subject_ids = (
                SectionSubjectTeacher.objects.filter(
                    section=section,
                    teacher__isnull=False,
                )
                .values_list(
                    "subject_id",
                    flat=True,
                )
            )

            missing_subjects = required_subjects.exclude(
                id__in=assigned_subject_ids,
            )

            if missing_subjects.exists():

                subject_names = ", ".join(
                    missing_subjects.values_list(
                        "subject_name",
                        flat=True,
                    )
                )

                resource_data = check_timetable_resources(
                    section,
                    year_int,
                    semester_int,
                )

                generation_error = {
                    "status": "failed",
                    "message": (
                        "Some Subjects do not have assigned Teachers."
                    ),
                    "problem": (
                        "Teachers are not assigned for these Subjects: "
                        f"{subject_names}."
                    ),
                    "possible_reasons": [
                        (
                            "One or more Subjects are not assigned "
                            "to a Main Teacher."
                        ),
                        (
                            "Teacher assignment was not completed "
                            "for this Section."
                        ),
                        "An assigned Teacher may have been deleted.",
                    ],
                    "solutions": [
                        "Open the Assign Teachers page.",
                        (
                            "Assign a Main Teacher for every Subject "
                            "in the selected Section."
                        ),
                        (
                            "After completing all assignments, return "
                            "and generate the timetable again."
                        ),
                    ],
                }

                messages.error(
                    request,
                    generation_error["problem"],
                )

                return render(
                    request,
                    "generate_timetable.html",
                    page_context(),
                )

            # ------------------------------------------
            # FAST RESOURCE CHECK
            # ------------------------------------------

            resource_data = check_timetable_resources(
                section,
                year_int,
                semester_int,
            )

            if not resource_data["ok"]:

                generation_error = {
                    "status": "failed",
                    "message": "Resources are insufficient.",
                    "problem": (
                        f"Resources are insufficient for {section_label}."
                    ),
                    "possible_reasons": [
                        "A Teacher assignment may be missing.",
                        "No suitable active Room may be available.",
                        (
                            "Available Room capacity may be smaller "
                            "than the Student count."
                        ),
                        "A Laboratory may be missing for a Lab Subject.",
                        (
                            "A Theory classroom may be missing for "
                            "a Theory Subject."
                        ),
                        (
                            "Lab weekly hours may not be a multiple "
                            "of three."
                        ),
                    ],
                    "solutions": [
                        "Assign Teachers for every Subject.",
                        (
                            "Add or activate Rooms for the HOD "
                            "Department."
                        ),
                        "Check Room capacity and Room type.",
                        "Add Lab Rooms for Lab Subjects.",
                        "Add Theory Rooms for Theory Subjects.",
                        "Use Lab weekly hours such as 3, 6 or 9.",
                    ],
                }

                messages.error(
                    request,
                    generation_error["problem"],
                )

                return render(
                    request,
                    "generate_timetable.html",
                    page_context(),
                )

            # ------------------------------------------
            # GENERATE TIMETABLE
            # ------------------------------------------

            result = generate_timetable(
                section,
                year_int,
                semester_int,
            )

            if result.get("status") == "success":

                messages.success(
                    request,
                    result.get(
                        "message",
                        "Timetable generated successfully.",
                    ),
                )

                return redirect("view_timetable")

            # ------------------------------------------
            # GENERATION FAILED AFTER BACKTRACKING
            # ------------------------------------------

            resource_data = check_timetable_resources(
                section,
                year_int,
                semester_int,
            )

            generation_error = result

            messages.error(
                request,
                result.get(
                    "message",
                    "Timetable generation failed.",
                ),
            )

            return render(
                request,
                "generate_timetable.html",
                page_context(),
            )

        # ==================================================
        # UNKNOWN ACTION
        # ==================================================

        messages.error(
            request,
            "Invalid timetable action.",
        )

        return render(
            request,
            "generate_timetable.html",
            page_context(),
        )

    # ==================================================
    # FIRST PAGE LOAD
    # ==================================================

    return render(
        request,
        "generate_timetable.html",
        page_context(),
    )


from django.utils.text import slugify

# ======================================================
# VIEW SECTION-WISE TIMETABLE
# ======================================================

@login_required(login_url="/account/")
def view_timetable(request):

    if request.user.role != "hod":
        return redirect("hod_login")

    hod_department = request.user.department

    if not hod_department:

        messages.error(
            request,
            "Your HOD account does not have a Department assigned.",
        )

        return redirect("hod_dashboard")

    # Selected filters
    selected_program = request.GET.get(
        "program",
        "",
    ).strip()

    selected_semester = request.GET.get(
        "semester",
        "",
    ).strip()

    # Programs available under HOD Department
    programs = Program.objects.filter(
        department=hod_department,
        is_active=True,
    ).order_by(
        "name"
    )

    timetable_data = {}

    selected_program_object = None

    day_order_map = {
        "Monday": 1,
        "Tuesday": 2,
        "Wednesday": 3,
        "Thursday": 4,
        "Friday": 5,
        "Saturday": 6,
        "Sunday": 7,
    }

    # ==================================================
    # SHOW ROUTINES ONLY AFTER PROGRAM AND SEMESTER
    # ARE SELECTED
    # ==================================================

    if selected_program and selected_semester:

        try:

            semester_int = int(
                selected_semester
            )

        except ValueError:

            semester_int = None

            messages.error(
                request,
                "Invalid Semester selected.",
            )

        selected_program_object = (
            programs.filter(
                id=selected_program
            )
            .first()
        )

        if not selected_program_object:

            messages.error(
                request,
                "Invalid Program selected.",
            )

        elif semester_int:

            # All Sections belonging to the selected
            # Program and Semester that have timetables
            sections = (
                Section.objects.filter(
                    program=selected_program_object,
                    semester=semester_int,
                    timetable_entries__isnull=False,
                )
                .select_related(
                    "program",
                    "program__department",
                )
                .distinct()
                .order_by(
                    "year",
                    "section_name",
                )
            )

            for section in sections:

                timetables = list(
                    TimeTable.objects.filter(
                        section=section
                    )
                    .select_related(
                        "section",
                        "section__program",
                        "section__program__department",
                        "subject",
                        "teacher",
                        "assistant_teacher",
                        "room",
                        "room__building",
                        "time_slot",
                    )
                )

                if not timetables:
                    continue

                timetables.sort(
                    key=lambda entry: (
                        day_order_map.get(
                            entry.time_slot.day,
                            99,
                        ),
                        entry.time_slot.start_time,
                    )
                )

                timetable_data[
                    section
                ] = timetables

    return render(
        request,
        "view_timetable.html",
        {
            "department": hod_department,
            "programs": programs,
            "timetable_data": timetable_data,
            "selected_program": selected_program,
            "selected_program_object": selected_program_object,
            "selected_semester": selected_semester,
            "filters_applied": bool(
                selected_program
                and selected_semester
            ),
        },
    )

    
# ======================================================
# DELETE ONE SECTION TIMETABLE
# ======================================================

@login_required(login_url="/account/")
@require_POST
def delete_section_timetable(
    request,
    section_id,
):

    # Only HOD can delete a timetable
    if request.user.role != "hod":
        return redirect("hod_login")

    hod_department = request.user.department

    if not hod_department:

        messages.error(
            request,
            "Your HOD account does not have a Department assigned.",
        )

        return redirect("view_timetable")

    # HOD can delete only their Department timetable
    section = get_object_or_404(
        Section.objects.select_related(
            "program",
            "program__department",
        ),
        id=section_id,
        program__department=hod_department,
    )

    deleted_count, _ = TimeTable.objects.filter(
        section=section
    ).delete()

    if deleted_count > 0:

        messages.success(
            request,
            (
                "Timetable deleted successfully for "
                f"{section.program.department.name} - "
                f"{section.program.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}."
            ),
        )

    else:

        messages.warning(
            request,
            (
                "No timetable was found for "
                f"{section.program.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}."
            ),
        )

    return redirect("view_timetable")


# ======================================================
# DOWNLOAD SECTION TIMETABLE PDF
# ======================================================

@login_required(login_url="/account/")
def download_timetable_pdf(
    request,
    section_id,
):

    # Only HOD can download from this page
    if request.user.role != "hod":
        return redirect("hod_login")

    hod_department = request.user.department

    if not hod_department:

        messages.error(
            request,
            "Your HOD account does not have a Department assigned.",
        )

        return redirect("view_timetable")

    # HOD can download only their Department timetable
    section = get_object_or_404(
        Section.objects.select_related(
            "program",
            "program__department",
        ),
        id=section_id,
        program__department=hod_department,
    )

    if not TimeTable.objects.filter(
        section=section
    ).exists():

        messages.error(
            request,
            "No generated timetable was found for this Section.",
        )

        return redirect("view_timetable")

    pdf = generate_timetable_pdf(
        section
    )

    department_name = slugify(
        section.program.department.name
    )

    program_name = slugify(
        section.program.name
    )

    filename = (
        f"{department_name}-"
        f"{program_name}-"
        f"year-{section.year}-"
        f"semester-{section.semester}-"
        f"section-{section.section_name}.pdf"
    )

    response = HttpResponse(
        pdf,
        content_type="application/pdf",
    )

    response["Content-Disposition"] = (
        f'attachment; filename="{filename}"'
    )

    return response




@login_required(login_url='/account/')
def hod_password_reset(request):

    if request.method == 'POST':

        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        if not new_password:

            messages.error(
                request,
                'Password cannot be empty.'
            )

            return render(
                request,
                'password_reset.html'
            )

        if new_password != confirm_password:

            messages.error(
                request,
                'Passwords do not match.'
            )

            return render(
                request,
                'password_reset.html'
            )

        if len(new_password) < 8:

            messages.error(
                request,
                'Password must be at least 8 characters long.'
            )

            return render(
                request,
                'password_reset.html'
            )

        request.user.set_password(new_password)
        request.user.save()

        update_session_auth_hash(
            request,
            request.user
        )

        messages.success(
            request,
            'Password changed successfully.'
        )

        return redirect('hod_dashboard')

    return render(
        request,
        'password_reset.html'
    )




def generate_timetable_excel(section):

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
    # GET TIMETABLE ENTRIES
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
    # UNIQUE TIME SLOTS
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
    # ENTRY MAP
    #
    # (day, start_time, end_time) -> TimeTable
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


        entry_map[
            key
        ] = entry


    # ==================================================
    # WORKBOOK
    # ==================================================

    workbook = Workbook()

    worksheet = (
        workbook.active
    )

    worksheet.title = (
        "Class Timetable"
    )


    # ==================================================
    # TOTAL COLUMNS
    # ==================================================

    total_columns = (
        len(slots) + 1
    )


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


    # Lunch background pure white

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
        fgColor="FFFFFF",
    )


    # ==================================================
    # SUBJECT COLORS
    # ==================================================

    subject_color_codes = [

        "DBEAFE",
        "DCFCE7",
        "FCE7F3",
        "FFEDD5",
        "FEF9C3",
        "EDE9FE",
        "CFFAFE",
        "FFE4E6",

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

    if (
        section.program
        and
        section.program.department
    ):

        department_name = (
            section.program.department.name
        )

    else:

        department_name = (
            "Not Assigned"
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
    # HEADER ROW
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


        cell = worksheet.cell(

            row=header_row,

            column=column_index,

        )


        cell.value = (

            f"{start_time.strftime('%I:%M %p')}"

            f"\n-\n"

            f"{end_time.strftime('%I:%M %p')}"

        )


        cell.fill = (
            header_fill
        )


        cell.font = Font(

            bold=True,

            color="FFFFFF",

            size=9,

        )


        cell.alignment = Alignment(

            horizontal="center",

            vertical="center",

            wrap_text=True,

        )


        cell.border = (
            table_border
        )


    worksheet.row_dimensions[
        header_row
    ].height = 48


    # ==================================================
    # NO TIMETABLE
    # ==================================================

    if not slots:


        worksheet.merge_cells(

            start_row=6,

            start_column=1,

            end_row=6,

            end_column=total_columns,

        )


        cell = worksheet.cell(

            row=6,

            column=1,

        )


        cell.value = (

            "No timetable has been generated "
            "for this section."

        )


        cell.font = Font(

            bold=True,

            color="64748B",

        )


        cell.alignment = Alignment(

            horizontal="center",

            vertical="center",

        )


        output = BytesIO()


        workbook.save(
            output
        )


        output.seek(
            0
        )


        return output.getvalue()


    # ==================================================
    # CREATE DAY ROWS
    # ==================================================

    first_data_row = (
        header_row + 1
    )


    for row_offset, day in enumerate(

        display_days

    ):


        row_index = (

            first_data_row

            +

            row_offset

        )


        # ==============================================
        # DAY CELL
        # ==============================================

        day_cell = worksheet.cell(

            row=row_index,

            column=1,

            value=day,

        )


        day_cell.fill = (

            holiday_fill

            if day == "Saturday"

            else day_fill

        )


        day_cell.font = Font(

            bold=True,

            color=(

                "FFFFFF"

                if day == "Saturday"

                else "312E81"

            ),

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
            # GET TIMETABLE ENTRY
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


                cell.value = ""


                cell.fill = (
                    free_fill
                )


                continue


            # ==========================================
            # LUNCH
            #
            # PURE WHITE BACKGROUND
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

                    color="000000",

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

                    f"Bldg: "
                    f"{building_name}"

                )


                if building_number:


                    building_text += (

                        f" "
                        f"({building_number})"

                    )


            # ==========================================
            # BUILD CELL CONTENT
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
            # SUBJECT BACKGROUND COLOR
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

                        subject_color_codes[

                            subject_color_index

                            %

                            len(
                                subject_color_codes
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
    # FREEZE HEADER + DAY COLUMN
    # ==================================================

    worksheet.freeze_panes = (
        "B6"
    )


    # ==================================================
    # REMOVE DEFAULT GRIDLINES
    # ==================================================

    worksheet.sheet_view.showGridLines = (
        False
    )


    # ==================================================
    # PRINT SETTINGS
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


    worksheet.print_options.horizontalCentered = (
        True
    )


    # ==================================================
    # MARGINS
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
    # SAVE
    # ==================================================

    output = BytesIO()


    workbook.save(
        output
    )


    output.seek(
        0
    )


    return output.getvalue()


# ======================================================
# DOWNLOAD SECTION TIMETABLE EXCEL
# ======================================================

@login_required(login_url="/account/")
def download_timetable_excel(
    request,
    section_id,
):

    # ==================================================
    # GET SECTION
    # ==================================================

    section = get_object_or_404(

        Section.objects.select_related(
            "program",
            "program__department",
        ),

        id=section_id,

    )


    # ==================================================
    # OPTIONAL HOD SECURITY
    #
    # HOD can download only a Section belonging
    # to their own Department.
    # ==================================================

    if request.user.role == "hod":

        if (
            request.user.department
            and
            section.program
            and
            section.program.department_id
            != request.user.department_id
        ):

            return redirect(
                "view_timetable"
            )


    # ==================================================
    # GENERATE EXCEL
    # ==================================================

    excel_file = (

        generate_timetable_excel(
            section
        )

    )


    # ==================================================
    # FILE NAME
    # ==================================================

    filename = (

        f"Timetable_"

        f"{section.program.name}_"

        f"Sem_{section.semester}_"

        f"Section_{section.section_name}"

        f".xlsx"

    )


    # ==================================================
    # RESPONSE
    # ==================================================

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