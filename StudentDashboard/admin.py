from django import forms
from django.contrib import admin
from django.db.models import Q

from core.models import (
    CustomUser,
    Department,
    Program,
)

from HodDashboard.models import Section

from .models import Student


# ======================================================
# STUDENT USER SELECT WIDGET
#
# Adds:
#
# data-username
# data-department
#
# JavaScript uses these values to:
#
# 1. Filter Students by Department
# 2. Automatically display Username / Student Code
# ======================================================

class StudentUserSelect(forms.Select):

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

        user = getattr(
            value,
            "instance",
            None,
        )

        if user is not None:

            option["attrs"]["data-username"] = (
                user.username or ""
            )

            option["attrs"]["data-department"] = (
                str(user.department_id)
                if user.department_id
                else ""
            )

        return option


# ======================================================
# PROGRAM SELECT WIDGET
#
# Adds Department ID to every Program option.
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
# SECTION SELECT WIDGET
#
# Adds:
#
# data-program
# data-department
#
# JavaScript uses these values to show only Sections
# belonging to the selected Program and Department.
# ======================================================

class SectionSelect(forms.Select):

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

        section = getattr(
            value,
            "instance",
            None,
        )

        if section is not None:

            option["attrs"]["data-program"] = (
                str(section.program_id)
                if section.program_id
                else ""
            )

            option["attrs"]["data-department"] = (
                str(section.program.department_id)
                if section.program_id
                else ""
            )

        return option


# ======================================================
# STUDENT USER CHOICE FIELD
#
# Shows Student full name.
#
# Username is shown when full name is unavailable.
# ======================================================

class StudentUserChoiceField(forms.ModelChoiceField):

    def label_from_instance(self, obj):

        full_name = obj.get_full_name().strip()

        return (
            full_name
            or obj.username
        )


# ======================================================
# PROGRAM CHOICE FIELD
# ======================================================

class ProgramChoiceField(forms.ModelChoiceField):

    def label_from_instance(self, obj):

        return obj.name


# ======================================================
# SECTION CHOICE FIELD
# ======================================================

class SectionChoiceField(forms.ModelChoiceField):

    def label_from_instance(self, obj):

        return (
            f"Year {obj.year} - "
            f"Semester {obj.semester} - "
            f"Section {obj.section_name}"
        )


# ======================================================
# STUDENT ADMIN FORM
#
# Final flow:
#
# Department
#     ↓
# Student Name
#     ↓
# Username / Student Code
#     ↓
# Program
#     ↓
# Section
# ======================================================

class StudentAdminForm(forms.ModelForm):


    # ==================================================
    # DEPARTMENT FILTER
    #
    # Helper field only.
    #
    # It is used to filter Student Users and Programs.
    # ==================================================

    selected_department = forms.ModelChoiceField(
        queryset=Department.objects.none(),
        required=True,
        label="Department",
        empty_label="Select Department",
    )


    # ==================================================
    # STUDENT USER
    #
    # JavaScript shows only Students belonging to the
    # selected Department.
    # ==================================================

    student_user = StudentUserChoiceField(
        queryset=CustomUser.objects.none(),
        required=True,
        label="Student Name",
        empty_label="Select Department First",
        widget=StudentUserSelect(),
    )


    # ==================================================
    # READ-ONLY USERNAME / STUDENT CODE
    #
    # Username is automatically used as Student Code.
    # ==================================================

    username_display = forms.CharField(
        required=False,
        label="Username / Student Code",
        widget=forms.TextInput(
            attrs={
                "readonly": "readonly",
                "placeholder": "Select a Student first",
            }
        ),
        help_text=(
            "The Username is automatically used "
            "as the Student Code."
        ),
    )


    # ==================================================
    # PROGRAM FILTER
    #
    # Helper field only.
    #
    # Student does not store Program directly.
    #
    # Student → Section → Program
    # ==================================================

    program = ProgramChoiceField(
        queryset=Program.objects.none(),
        required=True,
        label="Program",
        empty_label="Select Department First",
        widget=ProgramSelect(),
    )


    # ==================================================
    # SECTION
    # ==================================================

    section = SectionChoiceField(
        queryset=Section.objects.none(),
        required=True,
        label="Section",
        empty_label="Select Program First",
        widget=SectionSelect(),
    )


    class Meta:

        model = Student

        fields = (
            "section",
        )


    # ==================================================
    # JAVASCRIPT
    # ==================================================

    class Media:

        js = (
            "js/adminStudentDepartmentFilter.js",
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


        current_user_id = None
        current_department_id = None
        current_program_id = None
        current_section_id = None


        # ==============================================
        # DEPARTMENT QUERYSET
        # ==============================================

        self.fields[
            "selected_department"
        ].queryset = Department.objects.order_by(
            "name"
        )


        # ==============================================
        # EDITING EXISTING STUDENT
        # ==============================================

        if (
            self.instance
            and self.instance.pk
        ):

            current_user_id = (
                self.instance.user_id
            )

            current_section_id = (
                self.instance.section_id
            )


            # ------------------------------------------
            # EXISTING USER INFORMATION
            # ------------------------------------------

            if self.instance.user:

                self.fields[
                    "student_user"
                ].initial = (
                    self.instance.user_id
                )

                self.fields[
                    "username_display"
                ].initial = (
                    self.instance.user.username
                )

                if self.instance.user.department_id:

                    current_department_id = (
                        self.instance.user.department_id
                    )

                    self.fields[
                        "selected_department"
                    ].initial = current_department_id


            # ------------------------------------------
            # EXISTING PROGRAM
            # ------------------------------------------

            if (
                self.instance.section
                and self.instance.section.program_id
            ):

                current_program_id = (
                    self.instance.section.program_id
                )


        # ==============================================
        # STUDENT USER QUERYSET
        #
        # Includes:
        #
        # 1. Users with role=student
        # 2. Users having a Department
        # 3. Users not linked to another Student
        # 4. Current Student User while editing
        # ==============================================

        student_users = (
            CustomUser.objects.filter(
                role="student",
                department__isnull=False,
            )
            .select_related(
                "department"
            )
        )


        if current_user_id:

            student_users = student_users.filter(
                Q(
                    student_profile__isnull=True
                )
                |
                Q(
                    pk=current_user_id
                )
            )

        else:

            student_users = student_users.filter(
                student_profile__isnull=True
            )


        self.fields[
            "student_user"
        ].queryset = student_users.order_by(
            "department__name",
            "first_name",
            "last_name",
            "username",
        )


        # ==============================================
        # PROGRAM QUERYSET
        #
        # JavaScript filters Programs by Department.
        # Existing Program is preserved while editing.
        # ==============================================

        if current_program_id:

            program_queryset = Program.objects.filter(
                Q(
                    is_active=True
                )
                |
                Q(
                    pk=current_program_id
                )
            )

        else:

            program_queryset = Program.objects.filter(
                is_active=True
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


        if current_program_id:

            self.fields[
                "program"
            ].initial = current_program_id

            self.fields[
                "program"
            ].empty_label = "Select Program"


        # ==============================================
        # SECTION QUERYSET
        #
        # Includes active Sections with Programs.
        # Existing Section remains available while edit.
        # ==============================================

        section_filter = Q(
            program__isnull=False,
            is_active=True,
        )


        if current_section_id:

            section_filter = (
                section_filter
                |
                Q(
                    pk=current_section_id
                )
            )


        self.fields[
            "section"
        ].queryset = (
            Section.objects.filter(
                section_filter
            )
            .select_related(
                "program",
                "program__department",
            )
            .order_by(
                "program__department__name",
                "program__name",
                "year",
                "semester",
                "section_name",
            )
        )


        if current_section_id:

            self.fields[
                "section"
            ].initial = current_section_id

            self.fields[
                "section"
            ].empty_label = "Select Section"


    # ==================================================
    # FORM VALIDATION
    # ==================================================

    def clean(self):

        cleaned_data = super().clean()


        selected_department = cleaned_data.get(
            "selected_department"
        )

        student_user = cleaned_data.get(
            "student_user"
        )

        program = cleaned_data.get(
            "program"
        )

        section = cleaned_data.get(
            "section"
        )


        # ==============================================
        # DEPARTMENT REQUIRED
        # ==============================================

        if not selected_department:

            self.add_error(
                "selected_department",
                "Please select a Department.",
            )


        # ==============================================
        # STUDENT USER REQUIRED
        # ==============================================

        if not student_user:

            return cleaned_data


        # ==============================================
        # ROLE MUST BE STUDENT
        # ==============================================

        if student_user.role != "student":

            self.add_error(
                "student_user",
                (
                    "The selected User is not registered "
                    "with the Student role."
                ),
            )


        # ==============================================
        # STUDENT MUST HAVE DEPARTMENT
        # ==============================================

        if not student_user.department:

            self.add_error(
                "student_user",
                (
                    "The selected Student User does not "
                    "have a Department assigned."
                ),
            )

            return cleaned_data


        # ==============================================
        # STUDENT MUST BELONG TO SELECTED DEPARTMENT
        # ==============================================

        if (
            selected_department
            and student_user.department_id
            != selected_department.id
        ):

            self.add_error(
                "student_user",
                (
                    "The selected Student does not belong "
                    "to the selected Department."
                ),
            )


        # ==============================================
        # ONE STUDENT PROFILE PER USER
        # ==============================================

        existing_student = Student.objects.filter(
            user=student_user
        )


        if (
            self.instance
            and self.instance.pk
        ):

            existing_student = (
                existing_student.exclude(
                    pk=self.instance.pk
                )
            )


        if existing_student.exists():

            self.add_error(
                "student_user",
                (
                    "This User already has a Student profile."
                ),
            )


        # ==============================================
        # PROGRAM MUST BELONG TO SELECTED DEPARTMENT
        # ==============================================

        if (
            program
            and selected_department
            and program.department_id
            != selected_department.id
        ):

            self.add_error(
                "program",
                (
                    "The selected Program does not belong "
                    "to the selected Department."
                ),
            )


        # ==============================================
        # SECTION VALIDATION
        # ==============================================

        if section:

            if not section.program_id:

                self.add_error(
                    "section",
                    (
                        "The selected Section does not "
                        "have a Program assigned."
                    ),
                )


            elif (
                program
                and section.program_id
                != program.id
            ):

                self.add_error(
                    "section",
                    (
                        "The selected Section does not belong "
                        "to the selected Program."
                    ),
                )


            elif (
                selected_department
                and section.program.department_id
                != selected_department.id
            ):

                self.add_error(
                    "section",
                    (
                        "The selected Section does not belong "
                        "to the selected Department."
                    ),
                )


        # ==============================================
        # STUDENT CODE DUPLICATE VALIDATION
        #
        # Username = Student Code
        # ==============================================

        username = student_user.username.strip()


        duplicate_student_code = Student.objects.filter(
            student_code__iexact=username
        )


        if (
            self.instance
            and self.instance.pk
        ):

            duplicate_student_code = (
                duplicate_student_code.exclude(
                    pk=self.instance.pk
                )
            )


        if duplicate_student_code.exists():

            self.add_error(
                "student_user",
                (
                    f"The Username / Student Code "
                    f"'{username}' is already assigned "
                    f"to another Student."
                ),
            )


        return cleaned_data


    # ==================================================
    # SAVE STUDENT
    #
    # Automatically copies:
    #
    # user
    # student_name
    # student_code
    # role
    # ==================================================

    def save(
        self,
        commit=True,
    ):

        student = super().save(
            commit=False
        )


        student_user = self.cleaned_data[
            "student_user"
        ]


        full_name = (
            student_user.get_full_name().strip()
        )


        student.user = student_user

        student.student_name = (
            full_name
            or student_user.username
        )

        student.student_code = (
            student_user.username
        )

        student.role = "student"


        if hasattr(
            student,
            "password_text"
        ):

            student.password_text = ""


        if commit:

            student.save()


        return student


# ======================================================
# STUDENT ADMIN
# ======================================================

@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):

    form = StudentAdminForm


    # ==================================================
    # LIST DISPLAY
    # ==================================================

    list_display = (
        "student_name",
        "get_student_identifier",
        "get_department",
        "get_program",
        "get_year",
        "get_semester",
        "get_section",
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
    )


    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "student_name",
        "student_code",
        "user__username",
        "user__first_name",
        "user__last_name",
        "user__email",
        "section__section_name",
        "section__program__name",
        "section__program__department__name",
    )


    # ==================================================
    # ORDERING
    # ==================================================

    ordering = (
        "student_name",
        "student_code",
    )


    # ==================================================
    # FORM LAYOUT
    # ==================================================

    fieldsets = (

        (
            "Student Information",
            {
                "fields": (
                    "selected_department",
                    "student_user",
                    "username_display",
                ),

                "description": (
                    "First select a Department. The Student "
                    "Name dropdown will then show only Student "
                    "Users from that Department. Username / "
                    "Student Code will be filled automatically."
                ),
            },
        ),


        (
            "Academic Assignment",
            {
                "fields": (
                    "program",
                    "section",
                ),

                "description": (
                    "The Program dropdown shows Programs under "
                    "the selected Department. The Section dropdown "
                    "shows Sections under the selected Program."
                ),
            },
        ),

    )


    list_per_page = 25


    # ==================================================
    # OPTIMIZED QUERYSET
    # ==================================================

    def get_queryset(
        self,
        request,
    ):

        queryset = super().get_queryset(
            request
        )

        return queryset.select_related(
            "user",
            "section",
            "section__program",
            "section__program__department",
        )


    # ==================================================
    # USERNAME / STUDENT CODE
    # ==================================================

    @admin.display(
        description="Username / Student Code",
        ordering="user__username",
    )
    def get_student_identifier(
        self,
        obj,
    ):

        if obj.user:

            return obj.user.username

        return (
            obj.student_code
            or "Not Assigned"
        )


    # ==================================================
    # DEPARTMENT
    # ==================================================

    @admin.display(
        description="Department",
        ordering="section__program__department__name",
    )
    def get_department(
        self,
        obj,
    ):

        if (
            obj.section
            and obj.section.program
            and obj.section.program.department
        ):

            return obj.section.program.department.name

        return "Not Assigned"


    # ==================================================
    # PROGRAM
    # ==================================================

    @admin.display(
        description="Program",
        ordering="section__program__name",
    )
    def get_program(
        self,
        obj,
    ):

        if (
            obj.section
            and obj.section.program
        ):

            return obj.section.program.name

        return "Not Assigned"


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

        if obj.section:

            return (
                f"Year {obj.section.year}"
            )

        return "Not Assigned"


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

        if obj.section:

            return (
                f"Semester {obj.section.semester}"
            )

        return "Not Assigned"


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

        if obj.section:

            return obj.section.section_name

        return "Not Assigned"