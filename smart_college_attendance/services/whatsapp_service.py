from datetime import datetime, date
import re
import json
import time
import uuid
import logging
from typing import Dict, Any, List, Optional
from urllib.parse import quote
from datetime import datetime, date
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from flask import current_app
from models import db, WhatsAppLog, Student, Attendance

logger = logging.getLogger(__name__)

class WhatsAppCloudService:
    """
    Official Meta WhatsApp Business Cloud API Service.
    Handles parent notification dispatches for absent students with
    consent verification, duplicate prevention, resilient retries, and comprehensive audit logs.
    """

    def __init__(self, app=None):
        self.app = app
        self._session = None

    def _get_http_session(self) -> requests.Session:
        """Returns a reusable requests Session configured with exponential backoff retries."""
        if self._session is None:
            session = requests.Session()
            retry_strategy = Retry(
                total=3,
                backoff_factor=1.5,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["POST"]
            )
            adapter = HTTPAdapter(max_retries=retry_strategy)
            session.mount("https://", adapter)
            session.mount("http://", adapter)
            self._session = session
        return self._session

    @staticmethod
    def normalize_phone_number(phone_raw: str, default_country_code: str = "91") -> Optional[str]:
        """
        Cleans and normalizes phone number to E.164 digits format (without '+').
        Example: '+91 98765-43210' -> '919876543210'
        """
        if not phone_raw:
            return None
        # Remove non-digits
        digits = re.sub(r"\D", "", phone_raw)
        if not digits:
            return None
        # Strip leading 0
        if digits.startswith("0") and len(digits) > 10:
            digits = digits[1:]
        # If 10 digits provided (standard Indian mobile), prepend country code
        if len(digits) == 10:
            digits = f"{default_country_code}{digits}"
        return digits

    @classmethod
    def build_absent_message_text(
        cls,
        parent_name: str,
        student_name: str,
        roll_number: str,
        class_name: str,
        subject_name: str,
        attendance_date: Any,
        college_name: Optional[str] = None
    ) -> str:
        """Builds a clean, human-readable WhatsApp message for an absent student."""
        date_str = attendance_date.strftime("%Y-%m-%d") if hasattr(attendance_date, "strftime") else str(attendance_date)
        if not college_name:
            try:
                college_name = current_app.config.get("COLLEGE_NAME", "College Administration")
            except RuntimeError:
                college_name = "College Administration"

        return (
            f"Dear {parent_name or 'Parent'},\n\n"
            f"This is to inform you that your ward *{student_name}* (Roll No: {roll_number}) "
            f"was marked *ABSENT* on {date_str}.\n\n"
            f"Class: {class_name}\n"
            f"Subject: {subject_name}\n"
            f"Date: {date_str}\n"
            f"Status: ABSENT\n\n"
            f"Regards,\n{college_name}"
        )

    @classmethod
    def build_wa_me_link(
        cls,
        phone_raw: str,
        message_text: str,
        default_country_code: str = "91"
    ) -> Optional[str]:
        """Builds an official https://wa.me/<phone>?text=<encoded> click-to-chat URL."""
        clean_phone = cls.normalize_phone_number(phone_raw, default_country_code=default_country_code)
        if not clean_phone or len(clean_phone) < 10:
            return None
        return f"https://wa.me/{clean_phone}?text={quote(message_text)}"

    @classmethod
    def get_wa_me_url_for_attendance(cls, attendance_record: Attendance) -> Optional[str]:
        """Returns a direct wa.me link for an Attendance record if student phone is valid."""
        if not attendance_record or not attendance_record.student:
            return None
        student = attendance_record.student
        class_name = attendance_record.class_group.display_name if attendance_record.class_group else "Class"
        subject_name = attendance_record.subject.subject_name if attendance_record.subject else "Subject"
        msg = cls.build_absent_message_text(
            parent_name=student.parent_name,
            student_name=student.full_name,
            roll_number=student.roll_number,
            class_name=class_name,
            subject_name=subject_name,
            attendance_date=attendance_record.attendance_date
        )
        return cls.build_wa_me_link(student.parent_phone, msg)

    @classmethod
    def get_wa_me_url_for_log(cls, log_entry: WhatsAppLog) -> Optional[str]:
        """Returns a direct wa.me link for an existing WhatsAppLog entry."""
        if not log_entry:
            return None
        if log_entry.attendance_record:
            return cls.get_wa_me_url_for_attendance(log_entry.attendance_record)

        student = log_entry.student
        student_name = student.full_name if student else "Student"
        roll_number = student.roll_number if student else "-"
        class_name = student.class_group.display_name if student and student.class_group else "Class"
        date_val = log_entry.sent_at.strftime("%Y-%m-%d") if log_entry.sent_at else ""
        msg = cls.build_absent_message_text(
            parent_name=log_entry.parent_name,
            student_name=student_name,
            roll_number=roll_number,
            class_name=class_name,
            subject_name="Class Session",
            attendance_date=date_val
        )
        return cls.build_wa_me_link(log_entry.recipient_phone, msg)

    def has_duplicate_notification_today(self, student_id: int, attendance_date) -> bool:
        """
        Checks if an absent notification has already been successfully SENT 
        to the parent of this student for today's session.
        """
        if isinstance(attendance_date, datetime):
            target_date = attendance_date.date()
        elif isinstance(attendance_date, date):
            target_date = attendance_date
        else:
            try:
                target_date = datetime.strptime(str(attendance_date), "%Y-%m-%d").date()
            except ValueError:
                target_date = date.today()

        existing = WhatsAppLog.query.filter(
            WhatsAppLog.student_id == student_id,
            WhatsAppLog.status == "SENT",
            db.cast(WhatsAppLog.sent_at, db.Date) == target_date
        ).first()
        return existing is not None

    def send_absent_notification(
        self,
        student: Student,
        class_name: str,
        subject_name: str,
        attendance_date: Any,
        attendance_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Validates consent, cleans phone, checks duplicates, and sends official Meta template.
        """
        recipient_phone = student.parent_phone or ""
        clean_phone = self.normalize_phone_number(recipient_phone)
        template_name = current_app.config.get("WHATSAPP_TEMPLATE_NAME", "student_absent_notification")
        date_str = attendance_date.strftime("%Y-%m-%d") if hasattr(attendance_date, "strftime") else str(attendance_date)
        message_text = self.build_absent_message_text(
            parent_name=student.parent_name,
            student_name=student.full_name,
            roll_number=student.roll_number,
            class_name=class_name,
            subject_name=subject_name,
            attendance_date=date_str
        )
        wa_me_url = self.build_wa_me_link(recipient_phone, message_text)

        # 1. Verification: WhatsApp Notification Consent
        if not student.whatsapp_consent:
            reason = "Consent not granted: Parent opted out of WhatsApp alerts (whatsapp_consent is False)."
            logger.info(f"Skipping notification for student {student.id} ({student.full_name}): {reason}")
            log_entry = WhatsAppLog(
                attendance_id=attendance_id,
                student_id=student.id,
                recipient_phone=recipient_phone,
                parent_name=student.parent_name,
                template_name=template_name,
                status="SKIPPED",
                request_payload=json.dumps({"student_id": student.id, "reason": "No Consent"}),
                response_payload=None,
                error_message=reason,
                retry_count=0
            )
            db.session.add(log_entry)
            db.session.commit()
            return {"status": "SKIPPED", "message": reason, "log_id": log_entry.id}

        # 2. Verification: Valid Phone Number
        if not clean_phone or len(clean_phone) < 10:
            reason = f"Invalid parent WhatsApp number format: '{recipient_phone}'."
            logger.warning(f"Student {student.id}: {reason}")
            log_entry = WhatsAppLog(
                attendance_id=attendance_id,
                student_id=student.id,
                recipient_phone=recipient_phone,
                parent_name=student.parent_name,
                template_name=template_name,
                status="FAILED",
                request_payload=json.dumps({"student_id": student.id, "raw_phone": recipient_phone}),
                error_message=reason,
                retry_count=0
            )
            db.session.add(log_entry)
            db.session.commit()
            return {"status": "FAILED", "message": reason, "log_id": log_entry.id}

        # 3. Verification: Prevent Duplicate Notifications
        if self.has_duplicate_notification_today(student.id, date_str):
            reason = f"Duplicate notification suppressed: An alert was already sent today ({date_str}) for this student."
            logger.info(reason)
            log_entry = WhatsAppLog(
                attendance_id=attendance_id,
                student_id=student.id,
                recipient_phone=recipient_phone,
                parent_name=student.parent_name,
                template_name=template_name,
                status="SKIPPED",
                request_payload=json.dumps({"student_id": student.id, "date": date_str}),
                error_message=reason,
                retry_count=0
            )
            db.session.add(log_entry)
            db.session.commit()
            return {"status": "SKIPPED", "message": reason, "log_id": log_entry.id, "wa_me_url": wa_me_url}

        # 4. Construct Official Meta WhatsApp Cloud API Template Payload
        # Sample approved message template parameters:
        # {{1}} = student_name, {{2}} = roll_number, {{3}} = class_name, {{4}} = subject_name, {{5}} = date
        api_url_base = current_app.config.get("WHATSAPP_API_URL", "https://graph.facebook.com/v19.0").rstrip("/")
        phone_number_id = current_app.config.get("WHATSAPP_PHONE_NUMBER_ID", "").strip()
        access_token = current_app.config.get("WHATSAPP_ACCESS_TOKEN", "").strip()
        lang_code = current_app.config.get("WHATSAPP_LANGUAGE_CODE", "en_US")
        simulation_mode = current_app.config.get("WHATSAPP_SIMULATION_MODE", False)

        endpoint = f"{api_url_base}/{phone_number_id}/messages"
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": clean_phone,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {
                    "code": lang_code
                },
                "components": [
                    {
                        "type": "body",
                        "parameters": [
                            {"type": "text", "text": student.full_name},
                            {"type": "text", "text": student.roll_number},
                            {"type": "text", "text": class_name},
                            {"type": "text", "text": subject_name},
                            {"type": "text", "text": date_str}
                        ]
                    }
                ]
            }
        }

        # Check if simulation/test mode is enabled or token is placeholder
        is_mock = simulation_mode or not access_token or "DEMO" in access_token or access_token.startswith("YOUR_")

        if is_mock:
            # High-fidelity Meta WhatsApp Cloud API response simulator
            simulated_wamid = f"wamid.HBgL{clean_phone}FQIAERgS{uuid.uuid4().hex[:20].upper()}BAA=="
            simulated_response = {
                "messaging_product": "whatsapp",
                "contacts": [
                    {
                        "input": clean_phone,
                        "wa_id": clean_phone
                    }
                ],
                "messages": [
                    {
                        "id": simulated_wamid,
                        "message_status": "accepted"
                    }
                ],
                "wa_me_url": wa_me_url,
                "_simulation_note": "Meta WhatsApp Cloud API simulated response (Free wa.me Direct Link Ready)"
            }

            log_entry = WhatsAppLog(
                attendance_id=attendance_id,
                student_id=student.id,
                recipient_phone=clean_phone,
                parent_name=student.parent_name,
                template_name=template_name,
                message_id=simulated_wamid,
                status="SENT",
                request_payload=json.dumps(payload, indent=2),
                response_payload=json.dumps(simulated_response, indent=2),
                error_message=None,
                retry_count=0
            )
            db.session.add(log_entry)
            db.session.commit()
            logger.info(f"[SIMULATED WHATSAPP] Notification dispatched to {clean_phone} for absent student {student.full_name}.")
            return {
                "status": "SENT",
                "message_id": simulated_wamid,
                "simulated": True,
                "wa_me_url": wa_me_url,
                "log_id": log_entry.id
            }

        # 5. Live Production Call to Meta WhatsApp Cloud API
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        retries = 0
        max_attempts = 3
        last_error = None
        response_data = None

        session = self._get_http_session()

        for attempt in range(1, max_attempts + 1):
            try:
                retries = attempt - 1
                resp = session.post(endpoint, headers=headers, json=payload, timeout=12)
                
                try:
                    response_data = resp.json()
                except Exception:
                    response_data = {"raw_text": resp.text}

                if resp.status_code in (200, 201):
                    messages = response_data.get("messages", [])
                    msg_id = messages[0].get("id") if messages else f"wamid.GEN_{uuid.uuid4().hex[:16]}"

                    log_entry = WhatsAppLog(
                        attendance_id=attendance_id,
                        student_id=student.id,
                        recipient_phone=clean_phone,
                        parent_name=student.parent_name,
                        template_name=template_name,
                        message_id=msg_id,
                        status="SENT",
                        request_payload=json.dumps(payload),
                        response_payload=json.dumps(response_data),
                        error_message=None,
                        retry_count=retries
                    )
                    db.session.add(log_entry)
                    db.session.commit()
                    return {"status": "SENT", "message_id": msg_id, "log_id": log_entry.id}
                else:
                    err_msg = f"HTTP {resp.status_code}: {response_data.get('error', {}).get('message', resp.text)}"
                    last_error = err_msg
                    logger.warning(f"Meta WhatsApp API call attempt {attempt} failed: {err_msg}")
                    if resp.status_code in (401, 403):
                        # Auth failure should not be retried in a loop
                        break
                    time.sleep(1.0 * attempt)

            except requests.exceptions.RequestException as exc:
                last_error = f"Network exception: {str(exc)}"
                logger.warning(f"Network error on attempt {attempt}: {exc}")
                time.sleep(1.0 * attempt)

        # If all attempts failed
        log_entry = WhatsAppLog(
            attendance_id=attendance_id,
            student_id=student.id,
            recipient_phone=clean_phone,
            parent_name=student.parent_name,
            template_name=template_name,
            message_id=None,
            status="FAILED",
            request_payload=json.dumps(payload),
            response_payload=json.dumps(response_data) if response_data else None,
            error_message=last_error or "Unknown API error",
            retry_count=retries
        )
        db.session.add(log_entry)
        db.session.commit()
        return {"status": "FAILED", "error": last_error, "log_id": log_entry.id}

    def process_absent_notifications(
        self,
        absent_attendance_records: List[Attendance],
        class_name: str,
        subject_name: str,
        attendance_date: Any
    ) -> Dict[str, Any]:
        """
        Dispatches WhatsApp notifications for all absent students in a submitted attendance session.
        Returns aggregate stats (sent, failed, skipped).
        """
        results = {
            "total_absent": len(absent_attendance_records),
            "sent": 0,
            "failed": 0,
            "skipped": 0,
            "details": []
        }

        for att in absent_attendance_records:
            student = att.student
            if not student:
                continue

            res = self.send_absent_notification(
                student=student,
                class_name=class_name,
                subject_name=subject_name,
                attendance_date=attendance_date,
                attendance_id=att.id
            )

            status = res.get("status", "FAILED")
            if status == "SENT":
                results["sent"] += 1
            elif status == "SKIPPED":
                results["skipped"] += 1
            else:
                results["failed"] += 1

            results["details"].append({
                "student_id": student.id,
                "student_name": student.full_name,
                "roll_number": student.roll_number,
                "parent_name": student.parent_name,
                "phone": student.parent_phone,
                "status": status,
                "wa_me_url": res.get("wa_me_url"),
                "message": res.get("message") or res.get("error") or "Ready via wa.me"
            })

        return results
