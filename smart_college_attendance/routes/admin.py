from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required
from models import (
    db, User, Teacher, Student, Course, ClassModel, Subject,
    TeacherAssignment, Attendance, WhatsAppLog, AuditLog
)
from services import log_audit
from . import admin_required

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# ------------------------------------------------------------------------------
# 1. Admin Dashboard
# ------------------------------------------------------------------------------
@admin_bp.route("/dashboard")
@login_required
@admin_required
def dashboard():
    today = date.today()
    
    total_students = Student.query.filter_by(status="Active").count()
    total_teachers = Teacher.query.count()
    total_classes = ClassModel.query.count()
    total_courses = Course.query.count()

    # Today's attendance stats
    today_records = Attendance.query.filter(Attendance.attendance_date == today).all()
    today_total = len(today_records)
    today_present = sum(1 for r in today_records if r.status == "PRESENT")
    today_absent = sum(1 for r in today_records if r.status == "ABSENT")
    attendance_rate = (today_present / today_total * 100) if today_total > 0 else 0.0

    # WhatsApp notification stats
    total_whatsapp_sent = WhatsAppLog.query.filter_by(status="SENT").count()
    total_whatsapp_failed = WhatsAppLog.query.filter_by(status="FAILED").count()
    total_whatsapp_skipped = WhatsAppLog.query.filter_by(status="SKIPPED").count()

    # Recent activity
    recent_attendances = Attendance.query.order_by(Attendance.created_at.desc()).limit(8).all()
    recent_whatsapp_logs = WhatsAppLog.query.order_by(WhatsAppLog.sent_at.desc()).limit(8).all()

    return render_template(
        "admin/dashboard.html",
        total_students=total_students,
        total_teachers=total_teachers,
        total_classes=total_classes,
        total_courses=total_courses,
        today_total=today_total,
        today_present=today_present,
        today_absent=today_absent,
        attendance_rate=attendance_rate,
        total_whatsapp_sent=total_whatsapp_sent,
        total_whatsapp_failed=total_whatsapp_failed,
        total_whatsapp_skipped=total_whatsapp_skipped,
        recent_attendances=recent_attendances,
        recent_whatsapp_logs=recent_whatsapp_logs,
        today_date=today
    )

# ------------------------------------------------------------------------------
# 2. Student Management
# ------------------------------------------------------------------------------
@admin_bp.route("/students")
@login_required
@admin_required
def students():
    search = request.args.get("search", "").strip()
    class_id = request.args.get("class_id", type=int)
    course_id = request.args.get("course_id", type=int)
    status_filter = request.args.get("status", "").strip()

    query = Student.query

    if search:
        query = query.filter(
            (Student.full_name.ilike(f"%{search}%")) |
            (Student.roll_number.ilike(f"%{search}%")) |
            (Student.student_id_code.ilike(f"%{search}%")) |
            (Student.parent_name.ilike(f"%{search}%")) |
            (Student.parent_phone.ilike(f"%{search}%"))
        )
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if course_id:
        query = query.filter(Student.course_id == course_id)
    if status_filter:
        query = query.filter(Student.status == status_filter)

    students_list = query.order_by(Student.roll_number.asc()).all()
    courses_list = Course.query.order_by(Course.course_name).all()
    classes_list = ClassModel.query.order_by(ClassModel.class_name).all()

    return render_template(
        "admin/students.html",
        students=students_list,
        courses=courses_list,
        classes=classes_list,
        search=search,
        selected_class=class_id,
        selected_course=course_id,
        selected_status=status_filter
    )

@admin_bp.route("/students/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_student():
    courses = Course.query.order_by(Course.course_name).all()
    classes = ClassModel.query.order_by(ClassModel.class_name).all()

    if request.method == "POST":
        student_id_code = request.form.get("student_id_code", "").strip()
        full_name = request.form.get("full_name", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        course_id = request.form.get("course_id", type=int)
        class_id = request.form.get("class_id", type=int)
        parent_name = request.form.get("parent_name", "").strip()
        parent_phone = request.form.get("parent_phone", "").strip()
        whatsapp_consent = bool(request.form.get("whatsapp_consent"))
        admission_date_str = request.form.get("admission_date", "").strip()
        status = request.form.get("status", "Active")

        # Validation
        if not (student_id_code and full_name and roll_number and course_id and class_id and parent_name and parent_phone and admission_date_str):
            flash("All required fields must be filled.", "danger")
            return render_template("admin/student_form.html", courses=courses, classes=classes, student=None)

        if Student.query.filter_by(student_id_code=student_id_code).first():
            flash(f"Student ID Code '{student_id_code}' is already registered.", "danger")
            return render_template("admin/student_form.html", courses=courses, classes=classes, student=None)

        if Student.query.filter_by(class_id=class_id, roll_number=roll_number).first():
            flash(f"Roll Number '{roll_number}' already exists in this class.", "danger")
            return render_template("admin/student_form.html", courses=courses, classes=classes, student=None)

        try:
            admission_date = datetime.strptime(admission_date_str, "%Y-%m-%d").date()
        except ValueError:
            admission_date = date.today()

        new_student = Student(
            student_id_code=student_id_code,
            full_name=full_name,
            roll_number=roll_number,
            course_id=course_id,
            class_id=class_id,
            parent_name=parent_name,
            parent_phone=parent_phone,
            whatsapp_consent=whatsapp_consent,
            admission_date=admission_date,
            status=status
        )
        db.session.add(new_student)
        db.session.commit()

        log_audit("STUDENT_CREATED", f"Created student {full_name} ({roll_number}) in class ID {class_id}")
        flash(f"Student '{full_name}' added successfully!", "success")
        return redirect(url_for("admin.students"))

    return render_template("admin/student_form.html", courses=courses, classes=classes, student=None)

@admin_bp.route("/students/edit/<int:id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_student(id):
    student = Student.query.get_or_404(id)
    courses = Course.query.order_by(Course.course_name).all()
    classes = ClassModel.query.order_by(ClassModel.class_name).all()

    if request.method == "POST":
        student_id_code = request.form.get("student_id_code", "").strip()
        full_name = request.form.get("full_name", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        course_id = request.form.get("course_id", type=int)
        class_id = request.form.get("class_id", type=int)
        parent_name = request.form.get("parent_name", "").strip()
        parent_phone = request.form.get("parent_phone", "").strip()
        whatsapp_consent = bool(request.form.get("whatsapp_consent"))
        admission_date_str = request.form.get("admission_date", "").strip()
        status = request.form.get("status", "Active")

        if not (student_id_code and full_name and roll_number and course_id and class_id and parent_name and parent_phone):
            flash("All required fields must be filled.", "danger")
            return render_template("admin/student_form.html", courses=courses, classes=classes, student=student)

        # Uniqueness checks
        existing_code = Student.query.filter(Student.student_id_code == student_id_code, Student.id != id).first()
        if existing_code:
            flash(f"Student ID Code '{student_id_code}' belongs to another student.", "danger")
            return render_template("admin/student_form.html", courses=courses, classes=classes, student=student)

        existing_roll = Student.query.filter(
            Student.class_id == class_id,
            Student.roll_number == roll_number,
            Student.id != id
        ).first()
        if existing_roll:
            flash(f"Roll Number '{roll_number}' already exists in the selected class.", "danger")
            return render_template("admin/student_form.html", courses=courses, classes=classes, student=student)

        try:
            student.admission_date = datetime.strptime(admission_date_str, "%Y-%m-%d").date()
        except ValueError:
            pass

        student.student_id_code = student_id_code
        student.full_name = full_name
        student.roll_number = roll_number
        student.course_id = course_id
        student.class_id = class_id
        student.parent_name = parent_name
        student.parent_phone = parent_phone
        student.whatsapp_consent = whatsapp_consent
        student.status = status

        db.session.commit()
        log_audit("STUDENT_UPDATED", f"Updated student {full_name} ({roll_number})")
        flash(f"Student '{full_name}' updated successfully!", "success")
        return redirect(url_for("admin.students"))

    return render_template("admin/student_form.html", courses=courses, classes=classes, student=student)

@admin_bp.route("/students/delete/<int:id>", methods=["POST"])
@login_required
@admin_required
def delete_student(id):
    student = Student.query.get_or_404(id)
    name = student.full_name
    roll = student.roll_number
    db.session.delete(student)
    db.session.commit()
    log_audit("STUDENT_DELETED", f"Deleted student {name} ({roll})")
    flash(f"Student '{name}' has been deleted.", "info")
    return redirect(url_for("admin.students"))

# ------------------------------------------------------------------------------
# 3. Teacher Management
# ------------------------------------------------------------------------------
@admin_bp.route("/teachers")
@login_required
@admin_required
def teachers():
    search = request.args.get("search", "").strip()
    query = Teacher.query
    if search:
        query = query.filter(
            (Teacher.full_name.ilike(f"%{search}%")) |
            (Teacher.employee_id.ilike(f"%{search}%")) |
            (Teacher.email.ilike(f"%{search}%")) |
            (Teacher.department.ilike(f"%{search}%"))
        )
    teachers_list = query.order_by(Teacher.full_name.asc()).all()
    return render_template("admin/teachers.html", teachers=teachers_list, search=search)

@admin_bp.route("/teachers/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_teacher():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        employee_id = request.form.get("employee_id", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        department = request.form.get("department", "").strip()
        qualification = request.form.get("qualification", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not (full_name and employee_id and email and phone and department and username and password):
            flash("All required fields must be filled.", "danger")
            return render_template("admin/teacher_form.html", teacher=None)

        if User.query.filter_by(username=username).first():
            flash(f"Username '{username}' is already in use.", "danger")
            return render_template("admin/teacher_form.html", teacher=None)

        if User.query.filter_by(email=email).first() or Teacher.query.filter_by(email=email).first():
            flash(f"Email '{email}' is already registered.", "danger")
            return render_template("admin/teacher_form.html", teacher=None)

        if Teacher.query.filter_by(employee_id=employee_id).first():
            flash(f"Employee ID '{employee_id}' is already registered.", "danger")
            return render_template("admin/teacher_form.html", teacher=None)

        # Create user account for teacher
        user = User(username=username, email=email, role="teacher", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        # Create teacher profile
        teacher = Teacher(
            user_id=user.id,
            employee_id=employee_id,
            full_name=full_name,
            email=email,
            phone=phone,
            department=department,
            qualification=qualification
        )
        db.session.add(teacher)
        db.session.commit()

        log_audit("TEACHER_CREATED", f"Created teacher {full_name} ({employee_id}) with user account '{username}'")
        flash(f"Teacher '{full_name}' and login account created successfully!", "success")
        return redirect(url_for("admin.teachers"))

    return render_template("admin/teacher_form.html", teacher=None)

@admin_bp.route("/teachers/edit/<int:id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_teacher(id):
    teacher = Teacher.query.get_or_404(id)
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        employee_id = request.form.get("employee_id", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        department = request.form.get("department", "").strip()
        qualification = request.form.get("qualification", "").strip()
        new_password = request.form.get("new_password", "").strip()
        is_active = bool(request.form.get("is_active"))

        existing_email = Teacher.query.filter(Teacher.email == email, Teacher.id != id).first()
        if existing_email:
            flash(f"Email '{email}' is already registered to another teacher.", "danger")
            return render_template("admin/teacher_form.html", teacher=teacher)

        existing_emp = Teacher.query.filter(Teacher.employee_id == employee_id, Teacher.id != id).first()
        if existing_emp:
            flash(f"Employee ID '{employee_id}' is already registered to another teacher.", "danger")
            return render_template("admin/teacher_form.html", teacher=teacher)

        teacher.full_name = full_name
        teacher.employee_id = employee_id
        teacher.email = email
        teacher.phone = phone
        teacher.department = department
        teacher.qualification = qualification

        if teacher.user:
            teacher.user.email = email
            teacher.user.is_active = is_active
            if new_password:
                teacher.user.set_password(new_password)

        db.session.commit()
        log_audit("TEACHER_UPDATED", f"Updated teacher {full_name} ({employee_id})")
        flash(f"Teacher '{full_name}' updated successfully!", "success")
        return redirect(url_for("admin.teachers"))

    return render_template("admin/teacher_form.html", teacher=teacher)

@admin_bp.route("/teachers/delete/<int:id>", methods=["POST"])
@login_required
@admin_required
def delete_teacher(id):
    teacher = Teacher.query.get_or_404(id)
    user = teacher.user
    name = teacher.full_name
    db.session.delete(teacher)
    if user:
        db.session.delete(user)
    db.session.commit()
    log_audit("TEACHER_DELETED", f"Deleted teacher {name}")
    flash(f"Teacher '{name}' and associated login removed.", "info")
    return redirect(url_for("admin.teachers"))

# ------------------------------------------------------------------------------
# 4. Courses, Classes & Subjects
# ------------------------------------------------------------------------------
@admin_bp.route("/academics")
@login_required
@admin_required
def academics():
    courses = Course.query.order_by(Course.course_name).all()
    classes = ClassModel.query.order_by(ClassModel.class_name).all()
    subjects = Subject.query.order_by(Subject.subject_name).all()
    return render_template(
        "admin/courses_classes.html",
        courses=courses,
        classes=classes,
        subjects=subjects
    )

@admin_bp.route("/courses/add", methods=["POST"])
@login_required
@admin_required
def add_course():
    name = request.form.get("course_name", "").strip()
    code = request.form.get("course_code", "").strip()
    desc = request.form.get("description", "").strip()
    if not (name and code):
        flash("Course name and code are required.", "danger")
        return redirect(url_for("admin.academics"))
    if Course.query.filter_by(course_code=code).first():
        flash(f"Course code '{code}' already exists.", "warning")
        return redirect(url_for("admin.academics"))
    
    course = Course(course_name=name, course_code=code, description=desc)
    db.session.add(course)
    db.session.commit()
    log_audit("COURSE_CREATED", f"Created course {name} ({code})")
    flash(f"Course '{name}' added successfully!", "success")
    return redirect(url_for("admin.academics"))

@admin_bp.route("/classes/add", methods=["POST"])
@login_required
@admin_required
def add_class():
    name = request.form.get("class_name", "").strip()
    course_id = request.form.get("course_id", type=int)
    section = request.form.get("section", "A").strip()
    year = request.form.get("academic_year", "2026-2027").strip()
    
    if not (name and course_id and section):
        flash("Class name, course, and section are required.", "danger")
        return redirect(url_for("admin.academics"))
    if ClassModel.query.filter_by(course_id=course_id, class_name=name, section=section, academic_year=year).first():
        flash(f"Class '{name} - Sec {section} ({year})' already exists.", "warning")
        return redirect(url_for("admin.academics"))

    new_class = ClassModel(class_name=name, course_id=course_id, section=section, academic_year=year)
    db.session.add(new_class)
    db.session.commit()
    log_audit("CLASS_CREATED", f"Created class {name} - Sec {section}")
    flash(f"Class '{name}' added successfully!", "success")
    return redirect(url_for("admin.academics"))

@admin_bp.route("/subjects/add", methods=["POST"])
@login_required
@admin_required
def add_subject():
    name = request.form.get("subject_name", "").strip()
    code = request.form.get("subject_code", "").strip()
    course_id = request.form.get("course_id", type=int)

    if not (name and code and course_id):
        flash("Subject name, code, and course are required.", "danger")
        return redirect(url_for("admin.academics"))
    if Subject.query.filter_by(subject_code=code).first():
        flash(f"Subject code '{code}' already exists.", "warning")
        return redirect(url_for("admin.academics"))

    subject = Subject(subject_name=name, subject_code=code, course_id=course_id)
    db.session.add(subject)
    db.session.commit()
    log_audit("SUBJECT_CREATED", f"Created subject {name} ({code})")
    flash(f"Subject '{name}' added successfully!", "success")
    return redirect(url_for("admin.academics"))

# ------------------------------------------------------------------------------
# 5. Teacher Assignments
# ------------------------------------------------------------------------------
@admin_bp.route("/assignments", methods=["GET", "POST"])
@login_required
@admin_required
def assignments():
    if request.method == "POST":
        teacher_id = request.form.get("teacher_id", type=int)
        class_id = request.form.get("class_id", type=int)
        subject_id = request.form.get("subject_id", type=int)
        academic_year = request.form.get("academic_year", "2026-2027").strip()

        if not (teacher_id and class_id and subject_id):
            flash("Teacher, class, and subject are required.", "danger")
            return redirect(url_for("admin.assignments"))

        existing = TeacherAssignment.query.filter_by(
            teacher_id=teacher_id,
            class_id=class_id,
            subject_id=subject_id,
            academic_year=academic_year
        ).first()

        if existing:
            flash("This teacher is already assigned to this class and subject for the selected year.", "warning")
            return redirect(url_for("admin.assignments"))

        assign = TeacherAssignment(
            teacher_id=teacher_id,
            class_id=class_id,
            subject_id=subject_id,
            academic_year=academic_year
        )
        db.session.add(assign)
        db.session.commit()
        log_audit("TEACHER_ASSIGNED", f"Assigned teacher ID {teacher_id} to class ID {class_id}, subject ID {subject_id}")
        flash("Class and subject assigned to teacher successfully!", "success")
        return redirect(url_for("admin.assignments"))

    assignments_list = TeacherAssignment.query.order_by(TeacherAssignment.id.desc()).all()
    teachers_list = Teacher.query.order_by(Teacher.full_name).all()
    classes_list = ClassModel.query.order_by(ClassModel.class_name).all()
    subjects_list = Subject.query.order_by(Subject.subject_name).all()

    return render_template(
        "admin/assignments.html",
        assignments=assignments_list,
        teachers=teachers_list,
        classes=classes_list,
        subjects=subjects_list
    )

@admin_bp.route("/assignments/delete/<int:id>", methods=["POST"])
@login_required
@admin_required
def delete_assignment(id):
    assignment = TeacherAssignment.query.get_or_404(id)
    db.session.delete(assignment)
    db.session.commit()
    log_audit("ASSIGNMENT_DELETED", f"Deleted assignment ID {id}")
    flash("Assignment removed.", "info")
    return redirect(url_for("admin.assignments"))

# ------------------------------------------------------------------------------
# 6. View Attendance Records
# ------------------------------------------------------------------------------
@admin_bp.route("/attendance")
@login_required
@admin_required
def attendance():
    date_filter = request.args.get("date", "").strip()
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    status_filter = request.args.get("status", "").strip()

    query = Attendance.query

    if date_filter:
        try:
            d = datetime.strptime(date_filter, "%Y-%m-%d").date()
            query = query.filter(Attendance.attendance_date == d)
        except ValueError:
            pass
    if class_id:
        query = query.filter(Attendance.class_id == class_id)
    if subject_id:
        query = query.filter(Attendance.subject_id == subject_id)
    if status_filter:
        query = query.filter(Attendance.status == status_filter)

    records = query.order_by(Attendance.attendance_date.desc(), Attendance.id.desc()).limit(200).all()
    classes_list = ClassModel.query.order_by(ClassModel.class_name).all()
    subjects_list = Subject.query.order_by(Subject.subject_name).all()

    return render_template(
        "admin/attendance.html",
        records=records,
        classes=classes_list,
        subjects=subjects_list,
        selected_date=date_filter,
        selected_class=class_id,
        selected_subject=subject_id,
        selected_status=status_filter
    )

# ------------------------------------------------------------------------------
# 7. WhatsApp Message History
# ------------------------------------------------------------------------------
@admin_bp.route("/whatsapp-logs")
@login_required
@admin_required
def whatsapp_logs():
    status_filter = request.args.get("status", "").strip()
    search = request.args.get("search", "").strip()

    query = WhatsAppLog.query
    if status_filter:
        query = query.filter(WhatsAppLog.status == status_filter)
    if search:
        query = query.filter(
            (WhatsAppLog.recipient_phone.ilike(f"%{search}%")) |
            (WhatsAppLog.parent_name.ilike(f"%{search}%")) |
            (WhatsAppLog.message_id.ilike(f"%{search}%"))
        )

    logs = query.order_by(WhatsAppLog.sent_at.desc()).limit(150).all()
    return render_template("admin/whatsapp_logs.html", logs=logs, selected_status=status_filter, search=search)

# ------------------------------------------------------------------------------
# 8. Audit Logs
# ------------------------------------------------------------------------------
@admin_bp.route("/audit-logs")
@login_required
@admin_required
def audit_logs():
    logs = AuditLog.query.order_by(AuditLog.created_at.desc()).limit(150).all()
    return render_template("admin/audit_logs.html", logs=logs)
