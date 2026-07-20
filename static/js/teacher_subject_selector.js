document.addEventListener("DOMContentLoaded", function () {
    const root = document.getElementById("teacher-subject-selector");

    if (!root) {
        return;
    }

    const programSelect = document.getElementById("subject_program");
    const semesterButtons = document.getElementById("semester_buttons");

    const subjectOptions = Array.from(
        document.querySelectorAll(".subject-option")
    );

    const subjectCheckboxes = Array.from(
        document.querySelectorAll(".subject-checkbox")
    );

    const emptyMessage = document.getElementById(
        "subject_empty_message"
    );

    const initialMessage = document.getElementById(
        "subject_initial_message"
    );

    const summary = document.getElementById(
        "selected_subject_summary"
    );

    const selectedCount = document.getElementById(
        "selected_subject_count"
    );

    let activeSemester =
        root.dataset.initialSemester || "";


    // ==================================================
    // GET AVAILABLE SEMESTERS FOR SELECTED PROGRAM
    // ==================================================

    function availableSemesters(programId) {
        const counts = new Map();

        subjectOptions.forEach(function (option) {
            if (option.dataset.program !== programId) {
                return;
            }

            const semester = option.dataset.semester;

            counts.set(
                semester,
                (counts.get(semester) || 0) + 1
            );
        });

        return Array.from(
            counts.entries()
        ).sort(function (a, b) {
            return Number(a[0]) - Number(b[0]);
        });
    }


    // ==================================================
    // SHOW SUBJECTS FOR PROGRAM AND SEMESTER
    // ==================================================

    function showSubjects(programId, semester) {
        let visibleCount = 0;

        subjectOptions.forEach(function (option) {
            const visible =
                option.dataset.program === programId &&
                option.dataset.semester === semester;

            option.classList.toggle(
                "hidden",
                !visible
            );

            if (visible) {
                visibleCount += 1;
            }
        });

        emptyMessage.classList.toggle(
            "hidden",
            visibleCount !== 0
        );

        initialMessage.classList.add("hidden");
    }


    // ==================================================
    // ACTIVE SEMESTER BUTTON DESIGN
    // ==================================================

    function activateSemesterButton(button) {
        semesterButtons
            .querySelectorAll("button")
            .forEach(function (item) {
                item.classList.remove(
                    "bg-indigo-700",
                    "text-white",
                    "border-indigo-700"
                );

                item.classList.add(
                    "bg-white",
                    "text-gray-700",
                    "border-gray-200"
                );
            });

        button.classList.remove(
            "bg-white",
            "text-gray-700",
            "border-gray-200"
        );

        button.classList.add(
            "bg-indigo-700",
            "text-white",
            "border-indigo-700"
        );
    }


    // ==================================================
    // CREATE SEMESTER BUTTONS
    // ==================================================

    function renderSemesterButtons() {
        const programId = programSelect.value;

        semesterButtons.innerHTML = "";

        subjectOptions.forEach(function (option) {
            option.classList.add("hidden");
        });

        if (!programId) {
            activeSemester = "";

            initialMessage.classList.remove("hidden");
            emptyMessage.classList.add("hidden");

            return;
        }

        const semesters = availableSemesters(programId);

        if (semesters.length === 0) {
            activeSemester = "";

            initialMessage.classList.add("hidden");
            emptyMessage.classList.remove("hidden");

            return;
        }

        const semesterExists = semesters.some(
            function (entry) {
                return entry[0] === activeSemester;
            }
        );

        if (!semesterExists) {
            activeSemester = semesters[0][0];
        }

        semesters.forEach(function (entry) {
            const semester = entry[0];
            const count = entry[1];

            const button = document.createElement(
                "button"
            );

            button.type = "button";
            button.dataset.semester = semester;

            button.className =
                "px-5 py-3 rounded-xl border-2 " +
                "font-semibold transition duration-200";

            button.textContent =
                "Semester " +
                semester +
                " (" +
                count +
                ")";

            if (semester === activeSemester) {
                button.classList.add(
                    "bg-indigo-700",
                    "text-white",
                    "border-indigo-700"
                );
            } else {
                button.classList.add(
                    "bg-white",
                    "text-gray-700",
                    "border-gray-200"
                );
            }

            button.addEventListener(
                "click",
                function () {
                    activeSemester = semester;

                    activateSemesterButton(button);

                    showSubjects(
                        programId,
                        semester
                    );
                }
            );

            semesterButtons.appendChild(button);
        });

        showSubjects(
            programId,
            activeSemester
        );
    }


    // ==================================================
    // SHOW SELECTED SUBJECT SUMMARY
    // ==================================================

    function renderSelectedSummary() {
        const checked = subjectCheckboxes.filter(
            function (checkbox) {
                return checkbox.checked;
            }
        );

        selectedCount.textContent = String(
            checked.length
        );

        summary.innerHTML = "";

        if (checked.length === 0) {
            const empty = document.createElement("p");

            empty.className = "text-gray-500";

            empty.textContent =
                "No subjects selected yet.";

            summary.appendChild(empty);

            return;
        }

        const groups = new Map();

        checked.forEach(function (checkbox) {
            const option = checkbox.closest(
                ".subject-option"
            );

            const key =
                option.dataset.programName +
                "||" +
                option.dataset.semester;

            if (!groups.has(key)) {
                groups.set(key, {
                    program:
                        option.dataset.programName,

                    semester:
                        option.dataset.semester,

                    subjects: [],
                });
            }

            groups.get(key).subjects.push({
                name:
                    option.dataset.subjectName,

                code:
                    option.dataset.subjectCode,
            });
        });

        groups.forEach(function (group) {
            const card = document.createElement(
                "div"
            );

            card.className =
                "rounded-2xl border " +
                "border-indigo-100 " +
                "bg-indigo-50 p-4";

            const title = document.createElement(
                "p"
            );

            title.className =
                "font-bold text-indigo-800";

            title.textContent = group.program;

            card.appendChild(title);


            const semester =
                document.createElement("p");

            semester.className =
                "text-sm font-semibold " +
                "text-purple-700 mt-1";

            semester.textContent =
                "Semester " + group.semester;

            card.appendChild(semester);


            const list =
                document.createElement("ul");

            list.className =
                "mt-3 space-y-1 " +
                "text-sm text-gray-700";


            group.subjects.forEach(
                function (subject) {
                    const item =
                        document.createElement("li");

                    item.textContent =
                        "✓ " +
                        subject.name +
                        " (" +
                        subject.code +
                        ")";

                    list.appendChild(item);
                }
            );

            card.appendChild(list);

            summary.appendChild(card);
        });
    }


    // ==================================================
    // PROGRAM CHANGE
    // ==================================================

    programSelect.addEventListener(
        "change",
        function () {
            activeSemester = "";

            renderSemesterButtons();
        }
    );


    // ==================================================
    // SUBJECT CHECKBOX CHANGE
    // ==================================================

    subjectCheckboxes.forEach(
        function (checkbox) {
            checkbox.addEventListener(
                "change",
                renderSelectedSummary
            );
        }
    );


    // ==================================================
    // INITIAL VALUES FOR EDIT PAGE
    // ==================================================

    const initialProgram =
        root.dataset.initialProgram || "";

    if (initialProgram) {
        programSelect.value =
            initialProgram;
    }


    // ==================================================
    // INITIAL LOAD
    // ==================================================

    renderSemesterButtons();

    renderSelectedSummary();
});