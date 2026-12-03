from datetime import datetime, date
from flask import Blueprint, render_template, request, send_file, flash, redirect, url_for
from flask_login import login_required
from models import (
    db, Attendance, Student, ClassModel, Subject, Course, WhatsAppLog
)
from services import ReportService
from . import admin_required

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")

# ------------------------------------------------------------------------------
# 1. Reports Hub
# ------------------------------------------------------------------------------
@reports_bp.route("/")
@login_required
def index():
    classes = ClassModel.query.order_by(ClassModel.class_name).all()
    subjects = Subject.query.order_by(Subject.subject_name).all()
    return render_template("reports/index.html", classes=classes, subjects=subjects, today=date.today())

# ------------------------------------------------------------------------------
# 2. Daily Attendance Report
# ------------------------------------------------------------------------------
@reports_bp.route("/daily")
@login_required
def daily():
    date_str = request.args.get("date", "").strip() or date.today().strftime("%Y-%m-%d")
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    export_format = request.args.get("export", "").lower()

    try:
        att_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        att_date = date.today()

    query = Attendance.query.filter(Attendance.attendance_date == att_date)
    if class_id:
        query = query.filter(Attendance.class_id == class_id)
    if subject_id:
        query = query.filter(Attendance.subject_id == subject_id)

    records = query.join(Student).order_by(Student.roll_number.asc()).all()
    classes = ClassModel.query.order_by(ClassModel.class_name).all()
    subjects = Subject.query.order_by(Subject.subject_name).all()

    class_obj = db.session.get(ClassModel, class_id) if class_id else None
    subject_obj = db.session.get(Subject, subject_id) if subject_id else None
    class_info = class_obj.display_name if class_obj else "All Classes"
    subject_info = subject_obj.subject_name if subject_obj else "All Subjects"

    if export_format == "excel":
        excel_buffer = ReportService.export_daily_attendance_excel(records, class_info, subject_info, date_str)
        filename = f"Attendance_{class_info}_{date_str}.xlsx".replace(" ", "_").replace("/", "-")
        return send_file(
            excel_buffer,
            as_attachment=True,
            download_name=filename,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    elif export_format == "pdf":
        pdf_buffer = ReportService.export_daily_attendance_pdf(records, class_info, subject_info, date_str)
        filename = f"Attendance_{class_info}_{date_str}.pdf".replace(" ", "_").replace("/", "-")
        return send_file(
            pdf_buffer,
            as_attachment=True,
            download_name=filename,
            mimetype="application/pdf"
        )

    present_count = sum(1 for r in records if r.status == "PRESENT")
    absent_count = sum(1 for r in records if r.status == "ABSENT")

    return render_template(
        "reports/daily.html",
        records=records,
        classes=classes,
        subjects=subjects,
        selected_date=date_str,
        selected_class=class_id,
        selected_subject=subject_id,
        present_count=present_count,
        absent_count=absent_count
    )

# ------------------------------------------------------------------------------
# 3. Monthly Attendance Report
# ------------------------------------------------------------------------------
@reports_bp.route("/monthly")
@login_required
def monthly():
    month = request.args.get("month", type=int, default=date.today().month)
    year = request.args.get("year", type=int, default=date.today().year)
    if not (1 <= month <= 12):
        month = date.today().month
    if not (2000 <= year <= 2100):
        year = date.today().year
    class_id = request.args.get("class_id", type=int)

    classes = ClassModel.query.order_by(ClassModel.class_name).all()

    # Query attendance grouped by student for the given month & year
    query = db.session.query(
        Attendance.student_id,
        db.func.count(Attendance.id).label("total_sessions"),
        db.func.sum(db.case((Attendance.status == "PRESENT", 1), else_=0)).label("present_sessions"),
        db.func.sum(db.case((Attendance.status == "ABSENT", 1), else_=0)).label("absent_sessions")
    ).filter(
        db.extract("month", Attendance.attendance_date) == month,
        db.extract("year", Attendance.attendance_date) == year
    )

    if class_id:
        query = query.filter(Attendance.class_id == class_id)

    monthly_stats = query.group_by(Attendance.student_id).all()

    # Build student summary list
    summary_data = []
    for stat in monthly_stats:
        student = Student.query.get(stat.student_id)
        if not student:
            continue
        tot = stat.total_sessions or 0
        pres = int(stat.present_sessions or 0)
        pct = (pres / tot * 100) if tot > 0 else 0.0
        summary_data.append({
            "student": student,
            "total_classes": tot,
            "present_classes": pres,
            "absent_classes": int(stat.absent_sessions or 0),
            "percentage": pct
        })

    summary_data.sort(key=lambda x: x["student"].roll_number)

    return render_template(
        "reports/monthly.html",
        summary_data=summary_data,
        classes=classes,
        selected_class=class_id,
        selected_month=month,
        selected_year=year
    )

# ------------------------------------------------------------------------------
# 4. Student-wise Attendance Percentage
# ------------------------------------------------------------------------------
@reports_bp.route("/students-percentage")
@login_required
def students_percentage():
    class_id = request.args.get("class_id", type=int)
    threshold = request.args.get("threshold", type=float)
    export_format = request.args.get("export", "").lower()

    classes = ClassModel.query.order_by(ClassModel.class_name).all()
    
    # Query students
    students_query = Student.query.filter_by(status="Active")
    if class_id:
        students_query = students_query.filter(Student.class_id == class_id)
    students = students_query.order_by(Student.roll_number.asc()).all()

    students_data = []
    for s in students:
        total = Attendance.query.filter_by(student_id=s.id).count()
        present = Attendance.query.filter_by(student_id=s.id, status="PRESENT").count()
        absent = Attendance.query.filter_by(student_id=s.id, status="ABSENT").count()
        pct = (present / total * 100) if total > 0 else 0.0

        if threshold is not None:
            if pct > threshold:
                continue

        students_data.append({
            "student": s,
            "total_classes": total,
            "present_classes": present,
            "absent_classes": absent,
            "percentage": pct
        })

    if export_format == "excel":
        buf = ReportService.export_student_summary_excel(students_data)
        return send_file(
            buf,
            as_attachment=True,
            download_name="Student_Attendance_Percentages.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    return render_template(
        "reports/student_summary.html",
        students_data=students_data,
        classes=classes,
        selected_class=class_id,
        selected_threshold=threshold
    )

# ------------------------------------------------------------------------------
# 5. WhatsApp Delivery Report
# ------------------------------------------------------------------------------
@reports_bp.route("/whatsapp")
@login_required
@admin_required
def whatsapp_report():
    status = request.args.get("status", "").strip()
    export_format = request.args.get("export", "").lower()

    query = WhatsAppLog.query
    if status:
        query = query.filter(WhatsAppLog.status == status)

    logs = query.order_by(WhatsAppLog.sent_at.desc()).all()

    if export_format == "excel":
        buf = ReportService.export_whatsapp_logs_excel(logs)
        return send_file(
            buf,
            as_attachment=True,
            download_name="WhatsApp_Delivery_Report.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    total_count = WhatsAppLog.query.count()
    sent_count = WhatsAppLog.query.filter_by(status="SENT").count()
    failed_count = WhatsAppLog.query.filter_by(status="FAILED").count()
    skipped_count = WhatsAppLog.query.filter_by(status="SKIPPED").count()
    success_rate = (sent_count / (sent_count + failed_count) * 100) if (sent_count + failed_count) > 0 else 100.0

    return render_template(
        "reports/whatsapp_report.html",
        logs=logs,
        selected_status=status,
        total_count=total_count,
        sent_count=sent_count,
        failed_count=failed_count,
        skipped_count=skipped_count,
        success_rate=success_rate
    )
