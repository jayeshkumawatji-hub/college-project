from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User
from services import log_audit

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        if current_user.is_admin:
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("teacher.dashboard"))

    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "").strip()
        remember = bool(request.form.get("remember"))

        if not identity or not password:
            flash("Please enter both username/email and password.", "warning")
            return render_template("auth/login.html")

        # Allow login by either username or email
        user = User.query.filter(
            (User.username == identity) | (User.email == identity)
        ).first()

        if user and user.check_password(password):
            if not user.is_active:
                flash("Your account has been deactivated. Please contact the administrator.", "danger")
                log_audit("LOGIN_FAILED", f"Deactivated account attempt for user '{identity}'", user=user)
                return render_template("auth/login.html")

            login_user(user, remember=remember)
            log_audit("USER_LOGIN", f"User '{user.username}' logged in successfully as {user.role}", user=user)
            flash(f"Welcome back, {user.username}!", "success")

            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)

            if user.is_admin:
                return redirect(url_for("admin.dashboard"))
            else:
                return redirect(url_for("teacher.dashboard"))
        else:
            flash("Invalid credentials. Please verify your username and password.", "danger")
            log_audit("LOGIN_FAILED", f"Failed login attempt for identity '{identity}'")

    return render_template("auth/login.html")

@auth_bp.route("/logout")
@login_required
def logout():
    username = current_user.username
    log_audit("USER_LOGOUT", f"User '{username}' logged out")
    logout_user()
    flash("You have been signed out successfully.", "info")
    return redirect(url_for("auth.login"))

@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        current_pwd = request.form.get("current_password", "").strip()
        new_pwd = request.form.get("new_password", "").strip()
        confirm_pwd = request.form.get("confirm_password", "").strip()

        if not current_user.check_password(current_pwd):
            flash("Current password is incorrect.", "danger")
        elif len(new_pwd) < 6:
            flash("New password must be at least 6 characters long.", "warning")
        elif new_pwd != confirm_pwd:
            flash("New passwords do not match.", "warning")
        else:
            current_user.set_password(new_pwd)
            db.session.commit()
            log_audit("PASSWORD_CHANGED", f"User '{current_user.username}' changed their password")
            flash("Password updated successfully!", "success")
            return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html")
