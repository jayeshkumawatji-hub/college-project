import logging
from flask import request
from flask_login import current_user
from models import db, AuditLog

logger = logging.getLogger(__name__)

def log_audit(action: str, details: str = None, user=None):
    """
    Records an administrative or security audit event in the database.
    """
    try:
        active_user = user or (current_user if current_user and current_user.is_authenticated else None)
        user_id = active_user.id if active_user else None
        username = active_user.username if active_user else "anonymous"
        role = active_user.role if active_user else "public"

        ip_addr = "127.0.0.1"
        if request:
            # Check for proxy forwarding headers if present
            forwarded = request.headers.get("X-Forwarded-For")
            if forwarded:
                ip_addr = forwarded.split(",")[0].strip()
            else:
                ip_addr = request.remote_addr or "127.0.0.1"

        audit_entry = AuditLog(
            user_id=user_id,
            username=username,
            role=role,
            action=action,
            details=details,
            ip_address=ip_addr
        )
        db.session.add(audit_entry)
        db.session.commit()
    except Exception as e:
        logger.error(f"Failed to record audit log: {e}")
        db.session.rollback()
