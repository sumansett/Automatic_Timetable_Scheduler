from django.contrib import admin
from HodDashboard.models import Section, Subject, Building, Room, TimeSlot, TimeTable
from TeacherDashboard.models import Teacher

# Register your models here.
admin.site.site_header = "Timetable Scheduler Admin"
admin.site.site_title = "TTG Admin Panel"
admin.site.index_title = "Welcome to Admin Dashboard"
admin.site.register(Subject)
admin.site.register(Building)
admin.site.register(Room)
admin.site.register(Section)
admin.site.register(TimeSlot)
admin.site.register(TimeTable)


