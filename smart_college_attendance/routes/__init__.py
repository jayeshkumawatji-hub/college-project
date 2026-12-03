from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user

def admin_required(f):
    """Decorator ensuring that only authenticated administrators can access the endpoint."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin:
            flash("Access denied: Administrator privileges required.", "danger")
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

def teacher_required(f):
    """Decorator ensuring that only authenticated teachers can access the endpoint."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not (current_user.is_teacher or current_user.is_admin):
            flash("Access denied: Teacher privileges required.", "danger")
            abort(403)
        return f(*args, **kwargs)
    return decorated_function

from .auth import auth_bp
from .admin import admin_bp
from .teacher import teacher_bp
from .reports import reports_bp
from .api import api_bp

__all__ = [
    "admin_required",
    "teacher_required",
    "auth_bp",
    "admin_bp",
    "teacher_bp",
    "reports_bp",
    "api_bp"
]
