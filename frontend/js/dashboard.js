/* ==========================================================================
   KAWACH – Dashboard page logic
   Loads statistics from /api/dashboard and charts from /api/analytics.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", async () => {
  const $ = (id) => document.getElementById(id);
  let riskChart = null;
  let hourChart = null;

  function setStat(id, value) {
    const el = $(id);
    if (el) el.textContent = value;
  }

  function showAlert(msg, type = "error") {
    const box = $("alert-box");
    box.className = `alert ${type === "error" ? "alert-error" : "alert-info"}`;
    box.textContent = msg;
    box.classList.remove("hidden");
  }

  function renderRiskChart(dist) {
    const ctx = $("riskChart").getContext("2d");
    if (riskChart) riskChart.destroy();
    const labels = ["Low risk", "Medium risk", "High risk"];
    const data = [dist.low || 0, dist.medium || 0, dist.high || 0];
    const colors = ["#22c55e", "#f59e0b", "#ef4444"];
    riskChart = new Chart(ctx, {
      type: "doughnut",
      data: { labels, datasets: [{ data, backgroundColor: colors, borderWidth: 0, hoverOffset: 24 }] },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { color: "#94a3b8", font: { size: 12 }, padding: 20 } }, title: { display: false } },
        cutout: "70%",
      },
    });
  }

  function renderHourChart(hourCounts) {
    const ctx = $("hourChart").getContext("2d");
    if (hourChart) hourChart.destroy();
    const labels = [];
    const data = [];
    for (let h = 0; h < 24; h++) {
      labels.push(h + ":00");
      data.push(Number(hourCounts[String(h)]) || 0);
    }
    hourChart = new Chart(ctx, {
      type: "bar",
      data: {
        labels,
        datasets: [{ label: "Transactions", data, backgroundColor: "#38bdf8", borderRadius: 4 }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false }, title: { display: false } },
        scales: {
          x: { ticks: { color: "#64748b", font: { size: 10 } }, grid: { display: false } },
          y: { ticks: { color: "#64748b", font: { size: 10 } }, grid: { color: "#1e293b" }, beginAtZero: true },
        },
      },
    });
  }

  function renderRecent(rows) {
    const tbody = $("recent-suspicious");
    tbody.innerHTML = "";
    if (!rows || rows.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="text-center text-slate-400 py-8">No suspicious activity recorded yet.</td></tr>`;
      return;
    }
    rows.forEach((r) => {
      const riskCls = (r.risk_level || "low").toLowerCase();
      const tr = document.createElement("tr");
      tr.innerHTML = `
        <td><code class="text-xs">${r.transaction_id}</code></td>
        <td>₹${Number(r.amount || 0).toLocaleString()}</td>
        <td><span class="text-xs font-mono">${r.upi_flow}</span></td>
        <td><span class="risk-chip risk-${riskCls}">${r.risk_level}</span></td>
        <td class="text-xs text-slate-400">${new Date(r.created_at || Date.now()).toLocaleString()}</td>
        <td><a href="history.html?q=${encodeURIComponent(r.transaction_id)}" class="text-xs text-blue-400 font-bold hover:underline">Details</a></td>
      `;
      tbody.appendChild(tr);
    });
  }

  async function load() {
    try {
      const [dashResp, analyticsResp] = await Promise.all([
        fetch(`${KAWACH.API_BASE}/api/dashboard`),
        fetch(`${KAWACH.API_BASE}/api/analytics`),
      ]);
      if (!dashResp.ok) throw new Error("Dashboard stats unavailable");
      if (!analyticsResp.ok) throw new Error("Analytics unavailable");
      const dash = await dashResp.json();
      const ana = await analyticsResp.json();

      const s = dash.stats || {};
      setStat("stat-total", s.total_transactions || 0);
      setStat("stat-normal", s.normal_transactions || 0);
      setStat("stat-suspicious", s.suspicious_transactions || 0);
      setStat("stat-high", s.high_risk || 0);
      setStat("stat-medium", s.medium_risk || 0);
      setStat("stat-low", s.low_risk || 0);

      renderRiskChart(ana.risk_distribution || {});
      renderHourChart(ana.transactions_by_hour || {});
      renderRecent(dash.recent_suspicious || []);
    } catch (err) {
      console.error(err);
      showAlert("Unable to load dashboard data. Is the backend running? " + err.message);
    }
  }

  load();
});
