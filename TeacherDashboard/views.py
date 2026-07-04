from datetime import datetime

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db.models import Case, When, IntegerField, Q
from django.shortcuts import render, redirect

from HodDashboard.models import SectionSubjectTeacher, TimeTable
from TeacherDashboard.models import Teacher


@login_required(login_url="/account/")
def teacher_dashboard(request):

    teacher = Teacher.objects.filter(user=request.user).first()

    if not teacher:
        return render(request, "teacher_dashboard.html", {
            "teacher": None,
            "timetables": [],
            "today_classes": 0,
            "total_subjects": 0,
            "buildings": [],
        })

    today = datetime.now().strftime("%A")

    timetables = (
        TimeTable.objects.filter(
            Q(teacher=teacher) | Q(assistant_teacher=teacher),
            time_slot__day=today
        )
        .select_related(
            "subject",
            "section",
            "room__building",
            "time_slot",
            "teacher",
            "assistant_teacher"
        )
        .order_by("time_slot__start_time")
    )

    buildings = set()

    for tt in timetables:
        if tt.room and tt.room.building:
            buildings.add(tt.room.building.building_name)

    context = {
        "teacher": teacher,
        "timetables": timetables,
        "today_classes": timetables.count(),
        "total_subjects": teacher.subjects.count(),
        "buildings": buildings,
    }

    return render(request, "teacher_dashboard.html", context)


@login_required(login_url="/account/")
def view_subjects(request):

    if request.user.role != "teacher":
        return render(request, "view_subjects.html", {
            "subjects": []
        })

    teacher = Teacher.objects.filter(user=request.user).first()

    if not teacher:
        return render(request, "view_subjects.html", {
            "subjects": []
        })

    assignments = (
        SectionSubjectTeacher.objects.filter(
            Q(teacher=teacher) | Q(assistant_teacher=teacher)
        )
        .select_related(
            "subject",
            "section"
        )
    )

    data = {}

    for assignment in assignments:

        subject = assignment.subject

        if not subject:
            continue

        if subject.id not in data:
            data[subject.id] = {
                "subject": subject,
                "sections": [],
                "weekly_hours": subject.weekly_hours or 0,
            }

        section_name = assignment.section.section_name

        if section_name not in data[subject.id]["sections"]:
            data[subject.id]["sections"].append(section_name)

    subjects = []

    for item in data.values():
        item["section_list"] = item["sections"]
        item["total_hours_week"] = item["weekly_hours"] * len(item["sections"])
        subjects.append(item)

    return render(request, "view_subjects.html", {
        "subjects": subjects
    })


@login_required(login_url="/account/")
def teacher_timetable(request):

    if request.user.role != "teacher":
        return render(request, "teacher_timetable.html", {
            "timetables": []
        })

    teacher = Teacher.objects.filter(user=request.user).first()

    if not teacher:
        return render(request, "teacher_timetable.html", {
            "timetables": []
        })

    timetables = (
        TimeTable.objects.filter(
            Q(teacher=teacher) | Q(assistant_teacher=teacher)
        )
        .select_related(
            "subject",
            "section",
            "room__building",
            "time_slot",
            "teacher",
            "assistant_teacher"
        )
        .annotate(
            day_order=Case(
                When(time_slot__day="Monday", then=1),
                When(time_slot__day="Tuesday", then=2),
                When(time_slot__day="Wednesday", then=3),
                When(time_slot__day="Thursday", then=4),
                When(time_slot__day="Friday", then=5),
                When(time_slot__day="Saturday", then=6),
                When(time_slot__day="Sunday", then=7),
                default=99,
                output_field=IntegerField(),
            )
        )
        .order_by(
            "day_order",
            "time_slot__start_time"
        )
    )

    return render(request, "teacher_timetable.html", {
        "timetables": timetables
    })


@login_required(login_url="/account/")
def teacher_profile(request):

    teacher = None

    if request.user.role == "teacher":
        teacher = Teacher.objects.filter(user=request.user).first()

    return render(request, "teacher_profile.html", {
        "teacher": teacher
    })


@login_required(login_url="/account/")
def password_reset(request):

    if request.method == "POST":

        print("POST DATA:", request.POST)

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