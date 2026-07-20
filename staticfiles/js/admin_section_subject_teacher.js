(function () {

    "use strict";


    // ==================================================
    // INITIALIZE
    // ==================================================

    function initializeSectionSubjectTeacherAdmin() {

        const departmentSelect =
            document.getElementById(
                "id_department"
            );

        const programSelect =
            document.getElementById(
                "id_program"
            );

        const semesterSelect =
            document.getElementById(
                "id_semester"
            );

        const sectionSelect =
            document.getElementById(
                "id_section"
            );

        const subjectSelect =
            document.getElementById(
                "id_subject"
            );

        const teacherSelect =
            document.getElementById(
                "id_teacher"
            );

        const assistantSelect =
            document.getElementById(
                "id_assistant_teacher"
            );


        // ==================================================
        // CHECK FIELDS
        // ==================================================

        if (
            !departmentSelect ||
            !programSelect ||
            !semesterSelect ||
            !sectionSelect ||
            !subjectSelect ||
            !teacherSelect ||
            !assistantSelect
        ) {

            console.error(
                "Section Subject Teacher fields not found."
            );

            return;
        }


        // ==================================================
        // AJAX URL
        // ==================================================

        const optionsUrl =
            departmentSelect.dataset.optionsUrl;


        // ==================================================
        // CURRENT ASSIGNMENT ID
        //
        // Empty on Add page.
        // Contains ID on Edit page.
        // ==================================================

        const assignmentId =
            departmentSelect.dataset.assignmentId
            || "";


        if (!optionsUrl) {

            console.error(
                "AJAX options URL not found."
            );

            return;
        }


        // ==================================================
        // RESET NORMAL SELECT
        // ==================================================

        function resetSelect(
            element,
            placeholder,
            disabled = true
        ) {

            element.innerHTML = "";

            const option =
                document.createElement(
                    "option"
                );

            option.value = "";

            option.textContent =
                placeholder;

            option.selected = true;

            element.appendChild(
                option
            );

            element.disabled =
                disabled;
        }


        // ==================================================
        // POPULATE NORMAL SELECT
        //
        // IMPORTANT:
        // When no result exists, the dropdown itself
        // displays the supplied emptyMessage.
        // ==================================================

        function populateSelect(
            element,
            rows,
            placeholder,
            emptyMessage
        ) {

            element.innerHTML = "";


            // ==============================================
            // NO AVAILABLE RECORDS
            // ==============================================

            if (
                !rows ||
                rows.length === 0
            ) {

                const emptyOption =
                    document.createElement(
                        "option"
                    );

                emptyOption.value = "";

                emptyOption.textContent =
                    emptyMessage;

                emptyOption.selected = true;

                element.appendChild(
                    emptyOption
                );

                element.disabled = true;

                return;
            }


            // ==============================================
            // RECORDS AVAILABLE
            // ==============================================

            const placeholderOption =
                document.createElement(
                    "option"
                );

            placeholderOption.value = "";

            placeholderOption.textContent =
                placeholder;

            placeholderOption.selected = true;

            element.appendChild(
                placeholderOption
            );


            rows.forEach(
                function (row) {

                    const option =
                        document.createElement(
                            "option"
                        );

                    option.value =
                        String(
                            row.id
                        );

                    option.textContent =
                        row.text;

                    element.appendChild(
                        option
                    );

                }
            );


            element.disabled = false;
        }


        // ==================================================
        // AJAX REQUEST
        // ==================================================

        async function loadOptions(
            action,
            parameters
        ) {

            const url = new URL(
                optionsUrl,
                window.location.origin
            );


            url.searchParams.set(
                "action",
                action
            );


            Object.entries(
                parameters
            ).forEach(
                function (
                    [key, value]
                ) {

                    if (
                        value !== null &&
                        value !== undefined &&
                        value !== ""
                    ) {

                        url.searchParams.set(
                            key,
                            value
                        );
                    }

                }
            );


            try {

                const response =
                    await fetch(
                        url.toString(),
                        {
                            method: "GET",

                            credentials:
                                "same-origin",

                            cache:
                                "no-store",

                            headers: {

                                "X-Requested-With":
                                    "XMLHttpRequest",

                                "Accept":
                                    "application/json"

                            }
                        }
                    );


                if (!response.ok) {

                    const errorText =
                        await response.text();


                    console.error(
                        "AJAX Error:",
                        response.status,
                        errorText
                    );


                    return {
                        results: [],
                        meta: {}
                    };
                }


                return await response.json();


            } catch (error) {

                console.error(
                    "AJAX Request Error:",
                    error
                );


                return {
                    results: [],
                    meta: {}
                };
            }
        }


        // ==================================================
        // RESET TEACHER FIELDS
        // ==================================================

        function resetTeachers() {

            resetSelect(
                teacherSelect,
                "Select Teacher"
            );

            resetSelect(
                assistantSelect,
                "No Assistant Teacher"
            );

        }


        // ==================================================
        // DEPARTMENT
        //       ↓
        // PROGRAM
        // ==================================================

        departmentSelect.addEventListener(
            "change",
            async function () {

                resetSelect(
                    programSelect,
                    "Select Program"
                );

                resetSelect(
                    semesterSelect,
                    "Select Semester"
                );

                resetSelect(
                    sectionSelect,
                    "Select Section"
                );

                resetSelect(
                    subjectSelect,
                    "Select Subject"
                );

                resetTeachers();


                const departmentId =
                    departmentSelect.value;


                if (!departmentId) {
                    return;
                }


                const data =
                    await loadOptions(
                        "programs",
                        {
                            department:
                                departmentId
                        }
                    );


                populateSelect(
                    programSelect,
                    data.results || [],
                    "Select Program",
                    "No Program found for this Department"
                );

            }
        );


        // ==================================================
        // PROGRAM
        //       ↓
        // SEMESTER
        // ==================================================

        programSelect.addEventListener(
            "change",
            async function () {

                resetSelect(
                    semesterSelect,
                    "Select Semester"
                );

                resetSelect(
                    sectionSelect,
                    "Select Section"
                );

                resetSelect(
                    subjectSelect,
                    "Select Subject"
                );

                resetTeachers();


                const programId =
                    programSelect.value;


                if (!programId) {
                    return;
                }


                const data =
                    await loadOptions(
                        "semesters",
                        {
                            program:
                                programId
                        }
                    );


                populateSelect(
                    semesterSelect,
                    data.results || [],
                    "Select Semester",
                    "No Semester found for this Program"
                );

            }
        );


        // ==================================================
        // PROGRAM + SEMESTER
        //       ↓
        // SECTION
        // ==================================================

        semesterSelect.addEventListener(
            "change",
            async function () {

                resetSelect(
                    sectionSelect,
                    "Select Section"
                );

                resetSelect(
                    subjectSelect,
                    "Select Subject"
                );

                resetTeachers();


                const programId =
                    programSelect.value;


                const semester =
                    semesterSelect.value;


                if (
                    !programId ||
                    !semester
                ) {

                    return;
                }


                const data =
                    await loadOptions(
                        "sections",
                        {
                            program:
                                programId,

                            semester:
                                semester
                        }
                    );


                populateSelect(
                    sectionSelect,
                    data.results || [],
                    "Select Section",
                    "No Section found"
                );

            }
        );


        // ==================================================
        // SECTION
        //       ↓
        // ONLY UNASSIGNED SUBJECTS
        //
        // If all subjects are assigned:
        //
        // "All Subjects are already assigned
        //  for this Section"
        //
        // is displayed directly inside dropdown.
        // ==================================================

        sectionSelect.addEventListener(
            "change",
            async function () {

                resetSelect(
                    subjectSelect,
                    "Select Subject"
                );

                resetTeachers();


                const sectionId =
                    sectionSelect.value;


                if (!sectionId) {
                    return;
                }


                const data =
                    await loadOptions(
                        "subjects",
                        {
                            section:
                                sectionId,

                            assignment_id:
                                assignmentId
                        }
                    );


                populateSelect(
                    subjectSelect,

                    data.results || [],

                    "Select Subject",

                    "All Subjects are already assigned for this Section"
                );

            }
        );


        // ==================================================
        // PREVENT SAME MAIN TEACHER AND ASSISTANT
        // ==================================================

        function updateAssistantOptions() {

            const mainTeacherId =
                String(
                    teacherSelect.value
                    || ""
                );


            Array.from(
                assistantSelect.options
            ).forEach(
                function (option) {


                    if (!option.value) {
                        return;
                    }


                    const sameTeacher =
                        String(
                            option.value
                        )
                        ===
                        mainTeacherId;


                    // ======================================
                    // SAME AS MAIN TEACHER
                    // ======================================

                    if (sameTeacher) {

                        option.disabled =
                            true;

                        option.hidden =
                            true;

                        return;
                    }


                    // ======================================
                    // CHECK REMAINING CAPACITY
                    // ======================================

                    const remainingHours =
                        Number(
                            option.dataset
                                .remainingHours
                            || 0
                        );


                    const requiredHours =
                        Number(
                            option.dataset
                                .requiredHours
                            || 0
                        );


                    const enoughCapacity =
                        remainingHours
                        >=
                        requiredHours;


                    option.disabled =
                        !enoughCapacity;

                    option.hidden =
                        false;

                }
            );


            // ==============================================
            // CLEAR ASSISTANT IF SAME AS MAIN
            // ==============================================

            if (
                String(
                    assistantSelect.value
                )
                ===
                mainTeacherId
            ) {

                assistantSelect.value =
                    "";
            }

        }


        // ==================================================
        // POPULATE TEACHERS
        //
        // Example:
        //
        // Amit — 10 hrs remaining
        //
        // Rahul — 2 hrs remaining (Insufficient)
        // ==================================================

        function populateTeachers(
            rows,
            subjectType,
            selectedTeacherId = "",
            selectedAssistantId = ""
        ) {

            // ==================================================
            // MAIN TEACHER PLACEHOLDER
            // ==================================================

            teacherSelect.innerHTML = "";


            const teacherPlaceholder =
                document.createElement(
                    "option"
                );


            teacherPlaceholder.value =
                "";


            teacherPlaceholder.textContent =
                "Select Teacher";


            teacherSelect.appendChild(
                teacherPlaceholder
            );


            // ==================================================
            // ASSISTANT PLACEHOLDER
            // ==================================================

            assistantSelect.innerHTML = "";


            const assistantPlaceholder =
                document.createElement(
                    "option"
                );


            assistantPlaceholder.value =
                "";


            assistantPlaceholder.textContent =
                "No Assistant Teacher";


            assistantSelect.appendChild(
                assistantPlaceholder
            );


            // ==================================================
            // NO ELIGIBLE TEACHER
            // ==================================================

            if (
                !rows ||
                rows.length === 0
            ) {

                teacherPlaceholder.textContent =
                    "No eligible Teacher found";


                teacherSelect.disabled =
                    true;


                assistantPlaceholder.textContent =
                    "No eligible Assistant Teacher found";


                assistantSelect.disabled =
                    true;


                return;
            }


            // ==================================================
            // ADD TEACHER OPTIONS
            // ==================================================

            rows.forEach(
                function (teacher) {


                    // ==========================================
                    // MAIN TEACHER
                    // ==========================================

                    const teacherOption =
                        document.createElement(
                            "option"
                        );


                    teacherOption.value =
                        String(
                            teacher.id
                        );


                    teacherOption.textContent =
                        teacher.text;


                    teacherOption.dataset
                        .remainingHours =
                        String(
                            teacher.remaining_hours
                        );


                    teacherOption.dataset
                        .requiredHours =
                        String(
                            teacher.required_hours
                        );


                    // Teacher with insufficient capacity
                    // remains visible but cannot be selected.
                    //
                    // Existing teacher remains available
                    // while editing.

                    if (
                        !teacher.can_assign &&
                        String(
                            teacher.id
                        )
                        !==
                        String(
                            selectedTeacherId
                        )
                    ) {

                        teacherOption.disabled =
                            true;
                    }


                    teacherSelect.appendChild(
                        teacherOption
                    );


                    // ==========================================
                    // ASSISTANT TEACHER
                    // ==========================================

                    const assistantOption =
                        document.createElement(
                            "option"
                        );


                    assistantOption.value =
                        String(
                            teacher.id
                        );


                    assistantOption.textContent =
                        teacher.text;


                    assistantOption.dataset
                        .remainingHours =
                        String(
                            teacher.remaining_hours
                        );


                    assistantOption.dataset
                        .requiredHours =
                        String(
                            teacher.required_hours
                        );


                    if (
                        !teacher.can_assign &&
                        String(
                            teacher.id
                        )
                        !==
                        String(
                            selectedAssistantId
                        )
                    ) {

                        assistantOption.disabled =
                            true;
                    }


                    assistantSelect.appendChild(
                        assistantOption
                    );

                }
            );


            // ==================================================
            // RESTORE MAIN TEACHER ON EDIT PAGE
            // ==================================================

            if (selectedTeacherId) {

                const teacherExists =
                    Array.from(
                        teacherSelect.options
                    ).some(
                        function (option) {

                            return (
                                String(
                                    option.value
                                )
                                ===
                                String(
                                    selectedTeacherId
                                )
                            );

                        }
                    );


                if (teacherExists) {

                    teacherSelect.value =
                        String(
                            selectedTeacherId
                        );

                }

            }


            // ==================================================
            // RESTORE ASSISTANT ON EDIT PAGE
            // ==================================================

            if (selectedAssistantId) {

                const assistantExists =
                    Array.from(
                        assistantSelect.options
                    ).some(
                        function (option) {

                            return (
                                String(
                                    option.value
                                )
                                ===
                                String(
                                    selectedAssistantId
                                )
                            );

                        }
                    );


                if (assistantExists) {

                    assistantSelect.value =
                        String(
                            selectedAssistantId
                        );

                }

            }


            // ==================================================
            // ENABLE MAIN TEACHER
            // ==================================================

            teacherSelect.disabled =
                false;


            // ==================================================
            // ASSISTANT ONLY FOR LAB
            // ==================================================

            if (
                String(
                    subjectType
                ).toLowerCase()
                ===
                "lab"
            ) {

                assistantSelect.disabled =
                    false;

            } else {

                assistantSelect.value =
                    "";

                assistantSelect.disabled =
                    true;

                assistantPlaceholder.textContent =
                    "Assistant not required for Theory";

            }


            updateAssistantOptions();

        }


        // ==================================================
        // LOAD TEACHERS
        // ==================================================

        async function loadTeachers(
            preserveExisting = false
        ) {

            const subjectId =
                subjectSelect.value;


            if (!subjectId) {

                resetTeachers();

                return;
            }


            // ==================================================
            // SAVE CURRENT VALUES ON EDIT PAGE
            // ==================================================

            const currentTeacherId =
                preserveExisting
                    ?
                    teacherSelect.value
                    :
                    "";


            const currentAssistantId =
                preserveExisting
                    ?
                    assistantSelect.value
                    :
                    "";


            resetTeachers();


            const data =
                await loadOptions(
                    "teachers",
                    {
                        subject:
                            subjectId,

                        assignment_id:
                            assignmentId
                    }
                );


            const subjectType =
                (
                    data.meta &&
                    data.meta.subject_type
                )
                    ?
                    String(
                        data.meta.subject_type
                    ).toLowerCase()
                    :
                    "";


            populateTeachers(
                data.results || [],
                subjectType,
                currentTeacherId,
                currentAssistantId
            );

        }


        // ==================================================
        // SUBJECT
        //       ↓
        // TEACHER WITH REMAINING HOURS
        // ==================================================

        subjectSelect.addEventListener(
            "change",
            function () {

                loadTeachers(
                    false
                );

            }
        );


        // ==================================================
        // MAIN TEACHER CHANGE
        // ==================================================

        teacherSelect.addEventListener(
            "change",
            updateAssistantOptions
        );


        // ==================================================
        // INITIAL STATUS
        // ==================================================

        if (
            !departmentSelect.value
        ) {

            programSelect.disabled =
                true;
        }


        if (
            !programSelect.value
        ) {

            semesterSelect.disabled =
                true;
        }


        if (
            !semesterSelect.value
        ) {

            sectionSelect.disabled =
                true;
        }


        if (
            !sectionSelect.value
        ) {

            subjectSelect.disabled =
                true;
        }


        if (
            !subjectSelect.value
        ) {

            teacherSelect.disabled =
                true;

            assistantSelect.disabled =
                true;

        } else {

            // ==================================================
            // EDIT PAGE
            // LOAD TEACHERS + CURRENT REMAINING HOURS
            // ==================================================

            loadTeachers(
                true
            );

        }

    }


    // ==================================================
    // START
    // ==================================================

    if (
        document.readyState
        === "loading"
    ) {

        document.addEventListener(
            "DOMContentLoaded",
            initializeSectionSubjectTeacherAdmin
        );

    } else {

        initializeSectionSubjectTeacherAdmin();

    }

})();