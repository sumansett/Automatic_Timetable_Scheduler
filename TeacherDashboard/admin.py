from django import forms
from django.contrib import admin
from django.db.models import Q

from core.models import (
    CustomUser,
    Department,
    Program,
)

from HodDashboard.models import Subject

from .models import Teacher


# ======================================================
# TEACHER USER SELECT WIDGET
#
# Adds Username and Department ID to every Teacher
# option. JavaScript uses these values for filtering.
# ======================================================

class TeacherUserSelect(forms.Select):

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
# SUBJECT CHECKBOX WIDGET
#
# Adds Program and Department information to every
# Subject checkbox.
# ======================================================

class SubjectCheckboxSelectMultiple(
    forms.CheckboxSelectMultiple
):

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

        subject = getattr(
            value,
            "instance",
            None,
        )

        if subject is not None:

            option["attrs"]["data-program"] = (
                str(subject.program_id)
                if subject.program_id
                else ""
            )

            option["attrs"]["data-department"] = (
                str(subject.program.department_id)
                if subject.program_id
                else ""
            )

        return option


# ======================================================
# TEACHER USER CHOICE FIELD
# ======================================================

class TeacherUserChoiceField(
    forms.ModelChoiceField
):

    def label_from_instance(self, obj):

        full_name = obj.get_full_name().strip()

        return (
            full_name
            or obj.username
        )


# ======================================================
# PROGRAM CHOICE FIELD
# ======================================================

class ProgramChoiceField(
    forms.ModelChoiceField
):

    def label_from_instance(self, obj):

        return obj.name


# ======================================================
# SUBJECT CHOICE FIELD
# ======================================================

class SubjectChoiceField(
    forms.ModelMultipleChoiceField
):

    def label_from_instance(self, obj):

        return (
            f"{obj.subject_name} "
            f"({obj.subject_code}) - "
            f"Year {obj.year} - "
            f"Semester {obj.semester}"
        )


# ======================================================
# TEACHER ADMIN FORM
#
# Final flow:
#
# Department
#     ↓
# Teacher Name
#     ↓
# Username
#     ↓
# Program
#     ↓
# Multiple Subjects
# ======================================================

class TeacherAdminForm(forms.ModelForm):


    # ==================================================
    # DEPARTMENT FILTER
    #
    # Helper field only.
    # The selected Department is used to filter Teacher
    # Users and Programs.
    # ==================================================

    selected_department = forms.ModelChoiceField(
        queryset=Department.objects.none(),
        required=True,
        label="Department",
        empty_label="Select Department",
    )


    # ==================================================
    # TEACHER NAME
    #
    # JavaScript shows only Teachers from the selected
    # Department.
    # ==================================================

    teacher_user = TeacherUserChoiceField(
        queryset=CustomUser.objects.none(),
        required=True,
        label="Teacher Name",
        empty_label="Select Department First",
        widget=TeacherUserSelect(),
    )


    # ==================================================
    # READ-ONLY USERNAME
    # ==================================================

    username_display = forms.CharField(
        required=False,
        label="Username",
        widget=forms.TextInput(
            attrs={
                "readonly": "readonly",
                "placeholder": "Select a Teacher",
            }
        ),
    )


    # ==================================================
    # PROGRAM FILTER
    #
    # Helper field only.
    # Program is not stored directly in Teacher.
    # ==================================================

    program = ProgramChoiceField(
        queryset=Program.objects.none(),
        required=False,
        label="Program",
        empty_label="Select Department First",
        widget=ProgramSelect(),
    )


    # ==================================================
    # SUBJECTS
    #
    # Teacher may select multiple Subjects.
    # ==================================================

    subjects = SubjectChoiceField(
        queryset=Subject.objects.none(),
        required=False,
        label="Subjects",
        widget=SubjectCheckboxSelectMultiple(),
    )


    class Meta:

        model = Teacher

        fields = (
            "subjects",
            "max_hours_per_day",
            "working_days",
        )


    # ==================================================
    # JAVASCRIPT
    # ==================================================

    class Media:

        js = (
            "js/adminTeacherSubjectFilter.js",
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
        current_subject_ids = []
        current_program_id = None


        # ==============================================
        # DEPARTMENT QUERYSET
        # ==============================================

        self.fields[
            "selected_department"
        ].queryset = Department.objects.order_by(
            "name"
        )


        # ==============================================
        # EDITING EXISTING TEACHER
        # ==============================================

        if (
            self.instance
            and self.instance.pk
        ):

            current_user_id = (
                self.instance.user_id
            )

            current_department_id = (
                self.instance.department_id
            )

            current_subject_ids = list(
                self.instance.subjects.values_list(
                    "id",
                    flat=True,
                )
            )


            # Existing Department dropdown value
            if current_department_id:

                self.fields[
                    "selected_department"
                ].initial = current_department_id


            # Existing Teacher User and Username
            if self.instance.user:

                self.fields[
                    "teacher_user"
                ].initial = (
                    self.instance.user_id
                )

                self.fields[
                    "username_display"
                ].initial = (
                    self.instance.user.username
                )


            # Use first selected Subject's Program
            first_subject = (
                self.instance.subjects
                .filter(
                    program__isnull=False
                )
                .select_related(
                    "program"
                )
                .order_by(
                    "program__name",
                    "subject_name",
                )
                .first()
            )

            if first_subject:

                current_program_id = (
                    first_subject.program_id
                )


        # ==============================================
        # TEACHER USER QUERYSET
        #
        # Includes:
        #
        # 1. Users with role=teacher
        # 2. Users having a Department
        # 3. Users not linked to another Teacher
        # 4. Current Teacher User while editing
        # ==============================================

        teacher_users = (
            CustomUser.objects.filter(
                role="teacher",
                department__isnull=False,
            )
            .select_related(
                "department"
            )
        )


        if current_user_id:

            teacher_users = teacher_users.filter(
                Q(
                    teacher_profile__isnull=True
                )
                |
                Q(
                    pk=current_user_id
                )
            )

        else:

            teacher_users = teacher_users.filter(
                teacher_profile__isnull=True
            )


        self.fields[
            "teacher_user"
        ].queryset = teacher_users.order_by(
            "department__name",
            "first_name",
            "last_name",
            "username",
        )


        # ==============================================
        # PROGRAM QUERYSET
        #
        # JavaScript filters Programs by selected
        # Department.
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
        # SUBJECT QUERYSET
        #
        # Subjects without a Program are excluded.
        # Existing selected Subjects are preserved.
        # ==============================================

        subject_filter = Q(
            program__isnull=False,
            program__is_active=True,
        )


        if current_subject_ids:

            subject_filter = (
                subject_filter
                |
                Q(
                    pk__in=current_subject_ids
                )
            )


        self.fields[
            "subjects"
        ].queryset = (
            Subject.objects.filter(
                subject_filter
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
                "subject_name",
            )
        )


    # ==================================================
    # FORM VALIDATION
    # ==================================================

    def clean(self):

        cleaned_data = super().clean()

        selected_department = cleaned_data.get(
            "selected_department"
        )

        teacher_user = cleaned_data.get(
            "teacher_user"
        )

        program = cleaned_data.get(
            "program"
        )

        subjects = cleaned_data.get(
            "subjects"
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
        # TEACHER USER REQUIRED
        # ==============================================

        if not teacher_user:

            return cleaned_data


        # ==============================================
        # ROLE MUST BE TEACHER
        # ==============================================

        if teacher_user.role != "teacher":

            self.add_error(
                "teacher_user",
                (
                    "The selected User is not registered "
                    "with the Teacher role."
                ),
            )


        # ==============================================
        # TEACHER MUST HAVE DEPARTMENT
        # ==============================================

        if not teacher_user.department:

            self.add_error(
                "teacher_user",
                (
                    "The selected Teacher User does not "
                    "have a Department assigned."
                ),
            )

            return cleaned_data


        # ==============================================
        # TEACHER MUST BELONG TO SELECTED DEPARTMENT
        # ==============================================

        if (
            selected_department
            and teacher_user.department_id
            != selected_department.id
        ):

            self.add_error(
                "teacher_user",
                (
                    "The selected Teacher does not belong "
                    "to the selected Department."
                ),
            )


        # ==============================================
        # ONE TEACHER PROFILE PER USER
        # ==============================================

        existing_teacher = Teacher.objects.filter(
            user=teacher_user
        )


        if (
            self.instance
            and self.instance.pk
        ):

            existing_teacher = (
                existing_teacher.exclude(
                    pk=self.instance.pk
                )
            )


        if existing_teacher.exists():

            self.add_error(
                "teacher_user",
                (
                    "This User already has a Teacher profile."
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
        # SUBJECT DEPARTMENT VALIDATION
        #
        # Teacher may teach Subjects from different
        # Programs, but all Programs must belong to the
        # Teacher's Department.
        # ==============================================

        if (
            subjects
            and selected_department
        ):

            invalid_subjects = []

            for subject in subjects:

                if not subject.program_id:

                    invalid_subjects.append(
                        subject.subject_name
                    )

                    continue


                if (
                    subject.program.department_id
                    != selected_department.id
                ):

                    invalid_subjects.append(
                        subject.subject_name
                    )


            if invalid_subjects:

                self.add_error(
                    "subjects",
                    (
                        "These Subjects do not belong to "
                        "the selected Department: "
                        + ", ".join(invalid_subjects)
                        + "."
                    ),
                )


        return cleaned_data


    # ==================================================
    # SAVE TEACHER
    #
    # User, name, Department and role are automatically
    # copied from the selected CustomUser.
    # ==================================================

    def save(
        self,
        commit=True,
    ):

        teacher = super().save(
            commit=False
        )

        teacher_user = self.cleaned_data[
            "teacher_user"
        ]

        full_name = (
            teacher_user.get_full_name().strip()
        )

        teacher.user = teacher_user

        teacher.name = (
            full_name
            or teacher_user.username
        )

        teacher.department = (
            teacher_user.department
        )

        teacher.role = "teacher"


        if commit:

            teacher.save()

            self.save_m2m()


        return teacher


# ======================================================
# TEACHER ADMIN
# ======================================================

@admin.register(Teacher)
class TeacherAdmin(admin.ModelAdmin):

    form = TeacherAdminForm


    # ==================================================
    # LIST DISPLAY
    # ==================================================

    list_display = (
        "name",
        "get_username",
        "department",
        "get_programs",
        "get_subjects",
        "max_hours_per_day",
        "working_days",
        "get_max_weekly_hours",
        "get_allotted_weekly_hours",
        "get_remaining_hours",
    )


    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "department",
        "subjects__program",
        "subjects",
        "working_days",
        "max_hours_per_day",
    )


    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "name",
        "user__username",
        "user__first_name",
        "user__last_name",
        "user__email",
        "department__name",
        "subjects__subject_name",
        "subjects__subject_code",
        "subjects__program__name",
    )


    # ==================================================
    # ORDERING
    # ==================================================

    ordering = (
        "department__name",
        "name",
    )


    # ==================================================
    # FORM LAYOUT
    # ==================================================

    fieldsets = (

        (
            "Teacher Information",
            {
                "fields": (
                    "selected_department",
                    "teacher_user",
                    "username_display",
                ),

                "description": (
                    "First select a Department. The Teacher "
                    "Name dropdown will show only Teacher Users "
                    "belonging to that Department. Username will "
                    "be filled automatically."
                ),
            },
        ),


        (
            "Program & Subject Assignment",
            {
                "fields": (
                    "program",
                    "subjects",
                ),

                "description": (
                    "Select a Program to show only its Subjects. "
                    "Previously selected Subjects from other "
                    "Programs remain selected."
                ),
            },
        ),


        (
            "Workload Information",
            {
                "fields": (
                    "max_hours_per_day",
                    "working_days",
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

        return (
            queryset
            .select_related(
                "user",
                "department",
            )
            .prefetch_related(
                "subjects",
                "subjects__program",
            )
            .distinct()
        )


    # ==================================================
    # USERNAME
    # ==================================================

    @admin.display(
        description="Username",
        ordering="user__username",
    )
    def get_username(
        self,
        obj,
    ):

        if obj.user:

            return obj.user.username

        return "Not Assigned"


    # ==================================================
    # PROGRAMS
    # ==================================================

    @admin.display(
        description="Program(s)"
    )
    def get_programs(
        self,
        obj,
    ):

        programs = (
            obj.subjects
            .filter(
                program__isnull=False
            )
            .values_list(
                "program__name",
                flat=True,
            )
            .distinct()
            .order_by(
                "program__name"
            )
        )

        return (
            ", ".join(programs)
            or "Not Assigned"
        )


    # ==================================================
    # SUBJECTS
    # ==================================================

    @admin.display(
        description="Subject(s)"
    )
    def get_subjects(
        self,
        obj,
    ):

        subject_names = []

        for subject in (
            obj.subjects
            .select_related(
                "program"
            )
            .order_by(
                "program__name",
                "semester",
                "subject_name",
            )
        ):

            if subject.program:

                subject_names.append(
                    (
                        f"{subject.subject_name} "
                        f"({subject.subject_code}) - "
                        f"{subject.program.name} - "
                        f"Semester {subject.semester}"
                    )
                )

            else:

                subject_names.append(
                    (
                        f"{subject.subject_name} "
                        f"({subject.subject_code})"
                    )
                )


        return (
            ", ".join(subject_names)
            or "Not Assigned"
        )


    # ==================================================
    # MAX WEEKLY HOURS
    # ==================================================

    @admin.display(
        description="Max Weekly Hours"
    )
    def get_max_weekly_hours(
        self,
        obj,
    ):

        return obj.max_weekly_hours()


    # ==================================================
    # ALLOTTED HOURS
    # ==================================================

    @admin.display(
        description="Allotted Hours"
    )
    def get_allotted_weekly_hours(
        self,
        obj,
    ):

        return obj.allotted_weekly_hours()


    # ==================================================
    # REMAINING HOURS
    # ==================================================

    @admin.display(
        description="Remaining Hours"
    )
    def get_remaining_hours(
        self,
        obj,
    ):

        return obj.remaining_hours()