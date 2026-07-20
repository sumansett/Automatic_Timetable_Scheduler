document.addEventListener("DOMContentLoaded", function () {

    // ==================================================
    // GET DEPARTMENT AND PROGRAM FIELDS
    // ==================================================

    const departmentSelect = document.getElementById(
        "id_department"
    );

    const programSelect = document.getElementById(
        "id_program"
    );


    // Stop if current page is not a Subject or Section form.
    if (!departmentSelect || !programSelect) {
        return;
    }


    // ==================================================
    // SAVE ALL ORIGINAL PROGRAM OPTIONS
    //
    // Example:
    //
    // value="1"
    // text="B.Tech CSE (BTCSE)"
    // department="1"
    //
    // value="2"
    // text="B.Tech Data Science (BTDS)"
    // department="1"
    // ==================================================

    const allProgramOptions = Array.from(
        programSelect.options
    ).map(function (option) {

        return {

            value: (
                option.value
            ),

            text: (
                option.textContent
            ),

            department: (
                option.dataset.department || ""
            ),

            selected: (
                option.selected
            ),
        };

    });


    // ==================================================
    // FILTER PROGRAM DROPDOWN
    // ==================================================

    function filterPrograms(
        resetSelection = false
    ) {

        const selectedDepartment = (
            departmentSelect.value
        );


        const currentProgram = (
            resetSelection
                ? ""
                : programSelect.value
        );


        // ==============================================
        // CLEAR CURRENT PROGRAM OPTIONS
        // ==============================================

        programSelect.innerHTML = "";


        // ==============================================
        // NO DEPARTMENT SELECTED
        //
        // Disable Program field.
        // ==============================================

        if (!selectedDepartment) {

            const placeholder = (
                document.createElement(
                    "option"
                )
            );


            placeholder.value = "";


            placeholder.textContent = (
                "Select Department First"
            );


            programSelect.appendChild(
                placeholder
            );


            programSelect.disabled = true;


            return;
        }


        // ==============================================
        // DEPARTMENT SELECTED
        //
        // Enable Program dropdown.
        // ==============================================

        programSelect.disabled = false;


        // ==============================================
        // ADD PLACEHOLDER
        // ==============================================

        const placeholder = (
            document.createElement(
                "option"
            )
        );


        placeholder.value = "";


        placeholder.textContent = (
            "Select Program"
        );


        programSelect.appendChild(
            placeholder
        );


        // ==============================================
        // ADD ONLY PROGRAMS OF SELECTED DEPARTMENT
        // ==============================================

        allProgramOptions.forEach(
            function (programData) {

                if (
                    programData.value
                    &&
                    programData.department
                    === selectedDepartment
                ) {

                    const option = (
                        document.createElement(
                            "option"
                        )
                    );


                    option.value = (
                        programData.value
                    );


                    option.textContent = (
                        programData.text
                    );


                    option.dataset.department = (
                        programData.department
                    );


                    // ----------------------------------
                    // EDITING EXISTING SUBJECT/SECTION
                    //
                    // Preserve currently selected Program.
                    // ----------------------------------

                    if (
                        programData.value
                        === currentProgram
                    ) {

                        option.selected = true;

                    }


                    programSelect.appendChild(
                        option
                    );
                }
            }
        );


        // ==============================================
        // NO PROGRAM EXISTS FOR DEPARTMENT
        // ==============================================

        if (
            programSelect.options.length === 1
        ) {

            programSelect.options[0].textContent = (
                "No Active Program Available"
            );

            programSelect.disabled = true;

        }
    }


    // ==================================================
    // DEPARTMENT CHANGE EVENT
    //
    // Example:
    //
    // CSE selected
    //     ↓
    // Only CSE Programs appear.
    //
    // ECE selected
    //     ↓
    // Previous Program selection is cleared.
    // Only ECE Programs appear.
    // ==================================================

    departmentSelect.addEventListener(
        "change",
        function () {

            filterPrograms(true);

        }
    );


    // ==================================================
    // INITIAL PAGE LOAD
    //
    // Important when:
    //
    // - Adding a new Subject
    // - Adding a new Section
    // - Editing an existing Subject
    // - Editing an existing Section
    // ==================================================

    filterPrograms(false);

});