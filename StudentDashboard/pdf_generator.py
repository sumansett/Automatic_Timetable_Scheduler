from io import BytesIO
from html import escape

from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer,
)

from reportlab.lib import colors

from reportlab.lib.pagesizes import (
    landscape,
    A4,
    A3,
)

from reportlab.lib.styles import (
    getSampleStyleSheet,
    ParagraphStyle,
)

from reportlab.lib.enums import (
    TA_CENTER,
)

from HodDashboard.models import (
    TimeTable,
)


# ======================================================
# GENERATE SECTION / STUDENT TIMETABLE PDF
# ======================================================

def generate_timetable_pdf(section):

    # ==================================================
    # GET ALL TIMETABLE ENTRIES
    # ==================================================

    entries = list(

        TimeTable.objects
        .filter(
            section=section
        )
        .select_related(
            "subject",
            "subject__program",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
            "time_slot",
            "section",
            "section__program",
            "section__program__department",
        )

    )


    # ==================================================
    # DAYS
    #
    # Current scheduler works Monday-Friday.
    # Saturday is displayed as Holiday.
    # ==================================================

    working_days = [

        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",

    ]


    display_days = [

        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",

    ]


    # ==================================================
    # GET UNIQUE TIME SLOTS
    #
    # IMPORTANT:
    #
    # Do not depend only on QuerySet.distinct().
    # Model ordering may cause duplicate columns.
    #
    # Python set() guarantees unique:
    #
    # (start_time, end_time)
    # ==================================================

    slot_values = [

        (
            entry.time_slot.start_time,
            entry.time_slot.end_time,
        )

        for entry in entries

        if (
            entry.time_slot
            and
            entry.time_slot.day
            in working_days
        )

    ]


    slots = sorted(

        set(
            slot_values
        ),

        key=lambda slot: (

            slot[0],

            slot[1],

        ),

    )


    # ==================================================
    # PAGE SIZE
    #
    # Use A3 when there are many time columns.
    # This helps keep the complete routine on one page.
    # ==================================================

    if len(slots) > 8:

        page_size = landscape(
            A3
        )

    else:

        page_size = landscape(
            A4
        )


    # ==================================================
    # PDF BUFFER
    # ==================================================

    buffer = BytesIO()


    # ==================================================
    # DOCUMENT
    # ==================================================

    document = SimpleDocTemplate(

        buffer,

        pagesize=page_size,

        rightMargin=10,

        leftMargin=10,

        topMargin=12,

        bottomMargin=12,

        allowSplitting=0,

    )


    # ==================================================
    # STYLES
    # ==================================================

    styles = (
        getSampleStyleSheet()
    )


    title_style = ParagraphStyle(

        name="TimetableTitle",

        parent=styles["Title"],

        fontName="Helvetica-Bold",

        fontSize=15,

        leading=17,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#1E1B4B"
            )
        ),

        spaceAfter=3,

    )


    info_style = ParagraphStyle(

        name="TimetableInfo",

        parent=styles["Normal"],

        fontName="Helvetica",

        fontSize=8,

        leading=10,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#475569"
            )
        ),

    )


    header_style = ParagraphStyle(

        name="TimetableHeader",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=6.5,

        leading=7.5,

        alignment=TA_CENTER,

        textColor=colors.white,

        wordWrap="CJK",

    )


    day_style = ParagraphStyle(

        name="TimetableDay",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#312E81"
            )
        ),

    )


    cell_style = ParagraphStyle(

        name="TimetableCell",

        parent=styles["Normal"],

        fontName="Helvetica",

        fontSize=5.5,

        leading=6.5,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#0F172A"
            )
        ),

        wordWrap="CJK",

    )


    lunch_style = ParagraphStyle(

        name="LunchCell",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=TA_CENTER,

        textColor=(
            colors.HexColor(
                "#92400E"
            )
        ),

    )


    holiday_style = ParagraphStyle(

        name="HolidayCell",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=TA_CENTER,

        textColor=colors.white,

    )


    # ==================================================
    # DOCUMENT ELEMENTS
    # ==================================================

    elements = []


    # ==================================================
    # TITLE
    # ==================================================

    elements.append(

        Paragraph(

            "Class Timetable",

            title_style,

        )

    )


    # ==================================================
    # ACADEMIC INFORMATION
    #
    # Section -> Program -> Department
    # ==================================================

    program_name = (

        section.program.name

        if section.program

        else "Not Assigned"

    )


    department_name = (

        section.program.department.name

        if (
            section.program
            and
            section.program.department
        )

        else "Not Assigned"

    )


    academic_information = (

        f"<b>Department:</b> "
        f"{escape(str(department_name))}"

        f"&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;"

        f"<b>Program:</b> "
        f"{escape(str(program_name))}"

        f"&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;"

        f"<b>Year:</b> "
        f"{section.year}"

        f"&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;"

        f"<b>Semester:</b> "
        f"{section.semester}"

        f"&nbsp;&nbsp;&nbsp;|&nbsp;&nbsp;&nbsp;"

        f"<b>Section:</b> "
        f"{escape(str(section.section_name))}"

    )


    elements.append(

        Paragraph(

            academic_information,

            info_style,

        )

    )


    elements.append(

        Spacer(
            1,
            7,
        )

    )


    # ==================================================
    # NO TIMETABLE
    # ==================================================

    if not slots:


        no_data = [

            [

                Paragraph(

                    "Message",

                    header_style,

                )

            ],

            [

                Paragraph(

                    (
                        "No timetable has been "
                        "generated for this section."
                    ),

                    cell_style,

                )

            ],

        ]


        no_data_table = Table(

            no_data,

            colWidths=[
                300
            ],

        )


        no_data_table.setStyle(

            TableStyle(

                [

                    (
                        "BACKGROUND",
                        (0, 0),
                        (-1, 0),
                        colors.HexColor(
                            "#312E81"
                        ),
                    ),

                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.5,
                        colors.HexColor(
                            "#CBD5E1"
                        ),
                    ),

                    (
                        "ALIGN",
                        (0, 0),
                        (-1, -1),
                        "CENTER",
                    ),

                    (
                        "VALIGN",
                        (0, 0),
                        (-1, -1),
                        "MIDDLE",
                    ),

                    (
                        "TOPPADDING",
                        (0, 0),
                        (-1, -1),
                        8,
                    ),

                    (
                        "BOTTOMPADDING",
                        (0, 0),
                        (-1, -1),
                        8,
                    ),

                ]

            )

        )


        elements.append(
            no_data_table
        )


        document.build(
            elements
        )


        pdf = buffer.getvalue()

        buffer.close()


        return pdf


    # ==================================================
    # BUILD ENTRY MAP
    #
    # Key:
    #
    # (
    #     day,
    #     start_time,
    #     end_time
    # )
    # ==================================================

    entry_map = {}


    for entry in entries:


        if not entry.time_slot:

            continue


        key = (

            entry.time_slot.day,

            entry.time_slot.start_time,

            entry.time_slot.end_time,

        )


        entry_map[
            key
        ] = entry


    # ==================================================
    # CELL CONTENT FUNCTION
    # ==================================================

    def get_entry_content(entry):


        # ==============================================
        # LUNCH
        # ==============================================

        if entry.is_lunch:


            return Paragraph(

                "LUNCH",

                lunch_style,

            )


        # ==============================================
        # SUBJECT
        # ==============================================

        if entry.subject:


            subject_name = (

                entry
                .subject
                .subject_name

            )


            subject_code = (

                entry
                .subject
                .subject_code

                or ""

            )


            subject_type = (

                entry
                .subject
                .get_subject_type_display()

            )


        else:


            subject_name = "-"

            subject_code = ""

            subject_type = "-"


        # ==============================================
        # MAIN TEACHER
        # ==============================================

        teacher_name = (

            entry.teacher.name

            if entry.teacher

            else "-"

        )


        # ==============================================
        # ASSISTANT TEACHER
        # ==============================================

        assistant_name = (

            entry.assistant_teacher.name

            if entry.assistant_teacher

            else None

        )


        # ==============================================
        # ROOM
        # ==============================================

        room_number = (

            entry.room.room_number

            if entry.room

            else "-"

        )


        # ==============================================
        # BUILDING
        # ==============================================

        building_text = ""


        if (
            entry.room
            and
            entry.room.building
        ):


            building_name = (

                entry
                .room
                .building
                .building_name

            )


            building_number = (

                entry
                .room
                .building
                .building_number

            )


            building_text = (

                f"<br/>"
                f"Bldg: "
                f"{escape(str(building_name))}"

            )


            if building_number:


                building_text += (

                    f" "
                    f"({escape(str(building_number))})"

                )


        # ==============================================
        # SUBJECT CODE
        # ==============================================

        code_text = ""


        if subject_code:


            code_text = (

                f"<br/>"

                f"<font size='5'>"

                f"{escape(str(subject_code))}"

                f"</font>"

            )


        # ==============================================
        # ASSISTANT
        # ==============================================

        assistant_text = ""


        if assistant_name:


            assistant_text = (

                f"<br/>"

                f"Asst: "

                f"{escape(str(assistant_name))}"

            )


        # ==============================================
        # FINAL CELL
        # ==============================================

        text = (

            f"<b>"
            f"{escape(str(subject_name))}"
            f"</b>"

            f"{code_text}"

            f"<br/>"

            f"<font size='5'>"
            f"{escape(str(subject_type))}"
            f"</font>"

            f"<br/>"

            f"Faculty: "
            f"{escape(str(teacher_name))}"

            f"{assistant_text}"

            f"{building_text}"

            f"<br/>"

            f"Room: "
            f"{escape(str(room_number))}"

        )


        return Paragraph(

            text,

            cell_style,

        )


    # ==================================================
    # CREATE TABLE DATA
    # ==================================================

    data = []


    # ==================================================
    # HEADER ROW
    # ==================================================

    header = [

        Paragraph(

            "Day",

            header_style,

        )

    ]


    for start_time, end_time in slots:


        start_text = (

            start_time.strftime(
                "%I:%M %p"
            )

        )


        end_text = (

            end_time.strftime(
                "%I:%M %p"
            )

        )


        header.append(

            Paragraph(

                (

                    f"{escape(start_text)}"

                    f"<br/>"

                    f"-"

                    f"<br/>"

                    f"{escape(end_text)}"

                ),

                header_style,

            )

        )


    data.append(
        header
    )


    # ==================================================
    # BODY ROWS
    # ==================================================

    for day in display_days:


        row = [

            Paragraph(

                escape(day),

                (
                    holiday_style

                    if day == "Saturday"

                    else day_style
                ),

            )

        ]


        for (
            start_time,
            end_time
        ) in slots:


            # ==========================================
            # SATURDAY HOLIDAY
            # ==========================================

            if day == "Saturday":


                row.append(

                    Paragraph(

                        "HOLIDAY",

                        holiday_style,

                    )

                )


                continue


            # ==========================================
            # FIND ENTRY
            # ==========================================

            entry = entry_map.get(

                (

                    day,

                    start_time,

                    end_time,

                )

            )


            if entry:


                row.append(

                    get_entry_content(
                        entry
                    )

                )


            else:


                row.append(
                    ""
                )


        data.append(
            row
        )


    # ==================================================
    # COLUMN WIDTHS
    # ==================================================

    page_width = (
        page_size[0]
    )


    usable_width = (

        page_width

        - 20

    )


    day_column_width = (
        55
    )


    remaining_width = (

        usable_width

        - day_column_width

    )


    time_column_width = (

        remaining_width

        / len(slots)

    )


    column_widths = [

        day_column_width

    ]


    column_widths.extend(

        [

            time_column_width

            for _
            in slots

        ]

    )


    # ==================================================
    # CREATE TABLE
    # ==================================================

    timetable_table = Table(

        data,

        colWidths=(
            column_widths
        ),

        repeatRows=1,

        hAlign="CENTER",

    )


    # ==================================================
    # BASE TABLE STYLE
    # ==================================================

    table_style = TableStyle(

        [

            # ------------------------------------------
            # HEADER
            # ------------------------------------------

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor(
                    "#312E81"
                ),
            ),

            (
                "TEXTCOLOR",
                (0, 0),
                (-1, 0),
                colors.white,
            ),

            # ------------------------------------------
            # DAY COLUMN
            # ------------------------------------------

            (
                "BACKGROUND",
                (0, 1),
                (0, -2),
                colors.HexColor(
                    "#EEF2FF"
                ),
            ),

            # ------------------------------------------
            # ALIGNMENT
            # ------------------------------------------

            (
                "ALIGN",
                (0, 0),
                (-1, -1),
                "CENTER",
            ),

            (
                "VALIGN",
                (0, 0),
                (-1, -1),
                "MIDDLE",
            ),

            # ------------------------------------------
            # GRID
            # ------------------------------------------

            (
                "GRID",
                (0, 0),
                (-1, -1),
                0.45,
                colors.HexColor(
                    "#94A3B8"
                ),
            ),

            # ------------------------------------------
            # PADDING
            # ------------------------------------------

            (
                "TOPPADDING",
                (0, 0),
                (-1, -1),
                3,
            ),

            (
                "BOTTOMPADDING",
                (0, 0),
                (-1, -1),
                3,
            ),

            (
                "LEFTPADDING",
                (0, 0),
                (-1, -1),
                2,
            ),

            (
                "RIGHTPADDING",
                (0, 0),
                (-1, -1),
                2,
            ),

            # ------------------------------------------
            # SATURDAY
            # ------------------------------------------

            (
                "BACKGROUND",
                (0, -1),
                (-1, -1),
                colors.HexColor(
                    "#DC2626"
                ),
            ),

            (
                "TEXTCOLOR",
                (0, -1),
                (-1, -1),
                colors.white,
            ),

        ]

    )


    # ==================================================
    # SUBJECT COLORS
    # ==================================================

    subject_color_palette = [

        colors.HexColor(
            "#DBEAFE"
        ),

        colors.HexColor(
            "#DCFCE7"
        ),

        colors.HexColor(
            "#FCE7F3"
        ),

        colors.HexColor(
            "#FFEDD5"
        ),

        colors.HexColor(
            "#FEF9C3"
        ),

        colors.HexColor(
            "#EDE9FE"
        ),

        colors.HexColor(
            "#CFFAFE"
        ),

        colors.HexColor(
            "#FFE4E6"
        ),

    ]


    subject_colors = {}


    color_index = 0


    # ==================================================
    # APPLY COLORS TO CELLS
    # ==================================================

    for row_index in range(

        1,

        len(data),

    ):


        day = (
            display_days[
                row_index - 1
            ]
        )


        # Saturday already styled

        if day == "Saturday":

            continue


        for column_index in range(

            1,

            len(header),

        ):


            (
                start_time,
                end_time
            ) = slots[
                column_index - 1
            ]


            entry = entry_map.get(

                (

                    day,

                    start_time,

                    end_time,

                )

            )


            if not entry:

                continue


            # ==========================================
            # LUNCH COLOR
            # ==========================================

            if entry.is_lunch:


                table_style.add(

                    "BACKGROUND",

                    (
                        column_index,
                        row_index,
                    ),

                    (
                        column_index,
                        row_index,
                    ),

                    colors.HexColor(
                        "#FFFFFF"
                    ),

                )


                continue


            # ==========================================
            # SUBJECT COLOR
            # ==========================================

            if not entry.subject:

                continue


            subject_key = (

                entry.subject.id

            )


            if (
                subject_key
                not in
                subject_colors
            ):


                subject_colors[
                    subject_key
                ] = (

                    subject_color_palette[

                        color_index

                        %

                        len(
                            subject_color_palette
                        )

                    ]

                )


                color_index += 1


            table_style.add(

                "BACKGROUND",

                (
                    column_index,
                    row_index,
                ),

                (
                    column_index,
                    row_index,
                ),

                subject_colors[
                    subject_key
                ],

            )


    # ==================================================
    # APPLY STYLE
    # ==================================================

    timetable_table.setStyle(
        table_style
    )


    # ==================================================
    # ADD TABLE
    # ==================================================

    elements.append(
        timetable_table
    )


    # ==================================================
    # BUILD PDF
    # ==================================================

    document.build(
        elements
    )


    # ==================================================
    # RETURN PDF
    # ==================================================

    pdf = buffer.getvalue()


    buffer.close()


    return pdf