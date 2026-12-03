/**
 * Smart College Attendance System - Main Frontend Scripts
 */

document.addEventListener("DOMContentLoaded", function () {
  // 1. Mobile Sidebar Toggle
  const sidebar = document.getElementById("appSidebar");
  const toggleBtn = document.getElementById("sidebarToggle");
  const backdrop = document.getElementById("sidebarBackdrop");

  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener("click", function () {
      sidebar.classList.toggle("show");
      if (backdrop) backdrop.classList.toggle("show");
    });
  }

  if (backdrop) {
    backdrop.addEventListener("click", function () {
      sidebar.classList.remove("show");
      backdrop.classList.remove("show");
    });
  }

  // 2. Auto-dismiss Flash Alerts
  const flashAlerts = document.querySelectorAll(".alert-dismissible");
  flashAlerts.forEach(function (alert) {
    setTimeout(function () {
      const bsAlert = new bootstrap.Alert(alert);
      bsAlert.close();
    }, 6000);
  });

  // 3. Password Visibility Toggle
  const pwdToggles = document.querySelectorAll(".password-toggle-btn");
  pwdToggles.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const targetId = this.getAttribute("data-target");
      const input = document.getElementById(targetId);
      if (input) {
        if (input.type === "password") {
          input.type = "text";
          this.innerHTML = '<i class="bi bi-eye-slash"></i>';
        } else {
          input.type = "password";
          this.innerHTML = '<i class="bi bi-eye"></i>';
        }
      }
    });
  });

  // 4. Inspect WhatsApp Payload Modal
  const inspectButtons = document.querySelectorAll(".btn-inspect-payload");
  const payloadModal = document.getElementById("payloadModal");
  const payloadContent = document.getElementById("modalPayloadContent");
  const payloadTitle = document.getElementById("payloadModalTitle");

  if (payloadModal && payloadContent) {
    inspectButtons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        const title = this.getAttribute("data-title") || "Payload Details";
        const rawJson = this.getAttribute("data-payload") || "{}";
        try {
          const parsed = JSON.parse(rawJson);
          payloadContent.textContent = JSON.stringify(parsed, null, 2);
        } catch (e) {
          payloadContent.textContent = rawJson;
        }
        if (payloadTitle) payloadTitle.textContent = title;
        const modal = new bootstrap.Modal(payloadModal);
        modal.show();
      });
    });
  }
});
