/* ==========================================================================
   KAWACH – Transaction Analysis page logic
   Handles form validation, prediction API call, risk meter and results.
   ========================================================================== */

const KAWACH_APP = (() => {
  const form = document.getElementById("analysis-form");
  const btn = document.getElementById("analyse-btn");
  const btnText = document.getElementById("btn-text");
  const btnSpinner = document.getElementById("btn-spinner");
  const resultPanel = document.getElementById("result-panel");
  const alertBox = document.getElementById("alert-box");

  const meterProgress = document.getElementById("meter-progress");
  const CIRCLE_DASH = 440;

  function showAlert(msg, type = "error") {
    alertBox.className = `alert ${type === "error" ? "alert-error" : "alert-info"}`;
    alertBox.textContent = msg;
    alertBox.classList.remove("hidden");
    setTimeout(() => alertBox.classList.add("hidden"), 5000);
  }

  function hideAlert() {
    alertBox.classList.add("hidden");
  }

  function setLoading(loading) {
    if (loading) {
      btn.disabled = true;
      btnText.textContent = "Analyzing…";
      btnSpinner.classList.remove("hidden");
    } else {
      btn.disabled = false;
      btnText.textContent = "Analyze Transaction";
      btnSpinner.classList.add("hidden");
    }
  }

  function riskColor(level) {
    switch ((level || "").toLowerCase()) {
      case "high": return "#ef4444";
      case "medium": return "#f59e0b";
      case "low": return "#22c55e";
      default: return "#94a3b8";
    }
  }

  function renderResult(data) {
    // Header fields
    document.getElementById("res-txn-id").textContent = data.transaction_id;
    document.getElementById("res-amount").textContent = KAWACH.formatCurrency(data.amount);
    document.getElementById("res-prediction").textContent = data.prediction;
    document.getElementById("res-prob").textContent = (data.fraud_probability * 100).toFixed(2) + "%";

    const pct = data.risk_percentage;
    const level = data.risk_level;
    document.getElementById("res-risk-pct").textContent = pct.toFixed(2) + "%";
    document.getElementById("res-risk-label").textContent = level + " RISK";

    // Risk meter
    const color = riskColor(level);
    meterProgress.style.stroke = color;
    const offset = CIRCLE_DASH * (1 - pct / 100);
    meterProgress.style.strokeDashoffset = offset;
    document.getElementById("meter-progress").className = "meter-circle";

    // Indicators (genuine, feature-based)
    const indicatorsList = document.getElementById("res-indicators");
    indicatorsList.innerHTML = "";
    const indicators = data.risk_indicators || [];
    if (indicators.length === 0) {
      indicatorsList.innerHTML = `<li><span class="dot" style="background:#22c55e"></span>No significant risk indicators detected.</li>`;
    } else {
      indicators.forEach((text) => {
        const li = document.createElement("li");
        li.innerHTML = `<span class="dot"></span><span>${text}</span>`;
        indicatorsList.appendChild(li);
      });
    }

    // Explanation from top model features
    const expl = document.getElementById("res-explanation");
    const top = data.top_model_features || [];
    if (top && top.length) {
      const parts = top.map((f) => `<strong>${f.feature}</strong> (weight ${f.influence.toFixed(2)})`).join(", ");
      expl.innerHTML = `The most influential model features for this transaction were: ${parts}. Combined with active risk indicators, this produced a ${level.toLowerCase()} risk score of ${pct.toFixed(2)}%.`;
    } else {
      expl.innerHTML = `The model assessed the transaction features and assigned a ${level.toLowerCase()} risk score of ${pct.toFixed(2)}%.`;
    }

    // Recommendation
    document.getElementById("res-recommendation").textContent = data.recommendation;

    // Styling chips
    const predEl = document.getElementById("res-prediction");
    predEl.className = "font-bold text-sm " +
      (level === "LOW" ? "text-green-400" : level === "MEDIUM" ? "text-amber-400" : "text-red-400");

    resultPanel.classList.remove("hidden");
    resultPanel.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  async function handleSubmit(e) {
    e.preventDefault();
    hideAlert();

    const amount = parseFloat(form.amount.value);
    const hour = parseInt(form.hour.value, 10);
    const avg = parseFloat(form.user_avg_amount.value);
    const velocity = parseInt(form.transactions_last_10min.value, 10);
    const age = parseInt(form.account_age_days.value, 10);

    // Client-side validation
    if (!form.amount.value || amount < 0) {
      showAlert("Please enter a valid non-negative transaction amount.");
      form.amount.focus();
      return;
    }
    if (!form.hour.value || hour < 0 || hour > 23) {
      showAlert("Hour must be between 0 and 23.");
      form.hour.focus();
      return;
    }
    if (!form.user_avg_amount.value || avg < 0) {
      showAlert("Please enter a valid non-negative average amount.");
      form.user_avg_amount.focus();
      return;
    }
    if (!form.transactions_last_10min.value || velocity < 0) {
      showAlert("Transactions in last 10 minutes must not be negative.");
      form.transactions_last_10min.focus();
      return;
    }
    if (!form.account_age_days.value || age < 0) {
      showAlert("Account age must not be negative.");
      form.account_age_days.focus();
      return;
    }

    const payload = {
      transaction_id: "KAWACH" + Date.now(),
      amount,
      hour,
      new_payee: parseInt(form.new_payee.value, 10),
      new_device: parseInt(form.new_device.value, 10),
      transactions_last_10min: velocity,
      user_avg_amount: avg,
      location_mismatch: parseInt(form.location_mismatch.value, 10),
      account_age_days: age,
      upi_flow: form.upi_flow.value,
    };

    setLoading(true);
    try {
      const data = await KAWACH.api("/api/predict", { method: "POST", body: payload });
      renderResult(data);
    } catch (err) {
      console.error(err);
      showAlert(err.message || "Prediction failed. Is the backend running?");
    } finally {
      setLoading(false);
    }
  }

  function resetForm() {
    form.reset();
    resultPanel.classList.add("hidden");
    hideAlert();
    meterProgress.style.strokeDashoffset = CIRCLE_DASH;
    meterProgress.style.stroke = "#94a3b8";
  }

  async function downloadPDF() {
    const txnId = document.getElementById("res-txn-id").textContent;
    if (!txnId || txnId === "—") return;
    try {
      const res = await fetch(`${KAWACH.API_BASE}/api/report/${encodeURIComponent(txnId)}`);
      if (!res.ok) throw new Error("PDF report unavailable");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `kawach_report_${txnId}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      console.error(err);
      KAWACH.toast("Unable to generate PDF report.", "error");
    }
  }

  function goToHistory() {
    const txnId = document.getElementById("res-txn-id").textContent;
    window.location.href = `history.html?q=${encodeURIComponent(txnId || "")}`;
  }

  form.addEventListener("submit", handleSubmit);

  return { resetForm, downloadPDF, goToHistory };
})();
