/* Moroccan Job Market Observatory — Interactive Dashboard Logic */

const state = {
  page: 1,
  perPage: 15,
  totalPages: 1,
  charts: {},
  filters: {
    search: "",
    city: "all",
    sector: "all",
    contract: "all",
    experience: "all",
    work_mode: "all",
  },
};

const PALETTE = {
  terracotta: "#C25338",
  terracottaAlpha: "rgba(194, 83, 56, 0.16)",
  teal: "#1D6B68",
  tealAlpha: "rgba(29, 107, 104, 0.18)",
  ochre: "#C48B28",
  slate: "#395066",
  sage: "#3F7D58",
  sand: "#B89B72",
  grid: "#EDE8DF",
  text: "#5B6673",
};

const fmtNum = (n) => (n == null ? "—" : Number(n).toLocaleString("fr-MA"));
const fmtMad = (n) => (n == null ? "Non précisé" : `${Number(n).toLocaleString("fr-MA")} MAD`);

function buildQueryParams(extra = {}) {
  const params = new URLSearchParams();
  Object.entries({ ...state.filters, ...extra }).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== "" && v !== "all") {
      params.set(k, v);
    }
  });
  return params.toString();
}

function showToast(message) {
  const el = document.getElementById("toast");
  el.textContent = message;
  el.hidden = false;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => {
    el.hidden = true;
  }, 3400);
}

function populateSelect(id, options, defaultLabel) {
  const select = document.getElementById(id);
  const current = select.value || "all";
  select.innerHTML = `<option value="all">${defaultLabel}</option>`;
  options.forEach((opt) => {
    const o = document.createElement("option");
    o.value = opt;
    o.textContent = opt;
    select.appendChild(o);
  });
  select.value = options.includes(current) ? current : "all";
}

async function loadFilters() {
  const res = await fetch("/api/filters");
  const data = await res.json();
  populateSelect("filterCity", data.cities || [], "Toutes les villes");
  populateSelect("filterSector", data.sectors || [], "Tous les secteurs");
  populateSelect("filterContract", data.contracts || [], "Tous les contrats");
  populateSelect("filterExperience", data.experiences || [], "Tous niveaux");
  populateSelect("filterWorkMode", data.work_modes || [], "Tous modes");
}

function upsertChart(id, config) {
  if (state.charts[id]) {
    state.charts[id].destroy();
  }
  const ctx = document.getElementById(id).getContext("2d");
  state.charts[id] = new Chart(ctx, config);
}

function renderKpis(kpis) {
  document.getElementById("kpiTotalOffers").textContent = fmtNum(kpis.total_offers);
  document.getElementById("kpiTopCity").textContent = `Ville leader : ${kpis.top_city || "—"}`;
  document.getElementById("kpiCompanies").textContent = fmtNum(kpis.active_companies);
  document.getElementById("kpiCities").textContent = `Réparties sur ${fmtNum(kpis.active_cities)} villes`;
  document.getElementById("kpiAvgSalary").textContent = kpis.avg_salary_mad
    ? `${fmtNum(kpis.avg_salary_mad)} MAD`
    : "—";
  document.getElementById("kpiSalaryRange").textContent =
    kpis.min_salary_mad && kpis.max_salary_mad
      ? `De ${fmtNum(kpis.min_salary_mad)} à ${fmtNum(kpis.max_salary_mad)} MAD`
      : "Salaires non précisés";
  document.getElementById("kpiFlexible").textContent =
    kpis.flexible_pct != null ? `${kpis.flexible_pct}%` : "—";
  document.getElementById("kpiCdiShare").textContent =
    kpis.cdi_pct != null ? `Part des CDI : ${kpis.cdi_pct}%` : "Part des CDI : —";
  document.getElementById("kpiTopSkill").textContent = kpis.top_skill || "—";
}

function renderCharts(summary) {
  const baseFont = { family: "'Plus Jakarta Sans', sans-serif", size: 12 };

  // 1. Monthly Trend (Bar + Line)
  const months = summary.by_month || [];
  upsertChart("chartTrend", {
    type: "bar",
    data: {
      labels: months.map((m) => m.month),
      datasets: [
        {
          type: "bar",
          label: "Nombre d'offres",
          data: months.map((m) => m.count),
          backgroundColor: PALETTE.teal,
          borderRadius: 6,
          yAxisID: "y",
        },
        {
          type: "line",
          label: "Salaire moyen (MAD)",
          data: months.map((m) => m.avg_salary_mad),
          borderColor: PALETTE.terracotta,
          backgroundColor: PALETTE.terracotta,
          tension: 0.32,
          pointRadius: 4,
          yAxisID: "y1",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { font: baseFont, color: PALETTE.text } } },
      scales: {
        x: { grid: { display: false }, ticks: { color: PALETTE.text } },
        y: {
          position: "left",
          grid: { color: PALETTE.grid },
          ticks: { color: PALETTE.text },
          title: { display: true, text: "Offres", color: PALETTE.text },
        },
        y1: {
          position: "right",
          grid: { drawOnChartArea: false },
          ticks: { color: PALETTE.terracotta },
          title: { display: true, text: "MAD / mois", color: PALETTE.terracotta },
        },
      },
    },
  });

  // 2. City Breakdown
  const cities = (summary.by_city || []).slice(0, 10);
  upsertChart("chartCity", {
    type: "bar",
    data: {
      labels: cities.map((c) => c.city),
      datasets: [
        {
          label: "Offres",
          data: cities.map((c) => c.count),
          backgroundColor: cities.map((_, i) => (i === 0 ? PALETTE.terracotta : PALETTE.teal)),
          borderRadius: 6,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: PALETTE.grid }, ticks: { color: PALETTE.text } },
        y: { grid: { display: false }, ticks: { color: "#18212B", font: { weight: "600" } } },
      },
    },
  });

  // 3. Top Skills
  const skills = (summary.top_skills || []).slice(0, 12);
  upsertChart("chartSkills", {
    type: "bar",
    data: {
      labels: skills.map((s) => s.skill),
      datasets: [
        {
          label: "Mentions dans les offres",
          data: skills.map((s) => s.count),
          backgroundColor: PALETTE.terracotta,
          borderRadius: 6,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: PALETTE.grid }, ticks: { color: PALETTE.text } },
        y: { grid: { display: false }, ticks: { color: "#18212B", font: { weight: "600" } } },
      },
    },
  });

  // 4. Sectors
  const sectors = summary.by_sector || [];
  upsertChart("chartSector", {
    type: "bar",
    data: {
      labels: sectors.map((s) => s.sector),
      datasets: [
        {
          label: "Offres",
          data: sectors.map((s) => s.count),
          backgroundColor: PALETTE.slate,
          borderRadius: 6,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: PALETTE.grid }, ticks: { color: PALETTE.text } },
        y: { grid: { display: false }, ticks: { color: "#18212B" } },
      },
    },
  });

  // 5. Contracts Doughnut
  const contracts = summary.by_contract || [];
  upsertChart("chartContract", {
    type: "doughnut",
    data: {
      labels: contracts.map((c) => c.contract),
      datasets: [
        {
          data: contracts.map((c) => c.count),
          backgroundColor: [PALETTE.teal, PALETTE.terracotta, PALETTE.ochre, PALETTE.slate, PALETTE.sand],
          borderWidth: 2,
          borderColor: "#FFFFFF",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: { legend: { position: "bottom", labels: { font: baseFont, boxWidth: 12 } } },
    },
  });

  // 6. Work Mode Doughnut
  const modes = summary.by_work_mode || [];
  upsertChart("chartWorkMode", {
    type: "doughnut",
    data: {
      labels: modes.map((m) => m.mode),
      datasets: [
        {
          data: modes.map((m) => m.count),
          backgroundColor: [PALETTE.slate, PALETTE.teal, PALETTE.sage],
          borderWidth: 2,
          borderColor: "#FFFFFF",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      cutout: "62%",
      plugins: { legend: { position: "bottom", labels: { font: baseFont, boxWidth: 12 } } },
    },
  });

  // 7. Salary by Experience
  const exp = summary.by_experience || [];
  upsertChart("chartExperience", {
    type: "bar",
    data: {
      labels: exp.map((e) => e.experience.replace(" / ", "\n")),
      datasets: [
        {
          label: "Salaire moyen (MAD)",
          data: exp.map((e) => e.avg_salary_mad),
          backgroundColor: PALETTE.ochre,
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { color: PALETTE.text, font: { size: 11 } } },
        y: { grid: { color: PALETTE.grid }, ticks: { color: PALETTE.text } },
      },
    },
  });
}

function contractBadgeClass(type) {
  if (type === "CDI") return "badge badge-cdi";
  if (type === "Stage PFE") return "badge badge-stage";
  return "badge badge-other";
}

function openOfferModal(offer) {
  document.getElementById("modalTitle").textContent = offer.title;
  document.getElementById("modalSubtitle").textContent =
    `${offer.company_name} · ${offer.city_name} (${offer.region_name}) · Source : ${offer.source}`;

  const salaryText = offer.salary_avg_mad
    ? `${fmtNum(offer.salary_min_mad)} – ${fmtNum(offer.salary_max_mad)} MAD / mois`
    : "Selon profil / Non précisé";

  const skillsHtml = (offer.skills || [])
    .map((s) => `<span class="skill-chip">${s}</span>`)
    .join("");

  document.getElementById("modalBody").innerHTML = `
    <div class="modal-meta-grid">
      <div class="meta-box"><span>Contrat</span><strong>${offer.contract_type}</strong></div>
      <div class="meta-box"><span>Mode de travail</span><strong>${offer.work_mode}</strong></div>
      <div class="meta-box"><span>Expérience</span><strong>${offer.experience_level}</strong></div>
      <div class="meta-box"><span>Secteur</span><strong>${offer.sector_name}</strong></div>
      <div class="meta-box"><span>Formation</span><strong>${offer.education_level}</strong></div>
      <div class="meta-box"><span>Rémunération</span><strong>${salaryText}</strong></div>
    </div>
    <div>
      <h3 style="margin:0 0 6px;font-size:13px;">Description du poste</h3>
      <p style="margin:0;color:#394652;">${offer.description}</p>
    </div>
    <div>
      <h3 style="margin:0 0 8px;font-size:13px;">Compétences extraites par le pipeline</h3>
      <div>${skillsHtml || "<span class='card-sub'>Aucune compétence détectée</span>"}</div>
    </div>
  `;
  document.getElementById("offerModal").hidden = false;
}

async function loadSummary() {
  const qs = buildQueryParams();
  document.getElementById("exportCsvBtn").href = `/api/export/csv${qs ? `?${qs}` : ""}`;
  const res = await fetch(`/api/summary${qs ? `?${qs}` : ""}`);
  const summary = await res.json();
  renderKpis(summary.kpis || {});
  renderCharts(summary);
}

async function loadOffers() {
  const qs = buildQueryParams({ page: state.page, per_page: state.perPage });
  const res = await fetch(`/api/offers?${qs}`);
  const data = await res.json();
  state.totalPages = data.pages || 1;

  document.getElementById("explorerCount").textContent =
    `${fmtNum(data.total)} offre(s) correspondent aux filtres actifs`;
  document.getElementById("pageIndicator").textContent =
    `Page ${data.page} / ${state.totalPages}`;
  document.getElementById("prevPageBtn").disabled = data.page <= 1;
  document.getElementById("nextPageBtn").disabled = data.page >= state.totalPages;

  const tbody = document.getElementById("offersTableBody");
  tbody.innerHTML = "";

  if (!data.items || data.items.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;color:#84909E;padding:28px;">Aucune offre trouvée pour ces filtres.</td></tr>`;
    return;
  }

  data.items.forEach((offer) => {
    const tr = document.createElement("tr");
    tr.className = "clickable";
    const salaryDisplay = offer.salary_avg_mad ? fmtMad(offer.salary_avg_mad) : "À négocier";
    const skillsChips = (offer.skills || [])
      .slice(0, 4)
      .map((s) => `<span class="skill-chip">${s}</span>`)
      .join("");

    tr.innerHTML = `
      <td>
        <span class="offer-title">${offer.title}</span>
        <span class="offer-company">${offer.company_name} · ${offer.source}</span>
      </td>
      <td>
        <strong>${offer.city_name}</strong><br />
        <span class="offer-company">${offer.region_name}</span>
      </td>
      <td>${offer.sector_name}</td>
      <td>
        <span class="${contractBadgeClass(offer.contract_type)}">${offer.contract_type}</span><br />
        <span class="offer-company">${offer.work_mode}</span>
      </td>
      <td class="mono">${salaryDisplay}</td>
      <td>${skillsChips}</td>
      <td class="mono">${offer.posted_date}</td>
    `;
    tr.addEventListener("click", () => openOfferModal(offer));
    tbody.appendChild(tr);
  });
}

async function loadPipelineRuns() {
  const res = await fetch("/api/pipeline/runs");
  const data = await res.json();

  const linksEl = document.getElementById("powerbiLinks");
  linksEl.innerHTML = (data.powerbi_tables || [])
    .map(
      (tbl) => `
      <a class="export-card" href="/api/export/powerbi/${tbl}">
        <span>${tbl}.csv</span>
        <span class="mono">Télécharger ↓</span>
      </a>`
    )
    .join("");

  const tbody = document.getElementById("pipelineRunsBody");
  tbody.innerHTML = (data.runs || [])
    .map(
      (r) => `
      <tr>
        <td class="mono">#${r.run_id}</td>
        <td class="mono">${r.finished_at}</td>
        <td class="mono">${r.raw_count}</td>
        <td class="mono">${r.clean_count}</td>
        <td class="mono">${r.duplicates_removed}</td>
        <td class="mono">${r.salaries_parsed}</td>
        <td><span class="badge badge-success">${r.status}</span></td>
      </tr>`
    )
    .join("");
}

async function refreshAll() {
  await Promise.all([loadSummary(), loadOffers(), loadPipelineRuns()]);
}

function bindEvents() {
  // Tabs
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".nav-tab").forEach((b) => {
        b.classList.remove("active");
        b.setAttribute("aria-selected", "false");
      });
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      btn.setAttribute("aria-selected", "true");
      document.getElementById(`tab-${btn.dataset.tab}`).classList.add("active");
    });
  });

  // Filters
  const selectMap = {
    filterCity: "city",
    filterSector: "sector",
    filterContract: "contract",
    filterExperience: "experience",
    filterWorkMode: "work_mode",
  };
  Object.entries(selectMap).forEach(([elId, key]) => {
    document.getElementById(elId).addEventListener("change", (e) => {
      state.filters[key] = e.target.value;
      state.page = 1;
      loadSummary();
      loadOffers();
    });
  });

  let searchTimer;
  document.getElementById("filterSearch").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.filters.search = e.target.value;
      state.page = 1;
      loadSummary();
      loadOffers();
    }, 240);
  });

  document.getElementById("resetFiltersBtn").addEventListener("click", () => {
    state.filters = {
      search: "",
      city: "all",
      sector: "all",
      contract: "all",
      experience: "all",
      work_mode: "all",
    };
    state.page = 1;
    document.getElementById("filterSearch").value = "";
    Object.keys(selectMap).forEach((id) => {
      document.getElementById(id).value = "all";
    });
    loadSummary();
    loadOffers();
  });

  // Pagination
  document.getElementById("prevPageBtn").addEventListener("click", () => {
    if (state.page > 1) {
      state.page -= 1;
      loadOffers();
    }
  });
  document.getElementById("nextPageBtn").addEventListener("click", () => {
    if (state.page < state.totalPages) {
      state.page += 1;
      loadOffers();
    }
  });

  // Pipeline Run button
  document.getElementById("runPipelineBtn").addEventListener("click", async (e) => {
    const btn = e.currentTarget;
    btn.disabled = true;
    btn.textContent = "Exécution ETL...";
    try {
      const res = await fetch("/api/pipeline/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ live: false, count: 360 }),
      });
      const data = await res.json();
      await loadFilters();
      await refreshAll();
      showToast(
        `Pipeline ETL terminé : ${data.report.clean_count} offres chargées (${data.report.duplicates_removed} doublons supprimés).`
      );
    } catch (err) {
      showToast("Erreur lors de l'exécution du pipeline ETL.");
    } finally {
      btn.disabled = false;
      btn.textContent = "Relancer ETL";
    }
  });

  // Modal close
  const modal = document.getElementById("offerModal");
  document.getElementById("closeModalBtn").addEventListener("click", () => {
    modal.hidden = true;
  });
  modal.addEventListener("click", (e) => {
    if (e.target === modal) modal.hidden = true;
  });
}

document.addEventListener("DOMContentLoaded", async () => {
  bindEvents();
  await loadFilters();
  await refreshAll();
});
