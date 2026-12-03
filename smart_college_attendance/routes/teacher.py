from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify, session
from flask_login import login_required, current_user
from models import (
    db, Teacher, Student, ClassModel, Subject, TeacherAssignment, Attendance, WhatsAppLog
)
from services import log_audit, WhatsAppCloudService
from . import teacher_required

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")

def get_current_teacher():
    """Helper to get the Teacher profile of the current logged-in user."""
    if current_user.is_admin:
        # Admin can view teacher panel using first teacher or None
        return Teacher.query.first()
    return current_user.teacher_profile

# ------------------------------------------------------------------------------
# 1. Teacher Dashboard
# ------------------------------------------------------------------------------
@teacher_bp.route("/dashboard")
@login_required
@teacher_required
def dashboard():
    teacher = get_current_teacher()
    if not teacher and not current_user.is_admin:
        flash("No teacher profile linked to your user account. Please contact admin.", "warning")
        return redirect(url_for("auth.logout"))

    today = date.today()
    assignments = teacher.assignments.all() if teacher else []
    
    # Sessions marked today by this teacher
    today_sessions = Attendance.query.filter(
        Attendance.teacher_id == teacher.id if teacher else True,
        Attendance.attendance_date == today
    ).all() if teacher else []

    total_marked_today = len(today_sessions)
    total_absent_today = sum(1 for s in today_sessions if s.status == "ABSENT")
    total_present_today = sum(1 for s in today_sessions if s.status == "PRESENT")

    # Distinct classes and subjects assigned
    assigned_classes = list({a.class_ref for a in assignments if a.class_ref})
    assigned_subjects = list({a.subject for a in assignments if a.subject})

    return render_template(
        "teacher/dashboard.html",
        teacher=teacher,
        assignments=assignments,
        today=today,
        total_marked_today=total_marked_today,
        total_absent_today=total_absent_today,
        total_present_today=total_present_today,
        assigned_classes_count=len(assigned_classes),
        assigned_subjects_count=len(assigned_subjects)
    )

# ------------------------------------------------------------------------------
# 2. Mark Attendance
# ------------------------------------------------------------------------------
@teacher_bp.route("/mark-attendance", methods=["GET", "POST"])
@login_required
@teacher_required
def mark_attendance():
    teacher = get_current_teacher()
    assignments = teacher.assignments.all() if teacher else TeacherAssignment.query.all()

    # Query params for selection
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    date_str = request.args.get("date", "").strip() or date.today().strftime("%Y-%m-%d")

    try:
        attendance_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        attendance_date = date.today()

    students_list = []
    existing_attendance_map = {}
    selected_class = None
    selected_subject = None

    if class_id and subject_id:
        # Authorization check: verify teacher is assigned to this class and subject (unless admin)
        if not current_user.is_admin and teacher:
            is_assigned = TeacherAssignment.query.filter_by(
                teacher_id=teacher.id,
                class_id=class_id,
                subject_id=subject_id
            ).first()
            if not is_assigned:
                flash("Unauthorized: You are not assigned to teach this class and subject.", "danger")
                return redirect(url_for("teacher.mark_attendance"))

        selected_class = ClassModel.query.get(class_id)
        selected_subject = Subject.query.get(subject_id)

        if selected_class and selected_subject:
            students_list = Student.query.filter_by(
                class_id=class_id,
                status="Active"
            ).order_by(Student.roll_number.asc()).all()

            # Check if attendance was already recorded for this session
            existing_records = Attendance.query.filter_by(
                class_id=class_id,
                subject_id=subject_id,
                attendance_date=attendance_date
            ).all()

            for rec in existing_records:
                existing_attendance_map[rec.student_id] = rec

    # Form Submission (Save or Update Attendance)
    if request.method == "POST":
        post_class_id = request.form.get("class_id", type=int)
        post_subject_id = request.form.get("subject_id", type=int)
        post_date_str = request.form.get("attendance_date", "").strip()

        try:
            post_date = datetime.strptime(post_date_str, "%Y-%m-%d").date()
        except ValueError:
            post_date = date.today()

        # Authorization check on POST
        if not current_user.is_admin and teacher:
            is_assigned = TeacherAssignment.query.filter_by(
                teacher_id=teacher.id,
                class_id=post_class_id,
                subject_id=post_subject_id
            ).first()
            if not is_assigned:
                flash("Unauthorized attendance submission attempt.", "danger")
                return redirect(url_for("teacher.mark_attendance"))

        class_obj = ClassModel.query.get_or_404(post_class_id)
        subject_obj = Subject.query.get_or_404(post_subject_id)
        class_students = Student.query.filter_by(class_id=post_class_id, status="Active").all()

        effective_teacher = teacher or Teacher.query.first()
        if not effective_teacher:
            flash("No teacher profile found in system. Please add a teacher first.", "danger")
            return redirect(url_for("teacher.mark_attendance", class_id=post_class_id, subject_id=post_subject_id, date=post_date_str))

        if not class_students:
            flash("No active students found in this class.", "warning")
            return redirect(url_for("teacher.mark_attendance", class_id=post_class_id, subject_id=post_subject_id, date=post_date_str))

        present_count = 0
        absent_count = 0
        absent_attendance_records = []

        for student in class_students:
            status_val = request.form.get(f"status_{student.id}", "PRESENT").upper()
            remarks_val = request.form.get(f"remarks_{student.id}", "").strip()

            if status_val not in ("PRESENT", "ABSENT", "LATE"):
                status_val = "PRESENT"

            # Check for existing attendance record (Rule: one record per student/class/subject/date)
            record = Attendance.query.filter_by(
                student_id=student.id,
                class_id=post_class_id,
                subject_id=post_subject_id,
                attendance_date=post_date
            ).first()

            if record:
                # Update existing record
                record.status = status_val
                record.remarks = remarks_val
                record.teacher_id = teacher.id if teacher else record.teacher_id
            else:
                # Create new record
                record = Attendance(
                    student_id=student.id,
                    class_id=post_class_id,
                    subject_id=post_subject_id,
                    teacher_id=effective_teacher.id,
                    attendance_date=post_date,
                    status=status_val,
                    remarks=remarks_val
                )
                db.session.add(record)

            db.session.flush()

            if status_val == "PRESENT":
                present_count += 1
            elif status_val == "ABSENT":
                absent_count += 1
                absent_attendance_records.append(record)

        db.session.commit()

        # Dispatch Automatic Meta WhatsApp Notifications for Absent Students
        whatsapp_service = WhatsAppCloudService()
        notification_results = whatsapp_service.process_absent_notifications(
            absent_attendance_records=absent_attendance_records,
            class_name=class_obj.display_name,
            subject_name=subject_obj.subject_name,
            attendance_date=post_date
        )

        log_audit(
            "SUBMIT_ATTENDANCE",
            f"Attendance saved for {class_obj.display_name} | {subject_obj.subject_name} ({post_date}). "
            f"Present: {present_count}, Absent: {absent_count}. "
            f"WhatsApp sent: {notification_results['sent']}, skipped: {notification_results['skipped']}, failed: {notification_results['failed']}."
        )

        flash(
            f"Attendance saved successfully! ({present_count} Present, {absent_count} Absent). "
            f"WhatsApp Alerts: {notification_results['sent']} ready/logged, {notification_results['skipped']} skipped (duplicate/no consent).",
            "success"
        )
        session["pending_wa_links"] = [
            item for item in notification_results.get("details", [])
            if item.get("wa_me_url")
        ]
        return redirect(url_for("teacher.view_attendance", class_id=post_class_id, subject_id=post_subject_id, date=post_date_str))

    return render_template(
        "teacher/mark_attendance.html",
        teacher=teacher,
        assignments=assignments,
        selected_class_id=class_id,
        selected_subject_id=subject_id,
        selected_date=attendance_date,
        selected_class=selected_class,
        selected_subject=selected_subject,
        students=students_list,
        existing_attendance=existing_attendance_map
    )

# ------------------------------------------------------------------------------
# 3. View Previous Attendance
# ------------------------------------------------------------------------------
@teacher_bp.route("/view-attendance")
@login_required
@teacher_required
def view_attendance():
    teacher = get_current_teacher()
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    date_str = request.args.get("date", "").strip()

    query = Attendance.query
    if teacher and not current_user.is_admin:
        query = query.filter(Attendance.teacher_id == teacher.id)

    if class_id:
        query = query.filter(Attendance.class_id == class_id)
    if subject_id:
        query = query.filter(Attendance.subject_id == subject_id)
    if date_str:
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d").date()
            query = query.filter(Attendance.attendance_date == d)
        except ValueError:
            pass

    records = query.order_by(Attendance.attendance_date.desc(), Attendance.id.desc()).limit(150).all()
    assignments = teacher.assignments.all() if teacher else TeacherAssignment.query.all()
    pending_wa_links = session.pop("pending_wa_links", [])

    return render_template(
        "teacher/view_attendance.html",
        records=records,
        assignments=assignments,
        selected_class_id=class_id,
        selected_subject_id=subject_id,
        selected_date=date_str,
        pending_wa_links=pending_wa_links
    )
