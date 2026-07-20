document.addEventListener("DOMContentLoaded", function () {

    const departmentSelect =
        document.getElementById(
            "id_selected_department"
        );

    const studentSelect =
        document.getElementById(
            "id_student_user"
        );

    const usernameInput =
        document.getElementById(
            "id_username_display"
        );

    const programSelect =
        document.getElementById(
            "id_program"
        );

    const sectionSelect =
        document.getElementById(
            "id_section"
        );


    if (
        !departmentSelect ||
        !studentSelect ||
        !programSelect ||
        !sectionSelect
    ) {

        console.error(
            "Student Admin filtering fields were not found."
        );

        return;
    }


    // ==================================================
    // INITIAL VALUES FOR EDIT PAGE
    // ==================================================

    const initialStudentId =
        studentSelect.value || "";

    const initialProgramId =
        programSelect.value || "";

    const initialSectionId =
        sectionSelect.value || "";


    // ==================================================
    // STORE ORIGINAL STUDENT OPTIONS
    // ==================================================

    const allStudentOptions = Array.from(
        studentSelect.options
    )
        .filter(function (option) {
            return option.value;
        })
        .map(function (option) {
            return option.cloneNode(true);
        });


    // ==================================================
    // STORE ORIGINAL PROGRAM OPTIONS
    // ==================================================

    const allProgramOptions = Array.from(
        programSelect.options
    )
        .filter(function (option) {
            return option.value;
        })
        .map(function (option) {
            return option.cloneNode(true);
        });


    // ==================================================
    // STORE ORIGINAL SECTION OPTIONS
    // ==================================================

    const allSectionOptions = Array.from(
        sectionSelect.options
    )
        .filter(function (option) {
            return option.value;
        })
        .map(function (option) {
            return option.cloneNode(true);
        });


    // ==================================================
    // CLEAR USERNAME
    // ==================================================

    function clearUsername() {

        if (usernameInput) {
            usernameInput.value = "";
        }
    }


    // ==================================================
    // UPDATE USERNAME / STUDENT CODE
    // ==================================================

    function updateUsername() {

        const option =
            studentSelect.options[
                studentSelect.selectedIndex
            ];


        if (
            !option ||
            !option.value
        ) {

            clearUsername();

            return;
        }


        if (usernameInput) {

            usernameInput.value =
                option.dataset.username || "";
        }
    }


    // ==================================================
    // FILTER STUDENTS BY DEPARTMENT
    // ==================================================

    function filterStudents(
        preserveInitial = false
    ) {

        const departmentId =
            departmentSelect.value;


        studentSelect.innerHTML = "";


        const placeholder =
            document.createElement("option");

        placeholder.value = "";

        placeholder.textContent = departmentId
            ? "Select Student"
            : "Select Department First";


        studentSelect.appendChild(
            placeholder
        );


        if (!departmentId) {

            clearUsername();

            return;
        }


        allStudentOptions.forEach(
            function (option) {

                const studentDepartment =
                    option.dataset.department || "";


                if (
                    studentDepartment === departmentId
                ) {

                    studentSelect.appendChild(
                        option.cloneNode(true)
                    );
                }
            }
        );


        if (
            preserveInitial &&
            initialStudentId
        ) {

            const studentExists = Array.from(
                studentSelect.options
            ).some(function (option) {

                return (
                    option.value === initialStudentId
                );
            });


            if (studentExists) {

                studentSelect.value =
                    initialStudentId;
            }
        }


        updateUsername();
    }


    // ==================================================
    // FILTER PROGRAMS BY DEPARTMENT
    // ==================================================

    function filterPrograms(
        preserveInitial = false
    ) {

        const departmentId =
            departmentSelect.value;


        programSelect.innerHTML = "";


        const placeholder =
            document.createElement("option");

        placeholder.value = "";

        placeholder.textContent = departmentId
            ? "Select Program"
            : "Select Department First";


        programSelect.appendChild(
            placeholder
        );


        if (!departmentId) {

            filterSections(false);

            return;
        }


        allProgramOptions.forEach(
            function (option) {

                const programDepartment =
                    option.dataset.department || "";


                if (
                    programDepartment === departmentId
                ) {

                    programSelect.appendChild(
                        option.cloneNode(true)
                    );
                }
            }
        );


        if (
            preserveInitial &&
            initialProgramId
        ) {

            const programExists = Array.from(
                programSelect.options
            ).some(function (option) {

                return (
                    option.value === initialProgramId
                );
            });


            if (programExists) {

                programSelect.value =
                    initialProgramId;
            }
        }


        filterSections(
            preserveInitial
        );
    }


    // ==================================================
    // FILTER SECTIONS BY PROGRAM
    // ==================================================

    function filterSections(
        preserveInitial = false
    ) {

        const departmentId =
            departmentSelect.value;

        const programId =
            programSelect.value;


        sectionSelect.innerHTML = "";


        const placeholder =
            document.createElement("option");

        placeholder.value = "";

        placeholder.textContent = programId
            ? "Select Section"
            : "Select Program First";


        sectionSelect.appendChild(
            placeholder
        );


        if (
            !departmentId ||
            !programId
        ) {

            return;
        }


        allSectionOptions.forEach(
            function (option) {

                const sectionDepartment =
                    option.dataset.department || "";

                const sectionProgram =
                    option.dataset.program || "";


                if (
                    sectionDepartment === departmentId &&
                    sectionProgram === programId
                ) {

                    sectionSelect.appendChild(
                        option.cloneNode(true)
                    );
                }
            }
        );


        if (
            preserveInitial &&
            initialSectionId
        ) {

            const sectionExists = Array.from(
                sectionSelect.options
            ).some(function (option) {

                return (
                    option.value === initialSectionId
                );
            });


            if (sectionExists) {

                sectionSelect.value =
                    initialSectionId;
            }
        }
    }


    // ==================================================
    // DEPARTMENT CHANGE
    // ==================================================

    departmentSelect.addEventListener(
        "change",
        function () {

            filterStudents(false);

            filterPrograms(false);

            clearUsername();
        }
    );


    // ==================================================
    // STUDENT CHANGE
    // ==================================================

    studentSelect.addEventListener(
        "change",
        updateUsername
    );


    // ==================================================
    // PROGRAM CHANGE
    // ==================================================

    programSelect.addEventListener(
        "change",
        function () {

            filterSections(false);
        }
    );


    // ==================================================
    // INITIAL PAGE LOAD
    // ==================================================

    filterStudents(true);

    filterPrograms(true);

    updateUsername();
});