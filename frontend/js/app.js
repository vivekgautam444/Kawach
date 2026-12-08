/* ==========================================================================
   KAWACH – Shared frontend module
   API base, toast notifications, formatting helpers, nav behaviour.
   ========================================================================== */

const KAWACH = (() => {
  // Backend API base URL. Override via environment or inline for deployment.
  // For local development: http://127.0.0.1:5000
  const API_BASE = (window.__KAWACH_API_BASE || "http://127.0.0.1:5000").replace(/\/$/, "");

  // ------------------------------------------------------------------
  // Toast notifications
  // ------------------------------------------------------------------
  let toastContainer = document.getElementById("toast-container");
  function ensureToastContainer() {
    if (!toastContainer) {
      toastContainer = document.createElement("div");
      toastContainer.id = "toast-container";
      document.body.appendChild(toastContainer);
    }
    return toastContainer;
  }

  function toast(message, type = "info") {
    const container = ensureToastContainer();
    const el = document.createElement("div");
    el.className = `toast ${type === "error" ? "alert-error" : type === "success" ? "alert-success" : "alert-info"}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 300);
    }, 4000);
  }

  // ------------------------------------------------------------------
  // Formatting
  // ------------------------------------------------------------------
  const formatCurrency = (v) => {
    const n = Number(v);
    return Number.isFinite(n) ? "₹" + n.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "₹0.00";
  };
  const formatPercent = (v) => Number(v).toFixed(2) + "%";
  const formatDate = (iso) => {
    if (!iso) return "—";
    try { return new Date(iso).toLocaleString(); } catch (e) { return iso; }
  };

  // ------------------------------------------------------------------
  // Fetch wrapper with consistent error handling
  // ------------------------------------------------------------------
  async function api(path, { method = "GET", body, headers = {} } = {}) {
    const url = API_BASE + path;
    const opts = { method, headers: { "Content-Type": "application/json", ...headers } };
    if (body) opts.body = JSON.stringify(body);
    const res = await fetch(url, opts);
    let data;
    try { data = await res.json(); } catch (e) { data = { error: res.statusText || "Request failed" }; }
    if (!res.ok) {
      const err = new Error(data.error || `API error ${res.status}`);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  // ------------------------------------------------------------------
  // Sidebar / mobile nav
  // ------------------------------------------------------------------
  function initNav() {
    const toggle = document.getElementById("mobile-toggle");
    const overlay = document.getElementById("overlay");
    const sidebar = document.querySelector(".sidebar");
    const closeNav = () => {
      sidebar.classList.add("hidden");
      overlay.classList.remove("shown");
    };
    if (toggle) toggle.addEventListener("click", () => {
      sidebar.classList.remove("hidden");
      overlay.classList.add("shown");
    });
    if (overlay) overlay.addEventListener("click", closeNav);
    // Highlight current page in nav
    const page = window.location.pathname.split("/").pop() || "index.html";
    document.querySelectorAll(".nav a").forEach((a) => {
      const href = a.getAttribute("href");
      if (href === page) a.classList.add("active");
    });
  }

  return { API_BASE, toast, formatCurrency, formatPercent, formatDate, api, initNav };
})();

// Boot shared behaviours when DOM ready
document.addEventListener("DOMContentLoaded", () => {
  KAWACH.initNav();
});
