from datetime import datetime
from . import db

class Course(db.Model):
    """Course or academic department model."""
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    course_name = db.Column(db.String(150), nullable=False)
    course_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    classes = db.relationship("ClassModel", back_populates="course", cascade="all, delete-orphan", lazy="dynamic")
    subjects = db.relationship("Subject", back_populates="course", cascade="all, delete-orphan", lazy="dynamic")
    students = db.relationship("Student", back_populates="course", lazy="dynamic")

    def __repr__(self):
        return f"<Course {self.course_code}: {self.course_name}>"


class ClassModel(db.Model):
    """Class section and academic year cohort."""
    __tablename__ = "classes"

    id = db.Column(db.Integer, primary_key=True)
    class_name = db.Column(db.String(100), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    section = db.Column(db.String(20), default="A", nullable=False)
    academic_year = db.Column(db.String(30), default="2026-2027", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("course_id", "class_name", "section", "academic_year", name="uq_class_section_year"),
    )

    # Relationships
    course = db.relationship("Course", back_populates="classes")
    students = db.relationship("Student", back_populates="class_group", cascade="all, delete-orphan", lazy="dynamic")
    teacher_assignments = db.relationship("TeacherAssignment", back_populates="class_ref", cascade="all, delete-orphan", lazy="dynamic")
    attendances = db.relationship("Attendance", back_populates="class_group", cascade="all, delete-orphan", lazy="dynamic")

    @property
    def display_name(self):
        return f"{self.class_name} - Sec {self.section} ({self.academic_year})"

    def __repr__(self):
        return f"<ClassModel {self.class_name} - {self.section}>"


class Subject(db.Model):
    """Subject/Module curriculum model."""
    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    subject_name = db.Column(db.String(150), nullable=False)
    subject_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    course = db.relationship("Course", back_populates="subjects")
    teacher_assignments = db.relationship("TeacherAssignment", back_populates="subject", cascade="all, delete-orphan", lazy="dynamic")
    attendances = db.relationship("Attendance", back_populates="subject", cascade="all, delete-orphan", lazy="dynamic")

    def __repr__(self):
        return f"<Subject {self.subject_code} - {self.subject_name}>"


class TeacherAssignment(db.Model):
    """Teacher assignment to a class and subject for an academic year."""
    __tablename__ = "teacher_assignments"

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False)
    subject_id = db.Column(db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    academic_year = db.Column(db.String(30), default="2026-2027", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("teacher_id", "class_id", "subject_id", "academic_year", name="uq_teacher_class_subject"),
    )

    # Relationships
    teacher = db.relationship("Teacher", back_populates="assignments")
    class_ref = db.relationship("ClassModel", back_populates="teacher_assignments")
    subject = db.relationship("Subject", back_populates="teacher_assignments")

    def __repr__(self):
        return f"<TeacherAssignment Teacher:{self.teacher_id} Class:{self.class_id} Subj:{self.subject_id}>"
