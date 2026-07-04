from django.urls import path
from . import views


urlpatterns = [
    path('hod-dashboard/', views.hod_dashboard, name='hod_dashboard'),
    path('add-subject/', views.subject, name='add_subject'),
    path('delete-subject/<int:pk>/',views.delete_subject,name='delete_subject'),
    path('add_room/', views.add_room, name='add_rooms'),
    path('delete-room/<int:room_id>/',views.delete_room,name='delete_room'),
    path('upload_teachers/', views.upload_teachers, name='upload_teachers'),
    path('upload_students/', views.upload_students, name='upload_students'),
    path('delete-student/<int:id>/', views.delete_student, name='delete_student'),
    path('upload_sections/', views.add_section, name='upload_sections'),
    path('delete-section/<int:section_id>/', views.delete_section, name='delete_section'),
    path('generate-timetable/', views.generate_timetable_view, name='generate_timetable'),
    path('view-timetable/',views.view_timetable,name='view_timetable'),
    path('delete-section-timetable/<int:section_id>/',views.delete_section_timetable,name='delete_section_timetable'),
    path('delete-teacher/<int:teacher_id>/',views.delete_teacher,name='delete_teacher'),
    path('assign-teachers/',views.assign_teachers,name='assign_teachers'),
    path('delete-assignment/<int:assignment_id>/',views.delete_assignment,name='delete_assignment'),
    path('download-pdf/<int:section_id>/', views.download_timetable_pdf,name='download_timetable_pdf'),
    path('hod-password-reset/',views.hod_password_reset,name='hod_password_reset'),
    path('edit-teacher/<int:teacher_id>/', views.edit_teacher, name='edit_teacher'),
]