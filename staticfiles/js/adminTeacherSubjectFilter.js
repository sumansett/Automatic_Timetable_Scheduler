document.addEventListener("DOMContentLoaded", function () {

    const departmentSelect =
        document.getElementById("id_selected_department");

    const teacherSelect =
        document.getElementById("id_teacher_user");

    const usernameInput =
        document.getElementById("id_username_display");

    const programSelect =
        document.getElementById("id_program");

    const subjectContainer =
        document.getElementById("id_subjects");


    if (!departmentSelect || !teacherSelect) {
        return;
    }


    // ==================================================
    // INITIAL VALUES FOR EDIT PAGE
    // ==================================================

    const initialTeacherValue =
        teacherSelect.value;

    const initialProgramValue =
        programSelect
            ? programSelect.value
            : "";


    // ==================================================
    // STORE ORIGINAL TEACHER OPTIONS
    // ==================================================

    const originalTeacherOptions = Array.from(
        teacherSelect.options
    ).map(function (option) {

        return option.cloneNode(true);

    });


    // ==================================================
    // STORE ORIGINAL PROGRAM OPTIONS
    // ==================================================

    const originalProgramOptions = programSelect
        ? Array.from(
            programSelect.options
        ).map(function (option) {

            return option.cloneNode(true);

        })
        : [];


    // ==================================================
    // SUBJECT LABELS
    // ==================================================

    const subjectLabels = subjectContainer
        ? Array.from(
            subjectContainer.querySelectorAll("label")
        )
        : [];


    // ==================================================
    // CLEAR USERNAME
    // ==================================================

    function clearTeacherInformation() {

        if (usernameInput) {
            usernameInput.value = "";
        }
    }


    // ==================================================
    // AUTOMATICALLY DISPLAY USERNAME
    // ==================================================

    function updateTeacherInformation() {

        const selectedOption =
            teacherSelect.options[
                teacherSelect.selectedIndex
            ];


        if (
            !selectedOption ||
            !selectedOption.value
        ) {

            clearTeacherInformation();

            return;
        }


        if (usernameInput) {

            usernameInput.value =
                selectedOption.dataset.username || "";
        }
    }


    // ==================================================
    // FILTER TEACHERS BY DEPARTMENT
    // ==================================================

    function filterTeachers(
        preserveInitialValue = false
    ) {

        const departmentId =
            departmentSelect.value;


        teacherSelect.innerHTML = "";


        const emptyOption =
            document.createElement("option");

        emptyOption.value = "";

        emptyOption.textContent = departmentId
            ? "Select Teacher"
            : "Select Department First";


        teacherSelect.appendChild(
            emptyOption
        );


        if (!departmentId) {

            teacherSelect.value = "";

            clearTeacherInformation();

            return;
        }


        originalTeacherOptions.forEach(
            function (originalOption) {

                if (!originalOption.value) {
                    return;
                }


                const teacherDepartment =
                    originalOption.dataset.department || "";


                if (
                    teacherDepartment === departmentId
                ) {

                    teacherSelect.appendChild(
                        originalOption.cloneNode(true)
                    );
                }
            }
        );


        if (
            preserveInitialValue &&
            initialTeacherValue
        ) {

            const teacherExists = Array.from(
                teacherSelect.options
            ).some(function (option) {

                return (
                    option.value ===
                    initialTeacherValue
                );
            });


            if (teacherExists) {

                teacherSelect.value =
                    initialTeacherValue;

            } else {

                teacherSelect.value = "";
            }

        } else {

            teacherSelect.value = "";
        }


        updateTeacherInformation();
    }


    // ==================================================
    // FILTER PROGRAMS BY DEPARTMENT
    // ==================================================

    function filterPrograms(
        preserveInitialValue = false
    ) {

        if (!programSelect) {
            return;
        }


        const departmentId =
            departmentSelect.value;


        programSelect.innerHTML = "";


        const emptyOption =
            document.createElement("option");

        emptyOption.value = "";

        emptyOption.textContent = departmentId
            ? "Select Program"
            : "Select Department First";


        programSelect.appendChild(
            emptyOption
        );


        if (!departmentId) {

            hideAllSubjects();

            return;
        }


        originalProgramOptions.forEach(
            function (originalOption) {

                if (!originalOption.value) {
                    return;
                }


                const programDepartment =
                    originalOption.dataset.department || "";


                if (
                    programDepartment === departmentId
                ) {

                    programSelect.appendChild(
                        originalOption.cloneNode(true)
                    );
                }
            }
        );


        if (
            preserveInitialValue &&
            initialProgramValue
        ) {

            const programExists = Array.from(
                programSelect.options
            ).some(function (option) {

                return (
                    option.value ===
                    initialProgramValue
                );
            });


            if (programExists) {

                programSelect.value =
                    initialProgramValue;

            } else {

                programSelect.value = "";
            }

        } else {

            programSelect.value = "";
        }


        filterSubjects();
    }


    // ==================================================
    // HIDE ALL SUBJECTS
    // ==================================================

    function hideAllSubjects() {

        subjectLabels.forEach(
            function (label) {

                label.style.display = "none";

            }
        );
    }


    // ==================================================
    // FILTER SUBJECTS BY DEPARTMENT AND PROGRAM
    // ==================================================

    function filterSubjects() {

        if (!programSelect) {
            return;
        }


        const departmentId =
            departmentSelect.value;

        const programId =
            programSelect.value;


        subjectLabels.forEach(
            function (label) {

                const checkbox =
                    label.querySelector(
                        'input[type="checkbox"]'
                    );


                if (!checkbox) {
                    return;
                }


                const subjectDepartment =
                    checkbox.dataset.department || "";

                const subjectProgram =
                    checkbox.dataset.program || "";


                const shouldShow =
                    departmentId &&
                    programId &&
                    subjectDepartment === departmentId &&
                    subjectProgram === programId;


                /*
                 * Checked Subjects from other Programs remain
                 * selected even while they are hidden.
                 */

                label.style.display =
                    shouldShow
                        ? ""
                        : "none";
            }
        );
    }


    // ==================================================
    // DEPARTMENT CHANGE
    // ==================================================

    departmentSelect.addEventListener(
        "change",
        function () {

            filterTeachers(false);

            filterPrograms(false);

            clearTeacherInformation();
        }
    );


    // ==================================================
    // TEACHER CHANGE
    // ==================================================

    teacherSelect.addEventListener(
        "change",
        function () {

            updateTeacherInformation();

        }
    );


    // ==================================================
    // PROGRAM CHANGE
    // ==================================================

    if (programSelect) {

        programSelect.addEventListener(
            "change",
            function () {

                filterSubjects();

            }
        );
    }


    // ==================================================
    // INITIAL LOAD
    // ==================================================

    filterTeachers(true);

    filterPrograms(true);

    updateTeacherInformation();
});