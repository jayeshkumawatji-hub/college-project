from flask import Blueprint, jsonify, request
from flask_login import login_required
from models import Course, ClassModel, Subject, Student, TeacherAssignment

api_bp = Blueprint("api", __name__, url_prefix="/api")

@api_bp.route("/classes/<int:course_id>")
@login_required
def get_classes_by_course(course_id):
    """Returns JSON list of classes under the specified course."""
    classes = ClassModel.query.filter_by(course_id=course_id).order_by(ClassModel.class_name).all()
    return jsonify([
        {
            "id": c.id,
            "class_name": c.class_name,
            "section": c.section,
            "academic_year": c.academic_year,
            "display_name": c.display_name
        }
        for c in classes
    ])

@api_bp.route("/subjects/<int:course_id>")
@login_required
def get_subjects_by_course(course_id):
    """Returns JSON list of subjects under the specified course."""
    subjects = Subject.query.filter_by(course_id=course_id).order_by(Subject.subject_name).all()
    return jsonify([
        {
            "id": s.id,
            "subject_name": s.subject_name,
            "subject_code": s.subject_code
        }
        for s in subjects
    ])

@api_bp.route("/teacher-subjects/<int:class_id>")
@login_required
def get_teacher_subjects_for_class(class_id):
    """Returns subjects assigned to the teacher for a particular class."""
    assignments = TeacherAssignment.query.filter_by(class_id=class_id).all()
    return jsonify([
        {
            "id": a.subject.id,
            "subject_name": a.subject.subject_name,
            "subject_code": a.subject.subject_code
        }
        for a in assignments if a.subject
    ])
