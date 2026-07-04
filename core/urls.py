from . import views
from django.urls import path

urlpatterns = [

    path('admin/',views.admin_login_view, name='admin_login'),
    path('hod-login/', views.hod_login_view, name='hod_login'),
    path('teacher-login/', views.teacher_login_view, name='teacher_login'),
    path('student-login/', views.student_login_view, name='student_login'),
    path('logout/', views.logout_view, name='logout')
  
]