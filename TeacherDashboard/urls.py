from django.urls import path
from . import views

urlpatterns = [
    path('teacher-dashboard/', views.teacher_dashboard, name='teacher_dashboard'),
    path('view-subjects/', views.view_subjects, name='view_subjects'),
    path('teacher-timetable/', views.teacher_timetable, name='teacher_timetable'),
    path('teacher-profile/', views.teacher_profile, name='teacher_profile'),
    path('password-reset/', views.password_reset, name='password_reset'),
    
    
    path("timetable/download/pdf/", views.download_teacher_timetable_pdf,name="download_teacher_timetable_pdf"),

    path(
        "timetable/download/excel/",
        views.download_teacher_timetable_excel,
        name="download_teacher_timetable_excel"
    ),
]   