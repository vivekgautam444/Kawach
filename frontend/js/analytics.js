/* ==========================================================================
   KAWACH – Analytics page logic
   Renders Chart.js charts from /api/analytics.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", async () => {
  const $ = (id) => document.getElementById(id);
  const charts = {};

  function destroy(name) {
    if (charts[name]) charts[name].destroy();
  }

  function showAlert(msg) {
    const box = $("alert-box");
    box.className = "alert alert-error";
    box.textContent = msg;
    box.classList.remove("hidden");
  }

  try {
    const res = await fetch(`${KAWACH.API_BASE}/api/analytics`);
    if (!res.ok) throw new Error("Analytics unavailable");
    const data = await res.json();

    // Stat cards
    $("stat-total").textContent = data.total_transactions || 0;
    const nv = data.normal_vs_suspicious || { normal: 0, suspicious: 0 };
    $("stat-split").textContent = `Normal ${nv.normal} / Suspicious ${nv.suspicious}`;

    // 1. Risk-level distribution (doughnut)
    destroy("risk");
    const rd = data.risk_distribution || {};
    charts.risk = new Chart($("riskChart").getContext("2d"), {
      type: "doughnut",
      data: {
        labels: ["Low", "Medium", "High"],
        datasets: [{
          data: [rd.low || 0, rd.medium || 0, rd.high || 0],
          backgroundColor: ["#22c55e", "#f59e0b", "#ef4444"],
          borderWidth: 0,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { color: "#94a3b8", font: { size: 12 }, padding: 20 } } },
        cutout: "70%",
      },
    });

    // 2. Normal vs suspicious (bar)
    destroy("ns");
    charts.ns = new Chart($("nsChart").getContext("2d"), {
      type: "bar",
      data: {
        labels: ["Normal", "Suspicious"],
        datasets: [{
          label: "Transactions",
          data: [nv.normal, nv.suspicious],
          backgroundColor: ["#22c55e", "#ef4444"],
          borderRadius: 6,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: { y: { beginAtZero: true, ticks: { color: "#64748b", font: { size: 11 } }, grid: { color: "#1e293b" } },
                  x: { ticks: { color: "#64748b", font: { size: 12, weight: "bold" } }, grid: { display: false } } },
      },
    });

    // 3. Transactions by hour (bar)
    destroy("hour");
    const hc = data.transactions_by_hour || {};
    const hourLabels = [], hourData = [];
    for (let h = 0; h < 24; h++) {
      hourLabels.push(h + ":00");
      hourData.push(Number(hc[String(h)]) || 0);
    }
    charts.hour = new Chart($("hourChart").getContext("2d"), {
      type: "bar",
      data: {
        labels: hourLabels,
        datasets: [{ label: "Transactions", data: hourData, backgroundColor: "#38bdf8", borderRadius: 4 }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: "#64748b", font: { size: 10 } }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: "#64748b", font: { size: 10 } }, grid: { color: "#1e293b" } },
        },
      },
    });

    // 4. UPI flow distribution (doughnut)
    destroy("flow");
    const fd = data.upi_flow_distribution || {};
    charts.flow = new Chart($("flowChart").getContext("2d"), {
      type: "doughnut",
      data: {
        labels: Object.keys(fd),
        datasets: [{
          data: Object.values(fd),
          backgroundColor: ["#38bdf8", "#818cf8", "#22d3ee"],
          borderWidth: 0,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { position: "bottom", labels: { color: "#94a3b8", font: { size: 12 }, padding: 15 } } },
        cutout: "70%",
      },
    });

    // 5. Amount distribution (bar)
    destroy("amount");
    const ad = data.amount_distribution || {};
    const amountLabels = Object.keys(ad);
    const amountData = Object.values(ad);
    charts.amount = new Chart($("amountChart").getContext("2d"), {
      type: "bar",
      data: {
        labels: amountLabels,
        datasets: [{
          label: "Transactions",
          data: amountData,
          backgroundColor: "#818cf8",
          borderRadius: 6,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: "#64748b", font: { size: 11 } }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: "#64748b", font: { size: 10 } }, grid: { color: "#1e293b" } },
        },
      },
    });

    // 6. Daily activity (line)
    destroy("daily");
    const dd = data.daily_activity || {};
    const dailyLabels = Object.keys(dd);
    const dailyData = Object.values(dd);
    charts.daily = new Chart($("dailyChart").getContext("2d"), {
      type: "line",
      data: {
        labels: dailyLabels,
        datasets: [{
          label: "Transactions",
          data: dailyData,
          borderColor: "#38bdf8",
          backgroundColor: "rgba(56,189,248,0.1)",
          fill: true,
          tension: 0.3,
          pointRadius: 3,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { ticks: { color: "#64748b", font: { size: 10 } }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: "#64748b", font: { size: 10 } }, grid: { color: "#1e293b" } },
        },
      },
    });

  } catch (err) {
    console.error(err);
    showAlert("Unable to load analytics. Is the backend running? " + err.message);
  }
});
