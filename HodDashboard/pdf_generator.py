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

from .models import TimeTable


# ======================================================
# GENERATE TIMETABLE PDF
#
# SAME STRUCTURE AS EXCEL:
#
# DAY | TIME | TIME | TIME
#
# MON | CLASS | CLASS | FREE
# TUE | CLASS | LUNCH | CLASS
# ...
# SAT | HOLIDAY | HOLIDAY | HOLIDAY
# ======================================================

def generate_timetable_pdf(section):

    # ==================================================
    # DAYS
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
    # GET TIMETABLE ENTRIES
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
    # GET UNIQUE TIME SLOTS
    #
    # SAME AS EXCEL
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
    # CREATE ENTRY MAP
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
    # PAGE SIZE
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
    # BUFFER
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

        topMargin=10,

        bottomMargin=10,

        allowSplitting=0,

    )


    # ==================================================
    # STYLES
    # ==================================================

    styles = getSampleStyleSheet()


    # TITLE

    title_style = ParagraphStyle(

        name="TitleStyle",

        parent=styles["Title"],

        fontName="Helvetica-Bold",

        fontSize=16,

        leading=18,

        alignment=1,

        textColor=(
            colors.HexColor(
                "#312E81"
            )
        ),

    )


    # INFORMATION

    info_style = ParagraphStyle(

        name="InfoStyle",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=8,

        leading=10,

        alignment=1,

        textColor=(
            colors.HexColor(
                "#334155"
            )
        ),

    )


    # HEADER

    header_style = ParagraphStyle(

        name="HeaderStyle",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=1,

        textColor=colors.white,

    )


    # DAY

    day_style = ParagraphStyle(

        name="DayStyle",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=1,

        textColor=(
            colors.HexColor(
                "#312E81"
            )
        ),

    )


    # NORMAL CELL

    cell_style = ParagraphStyle(

        name="CellStyle",

        parent=styles["Normal"],

        fontName="Helvetica",

        fontSize=5.5,

        leading=6.5,

        alignment=1,

        textColor=(
            colors.HexColor(
                "#0F172A"
            )
        ),

    )


    # LUNCH

    lunch_style = ParagraphStyle(

        name="LunchStyle",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=1,

        textColor=colors.black,

    )


    # HOLIDAY

    holiday_style = ParagraphStyle(

        name="HolidayStyle",

        parent=styles["Normal"],

        fontName="Helvetica-Bold",

        fontSize=7,

        leading=8,

        alignment=1,

        textColor=colors.white,

    )


    # ==================================================
    # ELEMENTS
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


    elements.append(

        Spacer(
            1,
            4,
        )

    )


    # ==================================================
    # ACADEMIC INFORMATION
    # ==================================================

    department_name = (

        section.program.department.name

        if (
            section.program
            and
            section.program.department
        )

        else "Not Assigned"

    )


    program_name = (

        section.program.name

        if section.program

        else "Not Assigned"

    )


    info_line_1 = (

        f"<b>Department:</b> "
        f"{escape(str(department_name))}"

        f"&nbsp;&nbsp;&nbsp;&nbsp;"

        f"<b>Program:</b> "
        f"{escape(str(program_name))}"

    )


    elements.append(

        Paragraph(

            info_line_1,

            info_style,

        )

    )


    info_line_2 = (

        f"<b>Year:</b> "
        f"{section.year}"

        f"&nbsp;&nbsp;&nbsp;&nbsp;"

        f"<b>Semester:</b> "
        f"{section.semester}"

        f"&nbsp;&nbsp;&nbsp;&nbsp;"

        f"<b>Section:</b> "
        f"{escape(str(section.section_name))}"

    )


    elements.append(

        Paragraph(

            info_line_2,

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

                    "No timetable has been generated "
                    "for this section.",

                    cell_style,

                )

            ]

        ]


        table = Table(

            no_data,

            colWidths=[
                400
            ],

        )


        table.setStyle(

            TableStyle(

                [

                    (
                        "GRID",
                        (0, 0),
                        (-1, -1),
                        0.5,
                        colors.black,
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
                        10,
                    ),

                    (
                        "BOTTOMPADDING",
                        (0, 0),
                        (-1, -1),
                        10,
                    ),

                ]

            )

        )


        elements.append(
            table
        )


        document.build(
            elements
        )


        pdf = buffer.getvalue()


        buffer.close()


        return pdf


    # ==================================================
    # CELL CONTENT FUNCTION
    # ==================================================

    def create_entry_cell(entry):


        # ==============================================
        # LUNCH
        # ==============================================

        if entry.is_lunch:


            return Paragraph(

                "<b>LUNCH</b>",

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
        # TEACHER
        # ==============================================

        teacher_name = (

            entry.teacher.name

            if entry.teacher

            else "-"

        )


        # ==============================================
        # ASSISTANT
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

                    f"("

                    f"{escape(str(building_number))}"

                    f")"

                )


        # ==============================================
        # SUBJECT CODE
        # ==============================================

        subject_code_text = ""


        if subject_code:


            subject_code_text = (

                f"<br/>"

                f"{escape(str(subject_code))}"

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
        # FINAL CONTENT
        #
        # SAME INFORMATION AS EXCEL
        # ==============================================

        text = (

            f"<b>"

            f"{escape(str(subject_name))}"

            f"</b>"

            f"{subject_code_text}"

            f"<br/>"

            f"{escape(str(subject_type))}"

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
    # TABLE DATA
    # ==================================================

    data = []


    # ==================================================
    # HEADER
    # ==================================================

    header = [

        Paragraph(

            "Day",

            header_style,

        )

    ]


    for (
        start_time,
        end_time
    ) in slots:


        time_text = (

            f"{start_time.strftime('%I:%M %p')}"

            f"<br/>"

            f"-"

            f"<br/>"

            f"{end_time.strftime('%I:%M %p')}"

        )


        header.append(

            Paragraph(

                time_text,

                header_style,

            )

        )


    data.append(
        header
    )


    # ==================================================
    # DAY ROWS
    # ==================================================

    for day in display_days:


        # ==============================================
        # DAY CELL
        # ==============================================

        if day == "Saturday":


            row = [

                Paragraph(

                    "Saturday",

                    holiday_style,

                )

            ]


        else:


            row = [

                Paragraph(

                    day,

                    day_style,

                )

            ]


        # ==============================================
        # SLOT CELLS
        # ==============================================

        for (
            start_time,
            end_time
        ) in slots:


            # ==========================================
            # SATURDAY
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
            # GET ENTRY
            # ==========================================

            entry = entry_map.get(

                (

                    day,

                    start_time,

                    end_time,

                )

            )


            # ==========================================
            # ENTRY
            # ==========================================

            if entry:


                row.append(

                    create_entry_cell(
                        entry
                    )

                )


            # ==========================================
            # EMPTY CELL
            # ==========================================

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

        -

        day_column_width

    )


    time_slot_width = (

        remaining_width

        /

        len(slots)

    )


    column_widths = [

        day_column_width

    ]


    column_widths.extend(

        [

            time_slot_width

            for _
            in slots

        ]

    )


    # ==================================================
    # TABLE
    # ==================================================

    table = Table(

        data,

        repeatRows=1,

        colWidths=(
            column_widths
        ),

        hAlign="CENTER",

    )


    # ==================================================
    # BASE TABLE STYLE
    # ==================================================

    table_style = TableStyle(

        [

            # ------------------------------------------
            # HEADER
            # SAME INDIGO AS EXCEL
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
            # ALL NORMAL CELLS DEFAULT WHITE
            # ------------------------------------------

            (
                "BACKGROUND",
                (1, 1),
                (-1, -2),
                colors.white,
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
                0.5,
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
            # SATURDAY HOLIDAY
            # SAME AS EXCEL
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
    #
    # EXACT SAME COLORS AS EXCEL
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
    # APPLY INDIVIDUAL CELL COLORS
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


        # ==============================================
        # SATURDAY ALREADY RED
        # ==============================================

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


            # ==========================================
            # EMPTY CELL
            #
            # SAME AS EXCEL -> PURE WHITE
            # ==========================================

            if not entry:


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

                    colors.white,

                )


                continue


            # ==========================================
            # LUNCH CELL
            #
            # SAME AS EXCEL -> PURE WHITE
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

                    colors.white,

                )


                continue


            # ==========================================
            # NO SUBJECT
            # ==========================================

            if not entry.subject:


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

                    colors.white,

                )


                continue


            # ==========================================
            # SUBJECT COLOR
            # ==========================================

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
    # APPLY TABLE STYLE
    # ==================================================

    table.setStyle(
        table_style
    )


    # ==================================================
    # ADD TABLE
    # ==================================================

    elements.append(
        table
    )


    # ==================================================
    # GENERATE PDF
    # ==================================================

    document.build(
        elements
    )


    # ==================================================
    # RETURN
    # ==================================================

    pdf = buffer.getvalue()


    buffer.close()


    return pdf