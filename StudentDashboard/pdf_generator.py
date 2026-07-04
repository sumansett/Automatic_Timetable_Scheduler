from reportlab.platypus import (
    SimpleDocTemplate,
    Table,
    TableStyle,
    Paragraph,
    Spacer
)

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

from io import BytesIO
from html import escape

from HodDashboard.models import TimeTable


def generate_timetable_pdf(section):

    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12,
        leftMargin=12,
        topMargin=18,
        bottomMargin=18
    )

    elements = []
    styles = getSampleStyleSheet()

    title_style = styles["Title"]

    cell_style = ParagraphStyle(
        name="CellStyle",
        parent=styles["Normal"],
        fontSize=6,
        leading=7,
        alignment=1,
        wordWrap="CJK"
    )

    header_style = ParagraphStyle(
        name="HeaderStyle",
        parent=styles["Normal"],
        fontSize=7,
        leading=8,
        alignment=1,
        textColor=colors.white,
        wordWrap="CJK"
    )

    day_style = ParagraphStyle(
        name="DayStyle",
        parent=styles["Normal"],
        fontSize=8,
        leading=9,
        alignment=1
    )

    title = Paragraph(
        f"<b>{escape(str(section))} - Class Schedule</b>",
        title_style
    )

    elements.append(title)
    elements.append(Spacer(1, 12))

    # ====================================
    # DAYS VERTICAL
    # ====================================

    days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday"
    ]

    working_days = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday"
    ]

    # ====================================
    # TIME SLOTS HORIZONTAL
    # Only take slots used by this section.
    # This prevents too many columns error.
    # ====================================

    slots = list(
        TimeTable.objects.filter(
            section=section,
            time_slot__day__in=working_days
        ).values_list(
            "time_slot__start_time",
            "time_slot__end_time"
        ).distinct()
    )

    slots.sort()

    # ====================================
    # NO TIMETABLE FOUND
    # ====================================

    if not slots:

        data = [
            [
                Paragraph(
                    "<b>Message</b>",
                    header_style
                )
            ],
            [
                Paragraph(
                    "No timetable found for this section.",
                    cell_style
                )
            ]
        ]

        table = Table(data)

        table.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.7, colors.black),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ])
        )

        elements.append(table)

        doc.build(elements)

        pdf = buffer.getvalue()
        buffer.close()

        return pdf

    # ====================================
    # PRELOAD TIMETABLE ENTRIES
    # This avoids repeated database queries.
    # ====================================

    entries = (
        TimeTable.objects.filter(
            section=section
        )
        .select_related(
            "subject",
            "teacher",
            "assistant_teacher",
            "room",
            "room__building",
            "time_slot"
        )
    )

    entry_map = {}

    for entry in entries:

        key = (
            entry.time_slot.day,
            entry.time_slot.start_time,
            entry.time_slot.end_time
        )

        entry_map[key] = entry

    # ====================================
    # TABLE HEADER
    # ====================================

    data = []

    header = [
        Paragraph(
            "<b>Day</b>",
            header_style
        )
    ]

    for start, end in slots:

        start_text = escape(
            start.strftime("%I:%M %p")
        )

        end_text = escape(
            end.strftime("%I:%M %p")
        )

        time_text = (
            f"<b>{start_text}</b>"
            f"<br/>-<br/>"
            f"<b>{end_text}</b>"
        )

        header.append(
            Paragraph(
                time_text,
                header_style
            )
        )

    data.append(header)

    # ====================================
    # CELL TEXT FUNCTION
    # ====================================

    def get_entry_text(entry):

        if entry.is_lunch:

            return Paragraph(
                "<b>Lunch</b>",
                cell_style
            )

        subject_name = "-"

        subject_code = ""

        if entry.subject:

            subject_name = str(
                entry.subject.subject_name
            ).title()

            if entry.subject.subject_code:

                subject_code = str(
                    entry.subject.subject_code
                )

        teacher_name = (
            entry.teacher.name
            if entry.teacher
            else "-"
        )

        subject_code_text = ""

        if subject_code:

            subject_code_text = (
                f"<br/>"
                f"<font size='5'>"
                f"{escape(subject_code)}"
                f"</font>"
            )

        assistant_text = ""

        if entry.assistant_teacher:

            assistant_text = (
                f"<br/>Asst: "
                f"{escape(entry.assistant_teacher.name)}"
            )

        room_text = ""

        if entry.room:

            room_number = getattr(
                entry.room,
                "room_number",
                "-"
            )

            room_text = (
                f"<br/>Room: {escape(str(room_number))}"
            )

            if hasattr(entry.room, "building") and entry.room.building:

                building_name = getattr(
                    entry.room.building,
                    "building_name",
                    "-"
                )

                building_number = getattr(
                    entry.room.building,
                    "building_number",
                    "-"
                )

                room_text += (
                    f"<br/>Bldg: "
                    f"{escape(str(building_name))} "
                    f"({escape(str(building_number))})"
                )

        text = (
            f"<b>{escape(str(subject_name))}</b>"
            f"{subject_code_text}"
            f"<br/>Faculty: {escape(str(teacher_name))}"
            f"{assistant_text}"
            f"{room_text}"
        )

        return Paragraph(
            text,
            cell_style
        )

    # ====================================
    # TABLE BODY
    # ====================================

    for day in days:

        row = []

        row.append(
            Paragraph(
                f"<b>{escape(day)}</b>",
                day_style
            )
        )

        for start, end in slots:

            # Saturday holiday row
            if day == "Saturday":

                row.append(
                    Paragraph(
                        "<b>HOLIDAY</b>",
                        cell_style
                    )
                )

                continue

            entry = entry_map.get(
                (
                    day,
                    start,
                    end
                )
            )

            if entry:

                row.append(
                    get_entry_text(entry)
                )

            else:

                row.append("")

        data.append(row)

    # ====================================
    # COLUMN WIDTHS
    # ====================================

    page_width = landscape(A4)[0]

    usable_width = page_width - 24

    day_col_width = 65

    remaining_width = usable_width - day_col_width

    slot_width = remaining_width / len(slots)

    col_widths = [day_col_width]

    for _ in slots:

        col_widths.append(slot_width)

    table = Table(
        data,
        repeatRows=1,
        colWidths=col_widths
    )

    # ====================================
    # TABLE STYLE
    # ====================================

    style = TableStyle([

        # Header row
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 7),

        # Day column
        ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#E0E7FF")),
        ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),

        # Body
        ("FONTNAME", (1, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 6),

        # Alignment
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

        # Grid
        ("GRID", (0, 0), (-1, -1), 0.5, colors.black),

        # Padding
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 2),

        # Header extra padding
        ("TOPPADDING", (0, 0), (-1, 0), 6),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
    ])

    # ====================================
    # SATURDAY HOLIDAY ROW COLOR
    # ====================================

    saturday_row_index = days.index("Saturday") + 1

    style.add(
        "BACKGROUND",
        (0, saturday_row_index),
        (-1, saturday_row_index),
        colors.HexColor("#DC2626")
    )

    style.add(
        "TEXTCOLOR",
        (0, saturday_row_index),
        (-1, saturday_row_index),
        colors.white
    )

    style.add(
        "FONTNAME",
        (0, saturday_row_index),
        (-1, saturday_row_index),
        "Helvetica-Bold"
    )

    # ====================================
    # SUBJECT COLORS
    # ====================================

    color_list = [
        colors.lightblue,
        colors.lightgreen,
        colors.pink,
        colors.orange,
        colors.yellow,
        colors.lavender,
        colors.aqua,
        colors.coral
    ]

    subject_colors = {}
    color_index = 0

    for row_index in range(1, len(data)):

        day = days[row_index - 1]

        if day == "Saturday":
            continue

        for col_index in range(1, len(header)):

            start, end = slots[col_index - 1]

            entry = entry_map.get(
                (
                    day,
                    start,
                    end
                )
            )

            if not entry:
                continue

            if entry.is_lunch:

                style.add(
                    "BACKGROUND",
                    (col_index, row_index),
                    (col_index, row_index),
                    colors.lightgrey
                )

                continue

            if not entry.subject:
                continue

            subject_name = str(
                entry.subject.subject_name
            ).title()

            if subject_name not in subject_colors:

                subject_colors[subject_name] = color_list[
                    color_index % len(color_list)
                ]

                color_index += 1

            style.add(
                "BACKGROUND",
                (col_index, row_index),
                (col_index, row_index),
                subject_colors[subject_name]
            )

    table.setStyle(style)

    elements.append(table)

    doc.build(elements)

    pdf = buffer.getvalue()

    buffer.close()

    return pdf