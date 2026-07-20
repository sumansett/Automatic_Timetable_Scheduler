from django.urls import path
from . import views

urlpatterns = [
    path('student-dashboard/', views.student_dashboard, name='student_dashboard'),
    path('student-timetable/', views.student_timetable, name='student_timetable'),
    path('student-password-reset/', views.password_reset, name='student_password_reset'),
    path("my-subjects/",views.student_subjects,name="student_subjects"),
]