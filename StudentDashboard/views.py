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






@login_required(login_url='/account/')
def student_dashboard(request):

    student = Student.objects.get(user=request.user)
    student_department = request.user.department
    student_semester = student.section.semester

    sections = Section.objects.filter(
        department=student_department,
        semester=student_semester
    )

    context = {
        'student': student,
        'student_department': student_department,
        'student_semester': student_semester,
        'sections': sections,
    }

    return render(
        request,
        'student_dashboard.html',
        context
    )







@login_required(login_url='/account/')
def student_timetable(request):

    student = get_object_or_404(Student, user=request.user)

    section_id = request.GET.get("section")

    if section_id:
        section = get_object_or_404(Section, id=section_id)
    else:
        section = student.section

    timetables = (
        TimeTable.objects.filter(section=section)
        .select_related(
            "subject",
            "teacher",
            "assistant_teacher",
            "room__building",
            "time_slot",
            "section"
        )
        .annotate(
            day_order=Case(
                When(time_slot__day="Monday", then=1),
                When(time_slot__day="Tuesday", then=2),
                When(time_slot__day="Wednesday", then=3),
                When(time_slot__day="Thursday", then=4),
                When(time_slot__day="Friday", then=5),
                When(time_slot__day="Saturday", then=6),
                default=99,
                output_field=IntegerField(),
            )
        )
        .order_by("day_order", "time_slot__start_time")
    )

    if request.GET.get("download") == "pdf":
        pdf = generate_timetable_pdf(section)

        response = HttpResponse(pdf, content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="Student_Timetable.pdf"'
        return response

    return render(request, "student_timetable.html", {
        "student": student,
        "section": section,
        "timetables": timetables,
    })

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