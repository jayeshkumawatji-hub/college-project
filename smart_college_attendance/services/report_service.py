import io
from datetime import datetime
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from reportlab.lib.pagesizes import letter, landscape, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from flask import current_app

class ReportService:
    """
    Enterprise Attendance & WhatsApp Delivery Reporting Service.
    Produces professionally styled Excel workbooks (.xlsx) and printable PDF documents (.pdf).
    """

    # -------------------------------------------------------------------------
    # EXCEL EXPORT METHODS
    # -------------------------------------------------------------------------
    @staticmethod
    def export_daily_attendance_excel(records, class_info, subject_info, att_date) -> io.BytesIO:
        """Generates a styled Excel sheet for a daily attendance session."""
        wb = Workbook()
        ws = wb.active
        ws.title = "Daily Attendance"
        ws.views.sheetView[0].showGridLines = True

        # Styles
        navy_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_fill = PatternFill(start_color="3B82F6", end_color="3B82F6", fill_type="solid")
        present_fill = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
        absent_fill = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")
        white_bold = Font(name="Arial", size=11, bold=True, color="FFFFFF")
        title_font = Font(name="Arial", size=14, bold=True, color="FFFFFF")
        meta_font = Font(name="Arial", size=10, bold=True, color="1F2937")
        data_font = Font(name="Arial", size=10)
        
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1")
        )

        college_name = current_app.config.get("COLLEGE_NAME", "College Attendance Management")
        
        # Title block
        ws.merge_cells("A1:G1")
        ws["A1"] = college_name.upper()
        ws["A1"].font = title_font
        ws["A1"].fill = navy_fill
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 30

        # Subtitle
        ws.merge_cells("A2:G2")
        ws["A2"] = f"DAILY ATTENDANCE SESSION REPORT — {att_date}"
        ws["A2"].font = Font(name="Arial", size=11, bold=True, color="FFFFFF")
        ws["A2"].fill = header_fill
        ws["A2"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[2].height = 22

        # Metadata info
        ws["A3"] = f"Class: {class_info}"
        ws["A3"].font = meta_font
        ws["D3"] = f"Subject: {subject_info}"
        ws["D3"].font = meta_font
        ws.row_dimensions[3].height = 20

        # Table Headers
        headers = ["#", "Roll No", "Student Name", "Status", "Parent Name", "Parent WhatsApp", "Remarks"]
        for col_idx, h in enumerate(headers, start=1):
            cell = ws.cell(row=5, column=col_idx, value=h)
            cell.font = white_bold
            cell.fill = navy_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border
        ws.row_dimensions[5].height = 24

        # Rows
        total_present = 0
        total_absent = 0
        row_num = 6
        for idx, rec in enumerate(records, start=1):
            status = rec.status.upper()
            if status == "PRESENT":
                total_present += 1
                row_fill = present_fill
            else:
                total_absent += 1
                row_fill = absent_fill

            vals = [
                idx,
                rec.student.roll_number if rec.student else "N/A",
                rec.student.full_name if rec.student else "N/A",
                status,
                rec.student.parent_name if rec.student else "N/A",
                rec.student.parent_phone if rec.student else "N/A",
                rec.remarks or "-"
            ]
            for col_idx, v in enumerate(vals, start=1):
                c = ws.cell(row=row_num, column=col_idx, value=v)
                c.font = data_font
                c.border = thin_border
                if col_idx == 4:
                    c.fill = row_fill
                    c.font = Font(name="Arial", size=10, bold=True, color="166534" if status == "PRESENT" else "991B1B")
                    c.alignment = Alignment(horizontal="center")
                elif col_idx in (1, 2):
                    c.alignment = Alignment(horizontal="center")
                else:
                    c.alignment = Alignment(horizontal="left")
            row_num += 1

        # Summary box
        row_num += 1
        ws.cell(row=row_num, column=2, value="Total Students:").font = meta_font
        ws.cell(row=row_num, column=3, value=len(records)).font = meta_font
        ws.cell(row=row_num, column=4, value="Present:").font = meta_font
        ws.cell(row=row_num, column=5, value=total_present).font = Font(name="Arial", size=10, bold=True, color="166534")
        ws.cell(row=row_num, column=6, value="Absent:").font = meta_font
        ws.cell(row=row_num, column=7, value=total_absent).font = Font(name="Arial", size=10, bold=True, color="991B1B")

        # Column widths
        widths = {"A": 6, "B": 15, "C": 26, "D": 14, "E": 24, "F": 20, "G": 24}
        for col_letter, w in widths.items():
            ws.column_dimensions[col_letter].width = w

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    @staticmethod
    def export_student_summary_excel(students_data) -> io.BytesIO:
        """Exports student attendance percentage summary to Excel."""
        wb = Workbook()
        ws = wb.active
        ws.title = "Student Attendance %"
        ws.views.sheetView[0].showGridLines = True

        navy_fill = PatternFill(start_color="1E3A8A", end_color="1E3A8A", fill_type="solid")
        header_fill = PatternFill(start_color="2563EB", end_color="2563EB", fill_type="solid")
        white_bold = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        data_font = Font(name="Arial", size=9)
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1")
        )

        ws.merge_cells("A1:H1")
        ws["A1"] = "STUDENT-WISE ATTENDANCE PERCENTAGE REPORT"
        ws["A1"].font = Font(name="Arial", size=13, bold=True, color="FFFFFF")
        ws["A1"].fill = navy_fill
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 26

        headers = ["#", "Student ID", "Roll Number", "Student Name", "Class", "Total Sessions", "Attended", "Percentage"]
        for idx, h in enumerate(headers, start=1):
            c = ws.cell(row=3, column=idx, value=h)
            c.font = white_bold
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = thin_border
        ws.row_dimensions[3].height = 22

        row_num = 4
        for idx, item in enumerate(students_data, start=1):
            pct = item.get("percentage", 0.0)
            vals = [
                idx,
                item["student"].student_id_code,
                item["student"].roll_number,
                item["student"].full_name,
                item["student"].class_group.display_name if item["student"].class_group else "N/A",
                item["total_classes"],
                item["present_classes"],
                f"{pct:.1f}%"
            ]
            for col_idx, v in enumerate(vals, start=1):
                c = ws.cell(row=row_num, column=col_idx, value=v)
                c.font = data_font
                c.border = thin_border
                if col_idx in (1, 2, 3, 6, 7, 8):
                    c.alignment = Alignment(horizontal="center")
                if col_idx == 8:
                    c.font = Font(name="Arial", size=9, bold=True, color="166534" if pct >= 75 else ("B45309" if pct >= 60 else "DC2626"))
            row_num += 1

        widths = {"A": 6, "B": 16, "C": 15, "D": 26, "E": 28, "F": 15, "G": 15, "H": 15}
        for col, w in widths.items():
            ws.column_dimensions[col].width = w

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    @staticmethod
    def export_whatsapp_logs_excel(logs) -> io.BytesIO:
        """Exports WhatsApp notification audit history to Excel."""
        wb = Workbook()
        ws = wb.active
        ws.title = "WhatsApp Notifications"
        ws.views.sheetView[0].showGridLines = True

        navy_fill = PatternFill(start_color="065F46", end_color="065F46", fill_type="solid")
        header_fill = PatternFill(start_color="059669", end_color="059669", fill_type="solid")
        white_bold = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        data_font = Font(name="Arial", size=9)
        thin_border = Border(
            left=Side(style="thin", color="CBD5E1"),
            right=Side(style="thin", color="CBD5E1"),
            top=Side(style="thin", color="CBD5E1"),
            bottom=Side(style="thin", color="CBD5E1")
        )

        ws.merge_cells("A1:H1")
        ws["A1"] = "META WHATSAPP BUSINESS CLOUD API — NOTIFICATION DELIVERY LOG"
        ws["A1"].font = Font(name="Arial", size=13, bold=True, color="FFFFFF")
        ws["A1"].fill = navy_fill
        ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 28

        headers = ["#", "Date & Time", "Student Name", "Roll No", "Parent Name", "WhatsApp Number", "Status", "Message ID / Details"]
        for idx, h in enumerate(headers, start=1):
            c = ws.cell(row=3, column=idx, value=h)
            c.font = white_bold
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center")
            c.border = thin_border
        ws.row_dimensions[3].height = 22

        row_num = 4
        for idx, log in enumerate(logs, start=1):
            dt_str = log.sent_at.strftime("%Y-%m-%d %H:%M:%S") if log.sent_at else "N/A"
            vals = [
                idx,
                dt_str,
                log.student.full_name if log.student else "N/A",
                log.student.roll_number if log.student else "N/A",
                log.parent_name,
                log.recipient_phone,
                log.status,
                log.message_id or log.error_message or "-"
            ]
            for col_idx, v in enumerate(vals, start=1):
                c = ws.cell(row=row_num, column=col_idx, value=v)
                c.font = data_font
                c.border = thin_border
                if col_idx == 7:
                    c.alignment = Alignment(horizontal="center")
                    c.font = Font(name="Arial", size=9, bold=True, color="059669" if log.status == "SENT" else ("D97706" if log.status == "SKIPPED" else "DC2626"))
                elif col_idx in (1, 2, 4, 6):
                    c.alignment = Alignment(horizontal="center")
            row_num += 1

        widths = {"A": 6, "B": 20, "C": 24, "D": 14, "E": 22, "F": 18, "G": 12, "H": 40}
        for col, w in widths.items():
            ws.column_dimensions[col].width = w

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    # -------------------------------------------------------------------------
    # PDF EXPORT METHODS (ReportLab)
    # -------------------------------------------------------------------------
    @staticmethod
    def export_daily_attendance_pdf(records, class_info, subject_info, att_date) -> io.BytesIO:
        """Generates a professional attendance PDF sheet."""
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=36,
            rightMargin=36,
            topMargin=36,
            bottomMargin=36
        )

        styles = getSampleStyleSheet()
        college_title = ParagraphStyle(
            "CollegeTitle",
            parent=styles["Heading1"],
            fontSize=16,
            leading=20,
            textColor=colors.HexColor("#1E3A8A"),
            alignment=1,
            spaceAfter=4
        )
        report_sub = ParagraphStyle(
            "ReportSub",
            parent=styles["Normal"],
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#475569"),
            alignment=1,
            spaceAfter=12
        )
        meta_style = ParagraphStyle(
            "MetaStyle",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#1E293B")
        )

        elements = []
        college_name = current_app.config.get("COLLEGE_NAME", "College Attendance System")
        elements.append(Paragraph(college_name.upper(), college_title))
        elements.append(Paragraph(f"Daily Attendance Session Report — <b>{att_date}</b>", report_sub))

        # Metadata table
        meta_data = [
            [
                Paragraph(f"<b>Class:</b> {class_info}", meta_style),
                Paragraph(f"<b>Subject:</b> {subject_info}", meta_style),
                Paragraph(f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M')}", meta_style)
            ]
        ]
        meta_table = Table(meta_data, colWidths=[180, 200, 140])
        meta_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
            ("PADDING", (0, 0), (-1, -1), 6),
            ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ]))
        elements.append(meta_table)
        elements.append(Spacer(1, 14))

        # Attendance Table
        table_data = [["#", "Roll No", "Student Name", "Status", "Parent WhatsApp", "Remarks"]]
        present_count = 0
        absent_count = 0

        for idx, rec in enumerate(records, start=1):
            st = rec.status.upper()
            if st == "PRESENT":
                present_count += 1
            else:
                absent_count += 1

            table_data.append([
                str(idx),
                rec.student.roll_number if rec.student else "N/A",
                rec.student.full_name if rec.student else "N/A",
                st,
                rec.student.parent_phone if rec.student else "N/A",
                rec.remarks or "-"
            ])

        att_table = Table(table_data, colWidths=[24, 70, 150, 70, 110, 96])
        t_style = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 9),
            ("ALIGN", (0, 0), (-1, 0), "CENTER"),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
            ("TOPPADDING", (0, 0), (-1, 0), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
            ("FONTSIZE", (0, 1), (-1, -1), 8),
            ("ALIGN", (0, 1), (0, -1), "CENTER"),
            ("ALIGN", (1, 1), (1, -1), "CENTER"),
            ("ALIGN", (3, 1), (3, -1), "CENTER"),
            ("ALIGN", (4, 1), (4, -1), "CENTER"),
        ]

        # Row zebra and status colors
        for row_idx, rec in enumerate(records, start=1):
            if rec.status.upper() == "PRESENT":
                t_style.append(("TEXTCOLOR", (3, row_idx), (3, row_idx), colors.HexColor("#166534")))
                t_style.append(("FONTNAME", (3, row_idx), (3, row_idx), "Helvetica-Bold"))
            else:
                t_style.append(("TEXTCOLOR", (3, row_idx), (3, row_idx), colors.HexColor("#DC2626")))
                t_style.append(("FONTNAME", (3, row_idx), (3, row_idx), "Helvetica-Bold"))
                t_style.append(("BACKGROUND", (0, row_idx), (-1, row_idx), colors.HexColor("#FEF2F2")))

        att_table.setStyle(TableStyle(t_style))
        elements.append(att_table)
        elements.append(Spacer(1, 14))

        # Summary box
        summary_text = (
            f"<b>Total Students:</b> {len(records)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<font color='#166534'><b>Present:</b> {present_count}</font> &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<font color='#DC2626'><b>Absent:</b> {absent_count}</font> &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Attendance Rate:</b> {(present_count/len(records)*100 if records else 0):.1f}%"
        )
        elements.append(Paragraph(summary_text, ParagraphStyle("Summary", parent=styles["Normal"], fontSize=9, alignment=1)))

        doc.build(elements)
        buffer.seek(0)
        return buffer
