/**
 * Interactive Attendance Marking & Real-Time Counter Logic
 */

document.addEventListener("DOMContentLoaded", function () {
  const table = document.getElementById("attendanceTable");
  if (!table) return;

  const presentBadge = document.getElementById("countPresent");
  const absentBadge = document.getElementById("countAbsent");
  const totalBadge = document.getElementById("countTotal");
  const submitBtn = document.getElementById("saveAttendanceBtn");
  const attendanceForm = document.getElementById("attendanceForm");

  function updateCountersAndStyles() {
    let presentCount = 0;
    let absentCount = 0;

    const rows = table.querySelectorAll("tbody tr");
    rows.forEach(function (row) {
      const presentRadio = row.querySelector(".input-present");
      const absentRadio = row.querySelector(".input-absent");

      if (presentRadio && presentRadio.checked) {
        presentCount++;
        row.classList.add("row-present");
        row.classList.remove("row-absent");
      } else if (absentRadio && absentRadio.checked) {
        absentCount++;
        row.classList.add("row-absent");
        row.classList.remove("row-present");
      }
    });

    if (presentBadge) presentBadge.textContent = presentCount;
    if (absentBadge) absentBadge.textContent = absentCount;
    if (totalBadge) totalBadge.textContent = rows.length;
  }

  // Listen for changes on all attendance radios
  table.addEventListener("change", function (e) {
    if (e.target.matches(".attendance-radio-input")) {
      updateCountersAndStyles();
    }
  });

  // Batch Action: Mark All Present
  const btnAllPresent = document.getElementById("btnMarkAllPresent");
  if (btnAllPresent) {
    btnAllPresent.addEventListener("click", function () {
      const radios = table.querySelectorAll(".input-present");
      radios.forEach(function (r) {
        r.checked = true;
      });
      updateCountersAndStyles();
    });
  }

  // Batch Action: Mark All Absent
  const btnAllAbsent = document.getElementById("btnMarkAllAbsent");
  if (btnAllAbsent) {
    btnAllAbsent.addEventListener("click", function () {
      const radios = table.querySelectorAll(".input-absent");
      radios.forEach(function (r) {
        r.checked = true;
      });
      updateCountersAndStyles();
    });
  }

  // Batch Action: Invert
  const btnInvert = document.getElementById("btnInvertSelection");
  if (btnInvert) {
    btnInvert.addEventListener("click", function () {
      const rows = table.querySelectorAll("tbody tr");
      rows.forEach(function (row) {
        const presentRadio = row.querySelector(".input-present");
        const absentRadio = row.querySelector(".input-absent");
        if (presentRadio && absentRadio) {
          if (presentRadio.checked) {
            absentRadio.checked = true;
          } else {
            presentRadio.checked = true;
          }
        }
      });
      updateCountersAndStyles();
    });
  }

  // Submit confirmation modal for WhatsApp alerts
  if (attendanceForm) {
    attendanceForm.addEventListener("submit", function (e) {
      const absentCount = parseInt(absentBadge ? absentBadge.textContent : "0", 10);
      if (absentCount > 0) {
        const confirmed = confirm(
          `Notice: You have marked ${absentCount} student(s) as ABSENT.\n\n` +
          `Submitting this attendance will automatically trigger official WhatsApp notifications to their registered parents.\n\n` +
          `Do you want to save attendance and send notifications?`
        );
        if (!confirmed) {
          e.preventDefault();
        }
      }
    });
  }

  // Initial calculation on page load
  updateCountersAndStyles();
});
