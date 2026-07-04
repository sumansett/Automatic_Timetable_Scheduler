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


@login_required(login_url='/account/')
def hod_dashboard(request):

    if request.user.role != 'hod':
        return redirect('hod_login')

    department = request.user.department

    total_teachers = Teacher.objects.filter(
        department=department
    ).count()

    total_students = Student.objects.filter(
        section__department=department
    ).count()

    total_subjects = Subject.objects.filter(
        department=department
    ).count()

    total_sections = Section.objects.filter(
        department=department
    ).count()

    # Room has no department field, so count all active rooms
    total_rooms = Room.objects.filter(
        department = department,
        is_active=True
    ).count()

    login_time = None
    session_duration = "0h 0m"

    login_time_str = request.session.get('login_time')

    if login_time_str:

        login_time = parse_datetime(login_time_str)

        if login_time:

            duration = timezone.now() - login_time

            total_seconds = int(duration.total_seconds())

            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60

            session_duration = f"{hours}h {minutes}m"

    context = {
        'department': department,
        'total_teachers': total_teachers,
        'total_students': total_students,
        'total_rooms': total_rooms,
        'total_subjects': total_subjects,
        'total_sections': total_sections,
        'login_time': login_time,
        'session_duration': session_duration,
    }

    return render(
        request,
        'hod_dashboard.html',
        context
    )


@login_required(login_url='/account/')
def subject(request):

    department = request.user.department

    selected_semester = request.GET.get('semester')

    subjects = Subject.objects.none()

    if selected_semester:
        subjects = Subject.objects.filter(
            department=department,
            semester=selected_semester
        ).order_by(
            'year',
            'subject_name'
        )

    if request.method == 'POST':

        Year = request.POST.get('year')
        Semester = request.POST.get('semester')
        subject_code = request.POST.get('subject_code')
        subject_name = request.POST.get('subject_name')
        total_hours_in_semester = request.POST.get('total_hours_in_semester')
        weekly_hours = request.POST.get('weekly_hours')
        subject_type = request.POST.get('subject_type')

        if (
            department and Year and Semester and subject_code and subject_name
            and total_hours_in_semester and weekly_hours and subject_type
        ):

            subject_code = subject_code.strip()
            subject_name = subject_name.strip()

            existing_code_subject = Subject.objects.filter(
                subject_code__iexact=subject_code
            ).select_related(
                'department'
            ).first()

            if existing_code_subject:

                if existing_code_subject.department == department:

                    messages.error(
                        request,
                        "Subject code already exists in your department."
                    )

                else:

                    messages.error(
                        request,
                        f"Subject code already exists in another department: {existing_code_subject.department.name}."
                    )

            elif Subject.objects.filter(
                department=department,
                semester=Semester,
                subject_name__iexact=subject_name
            ).exists():

                messages.error(
                    request,
                    "This subject name already exists in this semester."
                )

            elif int(total_hours_in_semester) <= 0:

                messages.error(
                    request,
                    "Total hours must be positive."
                )

            elif int(weekly_hours) <= 0:

                messages.error(
                    request,
                    "Weekly hours must be positive."
                )

            elif int(weekly_hours) > int(total_hours_in_semester):

                messages.error(
                    request,
                    "Weekly hours cannot exceed total hours."
                )

            else:

                Subject.objects.create(
                    department=department,
                    department_name=department.name,
                    year=Year,
                    semester=Semester,
                    subject_code=subject_code,
                    subject_name=subject_name,
                    total_hours_in_semester=total_hours_in_semester,
                    weekly_hours=weekly_hours,
                    subject_type=subject_type
                )

                messages.success(
                    request,
                    "Subject added successfully."
                )

                return redirect('add_subject')

        else:

            messages.error(
                request,
                "Please fill all required fields."
            )

    return render(
        request,
        'add_subject.html',
        {
            'departments': department,
            'subjects': subjects,
            'selected_semester': selected_semester,
        }
    )


@login_required(login_url='/account/')
def delete_subject(request, pk):

    subject = get_object_or_404(
        Subject,
        id=pk,
        department=request.user.department
    )

    subject.delete()

    messages.success(
        request,
        "Subject deleted successfully."
    )

    return redirect('add_subject')



@login_required(login_url='/account/')
def add_room(request):

    department = request.user.department

    buildings = Building.objects.all()

    rooms = Room.objects.filter(
        department=department
    ).select_related(
        'building'
    ).order_by(
        'building__building_name',
        'room_number'
    )

    if request.method == 'POST':

        building_id = request.POST.get('building')
        room_number = request.POST.get('room_number')
        room_type = request.POST.get('room_type')
        capacity = request.POST.get('capacity')

        if building_id and room_number and room_type and capacity:

            building = get_object_or_404(Building, id=building_id)

            room_number = room_number.strip()

            # Same department + same building + same room number not allowed
            # Different department can use same building + room number
            if Room.objects.filter(
                department=department,
                building=building,
                room_number__iexact=room_number
            ).exists():

                messages.error(
                    request,
                    "This room already exists in your department."
                )

            else:

                Room.objects.create(
                    department=department,
                    building=building,
                    room_number=room_number,
                    room_type=room_type,
                    capacity=capacity
                )

                messages.success(
                    request,
                    "Room added successfully."
                )

                return redirect('add_rooms')

        else:

            messages.error(
                request,
                "All fields are required."
            )

    context = {
        'buildings': buildings,
        'rooms': rooms
    }

    return render(request, 'add_rooms.html', context)




@login_required(login_url='/account/')
def delete_room(request, room_id):

    department = request.user.department

    room = get_object_or_404(
        Room,
        id=room_id,
        department=department
    )

    room.delete()

    messages.success(request, "Room deleted successfully.")

    return redirect('add_rooms')



@login_required(login_url='/account/')
def add_section(request):

    department = request.user.department

    sections = Section.objects.filter(
        department=department
    )
    if request.method == 'POST':

        year = request.POST.get('year')

        semester = request.POST.get('semester')

        section_name = request.POST.get('section_name')

        # CHECK EMPTY

        if not year or not semester or not section_name:

            messages.error(
                request,
                "All fields are required."
            )

            return redirect('upload_sections')

        # CHECK EXISTING SECTION

        exists = Section.objects.filter(

            department=department,
            year=year,
            semester=semester,
            section_name=section_name

        ).exists()

        if exists:

            messages.error(
                request,
                "Section already exists."
            )

            return redirect('upload_sections')

        # CREATE SECTION

        Section.objects.create(

            department=department,
            year=year,
            semester=semester,
            section_name=section_name

        )

        messages.success(
            request,
            "Section added successfully."
        )

        return redirect('upload_sections')

    return render(

        request,

        'add_section.html',

        {
            'departments': department,
            'sections': sections
        }
    )



@login_required(login_url='/account/')
def delete_section(request, section_id):

    section = get_object_or_404(Section, id=section_id)

    section.delete()

    messages.success(request, "Section deleted successfully.")

    return redirect('upload_sections')




@login_required(login_url='/account/')
def upload_students(request):

    department = request.user.department

    sections = Section.objects.filter(
        department=department
    ).order_by(
        "year",
        "semester",
        "section_name"
    )

    selected_section = request.GET.get("section")
    search_query = request.GET.get("search", "")

    students = Student.objects.none()

    # ==========================
    # SHOW STUDENTS
    # ==========================
    if selected_section:

        students = Student.objects.filter(
            section_id=selected_section,
            section__department=department
        ).select_related(
            "section"
        )

        if search_query:
            students = students.filter(
                student_name__icontains=search_query
            )

    # ==========================
    # POST REQUESTS
    # ==========================
    if request.method == "POST":

        form_type = request.POST.get("form_type")

        # ==========================
        # MANUAL STUDENT ADD
        # ==========================
        if form_type == "manual":

            student_name = request.POST.get(
                "student_name", ""
            ).strip()

            student_code = request.POST.get(
                "student_code", ""
            ).strip()

            course = request.POST.get(
                "course", ""
            ).strip()

            section_id = request.POST.get(
                "manual_section"
            )

            # Empty field validation
            if not student_name:
                messages.error(
                    request,
                    "Student name is required."
                )
                return redirect("upload_students")

            if not student_code:
                messages.error(
                    request,
                    "Student code is required."
                )
                return redirect("upload_students")

            if not course:
                messages.error(
                    request,
                    "Course is required."
                )
                return redirect("upload_students")

            # Duplicate student code
            if Student.objects.filter(
                student_code__iexact=student_code
            ).exists():

                messages.error(
                    request,
                    f"Student code '{student_code}' already exists."
                )
                return redirect("upload_students")

            try:

                section = Section.objects.get(
                    id=section_id,
                    department=department
                )

                username = student_code
                password = "nopass"

                user = CustomUser.objects.create_user(
                    username=username,
                    password=password,
                    first_name=student_name,
                    role="student",
                    department=section.department,
                )

                Student.objects.create(
                    user=user,
                    section=section,
                    student_name=student_name,
                    student_code=student_code,
                    course=course,
                    password_text=password,
                )

                messages.success(
                    request,
                    "Student added successfully."
                )

            except Section.DoesNotExist:

                messages.error(
                    request,
                    "Invalid section selected."
                )

            except Exception as e:

                messages.error(
                    request,
                    f"Error: {e}"
                )

            return redirect(
                "upload_students"
            )

        # ==========================
        # EXCEL UPLOAD
        # ==========================
        elif form_type == "excel":

            section_id = request.POST.get("section")
            excel_file = request.FILES.get("excel_file")

            if not section_id:
                messages.error(
                    request,
                    "Please select a section."
                )
                return redirect("upload_students")

            if not excel_file:
                messages.error(
                    request,
                    "Please upload an Excel file."
                )
                return redirect("upload_students")

            try:
                section = Section.objects.get(
                    id=section_id,
                    department=department
                )

            except Section.DoesNotExist:
                messages.error(
                    request,
                    "Invalid section selected."
                )
                return redirect("upload_students")

            try:
                df = pd.read_excel(excel_file)

                df.columns = [
                    str(col).strip().lower()
                    for col in df.columns
                ]

            except Exception as e:
                messages.error(
                    request,
                    f"Excel Error: {e}"
                )
                return redirect("upload_students")

            required_columns = [
                "student_name",
                "student_code",
                "course"
            ]

            missing_columns = []

            for col in required_columns:
                if col not in df.columns:
                    missing_columns.append(col)

            if missing_columns:
                messages.error(
                    request,
                    f"Missing column(s): {', '.join(missing_columns)}"
                )
                return redirect("upload_students")

            created_count = 0
            error_list = []
            uploaded_codes = set()

            for index, row in df.iterrows():

                row_no = index + 2

                try:

                    student_name = str(
                        row["student_name"]
                    ).strip()

                    student_code = str(
                        row["student_code"]
                    ).strip()

                    course = str(
                        row["course"]
                    ).strip()

                    if (
                        not student_name or
                        student_name.lower() == "nan"
                    ):
                        error_list.append(
                            f"Row {row_no}: Student name is empty."
                        )
                        continue

                    if (
                        not student_code or
                        student_code.lower() == "nan"
                    ):
                        error_list.append(
                            f"Row {row_no}: Student code is empty."
                        )
                        continue

                    if (
                        not course or
                        course.lower() == "nan"
                    ):
                        error_list.append(
                            f"Row {row_no}: Course is empty."
                        )
                        continue

                    # Duplicate in same Excel file
                    if student_code in uploaded_codes:
                        error_list.append(
                            f"Row {row_no}: Duplicate student code '{student_code}' in Excel file."
                        )
                        continue

                    uploaded_codes.add(
                        student_code
                    )

                    # Duplicate in database
                    if Student.objects.filter(
                        student_code__iexact=student_code
                    ).exists():

                        error_list.append(
                            f"Row {row_no}: Student code '{student_code}' already exists."
                        )
                        continue

                    username = student_code
                    password = "nopass"

                    user = CustomUser.objects.create_user(
                        username=username,
                        password=password,
                        first_name=student_name,
                        role="student",
                        department=section.department,
                    )

                    Student.objects.create(
                        user=user,
                        section=section,
                        student_name=student_name,
                        student_code=student_code,
                        course=course,
                        password_text=password,
                    )

                    created_count += 1

                except Exception as e:

                    error_list.append(
                        f"Row {row_no}: {str(e)}"
                    )

            if error_list:

                for err in error_list[:10]:
                    messages.error(
                        request,
                        err
                    )

                if len(error_list) > 10:
                    messages.error(
                        request,
                        f"And {len(error_list)-10} more errors..."
                    )

            messages.success(
                request,
                f"{created_count} students uploaded successfully."
            )

            return redirect(
                "upload_students"
            )

    # ==========================
    # PAGE LOAD
    # ==========================
    return render(
        request,
        "upload_students.html",
        {
            "sections": sections,
            "students": students,
            "selected_section": selected_section,
            "search_query": search_query,
        }
    )


@login_required(login_url='/account/')
def delete_student(request, id):

    department = request.user.department

    student = get_object_or_404(
        Student,
        id=id,
        section__department=department
    )

    if student.user:
        student.user.delete()
    else:
        student.delete()

    messages.success(
        request,
        "Student deleted successfully."
    )

    return redirect("upload_students")


@login_required(login_url='/account/')
def delete_teacher(request, teacher_id):

    try:

        teacher = Teacher.objects.get(
            id=teacher_id
        )

        # delete related custom user

        user = CustomUser.objects.filter(
            first_name=teacher.name
        ).first()

        if user:
            user.delete()

        # delete teacher

        teacher.delete()

        messages.success(
            request,
            "Teacher deleted successfully"
        )

    except Teacher.DoesNotExist:

        messages.error(
            request,
            "Teacher not found"
        )

    return redirect('upload_teachers')



def get_teacher_hours(teacher):

    main_hours = SectionSubjectTeacher.objects.filter(
        teacher=teacher
    ).aggregate(total=Sum('subject__weekly_hours'))['total'] or 0

    assistant_hours = SectionSubjectTeacher.objects.filter(
        assistant_teacher=teacher
    ).aggregate(total=Sum('subject__weekly_hours'))['total'] or 0

    return main_hours + assistant_hours


@login_required(login_url='/account/')
def assign_teachers(request):

    department = request.user.department

    # ============================
    # HOD DEPARTMENT DATA ONLY
    # ============================
    sections = Section.objects.filter(
        department=department
    ).order_by(
        "year",
        "semester",
        "section_name"
    )

    subjects = Subject.objects.filter(
        department=department
    ).order_by(
        "year",
        "semester",
        "subject_name"
    )

    all_teachers = Teacher.objects.filter(
        department=department
    ).prefetch_related(
        "subjects"
    )

    available_teachers = []

    # ============================
    # TEACHER AVAILABILITY
    # ============================
    for teacher in all_teachers:

        total_hours = get_teacher_hours(
            teacher
        )

        max_hours = (
            teacher.max_hours_per_day
            *
            teacher.working_days
        )

        teacher.total_hours = total_hours
        teacher.max_weekly_hours = max_hours
        teacher.remaining_hours = max_hours - total_hours

        if total_hours < max_hours:

            available_teachers.append(
                teacher
            )

    # ============================
    # ASSIGNMENTS LIST
    # ============================
    assignments = SectionSubjectTeacher.objects.filter(
        section__department=department
    ).select_related(
        "section",
        "subject",
        "teacher",
        "assistant_teacher",
        "section__department"
    ).order_by(
        "section__year",
        "section__semester",
        "section__section_name",
        "subject__subject_name"
    )

    # ============================
    # POST ASSIGNMENT
    # ============================
    if request.method == "POST":

        section_id = request.POST.get(
            "section"
        )

        subject_id = request.POST.get(
            "subject"
        )

        teacher_id = request.POST.get(
            "teacher"
        )

        assistant_teacher_id = request.POST.get(
            "assistant_teacher"
        )

        # ============================
        # BASIC VALIDATION
        # ============================
        if not section_id or not subject_id or not teacher_id:

            messages.error(
                request,
                "Please select section, subject and teacher."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # SAFE SECTION GET
        # HOD DEPARTMENT ONLY
        # ============================
        try:

            section = Section.objects.get(
                id=section_id,
                department=department
            )

        except Section.DoesNotExist:

            messages.error(
                request,
                "Invalid section selected."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # SAFE SUBJECT GET
        # SAME DEPARTMENT + YEAR + SEMESTER
        # ============================
        try:

            subject = Subject.objects.get(
                id=subject_id,
                department=department,
                year=section.year,
                semester=section.semester
            )

        except Subject.DoesNotExist:

            messages.error(
                request,
                "Invalid subject selected. Subject must belong to the selected section year and semester."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # SAFE TEACHER GET
        # HOD DEPARTMENT ONLY
        # ============================
        try:

            teacher = Teacher.objects.get(
                id=teacher_id,
                department=department
            )

        except Teacher.DoesNotExist:

            messages.error(
                request,
                "Invalid teacher selected."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # CHECK TEACHER CAN TEACH SUBJECT
        # ============================
        if not teacher.subjects.filter(
            id=subject.id
        ).exists():

            messages.error(
                request,
                f"{teacher.name} is not assigned to teach {subject.subject_name}."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # ASSISTANT TEACHER CHECK
        # ============================
        assistant_teacher = None

        if assistant_teacher_id:

            try:

                assistant_teacher = Teacher.objects.get(
                    id=assistant_teacher_id,
                    department=department
                )

            except Teacher.DoesNotExist:

                messages.error(
                    request,
                    "Invalid assistant teacher selected."
                )

                return redirect(
                    "assign_teachers"
                )

            if not assistant_teacher.subjects.filter(
                id=subject.id
            ).exists():

                messages.error(
                    request,
                    f"{assistant_teacher.name} is not assigned to teach {subject.subject_name}."
                )

                return redirect(
                    "assign_teachers"
                )

        # ============================
        # LAB / THEORY ASSISTANT RULE
        # ============================
        subject_type = str(
            subject.subject_type
        ).strip().lower()

        if subject_type != "lab":

            assistant_teacher = None

        # ============================
        # SAME TEACHER CHECK
        # ============================
        if assistant_teacher and teacher.id == assistant_teacher.id:

            messages.error(
                request,
                "Main teacher and assistant teacher cannot be same."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # DUPLICATE CHECK
        # ============================
        if SectionSubjectTeacher.objects.filter(
            section=section,
            subject=subject
        ).exists():

            messages.error(
                request,
                "This subject is already assigned for this section."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # MAIN TEACHER CAPACITY CHECK
        # ============================
        teacher_hours = get_teacher_hours(
            teacher
        )

        teacher_max = (
            teacher.max_hours_per_day
            *
            teacher.working_days
        )

        if teacher_hours + subject.weekly_hours > teacher_max:

            messages.error(
                request,
                f"{teacher.name} is overloaded. Remaining capacity is {teacher_max - teacher_hours} hours."
            )

            return redirect(
                "assign_teachers"
            )

        # ============================
        # ASSISTANT CAPACITY CHECK
        # ============================
        if assistant_teacher:

            assistant_hours = get_teacher_hours(
                assistant_teacher
            )

            assistant_max = (
                assistant_teacher.max_hours_per_day
                *
                assistant_teacher.working_days
            )

            if assistant_hours + subject.weekly_hours > assistant_max:

                messages.error(
                    request,
                    f"{assistant_teacher.name} is overloaded. Remaining capacity is {assistant_max - assistant_hours} hours."
                )

                return redirect(
                    "assign_teachers"
                )

        # ============================
        # CREATE ASSIGNMENT
        # ============================
        SectionSubjectTeacher.objects.create(
            section=section,
            subject=subject,
            teacher=teacher,
            assistant_teacher=assistant_teacher
        )

        messages.success(
            request,
            "Teacher assigned successfully."
        )

        return redirect(
            "assign_teachers"
        )

    return render(
        request,
        "assign_teachers.html",
        {
            "sections": sections,
            "subjects": subjects,
            "teachers": available_teachers,
            "assignments": assignments,
        }
    )

@login_required(login_url='/account/')
def delete_assignment(request, assignment_id):

    assignment = get_object_or_404(SectionSubjectTeacher, id=assignment_id)
    assignment.delete()

    messages.success(request, "Assignment deleted successfully")

    return redirect('assign_teachers')



def make_unique_username(username):
    base_username = username
    counter = 1

    while CustomUser.objects.filter(username=username).exists():
        username = f"{base_username}{counter}"
        counter += 1

    return username



@login_required(login_url='/account/')
def upload_teachers(request):

    department = request.user.department

    teachers = Teacher.objects.filter(
        department=department
    )

    subjects = Subject.objects.filter(
        department=department
    )

    # =====================================
    # POST REQUEST
    # =====================================

    if request.method == 'POST':

        form_type = request.POST.get('form_type')

        # =====================================
        # MANUAL ADD TEACHER
        # =====================================

        if form_type == 'manual_add':

            teacher_name = request.POST.get('teacher_name')
            username = request.POST.get('username')
            password = request.POST.get('password')
            subject_ids = request.POST.getlist('subjects')

            # CHECK DUPLICATE USERNAME

            if CustomUser.objects.filter(
                username=username
            ).exists():

                messages.error(
                    request,
                    "Username already exists."
                )

                return redirect('upload_teachers')

            # CREATE USER

            user = CustomUser.objects.create_user(
                username=username,
                password=password,
                first_name=teacher_name,
                role = 'teacher',
                department=department
            )

            # CREATE TEACHER

            teacher = Teacher.objects.create(
                user=user,
                name=teacher_name,
                department=department
            )

            # ASSIGN SUBJECTS

            teacher.subjects.set(
                Subject.objects.filter(
                    id__in=subject_ids
                )
            )

            messages.success(
                request,
                "Teacher added successfully."
            )

            return redirect('upload_teachers')

        # =====================================
        # EXCEL UPLOAD
        # =====================================

        elif form_type == 'upload_excel':

            excel_file = request.FILES.get('excel_file')

            if not excel_file:
                messages.error(
                    request,
                    "Please upload an Excel file."
                )
                return redirect('upload_teachers')

            try:
                df = pd.read_excel(excel_file)

                # Convert all column names to lowercase
                # Remove extra spaces
                df.columns = [
                    str(col).strip().lower()
                    for col in df.columns
                ]

            except Exception as e:
                messages.error(
                    request,
                    f"Excel Error: {e}"
                )
                return redirect('upload_teachers')

            required_columns = [
                'teacher_name',
                'username',
                'password',
                'subjects'
            ]

            missing_columns = []

            for col in required_columns:
                if col not in df.columns:
                    missing_columns.append(col)

            if missing_columns:

                messages.error(
                    request,
                    f"Missing column(s): {', '.join(missing_columns)}"
                )

                return redirect('upload_teachers')

            created_count = 0
            error_list = []

            for index, row in df.iterrows():

                row_no = index + 2  # Excel row number

                try:

                    teacher_name = str(
                        row['teacher_name']
                    ).strip()

                    username = make_unique_username(str(row['username']).strip())

                    password = str(
                        row['password']
                    ).strip()

                    subject_names = str(
                        row['subjects']
                    ).split(',')

                    if not teacher_name:
                        error_list.append(
                            f"Row {row_no}: Teacher name is empty."
                        )
                        continue

                    if not username:
                        error_list.append(
                            f"Row {row_no}: Username is empty."
                        )
                        continue

                    if not password:
                        error_list.append(
                            f"Row {row_no}: Password is empty."
                        )
                        continue

                    user, created = CustomUser.objects.update_or_create(
                        username=username,
                        defaults={
                            'first_name': teacher_name,
                            'role': 'teacher',
                            'department': department
                        }
                    )

                    user.set_password(password)
                    user.save()

                    teacher, created = Teacher.objects.update_or_create(
                        user=user,
                        defaults={
                            'name': teacher_name,
                            'department': department
                        }
                    )

                    teacher.subjects.clear()

                    for subject_name in subject_names:

                        subject_name = subject_name.strip()

                        subject = Subject.objects.filter(
                            subject_name__iexact=subject_name,
                            department=department
                        ).first()

                        if not subject:

                            error_list.append(
                                f"Row {row_no}: Subject '{subject_name}' not found."
                            )

                            continue

                        teacher.subjects.add(subject)

                    created_count += 1

                except Exception as e:

                    error_list.append(
                        f"Row {row_no}: {str(e)}"
                    )

            if error_list:

                for err in error_list[:10]:
                    messages.error(request, err)

                if len(error_list) > 10:
                    messages.error(
                        request,
                        f"And {len(error_list)-10} more errors..."
                    )

            messages.success(
                request,
                f"{created_count} teachers uploaded successfully."
            )

            return redirect('upload_teachers')
    # =====================================
    # GET REQUEST
    # =====================================

    return render(
        request,
        'upload_teachers.html',
        {
            'teachers': teachers,
            'subjects': subjects
        }
    )



@login_required(login_url='/account/')
def edit_teacher(request, teacher_id):

    teacher = get_object_or_404(
        Teacher,
        id=teacher_id,
        department=request.user.department
    )

    subjects = Subject.objects.filter(
        department=request.user.department
    )

    if request.method == "POST":

        teacher_name = request.POST.get('teacher_name', '').strip()
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()
        subject_ids = request.POST.getlist('subjects')

        # Update Teacher
        teacher.name = teacher_name

        # Check if teacher has linked user
        user = teacher.user

        if user is None:

            # Check duplicate username
            if CustomUser.objects.filter(username=username).exists():

                messages.error(
                    request,
                    f"Username '{username}' already exists."
                )

                return redirect(
                    'edit_teacher',
                    teacher_id=teacher.id
                )

            # Create new user
            user = CustomUser.objects.create_user(
                username=username,
                password=password if password else "nopass",
                first_name=teacher_name,
                role='teacher',
                department=teacher.department
            )

            teacher.user = user

        else:

            # Check duplicate username
            existing_user = CustomUser.objects.filter(
                username=username
            ).exclude(
                id=user.id
            ).first()

            if existing_user:

                messages.error(
                    request,
                    f"Username '{username}' already exists."
                )

                return redirect(
                    'edit_teacher',
                    teacher_id=teacher.id
                )

            user.first_name = teacher_name
            user.username = username

            if password:
                user.set_password(password)

            user.save()

        teacher.save()

        # Update Subjects
        teacher.subjects.set(
            Subject.objects.filter(
                id__in=subject_ids,
                department=request.user.department
            )
        )

        messages.success(
            request,
            "Teacher updated successfully."
        )

        return redirect('upload_teachers')

    return render(
        request,
        'edit_teacher.html',
        {
            'teacher': teacher,
            'subjects': subjects
        }
    )





@login_required(login_url='/account/')
def generate_timetable_view(request):

    sections = []
    resource_data = None
    generation_error = None

    selected_year = ""
    selected_semester = ""
    selected_section = ""

    hod_department = request.user.department

    if request.method == "POST":

        selected_year = request.POST.get("year", "")
        selected_semester = request.POST.get("semester", "")
        section_id = request.POST.get("section", "")
        action = request.POST.get("action", "")

        selected_section = section_id

        # -------------------------
        # Convert year and semester
        # -------------------------
        try:
            year_int = int(selected_year) if selected_year else None
            semester_int = int(selected_semester) if selected_semester else None

        except ValueError:

            messages.error(
                request,
                "Invalid year or semester selected."
            )

            return render(
                request,
                "generate_timetable.html",
                {
                    "sections": sections,
                    "resource_data": resource_data,
                    "generation_error": generation_error,
                    "selected_year": selected_year,
                    "selected_semester": selected_semester,
                    "selected_section": selected_section,
                }
            )

        # -------------------------
        # Load sections by HOD department
        # -------------------------
        if year_int and semester_int:

            sections = Section.objects.filter(
                department=hod_department,
                year=year_int,
                semester=semester_int
            ).order_by(
                "section_name"
            )

        # -------------------------
        # Load Button
        # -------------------------
        if action == "load":

            return render(
                request,
                "generate_timetable.html",
                {
                    "sections": sections,
                    "resource_data": resource_data,
                    "generation_error": generation_error,
                    "selected_year": selected_year,
                    "selected_semester": selected_semester,
                    "selected_section": selected_section,
                }
            )

        # -------------------------
        # Validation
        # -------------------------
        if not year_int or not semester_int or not section_id:

            messages.error(
                request,
                "Please select Year, Semester and Section."
            )

            return render(
                request,
                "generate_timetable.html",
                {
                    "sections": sections,
                    "resource_data": resource_data,
                    "generation_error": generation_error,
                    "selected_year": selected_year,
                    "selected_semester": selected_semester,
                    "selected_section": selected_section,
                }
            )

        # -------------------------
        # Get Section Safely
        # -------------------------
        try:
            section = Section.objects.get(
                id=section_id,
                department=hod_department,
                year=year_int,
                semester=semester_int
            )

        except Section.DoesNotExist:

            messages.error(
                request,
                "Invalid section selected."
            )

            return render(
                request,
                "generate_timetable.html",
                {
                    "sections": sections,
                    "resource_data": resource_data,
                    "generation_error": generation_error,
                    "selected_year": selected_year,
                    "selected_semester": selected_semester,
                    "selected_section": selected_section,
                }
            )

        # ==================================================
        # CHECK RESOURCE BUTTON
        # ==================================================
        if action == "check":

            resource_data = check_timetable_resources(
                section,
                year_int,
                semester_int
            )

            return render(
                request,
                "generate_timetable.html",
                {
                    "sections": sections,
                    "resource_data": resource_data,
                    "generation_error": generation_error,
                    "selected_year": selected_year,
                    "selected_semester": selected_semester,
                    "selected_section": selected_section,
                }
            )

        # ==================================================
        # GENERATE BUTTON
        # ==================================================
        if action == "generate":

            # -------------------------
            # Previous Routine Check
            # -------------------------
            if TimeTable.objects.filter(
                section=section
            ).exists():

                messages.error(
                    request,
                    (
                        f"{section.department.name} - "
                        f"Year {section.year} - "
                        f"Semester {section.semester} - "
                        f"Section {section.section_name} already has a timetable. "
                        f"Please delete the previous routine first, then generate again."
                    )
                )

                return render(
                    request,
                    "generate_timetable.html",
                    {
                        "sections": sections,
                        "resource_data": resource_data,
                        "generation_error": generation_error,
                        "selected_year": selected_year,
                        "selected_semester": selected_semester,
                        "selected_section": selected_section,
                    }
                )

            # -------------------------
            # Required Subjects
            # -------------------------
            required_subjects = Subject.objects.filter(
                department=section.department,
                year=year_int,
                semester=semester_int
            )

            if not required_subjects.exists():

                generation_error = {
                    "status": "failed",
                    "message": "No subjects found.",
                    "problem": (
                        f"No subjects found for "
                        f"{section.department.name} - "
                        f"Year {year_int} - Semester {semester_int}."
                    ),
                    "possible_reasons": [
                        "Subjects were not added for this department, year and semester.",
                    ],
                    "solutions": [
                        "Go to Add Subject page and add all subjects first.",
                        "Check that subject year and semester are correct.",
                        "Check that subjects belong to the HOD department.",
                    ],
                }

                messages.error(
                    request,
                    generation_error["problem"]
                )

                return render(
                    request,
                    "generate_timetable.html",
                    {
                        "sections": sections,
                        "resource_data": resource_data,
                        "generation_error": generation_error,
                        "selected_year": selected_year,
                        "selected_semester": selected_semester,
                        "selected_section": selected_section,
                    }
                )

            # -------------------------
            # Check Every Subject Assigned
            # -------------------------
            assigned_subjects = SectionSubjectTeacher.objects.filter(
                section=section,
                teacher__isnull=False
            ).values_list(
                "subject_id",
                flat=True
            )

            missing_subjects = required_subjects.exclude(
                id__in=assigned_subjects
            )

            if missing_subjects.exists():

                subject_names = ", ".join(
                    missing_subjects.values_list(
                        "subject_name",
                        flat=True
                    )
                )

                resource_data = check_timetable_resources(
                    section,
                    year_int,
                    semester_int
                )

                generation_error = {
                    "status": "failed",
                    "message": "Some subjects do not have assigned teachers.",
                    "problem": (
                        f"Teachers are not assigned for these subjects: "
                        f"{subject_names}"
                    ),
                    "possible_reasons": [
                        "One or more subjects are not assigned to any teacher.",
                        "Teacher assignment was not completed for this section.",
                        "The assigned teacher may have been deleted.",
                    ],
                    "solutions": [
                        "Go to Assign Teachers page.",
                        "Assign teacher for every subject.",
                        "After assigning all teachers, generate the timetable again.",
                    ],
                }

                messages.error(
                    request,
                    generation_error["problem"]
                )

                return render(
                    request,
                    "generate_timetable.html",
                    {
                        "sections": sections,
                        "resource_data": resource_data,
                        "generation_error": generation_error,
                        "selected_year": selected_year,
                        "selected_semester": selected_semester,
                        "selected_section": selected_section,
                    }
                )

            # -------------------------
            # Fast Resource Check
            # -------------------------
            resource_data = check_timetable_resources(
                section,
                year_int,
                semester_int
            )

            if not resource_data["ok"]:

                generation_error = {
                    "status": "failed",
                    "message": "Resources are insufficient.",
                    "problem": (
                        f"Resources are insufficient for "
                        f"{section.department.name} - "
                        f"Year {section.year} - "
                        f"Semester {section.semester} - "
                        f"Section {section.section_name}."
                    ),
                    "possible_reasons": [
                        "Teacher may be missing.",
                        "Room may be missing.",
                        "Room capacity may be smaller than student count.",
                        "Lab room may be missing.",
                        "Theory room may be missing.",
                        "Lab weekly hours may be incorrect.",
                    ],
                    "solutions": [
                        "Assign teachers for every subject.",
                        "Add active rooms.",
                        "Check room capacity.",
                        "Add lab rooms for lab subjects.",
                        "Add theory rooms for theory subjects.",
                        "Fix lab weekly hours as 3, 6, or 9.",
                    ],
                }

                messages.error(
                    request,
                    generation_error["problem"]
                )

                return render(
                    request,
                    "generate_timetable.html",
                    {
                        "sections": sections,
                        "resource_data": resource_data,
                        "generation_error": generation_error,
                        "selected_year": selected_year,
                        "selected_semester": selected_semester,
                        "selected_section": selected_section,
                    }
                )

            # -------------------------
            # Generate Timetable
            # -------------------------
            result = generate_timetable(
                section,
                year_int,
                semester_int
            )

            if result["status"] == "success":

                messages.success(
                    request,
                    result["message"]
                )

                return redirect(
                    "view_timetable"
                )

            # -------------------------
            # Generation Failed
            # -------------------------
            resource_data = check_timetable_resources(
                section,
                year_int,
                semester_int
            )

            generation_error = result

            messages.error(
                request,
                result.get(
                    "message",
                    "Timetable generation failed."
                )
            )

            return render(
                request,
                "generate_timetable.html",
                {
                    "sections": sections,
                    "resource_data": resource_data,
                    "generation_error": generation_error,
                    "selected_year": selected_year,
                    "selected_semester": selected_semester,
                    "selected_section": selected_section,
                }
            )

    # -------------------------
    # First Page Load
    # -------------------------
    return render(
        request,
        "generate_timetable.html",
        {
            "sections": sections,
            "resource_data": resource_data,
            "generation_error": generation_error,
            "selected_year": selected_year,
            "selected_semester": selected_semester,
            "selected_section": selected_section,
        }
    )





@login_required(login_url='/account/')
def view_timetable(request):

    timetable_data = {}

    hod_department = request.user.department

    day_order_map = {
        "Monday": 1,
        "Tuesday": 2,
        "Wednesday": 3,
        "Thursday": 4,
        "Friday": 5,
        "Saturday": 6,
        "Sunday": 7,
    }

    sections = Section.objects.filter(
        department=hod_department,
        id__in=TimeTable.objects.values_list(
            "section_id",
            flat=True
        ).distinct()
    ).order_by(
        "year",
        "semester",
        "section_name"
    )

    for section in sections:

        timetables = list(
            TimeTable.objects.filter(
                section=section
            ).select_related(
                "subject",
                "teacher",
                "assistant_teacher",
                "room",
                "room__building",
                "time_slot"
            )
        )

        if not timetables:
            continue

        timetables.sort(
            key=lambda x: (
                day_order_map.get(
                    x.time_slot.day,
                    99
                ),
                x.time_slot.start_time
            )
        )

        timetable_data[section] = timetables

    return render(
        request,
        "view_timetable.html",
        {
            "timetable_data": timetable_data
        }
    )



@login_required(login_url='/account/')
def delete_section_timetable(request, section_id):

    if request.method == "POST":

        section = get_object_or_404(
            Section,
            id=section_id
        )

        deleted_count, _ = TimeTable.objects.filter(
            section=section
        ).delete()

        messages.success(
            request,
            (
                f"Timetable deleted successfully for "
                f"{section.department.name} - "
                f"Year {section.year} - "
                f"Semester {section.semester} - "
                f"Section {section.section_name}."
            )
        )

    return redirect('view_timetable')




@login_required(login_url='/account/')
def download_timetable_pdf(
    request,
    section_id
):

    section = Section.objects.get(
        id=section_id
    )

    pdf = generate_timetable_pdf(
        section
    )

    response = HttpResponse(
        pdf,
        content_type='application/pdf'
    )

    response[
        'Content-Disposition'
    ] = (
        f'attachment; '
        f'filename="{section}.pdf"'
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
