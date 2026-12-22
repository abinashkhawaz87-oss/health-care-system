// SwasthyaCare Clinic — Lightweight Vanilla JavaScript (Zero Frameworks)
(function () {
  "use strict";

  // 1. Mobile navigation toggle
  const navToggle = document.querySelector("[data-nav-toggle]");
  const navMenu = document.querySelector("[data-nav-menu]");
  if (navToggle && navMenu) {
    navToggle.addEventListener("click", function () {
      const open = navMenu.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", String(open));
    });
  }

  // 2. Dismissible alert banners
  document.querySelectorAll("[data-alert-close]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const alert = btn.closest(".alert");
      if (alert) alert.remove();
    });
  });

  // 3. Confirm dialog before destructive/cancel actions
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const msg = form.getAttribute("data-confirm") || "Are you sure you want to continue?";
      if (!window.confirm(msg)) {
        event.preventDefault();
      }
    });
  });

  // 4. Dynamic appointment slot picker (Booking & Rescheduling)
  const slotContainer = document.querySelector("[data-slot-picker]");
  if (slotContainer) {
    const apiUrl = slotContainer.getAttribute("data-slots-url");
    const dateInput = document.querySelector("#id_appointment_date");
    const timeInput = document.querySelector("#id_start_time");
    const dayLabel = document.querySelector("[data-selected-day]");
    const submitBtn = document.querySelector("[data-booking-submit]");

    function bindSlotButtons() {
      slotContainer.querySelectorAll(".slot-btn").forEach(function (btn) {
        if (btn.disabled) return;
        btn.addEventListener("click", function () {
          slotContainer.querySelectorAll(".slot-btn").forEach(function (b) {
            b.classList.remove("selected");
          });
          btn.classList.add("selected");
          if (timeInput) timeInput.value = btn.getAttribute("data-time");
          if (submitBtn) submitBtn.disabled = false;
        });
      });
    }

    function renderSlots(data) {
      if (dayLabel) dayLabel.textContent = data.day + " (" + data.date + ")";
      if (timeInput) timeInput.value = "";
      if (submitBtn) submitBtn.disabled = true;

      if (!data.slots || data.slots.length === 0) {
        slotContainer.innerHTML =
          '<p class="text-muted">No clinic hours scheduled on ' +
          data.day +
          " (e.g., Saturday off). Please choose another date.</p>";
        return;
      }

      const grid = document.createElement("div");
      grid.className = "slot-grid";
      data.slots.forEach(function (slot) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "slot-btn";
        btn.setAttribute("data-time", slot.start);
        if (!slot.is_available) {
          btn.disabled = true;
          const note = slot.is_booked ? "Booked" : "Past";
          btn.innerHTML = slot.start + "<span>" + note + "</span>";
        } else {
          btn.innerHTML = slot.start + "<span>to " + slot.end + "</span>";
        }
        grid.appendChild(btn);
      });
      slotContainer.innerHTML = "";
      slotContainer.appendChild(grid);
      bindSlotButtons();
    }

    bindSlotButtons();

    if (dateInput && apiUrl) {
      dateInput.addEventListener("change", function () {
        if (!dateInput.value) return;
        slotContainer.innerHTML = '<p class="text-muted">Loading available slots...</p>';
        fetch(apiUrl + "?date=" + encodeURIComponent(dateInput.value))
          .then(function (res) {
            if (!res.ok) throw new Error("Failed to load slots");
            return res.json();
          })
          .then(renderSlots)
          .catch(function () {
            slotContainer.innerHTML =
              '<p class="errorlist">Could not load slots right now. Please try selecting the date again.</p>';
          });
      });
    }
  }

  // 5. Lightweight Canvas Chart Renderers (Analytics Dashboard)
  function prepCanvas(canvas) {
    const dpr = window.devicePixelRatio || 1;
    const width = canvas.clientWidth || 500;
    const height = canvas.clientHeight || 240;
    canvas.width = width * dpr;
    canvas.height = height * dpr;
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, width, height);
    return { ctx: ctx, w: width, h: height };
  }

  window.drawLineChart = function (canvasId, points, labelKey, valueKey, color) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const p = prepCanvas(canvas);
    const ctx = p.ctx, w = p.w, h = p.h;
    if (!points || points.length === 0) {
      ctx.fillStyle = "#64748b";
      ctx.font = "14px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data for selected period", w / 2, h / 2);
      return;
    }

    const pad = { top: 20, right: 20, bottom: 36, left: 38 };
    const plotW = w - pad.left - pad.right;
    const plotH = h - pad.top - pad.bottom;
    const maxVal = Math.max(1, Math.max.apply(null, points.map(function (d) { return d[valueKey]; })));

    // Grid lines
    ctx.strokeStyle = "#e2e8f0";
    ctx.lineWidth = 1;
    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const y = pad.top + (plotH * i) / 4;
      const val = Math.round(maxVal * (1 - i / 4));
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(w - pad.right, y);
      ctx.stroke();
      ctx.fillText(String(val), pad.left - 8, y + 4);
    }

    const stepX = points.length > 1 ? plotW / (points.length - 1) : 0;
    const lineColor = color || "#0f766e";

    // Area fill
    ctx.beginPath();
    points.forEach(function (d, idx) {
      const x = pad.left + (points.length > 1 ? idx * stepX : plotW / 2);
      const y = pad.top + plotH - (d[valueKey] / maxVal) * plotH;
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    const lastX = pad.left + (points.length > 1 ? (points.length - 1) * stepX : plotW / 2);
    ctx.lineTo(lastX, pad.top + plotH);
    ctx.lineTo(pad.left + (points.length > 1 ? 0 : plotW / 2), pad.top + plotH);
    ctx.closePath();
    ctx.fillStyle = "rgba(15, 118, 110, 0.12)";
    ctx.fill();

    // Line stroke
    ctx.beginPath();
    points.forEach(function (d, idx) {
      const x = pad.left + (points.length > 1 ? idx * stepX : plotW / 2);
      const y = pad.top + plotH - (d[valueKey] / maxVal) * plotH;
      if (idx === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });
    ctx.strokeStyle = lineColor;
    ctx.lineWidth = 2.5;
    ctx.stroke();

    // Labels (skip intermediate labels if dense)
    ctx.fillStyle = "#475569";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "center";
    const every = Math.max(1, Math.ceil(points.length / 7));
    points.forEach(function (d, idx) {
      const x = pad.left + (points.length > 1 ? idx * stepX : plotW / 2);
      const y = pad.top + plotH - (d[valueKey] / maxVal) * plotH;
      if (points.length <= 20 || d[valueKey] > 0) {
        ctx.beginPath();
        ctx.arc(x, y, 3, 0, Math.PI * 2);
        ctx.fillStyle = lineColor;
        ctx.fill();
      }
      if (idx % every === 0 || idx === points.length - 1) {
        ctx.fillStyle = "#475569";
        ctx.fillText(d[labelKey], x, h - 12);
      }
    });
  };

  window.drawBarChart = function (canvasId, items, labelKey, valueKey, color) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    const p = prepCanvas(canvas);
    const ctx = p.ctx, w = p.w, h = p.h;
    if (!items || items.length === 0) {
      ctx.fillStyle = "#64748b";
      ctx.font = "14px sans-serif";
      ctx.textAlign = "center";
      ctx.fillText("No data for selected period", w / 2, h / 2);
      return;
    }

    const pad = { top: 24, right: 16, bottom: 42, left: 36 };
    const plotW = w - pad.left - pad.right;
    const plotH = h - pad.top - pad.bottom;
    const maxVal = Math.max(1, Math.max.apply(null, items.map(function (d) { return d[valueKey]; })));
    const barSlot = plotW / items.length;
    const barW = Math.min(48, barSlot * 0.62);
    const barColor = color || "#0284c7";

    ctx.strokeStyle = "#e2e8f0";
    ctx.fillStyle = "#64748b";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "right";
    for (let i = 0; i <= 4; i++) {
      const y = pad.top + (plotH * i) / 4;
      const val = Math.round(maxVal * (1 - i / 4));
      ctx.beginPath();
      ctx.moveTo(pad.left, y);
      ctx.lineTo(w - pad.right, y);
      ctx.stroke();
      ctx.fillText(String(val), pad.left - 8, y + 4);
    }

    ctx.textAlign = "center";
    items.forEach(function (d, idx) {
      const barH = (d[valueKey] / maxVal) * plotH;
      const x = pad.left + idx * barSlot + (barSlot - barW) / 2;
      const y = pad.top + plotH - barH;
      ctx.fillStyle = barColor;
      ctx.fillRect(x, y, barW, barH);
      ctx.fillStyle = "#0f172a";
      ctx.font = "bold 11px sans-serif";
      ctx.fillText(String(d[valueKey]), x + barW / 2, y - 6);
      ctx.fillStyle = "#475569";
      ctx.font = "11px sans-serif";
      const lbl = d[labelKey].length > 11 ? d[labelKey].slice(0, 10) + "…" : d[labelKey];
      ctx.fillText(lbl, x + barW / 2, h - 16);
    });
  };
})();
