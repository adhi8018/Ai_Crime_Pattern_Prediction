const ZONE_COLORS = { Red: "#E5484D", Yellow: "#F5A524", Green: "#3DD68C" };

const map = L.map("map", { zoomControl: true }).setView([22.5, 79.5], 5);

L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: "&copy; OpenStreetMap contributors",
  maxZoom: 18,
  referrerPolicy: "strict-origin-when-cross-origin",
}).addTo(map);

let breakdownChart = null;
let trendChart = null;

function markerRadius(totalCrimes, maxCrimes) {
  const minR = 7, maxR = 22;
  if (maxCrimes === 0) return minR;
  return minR + (totalCrimes / maxCrimes) * (maxR - minR);
}

async function loadRiskMarkers() {
  const res = await fetch("/api/cities/risk/");
  const data = await res.json();
  const maxCrimes = Math.max(...data.results.map(c => c.total_crimes), 1);

  data.results.forEach(city => {
    const marker = L.circleMarker([city.latitude, city.longitude], {
      radius: markerRadius(city.total_crimes, maxCrimes),
      fillColor: ZONE_COLORS[city.zone] || "#888",
      color: ZONE_COLORS[city.zone] || "#888",
      weight: 1,
      fillOpacity: 0.65,
    }).addTo(map);

    marker.bindPopup(
      `<strong>${city.city}</strong><br>` +
      `Zone: ${city.zone}<br>` +
      `Risk score: ${city.risk_score}<br>` +
      `Total crimes: ${city.total_crimes}`
    );

    marker.on("click", () => openCityDetail(city.city, city.zone));
  });
}

async function openCityDetail(city, zone) {
  const res = await fetch(`/api/city/${encodeURIComponent(city)}/stats/`);
  if (!res.ok) return;
  const stats = await res.json();

  document.getElementById("emptyState").hidden = true;
  document.getElementById("cityDetail").hidden = false;

  document.getElementById("sideTitle").textContent = city;
  const zoneBadge = document.getElementById("sideZone");
  zoneBadge.textContent = zone;
  zoneBadge.className = "zone-badge " + zone;

  document.getElementById("statTotal").textContent = stats.total_crimes;
  document.getElementById("statRisk").textContent = stats.risk_score ?? "—";
  document.getElementById("statClosed").textContent = stats.case_closed_rate + "%";
  document.getElementById("statForecast").textContent =
    Math.round((stats.monthly_trend.length ? predictedNextMonth(stats) : 0));

  renderBreakdownChart(stats.crime_type_breakdown);
  renderTrendChart(stats.monthly_trend);
}

function predictedNextMonth(stats) {
  // The forecast is also available directly via /api/city/<city>/predict/
  // — kept here as a fallback if that endpoint isn't queried separately.
  return stats.monthly_trend.at(-1)?.count ?? 0;
}

function renderBreakdownChart(breakdown) {
  const ctx = document.getElementById("breakdownChart");
  if (breakdownChart) breakdownChart.destroy();
  breakdownChart = new Chart(ctx, {
    type: "bar",
    data: {
      labels: breakdown.map(b => b.crime_description),
      datasets: [{
        data: breakdown.map(b => b.count),
        backgroundColor: "#F5A524",
      }],
    },
    options: {
      indexAxis: "y",
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#8A97A0" }, grid: { color: "#2A343B" } },
        y: { ticks: { color: "#E8EDF0", font: { size: 10 } }, grid: { display: false } },
      },
    },
  });
}

function renderTrendChart(monthly) {
  const ctx = document.getElementById("trendChart");
  if (trendChart) trendChart.destroy();
  trendChart = new Chart(ctx, {
    type: "line",
    data: {
      labels: monthly.map(m => m.month),
      datasets: [{
        data: monthly.map(m => m.count),
        borderColor: "#3DD68C",
        backgroundColor: "rgba(61,214,140,0.15)",
        fill: true,
        tension: 0.3,
        pointRadius: 0,
      }],
    },
    options: {
      plugins: { legend: { display: false } },
      scales: {
        x: { ticks: { color: "#8A97A0", maxRotation: 0, autoSkip: true }, grid: { display: false } },
        y: { ticks: { color: "#8A97A0" }, grid: { color: "#2A343B" } },
      },
    },
  });
}

document.getElementById("recomputeBtn").addEventListener("click", async () => {
  const btn = document.getElementById("recomputeBtn");
  btn.textContent = "Recomputing...";
  const csrftoken = getCookie("csrftoken");
  await fetch("/api/recompute/", { method: "POST", headers: { "X-CSRFToken": csrftoken } });
  location.reload();
});

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return "";
}

loadRiskMarkers();
