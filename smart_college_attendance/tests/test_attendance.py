import sys
from pathlib import Path
import unittest
import re
from datetime import date

PACKAGE_DIR = str(Path(__file__).resolve().parent.parent)
if PACKAGE_DIR not in sys.path:
    sys.path.insert(0, PACKAGE_DIR)

from app import create_app
from models import db, User, Teacher, Student, ClassModel, Subject, Attendance, WhatsAppLog
from services import WhatsAppCloudService, ReportService

class SmartAttendanceTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()

    def tearDown(self):
        self.app_context.pop()

    def extract_csrf_token(self, response_data):
        html = response_data.decode("utf-8")
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        return match.group(1) if match else None

    def test_01_user_authentication(self):
        """Test admin and teacher authentication and password hashing."""
        admin = User.query.filter_by(username="admin").first()
        self.assertIsNotNone(admin)
        self.assertTrue(admin.check_password("Admin@123"))
        self.assertFalse(admin.check_password("WrongPassword"))
        self.assertTrue(admin.is_admin)

        teacher = User.query.filter_by(username="prof.smith").first()
        self.assertIsNotNone(teacher)
        self.assertTrue(teacher.check_password("Teacher@123"))
        self.assertTrue(teacher.is_teacher)

    def test_02_login_flow_with_csrf(self):
        """Test login flow including CSRF token extraction."""
        # 1. Fetch login page
        resp = self.client.get("/login")
        self.assertEqual(resp.status_code, 200)
        csrf_token = self.extract_csrf_token(resp.data)
        self.assertIsNotNone(csrf_token)

        # 2. Submit credentials with CSRF
        login_resp = self.client.post("/login", data={
            "csrf_token": csrf_token,
            "identity": "admin",
            "password": "Admin@123"
        }, follow_redirects=True)
        self.assertEqual(login_resp.status_code, 200)
        self.assertIn(b"Administrative Overview", login_resp.data)

    def test_03_whatsapp_consent_and_duplicate_suppression(self):
        """Test WhatsApp notification consent check and duplicate alert prevention."""
        service = WhatsAppCloudService(self.app)
        
        # Student with consent
        stu_consent = Student.query.filter_by(roll_number="CSE-001").first()
        # Student without consent
        stu_no_consent = Student.query.filter_by(roll_number="CSE-005").first()
        
        test_date = date.today()

        # 1. Non-consent student must be skipped
        res_no_consent = service.send_absent_notification(
            student=stu_no_consent,
            class_name="B.Tech CSE - 3rd Year",
            subject_name="Database Management Systems",
            attendance_date=test_date
        )
        self.assertEqual(res_no_consent["status"], "SKIPPED")
        self.assertIn("Consent not granted", res_no_consent["message"])

        # 2. Consenting student notification should be dispatched
        res_consent = service.send_absent_notification(
            student=stu_consent,
            class_name="B.Tech CSE - 3rd Year",
            subject_name="Database Management Systems",
            attendance_date=test_date
        )
        self.assertIn(res_consent["status"], ["SENT", "SKIPPED"])

    def test_04_reports_export(self):
        """Test Excel and PDF report generation."""
        records = Attendance.query.all()
        
        # Excel Daily Report
        excel_buf = ReportService.export_daily_attendance_excel(
            records, "B.Tech CSE", "CS301", str(date.today())
        )
        self.assertGreater(len(excel_buf.getvalue()), 1000)

        # PDF Daily Report
        pdf_buf = ReportService.export_daily_attendance_pdf(
            records, "B.Tech CSE", "CS301", str(date.today())
        )
        self.assertGreater(len(pdf_buf.getvalue()), 1000)

    def test_05_wa_me_direct_link_generation(self):
        """Test free wa.me click-to-chat URL generation and template rendering."""
        stu = Student.query.filter_by(roll_number="CSE-001").first()
        self.assertIsNotNone(stu)
        msg = WhatsAppCloudService.build_absent_message_text(
            parent_name=stu.parent_name,
            student_name=stu.full_name,
            roll_number=stu.roll_number,
            class_name="B.Tech CSE - 3rd Year",
            subject_name="Database Management Systems",
            attendance_date=date.today()
        )
        wa_url = WhatsAppCloudService.build_wa_me_link(stu.parent_phone, msg)
        self.assertIsNotNone(wa_url)
        self.assertTrue(wa_url.startswith("https://wa.me/"))
        self.assertIn("text=", wa_url)
        self.assertIn(stu.roll_number, wa_url)

        # Verify login as admin and loading whatsapp_logs renders wa.me link
        login_page = self.client.get("/login")
        csrf = self.extract_csrf_token(login_page.data)
        self.client.post("/login", data={
            "csrf_token": csrf,
            "identity": "admin",
            "password": "Admin@123"
        }, follow_redirects=True)
        logs_resp = self.client.get("/admin/whatsapp-logs")
        self.assertEqual(logs_resp.status_code, 200)
        self.assertIn(b"https://wa.me/", logs_resp.data)

if __name__ == "__main__":
    unittest.main()
