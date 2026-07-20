from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import JsonResponse
from django.urls import path, reverse
from core.models import Department, Program
from django.db.models import Sum
from HodDashboard.models import (
    Subject,
    Building,
    Room,
    Section,
    TimeSlot,
    TimeTable,
    SectionSubjectTeacher,
)

from TeacherDashboard.models import Teacher
# ======================================================
# CUSTOM PROGRAM SELECT WIDGET
#
# Adds the Department ID to every Program option.
# JavaScript uses this to filter Programs according
# to the selected Department.
# ======================================================

class ProgramSelect(forms.Select):

    def create_option(
        self,
        name,
        value,
        label,
        selected,
        index,
        subindex=None,
        attrs=None,
    ):

        option = super().create_option(
            name=name,
            value=value,
            label=label,
            selected=selected,
            index=index,
            subindex=subindex,
            attrs=attrs,
        )

        program = getattr(
            value,
            "instance",
            None,
        )

        if program is not None:

            option["attrs"]["data-department"] = str(
                program.department_id
            )

        return option


# ======================================================
# CUSTOM PROGRAM CHOICE FIELD
#
# Program code has been removed.
#
# Dropdown shows only:
#
# B.Tech Data Science
# B.Tech Computer Science
# B.Tech AI & ML
# ======================================================

class ProgramChoiceField(forms.ModelChoiceField):

    def label_from_instance(self, obj):

        return obj.name


# ======================================================
# SUBJECT ADMIN FORM
#
# Flow:
#
# Department
#     ↓
# Corresponding Programs
#     ↓
# Subject Information
# ======================================================

# ======================================================
# SUBJECT ADMIN FORM
# ======================================================

class SubjectAdminForm(forms.ModelForm):

    # Department is only a helper field in Admin.
    #
    # Actual database relationship:
    #
    # Subject -> Program -> Department

    department = forms.ModelChoiceField(
        queryset=Department.objects.all().order_by(
            "name"
        ),
        required=True,
        label="Department",
        empty_label="Select Department",
    )

    program = ProgramChoiceField(
        queryset=Program.objects.none(),
        required=True,
        label="Program",
        empty_label="Select Department First",
        widget=ProgramSelect(),
    )


    class Meta:

        model = Subject

        fields = "__all__"


    # ==================================================
    # JAVASCRIPT
    #
    # Location:
    # static/js/adminProgramFilter.js
    # ==================================================

    class Media:

        js = (
            "js/adminProgramFilter.js",
        )


    # ==================================================
    # INITIALIZE FORM
    # ==================================================

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(
            *args,
            **kwargs,
        )


        current_program_id = None


        # ==================================================
        # EDITING EXISTING SUBJECT
        # ==================================================

        if (
            self.instance
            and self.instance.pk
            and self.instance.program_id
        ):

            current_program_id = (
                self.instance.program_id
            )

            self.fields[
                "department"
            ].initial = (
                self.instance
                .program
                .department_id
            )


        # ==================================================
        # PROGRAM QUERYSET
        #
        # New Subject:
        # All active Programs are loaded for JavaScript.
        #
        # Existing Subject:
        # Active Programs plus current Program.
        # ==================================================

        if current_program_id:

            program_queryset = (
                Program.objects.filter(
                    Q(is_active=True)
                    |
                    Q(pk=current_program_id)
                )
            )

        else:

            program_queryset = (
                Program.objects.filter(
                    is_active=True
                )
            )


        self.fields[
            "program"
        ].queryset = (

            program_queryset

            .select_related(
                "department"
            )

            .order_by(
                "department__name",
                "name",
            )

        )


        # ==================================================
        # EMPTY LABEL
        # ==================================================

        if current_program_id:

            self.fields[
                "program"
            ].empty_label = (
                "Select Program"
            )

        else:

            self.fields[
                "program"
            ].empty_label = (
                "Select Department First"
            )


    # ==================================================
    # BACKEND VALIDATION
    #
    # JavaScript handles filtering visually.
    # Python provides actual validation/security.
    # ==================================================

    def clean(self):

        cleaned_data = (
            super().clean()
        )

        department = (
            cleaned_data.get(
                "department"
            )
        )

        program = (
            cleaned_data.get(
                "program"
            )
        )


        # ==================================================
        # PROGRAM MUST BELONG TO SELECTED DEPARTMENT
        # ==================================================

        if (
            department
            and program
            and program.department_id
            != department.id
        ):

            raise ValidationError(
                {
                    "program": (
                        "The selected program does not "
                        "belong to the selected department."
                    )
                }
            )


        return cleaned_data


# ======================================================
# SUBJECT ADMIN
# ======================================================

@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):

    form = SubjectAdminForm


    # ==================================================
    # LIST COLUMNS
    # ==================================================

    list_display = (
        "subject_code",
        "subject_name",
        "get_eligible_teachers",
        "get_department",
        "get_program",
        "year",
        "semester",
        "subject_type",
        "weekly_hours",
    )


    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "program__department",
        "program",
        "year",
        "semester",
        "subject_type",
    )


    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "subject_code",
        "subject_name",
        "program__name",
        "program__department__name",
    )


    # ==================================================
    # ORDERING
    # ==================================================

    ordering = (
        "program__department__name",
        "program__name",
        "year",
        "semester",
        "subject_name",
    )


    # ==================================================
    # PERFORMANCE
    # ==================================================

    list_select_related = (
        "program",
        "program__department",
    )


    list_per_page = 25


    # ==================================================
    # ADD / EDIT SUBJECT FORM
    # ==================================================

    fieldsets = (

        (
            "Department & Program",
            {
                "fields": (
                    "department",
                    "program",
                ),

                "description": (
                    "Select a department first. "
                    "The Program dropdown will automatically "
                    "show only programs belonging to that "
                    "department."
                ),
            },
        ),

        (
            "Subject Information",
            {
                "fields": (
                    "year",
                    "semester",
                    "subject_code",
                    "subject_name",
                    "subject_type",
                )
            },
        ),

        (
            "Teaching Hours",
            {
                "fields": (
                    "total_hours_in_semester",
                    "weekly_hours",
                )
            },
        ),

    )


    # ==================================================
    # ELIGIBLE TEACHERS COLUMN
    #
    # Fetches teachers from:
    #
    # Teacher.subjects
    #
    # This shows all teachers who are eligible /
    # registered to teach this exact Subject.
    #
    # It does NOT depend on SectionSubjectTeacher.
    # ==================================================

    @admin.display(
        description="Eligible Teachers",
    )
    def get_eligible_teachers(
        self,
        obj,
    ):

        teachers = (
            Teacher.objects.filter(
                subjects=obj
            )
            .distinct()
            .order_by(
                "name"
            )
        )


        if not teachers.exists():

            return "No Eligible Teacher"


        return ", ".join(

            teacher.name

            for teacher in teachers

        )


    # ==================================================
    # DEPARTMENT COLUMN
    # ==================================================

    @admin.display(
        description="Department",
        ordering="program__department__name",
    )
    def get_department(
        self,
        obj,
    ):

        if (
            obj.program
            and obj.program.department
        ):

            return (
                obj.program
                .department
                .name
            )


        return "Not Assigned"


    # ==================================================
    # PROGRAM COLUMN
    # ==================================================

    @admin.display(
        description="Program",
        ordering="program__name",
    )
    def get_program(
        self,
        obj,
    ):

        if obj.program:

            return (
                obj.program.name
            )


        return "Not Assigned"

# ======================================================
# BUILDING ADMIN
# ======================================================

@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):

    list_display = (
        "building_number",
        "building_name",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "building_number",
        "building_name",
    )

    ordering = (
        "building_name",
        "building_number",
    )

    list_editable = (
        "is_active",
    )

    list_per_page = 25


# ======================================================
# ROOM ADMIN FORM
#
# FINAL RULES:
#
# Same Building + Same Room Number:
# Only one physical Room record.
#
# Exclusive:
# Exactly one Department.
#
# Shared:
# Two or more Departments.
# ======================================================

class RoomAdminForm(forms.ModelForm):

    class Meta:

        model = Room

        fields = "__all__"

        widgets = {

            "departments": (
                forms.CheckboxSelectMultiple()
            ),

            "access_type": (
                forms.RadioSelect()
            ),
        }

        labels = {

            "departments": (
                "Department(s)"
            ),

            "building": (
                "Building"
            ),

            "room_number": (
                "Room Number"
            ),

            "room_type": (
                "Room Type"
            ),

            "capacity": (
                "Room Capacity"
            ),

            "access_type": (
                "Room Access"
            ),

            "is_active": (
                "Active Room"
            ),
        }

        help_texts = {

            "departments": (
                "Exclusive: select exactly one department. "
                "Shared: select two or more departments."
            ),

            "access_type": (
                "Exclusive means the room is allocated "
                "to one department only. "
                "Shared means the room is allocated "
                "to multiple departments."
            ),
        }


    # ==================================================
    # ROOM FORM VALIDATION
    # ==================================================

    def clean(self):

        cleaned_data = super().clean()

        building = cleaned_data.get(
            "building"
        )

        room_number = cleaned_data.get(
            "room_number"
        )

        access_type = cleaned_data.get(
            "access_type"
        )

        departments = cleaned_data.get(
            "departments"
        )


        # ==============================================
        # NORMALIZE ROOM NUMBER
        #
        # " a101 " -> "A101"
        # ==============================================

        if room_number:

            room_number = (
                room_number
                .strip()
                .upper()
            )

            cleaned_data[
                "room_number"
            ] = room_number


        # ==============================================
        # DUPLICATE PHYSICAL ROOM CHECK
        #
        # Building + Room Number can exist only once.
        # ==============================================

        if (
            building
            and room_number
        ):

            duplicate_rooms = (
                Room.objects.filter(
                    building=building,
                    room_number__iexact=room_number,
                )
            )


            # ------------------------------------------
            # EDITING EXISTING ROOM
            #
            # Ignore current record itself.
            # ------------------------------------------

            if (
                self.instance
                and self.instance.pk
            ):

                duplicate_rooms = (
                    duplicate_rooms.exclude(
                        pk=self.instance.pk
                    )
                )


            # ------------------------------------------
            # DUPLICATE FOUND
            # ------------------------------------------

            if duplicate_rooms.exists():

                existing_room = (
                    duplicate_rooms.first()
                )


                existing_departments = list(
                    existing_room
                    .departments
                    .order_by("name")
                    .values_list(
                        "name",
                        flat=True,
                    )
                )


                department_names = (
                    ", ".join(
                        existing_departments
                    )
                    or
                    "No department assigned"
                )


                # --------------------------------------
                # EXISTING EXCLUSIVE ROOM
                # --------------------------------------

                if (
                    existing_room.access_type
                    == "exclusive"
                ):

                    raise ValidationError({
                        "room_number": (

                            f"Room {room_number} of "
                            f"{building.building_name} "
                            f"is already allocated to "
                            f"{department_names} "
                            f"as an Exclusive room. "
                            f"Edit the existing room to modify "
                            f"its department allocation."
                        )
                    })


                # --------------------------------------
                # EXISTING SHARED ROOM
                # --------------------------------------

                raise ValidationError({
                    "room_number": (

                        f"Room {room_number} of "
                        f"{building.building_name} "
                        f"is already allocated to "
                        f"{department_names} "
                        f"as a Shared room. "
                        f"Edit the existing room to modify "
                        f"its department allocation."
                    )
                })


        # ==============================================
        # DEPARTMENT REQUIRED
        # ==============================================

        if not departments:

            raise ValidationError({
                "departments": (
                    "Please select at least one department."
                )
            })


        department_count = (
            departments.count()
        )


        # ==============================================
        # EXCLUSIVE
        #
        # Exactly one Department.
        # ==============================================

        if access_type == "exclusive":

            if department_count != 1:

                raise ValidationError({
                    "departments": (
                        "An Exclusive room can be allocated "
                        "to exactly one department only."
                    )
                })


        # ==============================================
        # SHARED
        #
        # At least two Departments.
        # ==============================================

        elif access_type == "shared":

            if department_count < 2:

                raise ValidationError({
                    "departments": (
                        "A Shared room must be allocated "
                        "to at least two departments."
                    )
                })


        return cleaned_data


# ======================================================
# ROOM ADMIN
# ======================================================

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):

    form = RoomAdminForm


    # ==================================================
    # LIST DISPLAY
    #
    # One physical Room = one row.
    #
    # Shared example:
    #
    # 101 | Building 4 | Shared | CSE, ECE
    # ==================================================

    list_display = (
        "room_number",
        "get_building_name",
        "get_building_number",
        "access_type",
        "get_departments",
        "room_type",
        "capacity",
        "is_active",
    )


    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "access_type",
        "departments",
        "building",
        "room_type",
        "is_active",
    )


    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "room_number",
        "building__building_name",
        "building__building_number",
        "departments__name",
    )


    # ==================================================
    # ORDERING
    # ==================================================

    ordering = (
        "building__building_name",
        "building__building_number",
        "room_number",
    )


    # ==================================================
    # PERFORMANCE
    # ==================================================

    list_select_related = (
        "building",
    )


    list_editable = (
        "is_active",
    )


    list_per_page = 25


    # ==================================================
    # ADD / EDIT ROOM FORM
    # ==================================================

    fieldsets = (

        (
            "Room Information",
            {
                "fields": (
                    "building",
                    "room_number",
                    "room_type",
                    "capacity",
                )
            },
        ),

        (
            "Room Access & Department Allocation",
            {
                "fields": (
                    "access_type",
                    "departments",
                ),

                "description": (
                    "Exclusive: select exactly one department. "
                    "Shared: select two or more departments."
                ),
            },
        ),

        (
            "Room Status",
            {
                "fields": (
                    "is_active",
                ),

                "description": (
                    "An inactive room remains saved but "
                    "is not available for timetable generation."
                ),
            },
        ),
    )


    # ==================================================
    # BUILDING NAME COLUMN
    # ==================================================

    @admin.display(
        description="Building Name",
        ordering="building__building_name",
    )
    def get_building_name(
        self,
        obj,
    ):

        return obj.building.building_name


    # ==================================================
    # BUILDING NUMBER COLUMN
    # ==================================================

    @admin.display(
        description="Building Number",
        ordering="building__building_number",
    )
    def get_building_number(
        self,
        obj,
    ):

        return obj.building.building_number


    # ==================================================
    # DEPARTMENTS COLUMN
    #
    # Exclusive:
    # CSE
    #
    # Shared:
    # CSE, ECE, EE
    # ==================================================

    @admin.display(
        description="Department(s)"
    )
    def get_departments(
        self,
        obj,
    ):

        department_names = (
            obj.departments
            .order_by("name")
            .values_list(
                "name",
                flat=True,
            )
        )

        return (
            ", ".join(
                department_names
            )
            or
            "Not Assigned"
        )


# ======================================================
# SECTION ADMIN FORM
#
# Flow:
#
# Department
#     ↓
# Corresponding Programs
#     ↓
# Section Information
# ======================================================

class SectionAdminForm(forms.ModelForm):

    # Department is only a helper field.
    #
    # Actual database relationship:
    #
    # Section -> Program -> Department

    department = forms.ModelChoiceField(
        queryset=Department.objects.all().order_by(
            "name"
        ),
        required=True,
        label="Department",
        empty_label="Select Department",
    )

    program = ProgramChoiceField(
        queryset=Program.objects.none(),
        required=True,
        label="Program",
        empty_label="Select Department First",
        widget=ProgramSelect(),
    )

    class Meta:

        model = Section

        fields = "__all__"


    # ==================================================
    # JAVASCRIPT
    #
    # Location:
    # static/js/adminProgramFilter.js
    # ==================================================

    class Media:

        js = (
            "js/adminProgramFilter.js",
        )


    # ==================================================
    # INITIALIZE FORM
    # ==================================================

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(
            *args,
            **kwargs,
        )

        current_program_id = None


        # ==============================================
        # EDIT EXISTING SECTION
        # ==============================================

        if (
            self.instance
            and self.instance.pk
            and self.instance.program_id
        ):

            current_program_id = (
                self.instance.program_id
            )

            self.fields["department"].initial = (
                self.instance.program.department_id
            )


        # ==============================================
        # PROGRAM QUERYSET
        # ==============================================

        if current_program_id:

            program_queryset = Program.objects.filter(
                Q(is_active=True)
                |
                Q(pk=current_program_id)
            )

        else:

            program_queryset = Program.objects.filter(
                is_active=True
            )


        self.fields["program"].queryset = (
            program_queryset
            .select_related(
                "department"
            )
            .order_by(
                "department__name",
                "name",
            )
        )


        # ==============================================
        # EMPTY LABEL
        # ==============================================

        if current_program_id:

            self.fields["program"].empty_label = (
                "Select Program"
            )

        else:

            self.fields["program"].empty_label = (
                "Select Department First"
            )


    # ==================================================
    # BACKEND VALIDATION
    # ==================================================

    def clean(self):

        cleaned_data = super().clean()

        department = cleaned_data.get(
            "department"
        )

        program = cleaned_data.get(
            "program"
        )


        # ==============================================
        # PROGRAM MUST BELONG TO SELECTED DEPARTMENT
        # ==============================================

        if (
            department
            and program
            and program.department_id != department.id
        ):

            raise ValidationError({
                "program": (
                    "The selected program does not belong "
                    "to the selected department."
                )
            })


        return cleaned_data


# ======================================================
# SECTION ADMIN
# ======================================================

@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):

    form = SectionAdminForm


    # ==================================================
    # LIST COLUMNS
    # ==================================================

    list_display = (
        "section_name",
        "get_department",
        "get_program",
        "year",
        "semester",
        "max_daily_hours",
        "max_weekly_hours",
        "is_active",
    )


    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "program__department",
        "program",
        "year",
        "semester",
        "is_active",
    )


    # ==================================================
    # SEARCH
    #
    # Program code removed.
    # ==================================================

    search_fields = (
        "section_name",
        "program__name",
        "program__department__name",
    )


    # ==================================================
    # ORDERING
    # ==================================================

    ordering = (
        "program__department__name",
        "program__name",
        "year",
        "semester",
        "section_name",
    )


    # ==================================================
    # PERFORMANCE
    # ==================================================

    list_select_related = (
        "program",
        "program__department",
    )


    list_editable = (
        "is_active",
    )


    list_per_page = 25


    # ==================================================
    # ADD / EDIT SECTION FORM
    # ==================================================

    fieldsets = (

        (
            "Department & Program",
            {
                "fields": (
                    "department",
                    "program",
                ),

                "description": (
                    "Select a department first. "
                    "The Program dropdown will automatically "
                    "show only programs belonging to that department."
                ),
            },
        ),

        (
            "Section Information",
            {
                "fields": (
                    "year",
                    "semester",
                    "section_name",
                )
            },
        ),

        (
            "Scheduling Limits",
            {
                "fields": (
                    "max_daily_hours",
                    "max_weekly_hours",
                )
            },
        ),

        (
            "Status",
            {
                "fields": (
                    "is_active",
                )
            },
        ),
    )


    # ==================================================
    # DEPARTMENT COLUMN
    # ==================================================

    @admin.display(
        description="Department",
        ordering="program__department__name",
    )
    def get_department(
        self,
        obj,
    ):

        if (
            obj.program
            and obj.program.department
        ):

            return obj.program.department.name

        return "Not Assigned"


    # ==================================================
    # PROGRAM COLUMN
    # ==================================================

    @admin.display(
        description="Program",
        ordering="program__name",
    )
    def get_program(
        self,
        obj,
    ):

        if obj.program:

            return obj.program.name

        return "Not Assigned"


# ======================================================
# TIME SLOT ADMIN
# ======================================================

@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):

    list_display = (
        "day",
        "start_time",
        "end_time",
    )

    list_filter = (
        "day",
    )

    ordering = (
        "day",
        "start_time",
    )

    list_per_page = 30


# ======================================================
# TIMETABLE ADMIN
# ======================================================

@admin.register(TimeTable)
class TimeTableAdmin(admin.ModelAdmin):

    list_display = (
        "section",
        "time_slot",
        "subject",
        "teacher",
        "assistant_teacher",
        "room",
        "is_lunch",
    )


    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "is_lunch",
        "section__program__department",
        "section__program",
        "section__year",
        "section__semester",
        "time_slot__day",
    )


    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "subject__subject_name",
        "subject__subject_code",
        "teacher__name",
        "section__section_name",
        "section__program__name",
        "room__room_number",
    )


    # ==================================================
    # PERFORMANCE
    # ==================================================

    list_select_related = (
        "section",
        "section__program",
        "section__program__department",
        "subject",
        "teacher",
        "assistant_teacher",
        "room",
        "time_slot",
    )


    list_per_page = 50

# ======================================================
# SECTION SUBJECT TEACHER ADMIN FORM
# ======================================================

class SectionSubjectTeacherAdminForm(forms.ModelForm):

    department = forms.ModelChoiceField(
        queryset=Department.objects.all().order_by(
            "name"
        ),
        required=True,
        empty_label="Select Department",
        label="Department",
    )

    program = forms.ModelChoiceField(
        queryset=Program.objects.none(),
        required=True,
        empty_label="Select Program",
        label="Program",
    )

    semester = forms.ChoiceField(
        choices=[
            ("", "Select Semester"),
        ],
        required=True,
        label="Semester",
    )

    class Meta:

        model = SectionSubjectTeacher

        fields = (
            "department",
            "program",
            "semester",
            "section",
            "subject",
            "teacher",
            "assistant_teacher",
        )


    # ==================================================
    # FORM INITIALIZATION
    # ==================================================

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(
            *args,
            **kwargs,
        )

        # ==============================================
        # GIVE JAVASCRIPT THE CORRECT DJANGO AJAX URL
        # ==============================================

        app_label = (
            self._meta.model._meta.app_label
        )

        model_name = (
            self._meta.model._meta.model_name
        )

        options_url = reverse(
            (
                f"admin:"
                f"{app_label}_"
                f"{model_name}_ajax_options"
            )
        )

        self.fields[
            "department"
        ].widget.attrs[
            "data-options-url"
        ] = options_url


        # ==============================================
        # DEFAULT EMPTY DEPENDENT FIELDS
        # ==============================================

        self.fields[
            "program"
        ].queryset = Program.objects.none()

        self.fields[
            "section"
        ].queryset = Section.objects.none()

        self.fields[
            "subject"
        ].queryset = Subject.objects.none()

        self.fields[
            "teacher"
        ].queryset = Teacher.objects.none()

        self.fields[
            "assistant_teacher"
        ].queryset = Teacher.objects.none()


        self.fields[
            "section"
        ].empty_label = "Select Section"

        self.fields[
            "subject"
        ].empty_label = "Select Subject"

        self.fields[
            "teacher"
        ].empty_label = "Select Teacher"

        self.fields[
            "assistant_teacher"
        ].empty_label = "No Assistant Teacher"


        # ==============================================
        # CURRENT VALUES
        # ==============================================

        department_id = None

        program_id = None

        semester_value = None

        section_id = None

        subject_id = None


        # ==============================================
        # EDIT PAGE VALUES
        # ==============================================

        if (
            self.instance
            and self.instance.pk
            and self.instance.section_id
        ):

            current_section = (
                self.instance.section
            )

            department_id = (
                current_section
                .program
                .department_id
            )

            program_id = (
                current_section.program_id
            )

            semester_value = str(
                current_section.semester
            )

            section_id = (
                current_section.id
            )

            subject_id = (
                self.instance.subject_id
            )


            self.initial[
                "department"
            ] = department_id

            self.initial[
                "program"
            ] = program_id

            self.initial[
                "semester"
            ] = semester_value


        # ==============================================
        # POSTED FORM VALUES
        # ==============================================

        if self.is_bound:

            department_id = (
                self.data.get(
                    "department"
                )
                or department_id
            )

            program_id = (
                self.data.get(
                    "program"
                )
                or program_id
            )

            semester_value = (
                self.data.get(
                    "semester"
                )
                or semester_value
            )

            section_id = (
                self.data.get(
                    "section"
                )
                or section_id
            )

            subject_id = (
                self.data.get(
                    "subject"
                )
                or subject_id
            )


        # ==============================================
        # PROGRAMS FOR SELECTED DEPARTMENT
        #
        # Needed for edit page and failed POST.
        # AJAX handles normal dropdown change.
        # ==============================================

        if department_id:

            self.fields[
                "program"
            ].queryset = (
                Program.objects.filter(
                    department_id=department_id,
                    is_active=True,
                )
                .order_by(
                    "name"
                )
            )


        # ==============================================
        # SEMESTERS FOR SELECTED PROGRAM
        # ==============================================

        if program_id:

            semester_values = (
                Section.objects.filter(
                    program_id=program_id,
                    is_active=True,
                )
                .order_by(
                    "semester"
                )
                .values_list(
                    "semester",
                    flat=True,
                )
                .distinct()
            )

            self.fields[
                "semester"
            ].choices = [

                (
                    "",
                    "Select Semester",
                ),

                *[
                    (
                        str(semester),
                        f"Semester {semester}",
                    )
                    for semester
                    in semester_values
                ],
            ]


        # ==============================================
        # SECTIONS FOR PROGRAM + SEMESTER
        # ==============================================

        if (
            program_id
            and semester_value
        ):

            self.fields[
                "section"
            ].queryset = (
                Section.objects.filter(
                    program_id=program_id,
                    semester=semester_value,
                    is_active=True,
                )
                .select_related(
                    "program",
                    "program__department",
                )
                .order_by(
                    "year",
                    "section_name",
                )
            )


        # ==============================================
        # GET SELECTED SECTION
        # ==============================================

        selected_section = None

        if section_id:

            selected_section = (
                Section.objects
                .select_related(
                    "program",
                    "program__department",
                )
                .filter(
                    id=section_id
                )
                .first()
            )


        # ==============================================
        # SUBJECTS FOR SELECTED SECTION
        #
        # Same Program + Year + Semester
        # ==============================================

        if selected_section:

            self.fields[
                "subject"
            ].queryset = (
                Subject.objects.filter(
                    program=(
                        selected_section.program
                    ),
                    year=(
                        selected_section.year
                    ),
                    semester=(
                        selected_section.semester
                    ),
                )
                .order_by(
                    "subject_name"
                )
            )


        # ==============================================
        # GET SELECTED SUBJECT
        # ==============================================

        selected_subject = None

        if subject_id:

            selected_subject = (
                Subject.objects
                .select_related(
                    "program",
                    "program__department",
                )
                .filter(
                    id=subject_id
                )
                .first()
            )


        # ==============================================
        # ELIGIBLE TEACHERS
        #
        # Teacher must:
        # 1. Belong to same Department
        # 2. Have selected Subject
        # ==============================================

        if selected_subject:

            eligible_teachers = (
                Teacher.objects.filter(
                    department=(
                        selected_subject
                        .program
                        .department
                    ),
                    subjects=(
                        selected_subject
                    ),
                )
                .distinct()
                .order_by(
                    "name"
                )
            )

            self.fields[
                "teacher"
            ].queryset = eligible_teachers

            self.fields[
                "assistant_teacher"
            ].queryset = eligible_teachers


    # ==================================================
    # SERVER SIDE VALIDATION
    # ==================================================

    def clean(self):

        cleaned_data = (
            super().clean()
        )

        department = (
            cleaned_data.get(
                "department"
            )
        )

        program = (
            cleaned_data.get(
                "program"
            )
        )

        semester = (
            cleaned_data.get(
                "semester"
            )
        )

        section = (
            cleaned_data.get(
                "section"
            )
        )

        subject = (
            cleaned_data.get(
                "subject"
            )
        )

        teacher = (
            cleaned_data.get(
                "teacher"
            )
        )

        assistant_teacher = (
            cleaned_data.get(
                "assistant_teacher"
            )
        )


        # ==============================================
        # PROGRAM MUST BELONG TO DEPARTMENT
        # ==============================================

        if (
            department
            and program
            and program.department_id
            != department.id
        ):

            self.add_error(
                "program",
                (
                    "Selected Program does not "
                    "belong to the selected Department."
                ),
            )


        # ==============================================
        # SECTION MUST BELONG TO PROGRAM
        # ==============================================

        if (
            section
            and program
            and section.program_id
            != program.id
        ):

            self.add_error(
                "section",
                (
                    "Selected Section does not "
                    "belong to the selected Program."
                ),
            )


        # ==============================================
        # SECTION MUST BELONG TO SEMESTER
        # ==============================================

        if (
            section
            and semester
            and str(
                section.semester
            ) != str(
                semester
            )
        ):

            self.add_error(
                "section",
                (
                    "Selected Section does not "
                    "belong to the selected Semester."
                ),
            )


        # ==============================================
        # SUBJECT MUST MATCH SECTION
        # ==============================================

        if (
            section
            and subject
        ):

            valid_subject = (

                subject.program_id
                == section.program_id

                and

                subject.year
                == section.year

                and

                subject.semester
                == section.semester
            )

            if not valid_subject:

                self.add_error(
                    "subject",
                    (
                        "Selected Subject must belong "
                        "to the same Program, Year and "
                        "Semester as the Section."
                    ),
                )


        # ==============================================
        # MAIN TEACHER DEPARTMENT CHECK
        # ==============================================

        if (
            teacher
            and department
            and teacher.department_id
            != department.id
        ):

            self.add_error(
                "teacher",
                (
                    "Selected Teacher does not "
                    "belong to this Department."
                ),
            )


        # ==============================================
        # MAIN TEACHER SUBJECT CHECK
        # ==============================================

        if (
            teacher
            and subject
            and not teacher.subjects.filter(
                id=subject.id
            ).exists()
        ):

            self.add_error(
                "teacher",
                (
                    f"{teacher.name} is not "
                    f"assigned to teach "
                    f"{subject.subject_name}."
                ),
            )


        # ==============================================
        # ASSISTANT DEPARTMENT CHECK
        # ==============================================

        if (
            assistant_teacher
            and department
            and assistant_teacher.department_id
            != department.id
        ):

            self.add_error(
                "assistant_teacher",
                (
                    "Assistant Teacher does not "
                    "belong to this Department."
                ),
            )


        # ==============================================
        # ASSISTANT SUBJECT CHECK
        # ==============================================

        if (
            assistant_teacher
            and subject
            and not assistant_teacher
            .subjects
            .filter(
                id=subject.id
            )
            .exists()
        ):

            self.add_error(
                "assistant_teacher",
                (
                    f"{assistant_teacher.name} "
                    f"is not assigned to teach "
                    f"{subject.subject_name}."
                ),
            )


        # ==============================================
        # MAIN AND ASSISTANT CANNOT BE SAME
        # ==============================================

        if (
            teacher
            and assistant_teacher
            and teacher.id
            == assistant_teacher.id
        ):

            self.add_error(
                "assistant_teacher",
                (
                    "Main Teacher and Assistant "
                    "Teacher cannot be the same."
                ),
            )


        # ==============================================
        # ASSISTANT ONLY FOR LAB
        # ==============================================

        if (
            subject
            and assistant_teacher
        ):

            subject_type = str(
                subject.subject_type
                or ""
            ).strip().lower()

            if subject_type != "lab":

                self.add_error(
                    "assistant_teacher",
                    (
                        "Assistant Teacher can be "
                        "selected only for Lab Subjects."
                    ),
                )


        # ==============================================
        # DUPLICATE SECTION + SUBJECT CHECK
        # ==============================================

        if (
            section
            and subject
        ):

            duplicate = (
                SectionSubjectTeacher
                .objects
                .filter(
                    section=section,
                    subject=subject,
                )
            )

            if (
                self.instance
                and self.instance.pk
            ):

                duplicate = (
                    duplicate.exclude(
                        id=self.instance.id
                    )
                )

            if duplicate.exists():

                self.add_error(
                    "subject",
                    (
                        "This Subject is already "
                        "assigned for this Section."
                    ),
                )

        return cleaned_data

# ======================================================
# TEACHER WORKLOAD HELPERS
# ======================================================

def get_teacher_allocated_hours(
    teacher,
    exclude_assignment_id=None,
):

    # Main Teacher workload
    main_assignments = (
        SectionSubjectTeacher.objects.filter(
            teacher=teacher
        )
    )

    # Assistant Teacher workload
    assistant_assignments = (
        SectionSubjectTeacher.objects.filter(
            assistant_teacher=teacher
        )
    )

    # While editing, do not count the current
    # assignment again.
    if exclude_assignment_id:

        main_assignments = (
            main_assignments.exclude(
                id=exclude_assignment_id
            )
        )

        assistant_assignments = (
            assistant_assignments.exclude(
                id=exclude_assignment_id
            )
        )

    main_hours = (
        main_assignments.aggregate(
            total=Sum(
                "subject__weekly_hours"
            )
        ).get(
            "total"
        )
        or 0
    )

    assistant_hours = (
        assistant_assignments.aggregate(
            total=Sum(
                "subject__weekly_hours"
            )
        ).get(
            "total"
        )
        or 0
    )

    return (
        float(main_hours)
        +
        float(assistant_hours)
    )


# ======================================================
# TEACHER MAXIMUM WEEKLY CAPACITY
# ======================================================

def get_teacher_weekly_capacity(
    teacher,
):

    max_hours_per_day = float(
        teacher.max_hours_per_day
        or 0
    )

    working_days = float(
        teacher.working_days
        or 0
    )

    return (
        max_hours_per_day
        *
        working_days
    )


# ======================================================
# TEACHER REMAINING WEEKLY HOURS
# ======================================================

def get_teacher_remaining_hours(
    teacher,
    exclude_assignment_id=None,
):

    weekly_capacity = (
        get_teacher_weekly_capacity(
            teacher
        )
    )

    allocated_hours = (
        get_teacher_allocated_hours(
            teacher,
            exclude_assignment_id,
        )
    )

    remaining_hours = (
        weekly_capacity
        -
        allocated_hours
    )

    return max(
        remaining_hours,
        0,
    )


# ======================================================
# SECTION SUBJECT TEACHER ADMIN FORM
# ======================================================

class SectionSubjectTeacherAdminForm(
    forms.ModelForm
):

    # ==================================================
    # EXTRA CASCADING FIELDS
    # ==================================================

    department = forms.ModelChoiceField(
        queryset=(
            Department.objects.all()
            .order_by(
                "name"
            )
        ),
        required=True,
        empty_label="Select Department",
        label="Department",
    )

    program = forms.ModelChoiceField(
        queryset=Program.objects.none(),
        required=True,
        empty_label="Select Program",
        label="Program",
    )

    semester = forms.ChoiceField(
        choices=[
            (
                "",
                "Select Semester",
            ),
        ],
        required=True,
        label="Semester",
    )


    class Meta:

        model = (
            SectionSubjectTeacher
        )

        fields = (
            "department",
            "program",
            "semester",
            "section",
            "subject",
            "teacher",
            "assistant_teacher",
        )


    # ==================================================
    # INITIALIZE FORM
    # ==================================================

    def __init__(
        self,
        *args,
        **kwargs,
    ):

        super().__init__(
            *args,
            **kwargs,
        )

        # ==================================================
        # AJAX URL
        # ==================================================

        app_label = (
            self._meta.model._meta.app_label
        )

        model_name = (
            self._meta.model._meta.model_name
        )

        options_url = reverse(
            (
                f"admin:"
                f"{app_label}_"
                f"{model_name}_"
                f"ajax_options"
            )
        )

        self.fields[
            "department"
        ].widget.attrs[
            "data-options-url"
        ] = options_url


        # ==================================================
        # CURRENT ASSIGNMENT ID
        #
        # Required for edit mode.
        # ==================================================

        assignment_id = ""

        if (
            self.instance
            and self.instance.pk
        ):

            assignment_id = str(
                self.instance.pk
            )

        self.fields[
            "department"
        ].widget.attrs[
            "data-assignment-id"
        ] = assignment_id


        # ==================================================
        # DEFAULT EMPTY QUERYSETS
        # ==================================================

        self.fields[
            "program"
        ].queryset = (
            Program.objects.none()
        )

        self.fields[
            "section"
        ].queryset = (
            Section.objects.none()
        )

        self.fields[
            "subject"
        ].queryset = (
            Subject.objects.none()
        )

        self.fields[
            "teacher"
        ].queryset = (
            Teacher.objects.none()
        )

        self.fields[
            "assistant_teacher"
        ].queryset = (
            Teacher.objects.none()
        )


        # ==================================================
        # EMPTY LABELS
        # ==================================================

        self.fields[
            "section"
        ].empty_label = (
            "Select Section"
        )

        self.fields[
            "subject"
        ].empty_label = (
            "Select Subject"
        )

        self.fields[
            "teacher"
        ].empty_label = (
            "Select Teacher"
        )

        self.fields[
            "assistant_teacher"
        ].empty_label = (
            "No Assistant Teacher"
        )


        # ==================================================
        # CURRENT VALUES
        # ==================================================

        department_id = None

        program_id = None

        semester_value = None

        section_id = None

        subject_id = None


        # ==================================================
        # EDIT PAGE INITIAL VALUES
        # ==================================================

        if (
            self.instance
            and self.instance.pk
            and self.instance.section_id
        ):

            current_section = (
                self.instance.section
            )

            department_id = (
                current_section
                .program
                .department_id
            )

            program_id = (
                current_section.program_id
            )

            semester_value = str(
                current_section.semester
            )

            section_id = (
                current_section.id
            )

            subject_id = (
                self.instance.subject_id
            )

            self.initial[
                "department"
            ] = department_id

            self.initial[
                "program"
            ] = program_id

            self.initial[
                "semester"
            ] = semester_value


        # ==================================================
        # POSTED VALUES
        # ==================================================

        if self.is_bound:

            department_id = (
                self.data.get(
                    "department"
                )
                or department_id
            )

            program_id = (
                self.data.get(
                    "program"
                )
                or program_id
            )

            semester_value = (
                self.data.get(
                    "semester"
                )
                or semester_value
            )

            section_id = (
                self.data.get(
                    "section"
                )
                or section_id
            )

            subject_id = (
                self.data.get(
                    "subject"
                )
                or subject_id
            )


        # ==================================================
        # PROGRAMS BY DEPARTMENT
        # ==================================================

        if department_id:

            self.fields[
                "program"
            ].queryset = (
                Program.objects.filter(
                    department_id=department_id,
                    is_active=True,
                )
                .order_by(
                    "name"
                )
            )


        # ==================================================
        # SEMESTERS BY PROGRAM
        # ==================================================

        if program_id:

            semester_values = (
                Section.objects.filter(
                    program_id=program_id,
                    is_active=True,
                )
                .order_by(
                    "semester"
                )
                .values_list(
                    "semester",
                    flat=True,
                )
                .distinct()
            )

            self.fields[
                "semester"
            ].choices = [

                (
                    "",
                    "Select Semester",
                ),

                *[
                    (
                        str(semester),
                        f"Semester {semester}",
                    )

                    for semester
                    in semester_values
                ],
            ]


        # ==================================================
        # SECTIONS BY PROGRAM + SEMESTER
        # ==================================================

        if (
            program_id
            and semester_value
        ):

            self.fields[
                "section"
            ].queryset = (
                Section.objects.filter(
                    program_id=program_id,
                    semester=semester_value,
                    is_active=True,
                )
                .select_related(
                    "program",
                    "program__department",
                )
                .order_by(
                    "year",
                    "section_name",
                )
            )


        # ==================================================
        # GET SELECTED SECTION
        # ==================================================

        selected_section = None

        if section_id:

            selected_section = (
                Section.objects
                .select_related(
                    "program",
                    "program__department",
                )
                .filter(
                    id=section_id
                )
                .first()
            )


        # ==================================================
        # ONLY UNASSIGNED SUBJECTS FOR SECTION
        # ==================================================

        if selected_section:

            assigned_subjects = (
                SectionSubjectTeacher.objects.filter(
                    section=selected_section
                )
            )

            # When editing, keep the current Subject
            # available in the dropdown.
            if (
                self.instance
                and self.instance.pk
            ):

                assigned_subjects = (
                    assigned_subjects.exclude(
                        id=self.instance.pk
                    )
                )

            assigned_subject_ids = (
                assigned_subjects.values_list(
                    "subject_id",
                    flat=True,
                )
            )

            self.fields[
                "subject"
            ].queryset = (
                Subject.objects.filter(
                    program=(
                        selected_section.program
                    ),
                    year=(
                        selected_section.year
                    ),
                    semester=(
                        selected_section.semester
                    ),
                )
                .exclude(
                    id__in=assigned_subject_ids
                )
                .order_by(
                    "subject_name"
                )
            )


        # ==================================================
        # GET SELECTED SUBJECT
        # ==================================================

        selected_subject = None

        if subject_id:

            selected_subject = (
                Subject.objects
                .select_related(
                    "program",
                    "program__department",
                )
                .filter(
                    id=subject_id
                )
                .first()
            )


        # ==================================================
        # ELIGIBLE TEACHERS
        # ==================================================

        if selected_subject:

            eligible_teachers = (
                Teacher.objects.filter(

                    department=(
                        selected_subject
                        .program
                        .department
                    ),

                    subjects=(
                        selected_subject
                    ),

                )
                .distinct()
                .order_by(
                    "name"
                )
            )

            self.fields[
                "teacher"
            ].queryset = (
                eligible_teachers
            )

            self.fields[
                "assistant_teacher"
            ].queryset = (
                eligible_teachers
            )


    # ==================================================
    # FORM VALIDATION
    # ==================================================

    def clean(self):

        cleaned_data = (
            super().clean()
        )

        department = (
            cleaned_data.get(
                "department"
            )
        )

        program = (
            cleaned_data.get(
                "program"
            )
        )

        semester = (
            cleaned_data.get(
                "semester"
            )
        )

        section = (
            cleaned_data.get(
                "section"
            )
        )

        subject = (
            cleaned_data.get(
                "subject"
            )
        )

        teacher = (
            cleaned_data.get(
                "teacher"
            )
        )

        assistant_teacher = (
            cleaned_data.get(
                "assistant_teacher"
            )
        )


        # ==================================================
        # PROGRAM MUST BELONG TO DEPARTMENT
        # ==================================================

        if (
            department
            and program
            and program.department_id
            != department.id
        ):

            self.add_error(
                "program",
                (
                    "Selected Program does not "
                    "belong to the selected Department."
                ),
            )


        # ==================================================
        # SECTION MUST BELONG TO PROGRAM
        # ==================================================

        if (
            section
            and program
            and section.program_id
            != program.id
        ):

            self.add_error(
                "section",
                (
                    "Selected Section does not "
                    "belong to the selected Program."
                ),
            )


        # ==================================================
        # SECTION MUST BELONG TO SEMESTER
        # ==================================================

        if (
            section
            and semester
            and str(
                section.semester
            )
            != str(
                semester
            )
        ):

            self.add_error(
                "section",
                (
                    "Selected Section does not "
                    "belong to the selected Semester."
                ),
            )


        # ==================================================
        # SUBJECT MUST MATCH SECTION
        # ==================================================

        if (
            section
            and subject
        ):

            valid_subject = (

                subject.program_id
                == section.program_id

                and

                subject.year
                == section.year

                and

                subject.semester
                == section.semester

            )

            if not valid_subject:

                self.add_error(
                    "subject",
                    (
                        "Selected Subject must belong "
                        "to the same Program, Year and "
                        "Semester as the Section."
                    ),
                )


        # ==================================================
        # TEACHER MUST BELONG TO DEPARTMENT
        # ==================================================

        if (
            teacher
            and department
            and teacher.department_id
            != department.id
        ):

            self.add_error(
                "teacher",
                (
                    "Selected Teacher does not "
                    "belong to this Department."
                ),
            )


        # ==================================================
        # TEACHER MUST BE ELIGIBLE FOR SUBJECT
        # ==================================================

        if (
            teacher
            and subject
            and not teacher
            .subjects
            .filter(
                id=subject.id
            )
            .exists()
        ):

            self.add_error(
                "teacher",
                (
                    f"{teacher.name} is not "
                    f"assigned to teach "
                    f"{subject.subject_name}."
                ),
            )


        # ==================================================
        # ASSISTANT DEPARTMENT CHECK
        # ==================================================

        if (
            assistant_teacher
            and department
            and assistant_teacher.department_id
            != department.id
        ):

            self.add_error(
                "assistant_teacher",
                (
                    "Assistant Teacher does not "
                    "belong to this Department."
                ),
            )


        # ==================================================
        # ASSISTANT SUBJECT CHECK
        # ==================================================

        if (
            assistant_teacher
            and subject
            and not assistant_teacher
            .subjects
            .filter(
                id=subject.id
            )
            .exists()
        ):

            self.add_error(
                "assistant_teacher",
                (
                    f"{assistant_teacher.name} "
                    f"is not assigned to teach "
                    f"{subject.subject_name}."
                ),
            )


        # ==================================================
        # MAIN AND ASSISTANT CANNOT BE SAME
        # ==================================================

        if (
            teacher
            and assistant_teacher
            and teacher.id
            == assistant_teacher.id
        ):

            self.add_error(
                "assistant_teacher",
                (
                    "Main Teacher and Assistant "
                    "Teacher cannot be the same."
                ),
            )


        # ==================================================
        # ASSISTANT ONLY FOR LAB
        # ==================================================

        if (
            subject
            and assistant_teacher
        ):

            subject_type = str(
                subject.subject_type
                or ""
            ).strip().lower()

            if subject_type != "lab":

                self.add_error(
                    "assistant_teacher",
                    (
                        "Assistant Teacher can be "
                        "selected only for a Lab Subject."
                    ),
                )


        # ==================================================
        # DUPLICATE SECTION + SUBJECT
        # ==================================================

        if (
            section
            and subject
        ):

            duplicate = (
                SectionSubjectTeacher.objects.filter(
                    section=section,
                    subject=subject,
                )
            )

            if (
                self.instance
                and self.instance.pk
            ):

                duplicate = (
                    duplicate.exclude(
                        id=self.instance.pk
                    )
                )

            if duplicate.exists():

                self.add_error(
                    "subject",
                    (
                        "This Subject is already "
                        "assigned for this Section."
                    ),
                )


        # ==================================================
        # CURRENT ASSIGNMENT ID FOR WORKLOAD
        # ==================================================

        exclude_assignment_id = None

        if (
            self.instance
            and self.instance.pk
        ):

            exclude_assignment_id = (
                self.instance.pk
            )


        # ==================================================
        # MAIN TEACHER CAPACITY CHECK
        # ==================================================

        if (
            teacher
            and subject
        ):

            remaining_hours = (
                get_teacher_remaining_hours(
                    teacher,
                    exclude_assignment_id,
                )
            )

            required_hours = float(
                subject.weekly_hours
                or 0
            )

            if (
                required_hours
                >
                remaining_hours
            ):

                self.add_error(
                    "teacher",
                    (
                        f"{teacher.name} does not have "
                        f"enough remaining weekly capacity. "
                        f"Remaining: "
                        f"{remaining_hours:g} hours. "
                        f"Required: "
                        f"{required_hours:g} hours."
                    ),
                )


        # ==================================================
        # ASSISTANT CAPACITY CHECK
        # ==================================================

        if (
            assistant_teacher
            and subject
        ):

            remaining_hours = (
                get_teacher_remaining_hours(
                    assistant_teacher,
                    exclude_assignment_id,
                )
            )

            required_hours = float(
                subject.weekly_hours
                or 0
            )

            if (
                required_hours
                >
                remaining_hours
            ):

                self.add_error(
                    "assistant_teacher",
                    (
                        f"{assistant_teacher.name} "
                        f"does not have enough remaining "
                        f"weekly capacity. "
                        f"Remaining: "
                        f"{remaining_hours:g} hours. "
                        f"Required: "
                        f"{required_hours:g} hours."
                    ),
                )

        return cleaned_data


# ======================================================
# SECTION SUBJECT TEACHER ADMIN
# ======================================================

@admin.register(
    SectionSubjectTeacher
)
class SectionSubjectTeacherAdmin(
    admin.ModelAdmin
):

    form = (
        SectionSubjectTeacherAdminForm
    )


    # ==================================================
    # FORM LAYOUT
    # ==================================================

    fieldsets = (

        (
            "Academic Selection",
            {
                "fields": (
                    "department",
                    "program",
                    "semester",
                    "section",
                    "subject",
                ),
            },
        ),

        (
            "Teacher Allocation",
            {
                "fields": (
                    "teacher",
                    "assistant_teacher",
                ),
            },
        ),

    )


    # ==================================================
    # JAVASCRIPT FILE
    #
    # Actual location:
    # static/js/section_subject_teacher.js
    # ==================================================

    class Media:

        js = (
            "js/admin_section_subject_teacher.js",
        )


    # ==================================================
    # CUSTOM AJAX URL
    # ==================================================

    def get_urls(self):

        default_urls = (
            super().get_urls()
        )

        app_label = (
            self.model._meta.app_label
        )

        model_name = (
            self.model._meta.model_name
        )

        custom_urls = [

            path(
                "ajax/options/",

                self.admin_site.admin_view(
                    self.ajax_options
                ),

                name=(
                    f"{app_label}_"
                    f"{model_name}_"
                    f"ajax_options"
                ),
            ),

        ]

        return (
            custom_urls
            +
            default_urls
        )


    # ==================================================
    # AJAX OPTIONS
    # ==================================================

    def ajax_options(
        self,
        request,
    ):

        action = (
            request.GET.get(
                "action",
                "",
            )
        )

        results = []

        meta = {}


        # ==================================================
        # DEPARTMENT → PROGRAM
        # ==================================================

        if action == "programs":

            department_id = (
                request.GET.get(
                    "department"
                )
            )

            if department_id:

                programs = (
                    Program.objects.filter(
                        department_id=department_id,
                        is_active=True,
                    )
                    .order_by(
                        "name"
                    )
                )

                results = [

                    {
                        "id": program.id,
                        "text": program.name,
                    }

                    for program
                    in programs

                ]


        # ==================================================
        # PROGRAM → SEMESTER
        # ==================================================

        elif action == "semesters":

            program_id = (
                request.GET.get(
                    "program"
                )
            )

            if program_id:

                semesters = (
                    Section.objects.filter(
                        program_id=program_id,
                        is_active=True,
                    )
                    .order_by(
                        "semester"
                    )
                    .values_list(
                        "semester",
                        flat=True,
                    )
                    .distinct()
                )

                results = [

                    {
                        "id": semester,

                        "text": (
                            f"Semester "
                            f"{semester}"
                        ),
                    }

                    for semester
                    in semesters

                ]


        # ==================================================
        # PROGRAM + SEMESTER → SECTION
        # ==================================================

        elif action == "sections":

            program_id = (
                request.GET.get(
                    "program"
                )
            )

            semester = (
                request.GET.get(
                    "semester"
                )
            )

            if (
                program_id
                and semester
            ):

                sections = (
                    Section.objects.filter(
                        program_id=program_id,
                        semester=semester,
                        is_active=True,
                    )
                    .order_by(
                        "year",
                        "section_name",
                    )
                )

                results = [

                    {
                        "id": section.id,

                        "text": (
                            f"Year {section.year} "
                            f"- Section "
                            f"{section.section_name}"
                        ),
                    }

                    for section
                    in sections

                ]


        # ==================================================
        # SECTION → ONLY UNASSIGNED SUBJECTS
        # ==================================================

        elif action == "subjects":

            section_id = (
                request.GET.get(
                    "section"
                )
            )

            assignment_id = (
                request.GET.get(
                    "assignment_id"
                )
            )

            section = (
                Section.objects
                .select_related(
                    "program",
                    "program__department",
                )
                .filter(
                    id=section_id
                )
                .first()
            )

            if section:

                # Subjects already assigned
                # to this Section.
                assigned_subjects = (
                    SectionSubjectTeacher
                    .objects
                    .filter(
                        section=section
                    )
                )

                # On edit page keep current
                # assignment subject available.
                if assignment_id:

                    assigned_subjects = (
                        assigned_subjects.exclude(
                            id=assignment_id
                        )
                    )

                assigned_subject_ids = (
                    assigned_subjects
                    .values_list(
                        "subject_id",
                        flat=True,
                    )
                )

                subjects = (
                    Subject.objects.filter(
                        program=(
                            section.program
                        ),
                        year=(
                            section.year
                        ),
                        semester=(
                            section.semester
                        ),
                    )
                    .exclude(
                        id__in=(
                            assigned_subject_ids
                        )
                    )
                    .order_by(
                        "subject_name"
                    )
                )

                results = [

                    {
                        "id": subject.id,

                        "text": (
                            subject.subject_name

                            +

                            (
                                f" "
                                f"({subject.subject_code})"

                                if subject.subject_code

                                else ""
                            )
                        ),
                    }

                    for subject
                    in subjects

                ]


        # ==================================================
        # SUBJECT → TEACHERS WITH REMAINING HOURS
        # ==================================================

        elif action == "teachers":

            subject_id = (
                request.GET.get(
                    "subject"
                )
            )

            assignment_id = (
                request.GET.get(
                    "assignment_id"
                )
            )

            subject = (
                Subject.objects
                .select_related(
                    "program",
                    "program__department",
                )
                .filter(
                    id=subject_id
                )
                .first()
            )

            if subject:

                teachers = (
                    Teacher.objects.filter(

                        department=(
                            subject
                            .program
                            .department
                        ),

                        subjects=subject,

                    )
                    .distinct()
                    .order_by(
                        "name"
                    )
                )

                required_hours = float(
                    subject.weekly_hours
                    or 0
                )

                subject_type = str(
                    subject.subject_type
                    or ""
                ).strip().lower()

                meta = {

                    "required_hours":
                        required_hours,

                    "subject_type":
                        subject_type,

                }

                for teacher in teachers:

                    weekly_capacity = (
                        get_teacher_weekly_capacity(
                            teacher
                        )
                    )

                    allocated_hours = (
                        get_teacher_allocated_hours(
                            teacher,
                            assignment_id,
                        )
                    )

                    remaining_hours = max(
                        weekly_capacity
                        -
                        allocated_hours,
                        0,
                    )

                    can_assign = (
                        remaining_hours
                        >=
                        required_hours
                    )

                    if can_assign:

                        display_text = (

                            f"{teacher.name} "

                            f"— "

                            f"{remaining_hours:g} "
                            f"hrs remaining"

                        )

                    else:

                        display_text = (

                            f"{teacher.name} "

                            f"— "

                            f"{remaining_hours:g} "
                            f"hrs remaining "

                            f"(Insufficient)"

                        )

                    results.append(

                        {

                            "id":
                                teacher.id,

                            "text":
                                display_text,

                            "name":
                                teacher.name,

                            "weekly_capacity":
                                weekly_capacity,

                            "allocated_hours":
                                allocated_hours,

                            "remaining_hours":
                                remaining_hours,

                            "required_hours":
                                required_hours,

                            "can_assign":
                                can_assign,

                        }

                    )


        return JsonResponse(

            {

                "results":
                    results,

                "meta":
                    meta,

            }

        )


    # ==================================================
    # LIST DISPLAY
    # ==================================================

    list_display = (
        "get_department",
        "get_program",
        "get_year",
        "get_semester",
        "get_section",
        "get_subject",
        "teacher",
        "assistant_teacher",
    )


    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "section__program__department",
        "section__program",
        "section__year",
        "section__semester",
        "section",
        "subject",
        "teacher",
    )


    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "section__program__department__name",
        "section__program__name",
        "section__section_name",
        "subject__subject_name",
        "subject__subject_code",
        "teacher__name",
        "assistant_teacher__name",
    )


    # ==================================================
    # ORDERING
    # ==================================================

    ordering = (
        "section__program__department__name",
        "section__program__name",
        "section__year",
        "section__semester",
        "section__section_name",
        "subject__subject_name",
    )


    # ==================================================
    # PERFORMANCE
    # ==================================================

    list_select_related = (
        "section",
        "section__program",
        "section__program__department",
        "subject",
        "teacher",
        "assistant_teacher",
    )

    list_per_page = 25


    # ==================================================
    # DEPARTMENT
    # ==================================================

    @admin.display(
        description="Department",
        ordering=(
            "section__program__department__name"
        ),
    )
    def get_department(
        self,
        obj,
    ):

        return (
            obj.section
            .program
            .department
            .name
        )


    # ==================================================
    # PROGRAM
    # ==================================================

    @admin.display(
        description="Program",
        ordering=(
            "section__program__name"
        ),
    )
    def get_program(
        self,
        obj,
    ):

        return (
            obj.section
            .program
            .name
        )


    # ==================================================
    # YEAR
    # ==================================================

    @admin.display(
        description="Year",
        ordering="section__year",
    )
    def get_year(
        self,
        obj,
    ):

        return (
            f"Year "
            f"{obj.section.year}"
        )


    # ==================================================
    # SEMESTER
    # ==================================================

    @admin.display(
        description="Semester",
        ordering="section__semester",
    )
    def get_semester(
        self,
        obj,
    ):

        return (
            f"Semester "
            f"{obj.section.semester}"
        )


    # ==================================================
    # SECTION
    # ==================================================

    @admin.display(
        description="Section",
        ordering="section__section_name",
    )
    def get_section(
        self,
        obj,
    ):

        return (
            obj.section.section_name
        )


    # ==================================================
    # SUBJECT
    # ==================================================

    @admin.display(
        description="Subject",
        ordering="subject__subject_name",
    )
    def get_subject(
        self,
        obj,
    ):

        if obj.subject.subject_code:

            return (
                f"{obj.subject.subject_name} "
                f"({obj.subject.subject_code})"
            )

        return (
            obj.subject.subject_name
        )