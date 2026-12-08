/* ==========================================================================
   KAWACH – Transaction History page logic
   Search, filter, sort, paginate and export transaction records.
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  const $ = (id) => document.getElementById(id);
  const tbody = $("txn-table-body");
  const paginationEl = $("pagination");
  const alertBox = $("alert-box");

  let state = {
    page: 1,
    per_page: 20,
    search: "",
    risk: "",
    date: "",
    sort: "desc",
  };

  function showAlert(msg, type = "error") {
    alertBox.className = `alert ${type === "error" ? "alert-error" : "alert-info"}`;
    alertBox.textContent = msg;
    alertBox.classList.remove("hidden");
  }

  function riskChip(level) {
    const l = (level || "low").toLowerCase();
    return `<span class="risk-chip risk-${l}">${level}</span>`;
  }

  function renderTable(transactions) {
    tbody.innerHTML = "";
    if (!transactions || transactions.length === 0) {
      tbody.innerHTML = `<tr><td colspan="8" class="text-center text-slate-400 py-10">No transactions found.</td></tr>`;
      return;
    }
    transactions.forEach((r) => {
      const tr = document.createElement("tr");
      const date = r.created_at ? new Date(r.created_at).toLocaleString() : "—";
      tr.innerHTML = `
        <td><code class="text-xs">${r.transaction_id}</code></td>
        <td class="text-xs text-slate-300">${date}</td>
        <td>₹${Number(r.amount || 0).toLocaleString()}</td>
        <td><span class="text-xs font-mono text-slate-300">${r.upi_flow}</span></td>
        <td class="font-mono text-xs">${(Number(r.fraud_probability || 0) * 100).toFixed(2)}%</td>
        <td>${riskChip(r.risk_level)}</td>
        <td class="text-xs">${r.prediction}</td>
        <td>
          <button class="btn-sm btn-outline" onclick="viewDetail('${r.transaction_id}')">Details</button>
        </td>
      `;
      tbody.appendChild(tr);
    });
  }

  window.viewDetail = async (id) => {
    const wrapper = document.getElementById("detail-modal-wrapper");
    const body = document.getElementById("detail-body");
    const modal = document.getElementById("detail-modal");
    body.innerHTML = `<div class="text-center py-4 text-slate-400"><div class="spinner" style="width:24px;height:24px;border-width:2px;margin:0 auto;"></div></div>`;
    wrapper.style.display = "flex";
    modal.classList.add("shown");
    try {
      const res = await fetch(`${KAWACH.API_BASE}/api/transactions/${encodeURIComponent(id)}`);
      if (!res.ok) throw new Error("Not found");
      const r = await res.json();
      const date = r.created_at ? new Date(r.created_at).toLocaleString() : "—";
      const riskCls = (r.risk_level || "low").toLowerCase();
      body.innerHTML = `
        <div class="grid grid-cols-2 gap-4 text-sm">
          <div><span class="text-slate-500 block text-xs uppercase">Transaction ID</span><span class="font-mono">${r.transaction_id}</span></div>
          <div><span class="text-slate-500 block text-xs uppercase">Date / time</span>${date}</div>
          <div><span class="text-slate-500 block text-xs uppercase">Amount</span>₹${Number(r.amount || 0).toLocaleString()}</div>
          <div><span class="text-slate-500 block text-xs uppercase">UPI flow</span>${r.upi_flow}</div>
          <div><span class="text-slate-500 block text-xs uppercase">Fraud probability</span>${(Number(r.fraud_probability || 0) * 100).toFixed(2)}%</div>
          <div><span class="text-slate-500 block text-xs uppercase">Risk level</span><span class="risk-chip risk-${riskCls}">${r.risk_level}</span></div>
          <div><span class="text-slate-500 block text-xs uppercase">Prediction</span>${r.prediction}</div>
          <div><span class="text-slate-500 block text-xs uppercase">New payee</span>${r.new_payee ? 'Yes' : 'No'}</div>
          <div><span class="text-slate-500 block text-xs uppercase">New device</span>${r.new_device ? 'Yes' : 'No'}</div>
          <div><span class="text-slate-500 block text-xs uppercase">Location mismatch</span>${r.location_mismatch ? 'Yes' : 'No'}</div>
          <div><span class="text-slate-500 block text-xs uppercase">Transactions (10 min)</span>${r.transactions_last_10min}</div>
          <div><span class="text-slate-500 block text-xs uppercase">Avg amount</span>₹${Number(r.user_avg_amount || 0).toLocaleString()}</div>
          <div><span class="text-slate-500 block text-xs uppercase">Account age (days)</span>${r.account_age_days}</div>
        </div>
      `;
    } catch (err) {
      body.innerHTML = `<div class="text-center py-4 text-red-400">Unable to load details.</div>`;
    }
  };

  window.closeDetail = () => {
    document.getElementById("detail-modal-wrapper").style.display = "none";
    document.getElementById("detail-modal").classList.remove("shown");
  };

  function renderPagination(total) {
    const pages = Math.ceil(total / state.per_page) || 1;
    let html = `<div class="text-xs text-slate-400">Showing ${((state.page - 1) * state.per_page) + 1}–${Math.min(state.page * state.per_page, total)} of ${total} records</div>`;
    html += `<div class="flex gap-2">`;
    if (state.page > 1) {
      html += `<button class="btn-outline btn-sm" onclick="changePage(${state.page - 1})">Prev</button>`;
    }
    for (let i = Math.max(1, state.page - 2); i <= Math.min(pages, state.page + 2); i++) {
      html += `<button class="btn-sm ${i === state.page ? "btn-primary" : "btn-outline"}" onclick="changePage(${i})">${i}</button>`;
    }
    if (state.page < pages) {
      html += `<button class="btn-outline btn-sm" onclick="changePage(${state.page + 1})">Next</button>`;
    }
    html += `</div>`;
    paginationEl.innerHTML = html;
  }

  async function load() {
    try {
      const qs = new URLSearchParams({
        search: state.search,
        risk: state.risk,
        date: state.date,
        sort: state.sort,
        page: state.page,
        per_page: state.per_page,
      });
      const res = await fetch(`${KAWACH.API_BASE}/api/transactions?${qs}`);
      if (!res.ok) throw new Error("Failed to load transactions");
      const data = await res.json();
      renderTable(data.transactions || []);
      renderPagination(data.pagination.total || 0);
    } catch (err) {
      console.error(err);
      showAlert("Unable to load transaction history. Is the backend running?");
    }
  }

  function changePage(page) {
    state.page = page;
    load();
  }

  // Wire controls
  $("search").addEventListener("input", (e) => { state.search = e.target.value; state.page = 1; load(); });
  $("filter-risk").addEventListener("change", (e) => { state.risk = e.target.value; state.page = 1; load(); });
  $("filter-date").addEventListener("change", (e) => { state.date = e.target.value; state.page = 1; load(); });
  $("sort-amount").addEventListener("change", (e) => { state.sort = e.target.value; state.page = 1; load(); });

  $("btn-export").addEventListener("click", () => {
    const qs = new URLSearchParams({
      search: state.search,
      risk: state.risk,
      date: state.date,
      sort: state.sort,
    });
    window.location = `${KAWACH.API_BASE}/api/transactions/export.csv?${qs}`;
  });

  // Initialise with any query param (e.g. ?q=KAWACH... from result page)
  const params = new URLSearchParams(window.location.search);
  const q = params.get("q");
  if (q) {
    $("search").value = q;
    state.search = q;
  }

  load();

  // Expose for inline handlers
  window.changePage = changePage;
});
