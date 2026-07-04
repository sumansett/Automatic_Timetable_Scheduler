from django.contrib import admin

# Register your models here.
admin.site.site_header = "Student Dashboard Admin"
admin.site.site_title = "Student Dashboard Admin Portal"
admin.site.index_title = "Welcome to Student Dashboard Admin Portal"
from .models import Student
admin.site.register(Student)