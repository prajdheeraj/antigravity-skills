/* Waypoint — 8-Agent Trip Planner Frontend + Interactive Map & Customizer */

const FALLBACK_VEHICLE_CATALOG = [
  { id: "bmw-x3", name: "BMW X3", category: "Luxury Compact SUV", mpg: 30, tank_gallons: 17.2, min_octane: 89 },
  { id: "bmw-x5", name: "BMW X5", category: "Luxury Midsize SUV", mpg: 25, tank_gallons: 21.9, min_octane: 89 },
  { id: "toyota-rav4", name: "Toyota RAV4", category: "Compact SUV", mpg: 30, tank_gallons: 14.5, min_octane: 87 },
  { id: "toyota-rav4-hybrid", name: "Toyota RAV4 Hybrid", category: "Hybrid SUV", mpg: 40, tank_gallons: 14.5, min_octane: 87 },
  { id: "toyota-camry", name: "Toyota Camry", category: "Midsize Sedan", mpg: 34, tank_gallons: 15.8, min_octane: 87 },
  { id: "toyota-highlander", name: "Toyota Highlander", category: "3-Row SUV", mpg: 25, tank_gallons: 17.9, min_octane: 87 },
  { id: "toyota-4runner", name: "Toyota 4Runner", category: "Off-Road SUV", mpg: 19, tank_gallons: 23.0, min_octane: 87 },
  { id: "honda-crv", name: "Honda CR-V", category: "Compact SUV", mpg: 30, tank_gallons: 14.0, min_octane: 87 },
  { id: "honda-crv-hybrid", name: "Honda CR-V Hybrid", category: "Hybrid SUV", mpg: 40, tank_gallons: 14.0, min_octane: 87 },
  { id: "honda-accord", name: "Honda Accord", category: "Midsize Sedan", mpg: 33, tank_gallons: 14.8, min_octane: 87 },
  { id: "honda-pilot", name: "Honda Pilot", category: "3-Row SUV", mpg: 22, tank_gallons: 18.5, min_octane: 87 },
  { id: "subaru-outback", name: "Subaru Outback", category: "AWD Wagon / SUV", mpg: 29, tank_gallons: 18.5, min_octane: 87 },
  { id: "mazda-cx5", name: "Mazda CX-5", category: "Compact SUV", mpg: 28, tank_gallons: 15.3, min_octane: 87 },
  { id: "lexus-rx350", name: "Lexus RX 350", category: "Luxury Midsize SUV", mpg: 25, tank_gallons: 17.8, min_octane: 89 },
  { id: "audi-q5", name: "Audi Q5", category: "Luxury Compact SUV", mpg: 26, tank_gallons: 18.5, min_octane: 91 },
  { id: "mercedes-glc300", name: "Mercedes-Benz GLC 300", category: "Luxury Compact SUV", mpg: 28, tank_gallons: 17.4, min_octane: 91 },
  { id: "porsche-macan", name: "Porsche Macan", category: "Performance SUV", mpg: 22, tank_gallons: 17.2, min_octane: 91 },
  { id: "volvo-xc60", name: "Volvo XC60", category: "Luxury Compact SUV", mpg: 26, tank_gallons: 18.8, min_octane: 91 },
  { id: "jeep-grand-cherokee", name: "Jeep Grand Cherokee", category: "Midsize SUV", mpg: 23, tank_gallons: 23.0, min_octane: 87 },
  { id: "ford-explorer", name: "Ford Explorer", category: "3-Row SUV", mpg: 24, tank_gallons: 17.9, min_octane: 87 },
  { id: "chevy-tahoe", name: "Chevrolet Tahoe", category: "Full-Size SUV", mpg: 18, tank_gallons: 24.0, min_octane: 87 },
  { id: "hyundai-tucson", name: "Hyundai Tucson", category: "Compact SUV", mpg: 28, tank_gallons: 14.3, min_octane: 87 },
  { id: "kia-telluride", name: "Kia Telluride", category: "3-Row SUV", mpg: 23, tank_gallons: 18.8, min_octane: 87 },
  { id: "acura-mdx", name: "Acura MDX", category: "Luxury 3-Row SUV", mpg: 22, tank_gallons: 18.5, min_octane: 91 },
];

const state = {
  mode: "road",
  agents: [],
  vehicleCatalog: [...FALLBACK_VEHICLE_CATALOG],
  apiVersion: null,
  hasEnvApiKey: false,
  settings: {
    apiKey: "",
    model: "gemini-helium",
    forceDemo: "auto",
    vehicleName: "BMW X3",
    mpg: 30,
    tankGallons: 17.2,
    minOctane: 89,
    maxSpread: 0.20,
    cuisines: ["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"],
    dietaryOptions: ["Chicken", "Vegetarian (Veg)", "Goat Meat"],
  },
  lastPlan: null,
  customization: null,
  selections: {
    selected_hotel_name: null,
    selected_route_option_id: null,
    selected_spot_names: [],
    scenic_pace: "balanced",
  },
  activeCuisineFilter: "All",
  inspectedSpotName: null,
  liveAvailabilityCache: {},
  nearbyExplorer: {
    selectedCity: null,
    selectedTypes: ["museums", "scenic_drives", "heritage"],
    loading: false,
    error: null,
    sourceNote: null,
    discoveredSpots: [],
    checkedDiscoveredIds: [],
  },
  mapLayers: {
    route: true,
    stopovers: true,
    fuel: true,
    hotels: true,
    spots: true,
    restaurants: true,
    spokes: true,
  },
  leafletMap: null,
  leafletTileLayer: null,
  activeTileStyle: null,
  leafletLayerGroup: null,
  mapStyle: "osm", // "osm" | "carto" | "satellite" | "gmaps" | "vector"
  gmapsFocusQuery: null,
  spotMarkersByName: {},
  hotelMarkersByName: {},
  mapBuiltForPlanId: null,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function money(n) {
  const num = Number(n || 0);
  return "$" + num.toLocaleString("en-US", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
}

// Global action bridge for Leaflet popup buttons (avoids inline quote-escaping pitfalls)
window.__waypointActions = {
  selectHotelByIdx(idx) {
    const hotels = (state.lastPlan?.results?.["hotel-scout-agent"]?.hotels) || [];
    if (hotels[idx]) applyCustomization({ selected_hotel_name: hotels[idx].name });
  },
  toggleSpotByIdx(idx) {
    const spots = state.customization?.spots || [];
    if (!spots[idx]) return;
    const name = spots[idx].name;
    const cur = new Set(state.selections.selected_spot_names);
    const adding = !cur.has(name);
    if (adding) {
      cur.add(name);
      state.inspectedSpotName = name;
    } else {
      cur.delete(name);
    }
    applyCustomization({ selected_spot_names: Array.from(cur) });
  },
};

function renderBookingLinks(links = [], compact = false) {
  if (!Array.isArray(links) || !links.length) return "";
  return `
    <div class="book-links">
      ${links
        .slice(0, compact ? 3 : 5)
        .map(
          (l) => `
            <a class="book-link ${l.primary ? "primary" : ""}" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer" title="${esc(l.url)}">
              ${l.verified_official ? "✓ " : ""}${esc(l.label || l.provider)} ↗
            </a>
          `
        )
        .join("")}
    </div>
  `;
}

function renderAvailabilityCard(avail, canLiveVerify = false, liveKey = "") {
  if (!avail) return "";
  const sev = avail.severity || "good";
  const isLiveConfigured =
    state.settings.forceDemo !== "demo" &&
    (Boolean(state.settings.apiKey.trim()) || state.hasEnvApiKey);
  const cached = liveKey && state.liveAvailabilityCache[liveKey];
  const active = cached || avail;

  return `
    <div class="avail-box avail-${esc(active.severity || sev)}">
      <div class="avail-head">
        <strong>${active.item_type === "hotel" ? "🏨" : "🎟"} ${esc(active.status)}</strong>
        <span class="xs">${esc(active.date_label || "")}${active.scheduled_day ? ` · Day ${esc(active.scheduled_day)}` : ""}</span>
      </div>
      ${active.hours ? `<div class="xs"><strong>Hours:</strong> ${esc(active.hours)}</div>` : ""}
      <div class="xs" style="margin-top:3px;">${esc(active.advisory)}</div>
      ${active.alternate_open_day ? `<div class="xs" style="margin-top:3px;"><strong>Open Day Alternative:</strong> ${esc(active.alternate_open_day)}</div>` : ""}
      ${renderBookingLinks(active.booking_links)}
      ${canLiveVerify && isLiveConfigured && !active.live_checked ? `
        <button class="btn btn-ghost btn-sm" style="margin-top:7px;" type="button" data-live-avail="${esc(liveKey)}">
          🔍 Verify Live Availability via Gemini Search
        </button>
      ` : ""}
      ${active.live_checked ? `<div class="xs" style="margin-top:5px;">✓ Verified live via Gemini Google Search</div>` : ""}
    </div>
  `;
}

async function runLiveAvailabilityCheck(itemType, itemObj, liveKey) {
  if (!state.lastPlan) return;
  const req = state.lastPlan.request;
  const payload =
    itemType === "hotel"
      ? {
          item_type: "hotel",
          hotel: itemObj,
          destination: req.destination,
          start_date: req.start_date,
          nights: Math.max(1, (req.days || 4) - 1),
          travelers: req.travelers || 2,
          rooms: req.rooms || 1,
          use_live: true,
          api_key: state.settings.apiKey || undefined,
          model: state.settings.model,
        }
      : {
          item_type: "attraction",
          spot: itemObj,
          destination: req.destination,
          target_date: itemObj.target_date || req.start_date,
          scheduled_day: itemObj.scheduled_day,
          trip_start_date: req.start_date,
          trip_days: req.days || 4,
          use_live: true,
          api_key: state.settings.apiKey || undefined,
          model: state.settings.model,
        };

  try {
    const resp = await fetch("/api/availability", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (resp.ok) {
      state.liveAvailabilityCache[liveKey] = await resp.json();
      renderAllTabs(false);
    }
  } catch (err) {
    console.error("Live availability check failed:", err);
  }
}

async function init() {
  populateVehicleDropdown(state.vehicleCatalog);
  try {
    const resp = await fetch("/api/health");
    const info = await resp.json();
    state.agents = info.agents || [];
    state.apiVersion = info.api_version || null;
    if (Array.isArray(info.vehicle_catalog) && info.vehicle_catalog.length) {
      state.vehicleCatalog = info.vehicle_catalog;
    }
    state.hasEnvApiKey = Boolean(info.has_env_api_key);
    if (info.default_model) {
      state.settings.model = info.default_model;
      $("#modelSelect").value = info.default_model;
    }
    populateVehicleDropdown(state.vehicleCatalog);
    renderAgentCards();
    updateRuntimeBadge();
    if (state.apiVersion !== "2.3" && $("#tankLookupStatus")) {
      $("#tankLookupStatus").innerHTML =
        `<strong style="color:var(--amber);">Heads-up:</strong> Your local server is running an older session. Press <code>Ctrl+C</code> in your terminal and re-run <code>python3 app.py</code> to activate Nearby-City Spots, Send-to-Phone Maps Links &amp; Web Tank Lookup.`;
    }
  } catch (err) {
    $("#pipelineMeta").textContent = "Could not connect to local backend: " + err.message;
  }
  bindEvents();
  syncVehicleAndDiningUI();
}

function populateVehicleDropdown(catalog = []) {
  const sel = $("#vehicleSelect");
  if (!sel || !catalog.length) return;
  const opts = catalog
    .map(
      (v) =>
        `<option value="${esc(v.name)}" ${v.name === state.settings.vehicleName ? "selected" : ""}>${esc(v.name)} · ${esc(v.mpg)} MPG · ${esc(v.tank_gallons)} gal</option>`
    )
    .join("");
  sel.innerHTML =
    opts + `<option value="__custom__">✏️ Custom Vehicle (Enter Any Model)...</option>`;
}

function getEffectiveCuisines() {
  const fromChips = $$("#cuisineChipRow .pref-chip.active").map((b) => b.dataset.cuisine);
  const extra = ($("#customCuisinesInput")?.value || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const merged = [];
  for (const item of [...fromChips, ...extra]) {
    if (!merged.some((x) => x.toLowerCase() === item.toLowerCase())) merged.push(item);
  }
  return merged.length ? merged : ["Mexican", "Mediterranean"];
}

function getEffectiveDietary() {
  const fromChips = $$("#dietaryChipRow .pref-chip.active").map((b) => b.dataset.dietary);
  const extra = ($("#customDietaryInput")?.value || "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  const merged = [];
  for (const item of [...fromChips, ...extra]) {
    if (!merged.some((x) => x.toLowerCase() === item.toLowerCase())) merged.push(item);
  }
  return merged.length ? merged : ["Chicken", "Vegetarian (Veg)", "Goat Meat"];
}

function syncVehicleAndDiningUI() {
  const vName = state.settings.vehicleName || "BMW X3";
  const mpg = Number(state.settings.mpg || 30);
  const tank = Number(state.settings.tankGallons || 17.2);
  const oct = Number(state.settings.minOctane || 89);
  const fullRange = Math.round(mpg * tank);
  const safeRefuel = Math.round(Math.max(160, fullRange * 0.74));

  if ($("#vehicleLabel")) $("#vehicleLabel").textContent = vName;
  if ($("#mpgLabel")) $("#mpgLabel").textContent = mpg;
  if ($("#tankLabel")) $("#tankLabel").textContent = tank.toFixed(1);
  if ($("#octaneLabel")) $("#octaneLabel").textContent = oct;
  if ($("#tankRangePill")) {
    $("#tankRangePill").textContent = `~${fullRange} mi tank · refuel ~${safeRefuel} mi`;
  }

  // Keep Settings Modal synced with Main Form
  if ($("#modalVehicleNameInput")) $("#modalVehicleNameInput").value = vName;
  if ($("#mpgInput")) $("#mpgInput").value = mpg;
  if ($("#modalTankInput")) $("#modalTankInput").value = tank;
  if ($("#minOctaneSelect")) $("#minOctaneSelect").value = String(oct);

  // Refresh dynamic policy pills
  const cuisines = getEffectiveCuisines();
  const dietary = getEffectiveDietary();
  state.settings.cuisines = cuisines;
  state.settings.dietaryOptions = dietary;
  if ($("#policyPills")) {
    $("#policyPills").innerHTML = `
      <span class="mini-pill">🚗 ${esc(vName)} (${esc(mpg)} MPG · ${esc(tank.toFixed(1))} gal · Min ${esc(oct)} Oct)</span>
      <span class="mini-pill">Fuel: Shell → Costco → Walmart → Sam's → Mobil → Exxon (&gt;$${state.settings.maxSpread.toFixed(2)} Override)</span>
      <span class="mini-pill">🍽 ${esc(cuisines.slice(0, 4).join(" · "))} (${esc(dietary.slice(0, 4).join(" / "))})</span>
      <span class="mini-pill">Hotels: 3★+ · Heated Pool · Free Parking &amp; Wi-Fi · Day Availability</span>
    `;
  }
}

async function lookupTankCapacityFromWeb(vehicleName, updateMpgAndOctane = false) {
  const statusEl = $("#tankLookupStatus");
  const target = (vehicleName || state.settings.vehicleName || "BMW X3").trim();
  if (!target) return;
  if (statusEl) {
    statusEl.innerHTML = `🌐 Looking up tank capacity &amp; specs on the web for <strong>${esc(target)}</strong>...`;
  }
  const btn = $("#fetchTankBtn");
  if (btn) btn.disabled = true;
  try {
    const resp = await fetch("/api/vehicle/specs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        vehicle_name: target,
        use_live: true,
        api_key: state.settings.apiKey || undefined,
        model: state.settings.model,
      }),
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const specs = await resp.json();
    state.settings.vehicleName = specs.vehicle_name || target;
    if (specs.tank_gallons) {
      state.settings.tankGallons = Number(specs.tank_gallons);
      if ($("#tankGallonsInput")) $("#tankGallonsInput").value = state.settings.tankGallons;
    }
    if (updateMpgAndOctane) {
      if (specs.typical_mpg) {
        state.settings.mpg = Number(specs.typical_mpg);
        if ($("#mainMpgInput")) $("#mainMpgInput").value = state.settings.mpg;
      }
      if (specs.recommended_min_octane) {
        state.settings.minOctane = Number(specs.recommended_min_octane);
        if ($("#mainOctaneSelect")) $("#mainOctaneSelect").value = String(state.settings.minOctane);
      }
    }
    syncVehicleAndDiningUI();
    if (statusEl) {
      const verifyHtml = (specs.verify_links || [])
        .map((l) => `<a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.label)} ↗</a>`)
        .join(" · ");
      statusEl.innerHTML = `
        <strong>${specs.web_fetched ? "✓ Web Verified" : "✓ Catalog Match"} (${esc(specs.source)}):</strong>
        ${esc(specs.tank_gallons)} gal tank · ~${esc(specs.full_tank_range_miles)} mi range. ${esc(specs.note)}
        ${verifyHtml ? ` · ${verifyHtml}` : ""}
      `;
    }
  } catch (err) {
    const localMatch = state.vehicleCatalog.find(
      (v) => v.name.toLowerCase() === target.toLowerCase() || target.toLowerCase().includes(v.name.toLowerCase())
    );
    if (localMatch) {
      state.settings.tankGallons = Number(localMatch.tank_gallons);
      if ($("#tankGallonsInput")) $("#tankGallonsInput").value = state.settings.tankGallons;
      if (updateMpgAndOctane) {
        state.settings.mpg = Number(localMatch.mpg);
        state.settings.minOctane = Number(localMatch.min_octane);
        if ($("#mainMpgInput")) $("#mainMpgInput").value = state.settings.mpg;
        if ($("#mainOctaneSelect")) $("#mainOctaneSelect").value = String(state.settings.minOctane);
      }
      syncVehicleAndDiningUI();
    }
    if (statusEl) {
      const is404 = String(err.message || "").includes("404");
      const googleUrl = "https://www.google.com/search?q=" + encodeURIComponent(`${target} fuel tank capacity gallons`);
      const epaUrl = "https://www.fueleconomy.gov/feg/findacar.shtml";
      statusEl.innerHTML = is404
        ? `<strong>${localMatch ? `✓ Built-in Spec (${esc(localMatch.tank_gallons)} gal)` : "Restart Needed for Live Web Lookup"}:</strong> Restart <code>python3 app.py</code> in your terminal to enable <code>/api/vehicle/specs</code>, or check <a href="${esc(epaUrl)}" target="_blank" rel="noopener">EPA FuelEconomy.gov ↗</a> · <a href="${esc(googleUrl)}" target="_blank" rel="noopener">Google Specs ↗</a>.`
        : `Could not reach web specs (${esc(err.message)}). ${localMatch ? `Using verified ${esc(localMatch.tank_gallons)} gal spec — ` : ""}you can edit Tank (gal) &amp; MPG manually or check <a href="${esc(googleUrl)}" target="_blank" rel="noopener">Google Specs ↗</a>.`;
    }
  } finally {
    if (btn) btn.disabled = false;
  }
}

function updateRuntimeBadge() {
  const badge = $("#runtimeBadge");
  const isLive =
    state.settings.forceDemo !== "demo" &&
    (Boolean(state.settings.apiKey.trim()) || state.hasEnvApiKey);
  if (isLive) {
    badge.className = "status-pill status-live";
    badge.textContent = `Live Gemini (${state.settings.model})`;
  } else {
    badge.className = "status-pill status-demo";
    badge.textContent = "Interactive Demo Mode";
  }
  syncVehicleAndDiningUI();
}

function renderAgentCards(statusMap = {}) {
  const grid = $("#agentGrid");
  grid.innerHTML = state.agents
    .map((a) => {
      const st = statusMap[a.agent_id] || { state: "idle", label: "Idle" };
      return `
        <div class="agent-card ${esc(st.state)}" id="card-${esc(a.agent_id)}">
          <div class="agent-top">
            <span class="wave-tag">${esc(a.wave)}</span>
            <span class="agent-state">${esc(st.label)}</span>
          </div>
          <div class="agent-name">${esc(a.display_name)}</div>
          <div class="agent-desc">${esc(a.role_summary)}</div>
        </div>
      `;
    })
    .join("");
}

function setAgentCardState(agentId, cls, label) {
  const el = document.getElementById("card-" + agentId);
  if (!el) return;
  el.className = `agent-card ${cls}`;
  const stateEl = el.querySelector(".agent-state");
  if (stateEl) stateEl.textContent = label;
}

function bindEvents() {
  $$(".mode-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      $$(".mode-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.mode = btn.dataset.mode;
    });
  });

  $$(".chip-btn[data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      if (btn.dataset.preset === "road") {
        state.mode = "road";
        $("#originInput").value = "Dallas, TX";
        $("#destinationInput").value = "Santa Fe, NM";
        $("#daysInput").value = 4;
        $("#travelersInput").value = 2;
      } else {
        state.mode = "flight";
        $("#originInput").value = "Austin, TX";
        $("#destinationInput").value = "Seattle, WA";
        $("#daysInput").value = 4;
        $("#travelersInput").value = 2;
      }
      $$(".mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.mode === state.mode));
    });
  });

  $$(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      $$(".tab-btn").forEach((b) => b.classList.remove("active"));
      $$(".tab-panel").forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      $("#tab-" + btn.dataset.tab).classList.add("active");
      if (btn.dataset.tab === "map" && state.leafletMap) {
        setTimeout(() => state.leafletMap.invalidateSize(), 60);
      }
    });
  });

  $("#openSettingsBtn").addEventListener("click", () => $("#settingsModal").classList.remove("hidden"));
  $("#closeSettingsBtn").addEventListener("click", () => $("#settingsModal").classList.add("hidden"));
  $("#saveSettingsBtn").addEventListener("click", () => {
    state.settings.apiKey = $("#apiKeyInput").value.trim();
    state.settings.model = $("#modelSelect").value;
    state.settings.forceDemo = $("#forceDemoSelect").value;
    const modalVeh = ($("#modalVehicleNameInput")?.value || "").trim();
    if (modalVeh) state.settings.vehicleName = modalVeh;
    state.settings.mpg = parseFloat($("#mpgInput").value) || 30;
    state.settings.tankGallons = parseFloat($("#modalTankInput")?.value) || 17.2;
    state.settings.minOctane = parseInt($("#minOctaneSelect").value, 10) || 89;
    state.settings.maxSpread = parseFloat($("#maxSpreadInput").value) || 0.20;

    // Reflect modal changes back into Main Form
    if ($("#mainMpgInput")) $("#mainMpgInput").value = state.settings.mpg;
    if ($("#tankGallonsInput")) $("#tankGallonsInput").value = state.settings.tankGallons;
    if ($("#mainOctaneSelect")) $("#mainOctaneSelect").value = String(state.settings.minOctane);
    const vSel = $("#vehicleSelect");
    if (vSel) {
      const hasOpt = Array.from(vSel.options).some((o) => o.value === state.settings.vehicleName);
      if (hasOpt) {
        vSel.value = state.settings.vehicleName;
        $("#customVehicleWrap")?.classList.add("hidden");
      } else {
        vSel.value = "__custom__";
        $("#customVehicleWrap")?.classList.remove("hidden");
        if ($("#customVehicleInput")) $("#customVehicleInput").value = state.settings.vehicleName;
      }
    }
    updateRuntimeBadge();
    $("#settingsModal").classList.add("hidden");
  });

  // Main form Vehicle Dropdown -> instant MPG/tank/octane prefill + optional web verification
  $("#vehicleSelect")?.addEventListener("change", (e) => {
    const val = e.target.value;
    if (val === "__custom__") {
      $("#customVehicleWrap")?.classList.remove("hidden");
      $("#customVehicleInput")?.focus();
      const typed = ($("#customVehicleInput")?.value || "").trim();
      if (typed) state.settings.vehicleName = typed;
      syncVehicleAndDiningUI();
      return;
    }
    $("#customVehicleWrap")?.classList.add("hidden");
    state.settings.vehicleName = val;
    const match = state.vehicleCatalog.find((v) => v.name === val);
    if (match) {
      state.settings.mpg = Number(match.mpg);
      state.settings.tankGallons = Number(match.tank_gallons);
      state.settings.minOctane = Number(match.min_octane);
      if ($("#mainMpgInput")) $("#mainMpgInput").value = state.settings.mpg;
      if ($("#tankGallonsInput")) $("#tankGallonsInput").value = state.settings.tankGallons;
      if ($("#mainOctaneSelect")) $("#mainOctaneSelect").value = String(state.settings.minOctane);
    }
    syncVehicleAndDiningUI();
    lookupTankCapacityFromWeb(val, false);
  });

  $("#customVehicleInput")?.addEventListener("input", (e) => {
    const v = e.target.value.trim();
    state.settings.vehicleName = v || "Custom Vehicle";
    syncVehicleAndDiningUI();
  });

  $("#mainMpgInput")?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    if (val >= 5 && val <= 150) {
      state.settings.mpg = val;
      syncVehicleAndDiningUI();
    }
  });

  $("#tankGallonsInput")?.addEventListener("input", (e) => {
    const val = parseFloat(e.target.value);
    if (val >= 5 && val <= 60) {
      state.settings.tankGallons = val;
      syncVehicleAndDiningUI();
    }
  });

  $("#mainOctaneSelect")?.addEventListener("change", (e) => {
    state.settings.minOctane = parseInt(e.target.value, 10) || 89;
    syncVehicleAndDiningUI();
  });

  $("#fetchTankBtn")?.addEventListener("click", () => {
    const vSel = $("#vehicleSelect")?.value;
    const target =
      vSel === "__custom__"
        ? ($("#customVehicleInput")?.value || "").trim() || state.settings.vehicleName
        : vSel || state.settings.vehicleName;
    lookupTankCapacityFromWeb(target, false);
  });

  $("#lookupCustomVehicleBtn")?.addEventListener("click", () => {
    const target = ($("#customVehicleInput")?.value || "").trim();
    if (!target) {
      $("#customVehicleInput")?.focus();
      return;
    }
    state.settings.vehicleName = target;
    lookupTankCapacityFromWeb(target, true);
  });

  // Main form Cuisine & Dietary toggle chips
  $$("#cuisineChipRow .pref-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.classList.toggle("active");
      syncVehicleAndDiningUI();
    });
  });
  $$("#dietaryChipRow .pref-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      btn.classList.toggle("active");
      syncVehicleAndDiningUI();
    });
  });
  $("#customCuisinesInput")?.addEventListener("input", syncVehicleAndDiningUI);
  $("#customDietaryInput")?.addEventListener("input", syncVehicleAndDiningUI);

  $("#resetPrefsBtn")?.addEventListener("click", () => {
    const defCuisines = new Set(["Mexican", "Mediterranean", "Indian / Asian", "African / Caribbean"]);
    const defDiet = new Set(["Chicken", "Vegetarian (Veg)", "Goat Meat"]);
    $$("#cuisineChipRow .pref-chip").forEach((b) => b.classList.toggle("active", defCuisines.has(b.dataset.cuisine)));
    $$("#dietaryChipRow .pref-chip").forEach((b) => b.classList.toggle("active", defDiet.has(b.dataset.dietary)));
    if ($("#customCuisinesInput")) $("#customCuisinesInput").value = "";
    if ($("#customDietaryInput")) $("#customDietaryInput").value = "";
    syncVehicleAndDiningUI();
  });

  $("#tripForm").addEventListener("submit", (e) => {
    e.preventDefault();
    runTripPlanStream();
  });
}

async function runTripPlanStream() {
  const btn = $("#planBtn");
  btn.disabled = true;
  btn.textContent = "Running 8 Specialist Agents...";
  renderAgentCards();
  $("#pipelineMeta").textContent = "Dispatching Wave 1 — Route & Stopover Strategist...";

  const vSel = $("#vehicleSelect")?.value;
  const activeVehicleName =
    vSel === "__custom__"
      ? ($("#customVehicleInput")?.value || "").trim() || state.settings.vehicleName || "Custom Vehicle"
      : vSel || state.settings.vehicleName || "BMW X3";
  state.settings.vehicleName = activeVehicleName;
  state.settings.mpg = parseFloat($("#mainMpgInput")?.value) || state.settings.mpg || 30;
  state.settings.tankGallons = parseFloat($("#tankGallonsInput")?.value) || state.settings.tankGallons || 17.2;
  state.settings.minOctane = parseInt($("#mainOctaneSelect")?.value, 10) || state.settings.minOctane || 89;

  const payload = {
    mode: state.mode,
    origin: $("#originInput").value.trim(),
    destination: $("#destinationInput").value.trim(),
    start_date: $("#dateInput").value,
    days: parseInt($("#daysInput").value, 10) || 4,
    travelers: parseInt($("#travelersInput").value, 10) || 2,
    rooms: parseInt($("#roomsInput").value, 10) || 1,
    vehicle_name: state.settings.vehicleName,
    mpg: state.settings.mpg,
    tank_gallons: state.settings.tankGallons,
    min_octane: state.settings.minOctane,
    max_spread: state.settings.maxSpread,
    cuisines: getEffectiveCuisines(),
    dietary_options: getEffectiveDietary(),
    api_key: state.settings.apiKey || undefined,
    model: state.settings.model,
    force_demo: state.settings.forceDemo === "demo",
  };

  try {
    const resp = await fetch("/api/plan/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) throw new Error(`Server returned ${resp.status}`);

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split("\n\n");
      buffer = blocks.pop() || "";

      for (const block of blocks) {
        let evName = "message";
        let dataStr = "";
        for (const line of block.split("\n")) {
          if (line.startsWith("event:")) evName = line.slice(6).trim();
          else if (line.startsWith("data:")) dataStr += line.slice(5).trim();
        }
        if (!dataStr) continue;
        handleStreamEvent(evName, JSON.parse(dataStr));
      }
    }
  } catch (err) {
    $("#pipelineMeta").textContent = "Error executing multi-agent pipeline: " + err.message;
  } finally {
    btn.disabled = false;
    btn.textContent = "Run All 8 Agents";
  }
}

function handleStreamEvent(eventName, data) {
  if (eventName === "wave_start") {
    $("#pipelineMeta").textContent = `Running ${data.wave}...`;
  } else if (eventName === "agent_start") {
    setAgentCardState(data.agent_id, "running", "Working...");
  } else if (eventName === "agent_complete") {
    setAgentCardState(data.agent_id, "completed", `Done · ${data.duration_ms}ms`);
  } else if (eventName === "agent_error") {
    setAgentCardState(data.agent_id, "error", "Error");
    $("#pipelineMeta").textContent = `${data.display_name} error: ${data.error}`;
  } else if (eventName === "plan_complete") {
    state.lastPlan = data;
    state.customization = data.customization || null;
    state.liveAvailabilityCache = {};
    state.activeCuisineFilter = "All";
    state.nearbyExplorer = {
      selectedCity: null,
      selectedTypes: ["museums", "scenic_drives", "heritage"],
      loading: false,
      error: null,
      sourceNote: null,
      discoveredSpots: [],
      checkedDiscoveredIds: [],
    };
    if (state.customization?.selections) {
      state.selections = { ...state.customization.selections };
      const firstSelSpot = (state.customization.spots || []).find((s) => s.selected);
      state.inspectedSpotName = firstSelSpot ? firstSelSpot.name : null;
    }
    // Reset map instance so fresh trip cleanly fits its new geographic bounds
    if (state.leafletMap) {
      state.leafletMap.remove();
      state.leafletMap = null;
      state.leafletTileLayer = null;
      state.activeTileStyle = null;
      state.leafletLayerGroup = null;
    }
    state.gmapsFocusQuery = null;
    state.mapBuiltForPlanId = Date.now();
    $("#pipelineMeta").textContent = `Completed all 8 agents in ${(data.total_duration_ms / 1000).toFixed(2)}s (${data.runtime_mode}). Customize hotel, scenic route & spots below!`;
    $("#resultsSection").classList.remove("hidden");
    renderAllTabs(true);
  } else if (eventName === "fatal_error") {
    $("#pipelineMeta").textContent = "Pipeline error: " + data.error;
  }
}

async function applyCustomization(patch = {}, fitMode = null) {
  if (!state.lastPlan) return;
  const nextSel = {
    ...state.selections,
    ...patch,
  };
  try {
    const resp = await fetch("/api/customize", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        plan: state.lastPlan,
        selected_hotel_name: nextSel.selected_hotel_name,
        selected_route_option_id: nextSel.selected_route_option_id,
        selected_spot_names: nextSel.selected_spot_names,
        scenic_pace: nextSel.scenic_pace,
      }),
    });
    if (!resp.ok) throw new Error(`Customize returned ${resp.status}`);
    const customized = await resp.json();
    state.customization = customized;
    state.selections = { ...customized.selections };
    renderAllTabs(false, fitMode);
  } catch (err) {
    console.error("Customization failed:", err);
  }
}

function findRating(list, name) {
  if (!Array.isArray(list)) return null;
  const low = String(name || "").toLowerCase();
  return list.find((x) => String(x.name || "").toLowerCase() === low)
    || list.find((x) => low.includes(String(x.name || "").toLowerCase().slice(0, 14)));
}

function renderAllTabs(isFreshPlan = false, fitMode = null) {
  const plan = state.lastPlan;
  const cust = state.customization;
  if (!plan || !cust) return;

  const vName = cust.preferences?.vehicle_name || plan.request.vehicle_name || "BMW X3";
  const prefCuisines = cust.preferences?.cuisines || plan.request.cuisines || ["Mexican", "Mediterranean"];
  if ($("#fuelTabBtn")) $("#fuelTabBtn").textContent = `${vName} Fuel Plan`;
  if ($("#diningTabBtn")) {
    const shortC = prefCuisines.slice(0, 2).join(" / ");
    $("#diningTabBtn").textContent = `Dining (${shortC}${prefCuisines.length > 2 ? "+" : ""})`;
  }

  renderCustomSummaryStrip(plan, cust);
  renderMapAndCustomizer(plan, cust, isFreshPlan, fitMode);
  renderOverview(plan, cust);
  renderRouteWeather(plan, cust);
  renderFuel(plan, cust);
  renderHotels(plan, cust);
  renderDining(plan, cust);
  renderItinerary(plan, cust);
  renderBudgetAndTools(plan, cust);
}

function renderCustomSummaryStrip(plan, cust) {
  const sel = cust.selections;
  const bud = cust.budget;
  const dur = cust.duration_recommendation;
  const delta = cust.cost_delta_vs_baseline || 0;
  const deltaCls = delta < -0.5 ? "save" : delta > 0.5 ? "add" : "";
  const deltaTxt =
    Math.abs(delta) < 1
      ? "Baseline Estimate"
      : delta < 0
        ? `Saves ${money(Math.abs(delta))} vs. baseline`
        : `+${money(delta)} vs. baseline`;

  $("#customSummaryStrip").innerHTML = `
    <div class="custom-strip-items">
      <div class="strip-item">
        <span class="strip-label">Selected Base Hotel</span>
        <span class="strip-val">🏨 ${esc(sel.selected_hotel_name || "Default")}</span>
      </div>
      <div class="strip-item">
        <span class="strip-label">Route / Scenic Option</span>
        <span class="strip-val">🛣 ${esc(sel.selected_route_option_name)} (${esc(cust.active_route_option?.one_way_miles || 0)} mi)</span>
      </div>
      <div class="strip-item">
        <span class="strip-label">Selected Spots</span>
        <span class="strip-val">⭐ ${esc(sel.selected_spot_count)} / ${esc(sel.total_spot_count)} spots · Pace: ${esc(sel.scenic_pace.replace("_", " "))}</span>
      </div>
      <div class="strip-item">
        <span class="strip-label">Customized Total · Optimal Stay</span>
        <span class="strip-val">${money(bud.total_expected)} (${money(bud.per_person_expected)}/pax) · ${esc(dur.recommended_days)}d optimal</span>
      </div>
    </div>
    <span class="strip-delta ${deltaCls}">${esc(deltaTxt)}</span>
  `;
}

// ---------------------------------------------------------------------------
// Interactive Map & Customizer Tab
// ---------------------------------------------------------------------------

function buildGoogleMapsPlaceUrl(label, lat, lng, destination = "", address = "") {
  const cleanLabel = String(label || "").replace(/\s*\([^)]*(?:stopover|detour|lunch|formerly)[^)]*\)\s*/gi, " ").trim();
  if (address) {
    const q = cleanLabel && !address.toLowerCase().includes(cleanLabel.toLowerCase())
      ? `${cleanLabel}, ${address}`
      : address;
    return "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(q);
  }
  if (cleanLabel && destination) {
    return "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(`${cleanLabel}, ${destination}`);
  }
  if (lat != null && lng != null) {
    return "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(`${lat},${lng}`);
  }
  return "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(cleanLabel || destination || "");
}

function buildGoogleMapsDirectionsUrl(plan, cust) {
  const req = plan.request || {};
  const origin = req.origin || "";
  const dest = req.destination || "";
  const selHotel = cust.selected_hotel;
  const destTarget = selHotel?.address
    ? `${selHotel.name}, ${selHotel.address}`
    : selHotel?.name
      ? `${selHotel.name}, ${dest}`
      : dest;

  if (req.mode === "road") {
    // Clean highway corridor: Origin -> en-route stopovers -> Selected Hotel (no duplicate hotel or local zigzag!)
    const routeStops = (plan.results?.["route-stopover-agent"]?.stopovers || [])
      .filter((s) => s.city && s.city.toLowerCase() !== dest.toLowerCase())
      .map((s) => s.city)
      .slice(0, 4);
    const enRouteSpots = (cust.spots || [])
      .filter((s) => s.selected && s.is_en_route)
      .map((s) => (s.address ? `${s.name.split("(")[0].trim()}, ${s.address}` : s.city || s.name))
      .slice(0, 2);
    const waypoints = [...routeStops, ...enRouteSpots].slice(0, 5);
    const params = new URLSearchParams({
      api: "1",
      origin,
      destination: destTarget,
      travelmode: "driving",
    });
    if (waypoints.length) params.set("waypoints", waypoints.join("|"));
    return "https://www.google.com/maps/dir/?" + params.toString();
  }

  return buildGoogleMapsLocalLoopUrl(plan, cust);
}

function buildGoogleMapsLocalLoopUrl(plan, cust) {
  const dest = plan.request?.destination || "";
  const selHotel = cust.selected_hotel;
  const startPt = selHotel?.address
    ? `${selHotel.name}, ${selHotel.address}`
    : selHotel?.name
      ? `${selHotel.name}, ${dest}`
      : dest;
  const localSpots = (cust.spots || [])
    .filter((s) => s.selected && !s.is_en_route)
    .slice(0, 7)
    .map((s) => {
      const clean = String(s.name || "").replace(/\s*\([^)]*\)\s*/g, " ").trim();
      return s.address ? `${clean}, ${s.address}` : `${clean}, ${s.city || dest}`;
    });
  const params = new URLSearchParams({
    api: "1",
    origin: startPt,
    destination: localSpots.length ? localSpots[localSpots.length - 1] : startPt,
    travelmode: "driving",
  });
  if (localSpots.length > 1) params.set("waypoints", localSpots.slice(0, -1).join("|"));
  return "https://www.google.com/maps/dir/?" + params.toString();
}

function copyTextWithFeedback(text, btnEl, defaultLabel) {
  const onDone = () => {
    if (!btnEl) return;
    btnEl.classList.add("btn-copy-ok");
    btnEl.textContent = "✓ Copied!";
    setTimeout(() => {
      btnEl.classList.remove("btn-copy-ok");
      btnEl.textContent = defaultLabel;
    }, 1800);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(onDone).catch(() => {
      fallbackCopyText(text);
      onDone();
    });
  } else {
    fallbackCopyText(text);
    onDone();
  }
}

function fallbackCopyText(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand("copy"); } catch (_) {}
  document.body.removeChild(ta);
}

function buildFallbackNavigationLinks(plan, cust) {
  const req = plan.request || {};
  const origin = req.origin || "Origin";
  const dest = req.destination || "Destination";
  const selHotel = cust.selected_hotel;
  const hotelName = selHotel?.name || dest;
  const outboundUrl = buildGoogleMapsDirectionsUrl(plan, cust);
  const localUrl = buildGoogleMapsLocalLoopUrl(plan, cust);
  const returnUrl =
    "https://www.google.com/maps/dir/?" +
    new URLSearchParams({
      api: "1",
      origin: selHotel?.address ? `${hotelName}, ${selHotel.address}` : `${hotelName}, ${dest}`,
      destination: origin,
      travelmode: "driving",
    }).toString();

  const outbound = {
    leg_id: "outbound",
    day: 1,
    date_label: req.start_date || "Day 1",
    leg_type: "outbound",
    title: `Outbound: ${origin} → ${hotelName}`,
    subtitle: "Source to Destination",
    stops: [origin, hotelName],
    google_maps_url: outboundUrl,
    share_text: `Day 1 Outbound: ${origin} → ${hotelName}\n${outboundUrl}`,
  };
  const day2 = {
    leg_id: "day-2",
    day: 2,
    date_label: "Explore Days",
    leg_type: "day_itinerary",
    title: `Destination Spots Loop from ${hotelName}`,
    subtitle: "Selected spots route",
    stops: [hotelName, dest, hotelName],
    google_maps_url: localUrl,
    share_text: `Destination Loop from ${hotelName}\n${localUrl}`,
  };
  const ret = {
    leg_id: "return",
    day: req.days || 4,
    date_label: `Day ${req.days || 4}`,
    leg_type: "return",
    title: `Return Trip: ${hotelName} → ${origin}`,
    subtitle: "Destination back to Source",
    stops: [hotelName, origin],
    google_maps_url: returnUrl,
    share_text: `Return Trip: ${hotelName} → ${origin}\n${returnUrl}`,
  };
  return {
    outbound,
    daily_itineraries: [day2],
    return_trip: ret,
    all_legs: [outbound, day2, ret],
    combined_phone_pack_text: [outbound.share_text, day2.share_text, ret.share_text].join("\n\n"),
  };
}

function renderPhoneNavigationPanel(plan, cust) {
  const host = document.getElementById("phoneNavLinksPanel");
  if (!host) return;
  const nav = cust.navigation_links || buildFallbackNavigationLinks(plan, cust);
  const allLegs = nav.all_legs || [];
  const outbound = nav.outbound;
  const daily = nav.daily_itineraries || [];
  const ret = nav.return_trip;
  const packText = nav.combined_phone_pack_text || allLegs.map((l) => l.share_text).join("\n\n");
  const canWebShare = typeof navigator !== "undefined" && typeof navigator.share === "function";

  const renderLegCard = (leg, cls, badgeText, badgeCls) => {
    if (!leg) return "";
    const smsHref = "sms:?&body=" + encodeURIComponent(leg.share_text || leg.google_maps_url);
    const mailHref =
      "mailto:?subject=" +
      encodeURIComponent(`Google Maps Route — ${leg.title}`) +
      "&body=" +
      encodeURIComponent(leg.share_text || leg.google_maps_url);
    return `
      <div class="phone-leg-card ${cls}">
        <div class="phone-leg-top">
          <div>
            <span class="badge ${badgeCls}">${esc(badgeText)}</span>
            ${leg.nearby_city ? `<span class="badge badge-purple">🏙 Nearby City: ${esc(leg.nearby_city)}</span>` : ""}
            <span class="xs muted">${esc(leg.date_label || "")}</span>
            <div class="phone-leg-title">${esc(leg.title)}</div>
            <div class="xs muted">${esc(leg.subtitle || "")}</div>
          </div>
        </div>
        <div class="phone-leg-stops">
          <strong>Route Stops:</strong> ${(leg.stops || []).map(esc).join(" → ")}
        </div>
        <div class="phone-leg-btns">
          <a class="book-link primary" href="${esc(leg.google_maps_url)}" target="_blank" rel="noopener noreferrer">
            📍 Open in Google Maps ↗
          </a>
          <button type="button" class="btn btn-ghost btn-sm" data-copy-leg-url="${esc(leg.leg_id)}">
            📋 Copy Link
          </button>
          <a class="book-link" href="${esc(smsHref)}">💬 Text to Phone</a>
          <a class="book-link" href="${esc(mailHref)}">✉️ Email</a>
          ${canWebShare ? `<button type="button" class="btn btn-ghost btn-sm" data-share-leg="${esc(leg.leg_id)}">📤 Share</button>` : ""}
        </div>
      </div>
    `;
  };

  const mailAllHref =
    "mailto:?subject=" +
    encodeURIComponent(`Trip Google Maps Links: ${plan.request?.origin} ↔ ${plan.request?.destination}`) +
    "&body=" +
    encodeURIComponent(packText);
  const smsAllHref = "sms:?&body=" + encodeURIComponent(packText);

  host.innerHTML = `
    <div class="phone-nav-card">
      <div class="phone-nav-head">
        <div>
          <h3>📱 Send Google Maps Links to Your Phone</h3>
          <p class="xs muted" style="margin-top:2px;">
            Separate ready-to-navigate links for <strong>Source → Destination</strong>, <strong>each stay day's itinerary</strong>, and your <strong>Return Trip</strong> — updated live with your hotel, scenic route &amp; nearby-city spots.
          </p>
        </div>
        <div class="phone-nav-actions">
          <button type="button" class="btn btn-primary btn-sm" id="copyAllPhoneLinksBtn">📋 Copy All Trip Links</button>
          <a class="book-link" href="${esc(smsAllHref)}">💬 Text All</a>
          <a class="book-link" href="${esc(mailAllHref)}">✉️ Email All</a>
        </div>
      </div>

      <div class="phone-leg-list">
        ${renderLegCard(outbound, "leg-outbound", "🚗 Outbound · Day 1 (Source → Dest)", "badge-blue")}
        ${daily
          .map((dLeg) =>
            renderLegCard(dLeg, "leg-day", `🗺 Day ${dLeg.day} Itinerary`, "badge-green")
          )
          .join("")}
        ${renderLegCard(ret, "leg-return", `🏠 Return Trip · Day ${ret?.day || ""} (Dest → Source)`, "badge-purple")}
      </div>
    </div>
  `;

  const legById = Object.fromEntries(allLegs.map((l) => [l.leg_id, l]));
  $("#copyAllPhoneLinksBtn")?.addEventListener("click", (e) => {
    copyTextWithFeedback(packText, e.currentTarget, "📋 Copy All Trip Links");
  });
  $$("#phoneNavLinksPanel [data-copy-leg-url]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const leg = legById[btn.dataset.copyLegUrl];
      if (leg) copyTextWithFeedback(leg.google_maps_url, btn, "📋 Copy Link");
    });
  });
  $$("#phoneNavLinksPanel [data-share-leg]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const leg = legById[btn.dataset.shareLeg];
      if (leg && navigator.share) {
        navigator.share({ title: leg.title, text: leg.share_text, url: leg.google_maps_url }).catch(() => {});
      }
    });
  });
}

async function discoverNearbyCitySpotsAction() {
  const exp = state.nearbyExplorer;
  const city = (exp.selectedCity || "").trim();
  if (!city) return;
  const types = exp.selectedTypes.length ? exp.selectedTypes : ["museums", "scenic_drives", "heritage"];
  exp.loading = true;
  exp.error = null;
  exp.sourceNote = null;
  renderCustomizerDock(state.lastPlan, state.customization);

  try {
    const dest = state.lastPlan?.request?.destination || "";
    const destCoords = state.lastPlan?.results?.["route-stopover-agent"]?.destination_coords || null;
    const isLive =
      state.settings.forceDemo !== "demo" &&
      (Boolean(state.settings.apiKey.trim()) || state.hasEnvApiKey);
    const resp = await fetch("/api/nearby-spots", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        nearby_city: city,
        spot_types: types,
        destination: dest,
        dest_coords: destCoords,
        use_live: isLive,
        api_key: state.settings.apiKey || undefined,
        model: state.settings.model,
      }),
    });
    if (!resp.ok) {
      if (resp.status === 404) {
        throw new Error("Restart your local python3 app.py server to activate /api/nearby-spots (v2.3).");
      }
      throw new Error(`HTTP ${resp.status}`);
    }
    const data = await resp.json();
    exp.discoveredSpots = data.spots || [];
    exp.checkedDiscoveredIds = exp.discoveredSpots.map((s) => s.name);
    exp.sourceNote = `${data.source || "Verified"}${data.note ? ` · ${data.note}` : ""}`;
  } catch (err) {
    exp.error = err.message || "Could not fetch nearby city spots.";
    exp.discoveredSpots = [];
  } finally {
    exp.loading = false;
    renderCustomizerDock(state.lastPlan, state.customization);
  }
}

async function addDiscoveredNearbySpotsToTrip() {
  const exp = state.nearbyExplorer;
  if (!state.lastPlan || !exp.discoveredSpots.length) return;
  const checkedSet = new Set(exp.checkedDiscoveredIds);
  const toAdd = exp.discoveredSpots.filter((s) => checkedSet.has(s.name));
  if (!toAdd.length) return;

  const route = state.lastPlan.results["route-stopover-agent"];
  if (!Array.isArray(route.spots_to_visit)) route.spots_to_visit = [];
  const existingNames = new Set(route.spots_to_visit.map((s) => String(s.name || "").trim().toLowerCase()));

  const nextSelected = new Set(state.selections.selected_spot_names);
  for (const sp of toAdd) {
    const low = String(sp.name || "").trim().toLowerCase();
    if (!existingNames.has(low)) {
      route.spots_to_visit.push({ ...sp, added_from_nearby_city: true, default_selected: true });
      existingNames.add(low);
    }
    nextSelected.add(sp.name);
  }

  state.inspectedSpotName = toAdd[0].name;
  exp.discoveredSpots = [];
  exp.checkedDiscoveredIds = [];
  exp.sourceNote = `✓ Added ${toAdd.length} spot${toAdd.length > 1 ? "s" : ""} in ${exp.selectedCity} to your interactive list & updated Phone Maps links!`;
  await applyCustomization({ selected_spot_names: Array.from(nextSelected) }, "destination");
}

async function removeNearbySpotFromTrip(spotName) {
  if (!state.lastPlan) return;
  const route = state.lastPlan.results["route-stopover-agent"];
  if (Array.isArray(route.spots_to_visit)) {
    route.spots_to_visit = route.spots_to_visit.filter((s) => s.name !== spotName);
  }
  const nextSelected = state.selections.selected_spot_names.filter((n) => n !== spotName);
  await applyCustomization({ selected_spot_names: nextSelected });
}

function renderMapAndCustomizer(plan, cust, isFreshPlan = false, fitMode = null) {
  const mapTab = $("#tab-map");
  // Build static outer shell once per plan so Leaflet container isn't destroyed on every click!
  if (!document.getElementById("tripMapCanvas")) {
    mapTab.innerHTML = `
      <div class="map-workspace">
        <div class="map-left-col">
          <div class="map-panel">
            <div class="map-toolbar">
              <div class="map-toolbar-row">
                <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                  <span class="badge badge-green" style="margin:0;">✓ Free Map · No API Key Needed</span>
                  <select id="mapStyleSelect" class="map-style-select" aria-label="Map Provider">
                    <option value="osm">🗺 Interactive Map (OpenStreetMap)</option>
                    <option value="gmaps">📍 Google Maps View (No Key)</option>
                    <option value="carto">✨ Clean Map (CARTO Voyager)</option>
                    <option value="satellite">🛰 Satellite Imagery (Esri)</option>
                    <option value="vector">📐 Offline Built-in Vector Map</option>
                  </select>
                </div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
                  <button id="fitRouteBtn" class="btn btn-ghost btn-sm" type="button">Fit Full Route</button>
                  <button id="focusDestBtn" class="btn btn-ghost btn-sm" type="button">Focus Hotel &amp; Spots</button>
                  <button id="jumpPhoneLinksBtn" class="btn btn-primary btn-sm" type="button">📱 Send Routes to Phone ↓</button>
                </div>
              </div>
              <div id="mapLayerRow" class="layer-toggles">
                <label class="layer-toggle"><input type="checkbox" data-layer="route" checked /> Route Line</label>
                <label class="layer-toggle"><input type="checkbox" data-layer="stopovers" checked /> Stopovers</label>
                <label class="layer-toggle"><input type="checkbox" data-layer="fuel" checked /> Fuel Stops</label>
                <label class="layer-toggle"><input type="checkbox" data-layer="hotels" checked /> 3★+ Hotels</label>
                <label class="layer-toggle"><input type="checkbox" data-layer="spots" checked /> Spots</label>
                <label class="layer-toggle"><input type="checkbox" data-layer="restaurants" checked /> Dining</label>
                <label class="layer-toggle"><input type="checkbox" data-layer="spokes" checked /> Hotel Distance Lines</label>
              </div>
            </div>
            <div id="tripMapCanvas"></div>
            <div class="map-legend">
              <span><i class="legend-dot" style="background:#0f4c81;border:2px solid #fbbf24;"></i>Selected Hotel</span>
              <span><i class="legend-dot" style="background:#334155;"></i>Other 3★+ Hotels</span>
              <span><i class="legend-dot" style="background:#059669;"></i>Scenic Spot (On)</span>
              <span><i class="legend-dot" style="background:#0d9488;"></i>Spot (On)</span>
              <span><i class="legend-dot" style="background:#7c3aed;border:1px solid #fbbf24;"></i>Nearby-City Spot</span>
              <span><i class="legend-dot" style="background:#94a3b8;"></i>Spot (Off)</span>
              <span><i class="legend-dot" style="background:#d97706;"></i><span id="mapLegendFuel">Fuel Stop</span></span>
              <span><i class="legend-dot" style="background:#7c3aed;"></i><span id="mapLegendDining">Curated Dining</span></span>
            </div>
          </div>
          <div id="phoneNavLinksPanel"></div>
        </div>
        <div id="customizerDock" class="customizer-dock"></div>
      </div>
    `;

    const styleSel = $("#mapStyleSelect");
    if (styleSel) {
      styleSel.value = state.mapStyle;
      styleSel.addEventListener("change", () => {
        state.mapStyle = styleSel.value;
        state.gmapsFocusQuery = null;
        if (state.mapStyle === "gmaps" || state.mapStyle === "vector") {
          if (state.leafletMap) {
            state.leafletMap.remove();
            state.leafletMap = null;
            state.leafletTileLayer = null;
            state.activeTileStyle = null;
            state.leafletLayerGroup = null;
          }
        }
        drawMapOverlays(state.lastPlan, state.customization, true);
      });
    }

    $$("#tab-map input[data-layer]").forEach((cb) => {
      cb.checked = Boolean(state.mapLayers[cb.dataset.layer]);
      cb.addEventListener("change", () => {
        state.mapLayers[cb.dataset.layer] = cb.checked;
        drawMapOverlays(state.lastPlan, state.customization, false);
      });
    });

    $("#fitRouteBtn").addEventListener("click", () => {
      if (state.mapStyle === "gmaps") {
        state.gmapsFocusQuery = null;
        drawMapOverlays(state.lastPlan, state.customization, false);
      } else {
        fitMapToScope("route");
      }
    });
    $("#focusDestBtn").addEventListener("click", () => {
      if (state.mapStyle === "gmaps") {
        const h = state.customization?.selected_hotel;
        const d = state.lastPlan?.request?.destination || "";
        state.gmapsFocusQuery = h?.name ? `${h.name}, ${d}` : d;
        drawMapOverlays(state.lastPlan, state.customization, false);
      } else {
        fitMapToScope("destination");
      }
    });
    $("#jumpPhoneLinksBtn")?.addEventListener("click", () => {
      $("#phoneNavLinksPanel")?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  const layerRow = $("#mapLayerRow");
  if (layerRow) layerRow.classList.toggle("hidden", state.mapStyle === "gmaps");

  const vName = cust.preferences?.vehicle_name || plan.request.vehicle_name || "BMW X3";
  const dietaryLbl = (cust.preferences?.dietary_options || plan.request.dietary_options || ["Chicken", "Veg", "Goat"]).slice(0, 3).join("/");
  if ($("#mapLegendFuel")) $("#mapLegendFuel").textContent = `${vName} Fuel Stop`;
  if ($("#mapLegendDining")) $("#mapLegendDining").textContent = `${dietaryLbl} Dining`;

  renderPhoneNavigationPanel(plan, cust);
  renderCustomizerDock(plan, cust);
  drawMapOverlays(plan, cust, isFreshPlan, fitMode);
}

function renderCustomizerDock(plan, cust) {
  const hotels = (plan.results["hotel-scout-agent"]?.hotels) || [];
  const reviewHotels = (plan.results["review-aggregator-agent"]?.hotels) || [];
  const routeOptions = cust.route_options || [];
  const spots = cust.spots || [];
  const selHotelName = cust.selections.selected_hotel_name;
  const selRouteId = cust.selections.selected_route_option_id;
  const pace = cust.selections.scenic_pace || "balanced";

  const hotelCardsHtml = hotels
    .map((h) => {
      const isActive = h.name === selHotelName;
      const audit = findRating(reviewHotels, h.name);
      const bfastBadge = h.amenities?.free_breakfast
        ? '<span class="badge badge-green">Free Breakfast</span>'
        : '<span class="badge badge-amber">On-Site Restaurant</span>';
      return `
        <div class="choice-card ${isActive ? "active" : ""}" data-select-hotel="${esc(h.name)}">
          <div class="choice-top">
            <span class="choice-title">${isActive ? "✓ " : ""}${esc(h.name)} (${esc(h.star_rating)}★)</span>
            <strong>${money(h.nightly_rate)}/nt</strong>
          </div>
          <div class="choice-meta">
            ${audit ? `<span class="badge badge-blue">${esc(audit.effective_rating)}★ Eff.</span>` : ""}
            ${bfastBadge}
            <span class="badge badge-purple">Heated Pool</span>
            <span class="badge badge-green">Free Parking</span>
          </div>
          <div class="choice-meta">${esc(h.best_for || h.location)}</div>
        </div>
      `;
    })
    .join("");

  const routeCardsHtml = routeOptions
    .map((opt) => {
      const isActive = opt.id === selRouteId;
      return `
        <div class="choice-card ${isActive ? "active" : ""}" data-select-route="${esc(opt.id)}">
          <div class="choice-top">
            <span class="choice-title">${isActive ? "✓ " : ""}${esc(opt.name)}</span>
            <span class="badge ${opt.id === "fastest" ? "badge-blue" : "badge-green"}">${esc(opt.badge || "Route")}</span>
          </div>
          <div class="choice-meta">
            ${esc(opt.one_way_miles)} mi${opt.one_way_drive_hours ? ` · ~${esc(opt.one_way_drive_hours)}h drive` : ""} · Scenic Score: <b>${esc(opt.scenic_score || 4.0)}/5</b>
          </div>
          <div class="choice-meta">${esc(opt.description)}</div>
        </div>
      `;
    })
    .join("");

  const spotRowsHtml = spots
    .map((sp) => {
      const distTxt =
        sp.distance_from_hotel_miles != null
          ? sp.is_en_route
            ? `En-route stopover (${esc(sp.area)})`
            : `${esc(sp.distance_from_hotel_miles)} mi · ~${esc(sp.drive_minutes_from_hotel)} min from hotel`
          : esc(sp.area);
      const av = sp.availability || {};
      const avBadgeCls =
        av.severity === "danger"
          ? "badge-red"
          : av.severity === "warn"
            ? "badge-amber"
            : "badge-green";
      const primaryUrl = (av.booking_links || [])[0]?.url;
      return `
        <div class="spot-row ${sp.selected ? "selected" : ""}">
          <input type="checkbox" data-toggle-spot="${esc(sp.name)}" ${sp.selected ? "checked" : ""} />
          <div>
            <div style="font-weight:700;font-size:0.84rem;">
              ${esc(sp.name)}
              ${sp.nearby_city ? `<span class="badge badge-purple">🏙 ${esc(sp.nearby_city)}</span>` : ""}
              ${sp.effective_rating ? `<span class="badge badge-blue">${esc(sp.effective_rating)}★</span>` : ""}
              ${sp.is_scenic ? '<span class="badge badge-green">Scenic</span>' : ""}
              ${av.date_label ? `<span class="badge ${avBadgeCls}">Day ${esc(sp.scheduled_day)} · ${av.is_open === false ? "Closed!" : "Open"}</span>` : ""}
            </div>
            <div class="xs muted">${distTxt} · ${sp.ticket_estimate ? money(sp.ticket_estimate) : "Free"} · ${esc(sp.estimated_hours || 2)}h</div>
            <div style="display:flex;gap:6px;margin-top:5px;flex-wrap:wrap;">
              <button class="chip-btn" style="padding:2px 8px;font-size:0.72rem;" type="button" data-inspect-spot="${esc(sp.name)}">
                🎟 Check Day Availability
              </button>
              ${primaryUrl ? `<a class="book-link" style="padding:2px 8px;font-size:0.72rem;" href="${esc(primaryUrl)}" target="_blank" rel="noopener noreferrer">Book / Info ↗</a>` : ""}
              ${sp.added_from_nearby_city ? `<button class="chip-btn" style="padding:2px 7px;font-size:0.7rem;color:var(--red);" type="button" data-remove-nearby-spot="${esc(sp.name)}" title="Remove nearby-city spot">✕ Remove</button>` : ""}
            </div>
          </div>
          <button class="spot-focus-btn" type="button" data-focus-spot="${esc(sp.name)}" title="Show on map">📍</button>
        </div>
      `;
    })
    .join("");

  const inspectedSpot =
    spots.find((s) => s.name === state.inspectedSpotName) ||
    spots.find((s) => s.selected) ||
    spots[0];

  const nearbyCities = cust.nearby_cities || [];
  const spotTypes = cust.spot_type_catalog || [
    { id: "museums", label: "Museums & Art", icon: "🏛" },
    { id: "scenic_drives", label: "Scenic Drives & Overlooks", icon: "🛣" },
    { id: "heritage", label: "Heritage & Historic Spots", icon: "🏯" },
    { id: "nature", label: "Nature, Parks & Trails", icon: "🌲" },
    { id: "local_culture", label: "Markets & Local Culture", icon: "🛍" },
  ];
  const exp = state.nearbyExplorer;

  const nearbyCityPillsHtml = nearbyCities
    .map((nc) => {
      const isAct = exp.selectedCity && exp.selectedCity.toLowerCase() === nc.city.toLowerCase();
      return `
        <button type="button" class="nearby-city-pill ${isAct ? "active" : ""}" data-pick-nearby-city="${esc(nc.city)}" title="${esc(nc.tagline || "")}">
          <span>🏙 ${esc(nc.city)}</span>
          <small>${esc(nc.distance_miles)} mi · ~${esc(nc.drive_minutes)}m ${esc(nc.direction || "")}</small>
        </button>
      `;
    })
    .join("");

  const spotTypeChipsHtml = spotTypes
    .map((st) => {
      const isAct = exp.selectedTypes.includes(st.id);
      return `<button type="button" class="pref-chip ${isAct ? "active" : ""}" data-nearby-type="${esc(st.id)}">${esc(st.icon || "")} ${esc(st.label)}</button>`;
    })
    .join("");

  const discoveredHtml = exp.discoveredSpots.length
    ? `
      <div class="nearby-step" style="background:#f0fdfa;border-color:#99f6e4;">
        <div class="nearby-step-title">
          <span>Step 3: Review &amp; Add Spots from ${esc(exp.selectedCity)}</span>
          <span class="xs muted">${exp.discoveredSpots.length} found</span>
        </div>
        <div class="nearby-preview-list">
          ${exp.discoveredSpots
            .map((sp) => {
              const checked = exp.checkedDiscoveredIds.includes(sp.name);
              return `
                <label class="nearby-preview-item">
                  <input type="checkbox" data-check-discovered="${esc(sp.name)}" ${checked ? "checked" : ""} />
                  <div>
                    <strong>${esc(sp.name)}</strong>
                    ${sp.effective_rating ? `<span class="badge badge-blue">${esc(sp.effective_rating)}★</span>` : ""}
                    <span class="badge badge-green">${esc(sp.category || sp.spot_type)}</span>
                    <div class="xs muted">${sp.ticket_estimate ? money(sp.ticket_estimate) : "Free"} · ${esc(sp.why || "")}</div>
                  </div>
                </label>
              `;
            })
            .join("")}
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
          <button type="button" class="btn btn-primary btn-sm" id="addDiscoveredSpotsBtn">
            ➕ Add Selected to Interactive Spots List
          </button>
          <button type="button" class="btn btn-ghost btn-sm" id="clearDiscoveredBtn">Clear</button>
        </div>
      </div>
    `
    : "";

  $("#customizerDock").innerHTML = `
    <div class="dock-card">
      <div class="dock-head">
        <h3>1. Choose Your 3★+ Base Hotel</h3>
        <span class="xs muted">Checks stay availability, booking links &amp; distances</span>
      </div>
      <div class="choice-list">${hotelCardsHtml}</div>
      ${renderAvailabilityCard(cust.selected_hotel_availability, true, "hotel:" + (selHotelName || ""))}
    </div>

    <div class="dock-card">
      <div class="dock-head">
        <h3>2. Route &amp; Scenic Option</h3>
        <span class="xs muted">Updates map polyline, vehicle fuel &amp; duration</span>
      </div>
      <div class="choice-list">${routeCardsHtml}</div>
      <div class="xs muted" style="margin-top:10px;font-weight:600;">Trip Pace:</div>
      <div class="pace-row">
        <button type="button" class="pace-btn ${pace === "scenic_relaxed" ? "active" : ""}" data-pace="scenic_relaxed">Scenic &amp; Relaxed</button>
        <button type="button" class="pace-btn ${pace === "balanced" ? "active" : ""}" data-pace="balanced">Balanced</button>
        <button type="button" class="pace-btn ${pace === "packed" ? "active" : ""}" data-pace="packed">Packed Highlights</button>
      </div>
    </div>

    <div class="dock-card">
      <div class="dock-head">
        <h3>3. Add Spots in Nearby Cities</h3>
        <span class="xs muted">Pick a nearby city → choose spot types → add to list</span>
      </div>
      <div class="nearby-step" style="margin-top:0;">
        <div class="nearby-step-title">
          <span>Step 1: Select a Nearby City (instead of vague surroundings)</span>
        </div>
        ${nearbyCityPillsHtml ? `<div class="nearby-city-grid">${nearbyCityPillsHtml}</div>` : `<div class="xs muted">Enter any nearby city near ${esc(plan.request?.destination || "your destination")} below:</div>`}
        <div class="nearby-custom-row">
          <input id="customNearbyCityInput" type="text" placeholder="Or type any nearby city (e.g., Chimayo, NM or Sedona, AZ)" value="${esc(exp.selectedCity && !nearbyCities.some((c) => c.city.toLowerCase() === exp.selectedCity.toLowerCase()) ? exp.selectedCity : "")}" />
          <button type="button" class="btn btn-ghost btn-sm" id="selectCustomNearbyCityBtn">Select City</button>
        </div>
      </div>

      ${exp.selectedCity ? `
        <div class="nearby-step">
          <div class="nearby-step-title">
            <span>Step 2: What types of spots do you want in <strong>${esc(exp.selectedCity)}</strong>?</span>
          </div>
          <div class="toggle-chip-row">${spotTypeChipsHtml}</div>
          <div style="margin-top:9px;display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
            <button type="button" class="btn btn-primary btn-sm" id="findNearbySpotsBtn" ${exp.loading ? "disabled" : ""}>
              ${exp.loading ? "Searching spots..." : `🔍 Find Spots in ${esc(exp.selectedCity)}`}
            </button>
            <span class="xs muted">Museums, scenic drives, heritage &amp; more</span>
          </div>
        </div>
      ` : `<div class="xs muted" style="margin-top:8px;">👆 Pick a nearby city above and we'll ask which spot types (museums, scenic drives, heritage spots...) you want to add.</div>`}

      ${exp.error ? `<div class="xs" style="color:var(--red);margin-top:8px;"><strong>Note:</strong> ${esc(exp.error)}</div>` : ""}
      ${exp.sourceNote ? `<div class="xs" style="color:var(--green);margin-top:8px;font-weight:600;">${esc(exp.sourceNote)}</div>` : ""}
      ${discoveredHtml}
    </div>

    <div class="dock-card">
      <div class="dock-head">
        <h3>4. Interactive Spots List &amp; Day Availability (${esc(cust.selections.selected_spot_count)}/${esc(cust.selections.total_spot_count)})</h3>
        <div style="display:flex;gap:5px;flex-wrap:wrap;">
          <button type="button" class="chip-btn" data-spot-preset="all">All</button>
          <button type="button" class="chip-btn" data-spot-preset="scenic">Scenic Only</button>
          <button type="button" class="chip-btn" data-spot-preset="top">4.7★+ Top</button>
        </div>
      </div>
      ${inspectedSpot ? `
        <div style="margin-bottom:10px;">
          <div class="xs muted" style="font-weight:700;">Selected Attraction Availability: ${esc(inspectedSpot.name)}</div>
          ${renderAvailabilityCard(inspectedSpot.availability, true, "spot:" + inspectedSpot.name)}
        </div>
      ` : ""}
      <div class="choice-list">${spotRowsHtml}</div>
    </div>
  `;

  // Bind Hotel selection
  $$("#customizerDock [data-select-hotel]").forEach((el) => {
    el.addEventListener("click", () => {
      applyCustomization({ selected_hotel_name: el.dataset.selectHotel }, "destination");
    });
  });

  // Bind Scenic Route option selection (auto-selects highlight spots of scenic route if switching to scenic!)
  $$("#customizerDock [data-select-route]").forEach((el) => {
    el.addEventListener("click", () => {
      const routeId = el.dataset.selectRoute;
      const opt = (cust.route_options || []).find((o) => o.id === routeId);
      const patch = { selected_route_option_id: routeId };
      if (opt && routeId !== "fastest" && Array.isArray(opt.highlight_spots) && opt.highlight_spots.length) {
        const merged = new Set(state.selections.selected_spot_names);
        opt.highlight_spots.forEach((hName) => {
          const match = (cust.spots || []).find((s) => s.name.toLowerCase() === hName.toLowerCase());
          if (match) merged.add(match.name);
        });
        patch.selected_spot_names = Array.from(merged);
      }
      applyCustomization(patch, "route");
    });
  });

  // Bind Pace buttons
  $$("#customizerDock [data-pace]").forEach((btn) => {
    btn.addEventListener("click", () => applyCustomization({ scenic_pace: btn.dataset.pace }));
  });

  // Bind Spot checkboxes (also focuses that spot's availability & booking box!)
  $$("#customizerDock [data-toggle-spot]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const spotName = cb.dataset.toggleSpot;
      const cur = new Set(state.selections.selected_spot_names);
      if (cb.checked) {
        cur.add(spotName);
        state.inspectedSpotName = spotName;
      } else {
        cur.delete(spotName);
      }
      applyCustomization({ selected_spot_names: Array.from(cur) });
    });
  });

  // Bind Spot Availability Inspector buttons
  $$("#customizerDock [data-inspect-spot]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.inspectedSpotName = btn.dataset.inspectSpot;
      renderCustomizerDock(state.lastPlan, state.customization);
    });
  });

  // Bind Live Gemini Availability Verify buttons (when API key is configured)
  $$("#customizerDock [data-live-avail]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.dataset.liveAvail;
      btn.disabled = true;
      btn.textContent = "Checking live...";
      if (key.startsWith("hotel:")) {
        runLiveAvailabilityCheck("hotel", cust.selected_hotel, key);
      } else {
        const sName = key.slice(5);
        const sp = spots.find((s) => s.name === sName);
        if (sp) runLiveAvailabilityCheck("attraction", sp, key);
      }
    });
  });

  // Bind Nearby City Selection (Step 1)
  $$("#customizerDock [data-pick-nearby-city]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.nearbyExplorer.selectedCity = btn.dataset.pickNearbyCity;
      state.nearbyExplorer.discoveredSpots = [];
      state.nearbyExplorer.checkedDiscoveredIds = [];
      state.nearbyExplorer.error = null;
      state.nearbyExplorer.sourceNote = null;
      renderCustomizerDock(state.lastPlan, state.customization);
    });
  });

  $("#selectCustomNearbyCityBtn")?.addEventListener("click", () => {
    const typed = ($("#customNearbyCityInput")?.value || "").trim();
    if (!typed) {
      $("#customNearbyCityInput")?.focus();
      return;
    }
    state.nearbyExplorer.selectedCity = typed;
    state.nearbyExplorer.discoveredSpots = [];
    state.nearbyExplorer.checkedDiscoveredIds = [];
    state.nearbyExplorer.error = null;
    state.nearbyExplorer.sourceNote = null;
    renderCustomizerDock(state.lastPlan, state.customization);
  });

  // Bind Spot-Type Selection (Step 2)
  $$("#customizerDock [data-nearby-type]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const id = btn.dataset.nearbyType;
      const cur = new Set(state.nearbyExplorer.selectedTypes);
      if (cur.has(id)) {
        if (cur.size > 1) cur.delete(id);
      } else {
        cur.add(id);
      }
      state.nearbyExplorer.selectedTypes = Array.from(cur);
      renderCustomizerDock(state.lastPlan, state.customization);
    });
  });

  $("#findNearbySpotsBtn")?.addEventListener("click", discoverNearbyCitySpotsAction);

  // Bind Step 3 Discovered Spot Checkboxes & Add Button
  $$("#customizerDock [data-check-discovered]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const nm = cb.dataset.checkDiscovered;
      const cur = new Set(state.nearbyExplorer.checkedDiscoveredIds);
      if (cb.checked) cur.add(nm);
      else cur.delete(nm);
      state.nearbyExplorer.checkedDiscoveredIds = Array.from(cur);
    });
  });

  $("#addDiscoveredSpotsBtn")?.addEventListener("click", addDiscoveredNearbySpotsToTrip);
  $("#clearDiscoveredBtn")?.addEventListener("click", () => {
    state.nearbyExplorer.discoveredSpots = [];
    state.nearbyExplorer.checkedDiscoveredIds = [];
    renderCustomizerDock(state.lastPlan, state.customization);
  });

  $$("#customizerDock [data-remove-nearby-spot]").forEach((btn) => {
    btn.addEventListener("click", () => removeNearbySpotFromTrip(btn.dataset.removeNearbySpot));
  });

  // Bind Spot Quick Presets
  $$("#customizerDock [data-spot-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const preset = btn.dataset.spotPreset;
      let next = [];
      if (preset === "all") next = spots.map((s) => s.name);
      else if (preset === "scenic") next = spots.filter((s) => s.is_scenic).map((s) => s.name);
      else if (preset === "top") next = spots.filter((s) => (s.effective_rating || 0) >= 4.7).map((s) => s.name);
      if (!next.length && spots.length) next = [spots[0].name];
      applyCustomization({ selected_spot_names: next }, "destination");
    });
  });

  // Bind Focus Spot on Map (works in Leaflet AND Google Maps View!)
  $$("#customizerDock [data-focus-spot]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const spotName = btn.dataset.focusSpot;
      const spObj = (cust.spots || []).find((s) => s.name === spotName);
      if (state.mapStyle === "gmaps") {
        const loc = spObj?.address || spObj?.city || spObj?.nearby_city || state.lastPlan?.request?.destination || "";
        state.gmapsFocusQuery = spObj?.address ? `${spotName}, ${spObj.address}` : `${spotName}, ${loc}`;
        drawMapOverlays(state.lastPlan, state.customization, false);
        return;
      }
      const m = state.spotMarkersByName[spotName];
      if (m && state.leafletMap) {
        state.leafletMap.flyTo(m.getLatLng(), 12, { duration: 0.6 });
        m.openPopup();
      }
    });
  });
}

function makeDivIcon(cls, emoji, size = 30) {
  return window.L.divIcon({
    className: "",
    html: `<div class="pin-marker ${cls}" style="width:${size}px;height:${size}px;">${emoji}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2],
  });
}

const TILE_PROVIDERS = {
  osm: {
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19,
  },
  carto: {
    url: "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png",
    attribution: '&copy; OpenStreetMap contributors &copy; CARTO',
    maxZoom: 18,
  },
  satellite: {
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attribution: 'Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics',
    maxZoom: 18,
  },
};

function renderGoogleMapsEmbed(container, plan, cust) {
  const req = plan.request || {};
  const origin = req.origin || "";
  const dest = req.destination || "";
  const selHotel = cust.selected_hotel;
  const focus = state.gmapsFocusQuery;

  let embedSrc = "";
  let label = "";
  if (focus) {
    embedSrc = `https://maps.google.com/maps?q=${encodeURIComponent(focus)}&z=13&ie=UTF8&iwloc=&output=embed`;
    label = `Focused on: ${focus}`;
  } else if (req.mode === "road" && origin && dest) {
    embedSrc = `https://maps.google.com/maps?saddr=${encodeURIComponent(origin)}&daddr=${encodeURIComponent(dest)}&ie=UTF8&output=embed`;
    label = `Google Maps Driving Route: ${origin} → ${dest}`;
  } else {
    const q = selHotel?.name ? `${selHotel.name}, ${dest}` : dest;
    embedSrc = `https://maps.google.com/maps?q=${encodeURIComponent(q)}&z=11&ie=UTF8&iwloc=&output=embed`;
    label = `Google Maps Destination View: ${q}`;
  }

  container.innerHTML = `
    <div class="gmaps-embed-wrap">
      <div class="gmaps-embed-bar">
        <span><strong>📍 ${esc(label)}</strong> (Keyless Google Maps Embed)</span>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button type="button" class="chip-btn" id="gmapsShowRouteBtn" style="padding:3px 9px;font-size:0.72rem;">Show Full Route</button>
          ${selHotel ? `<button type="button" class="chip-btn" id="gmapsShowHotelBtn" style="padding:3px 9px;font-size:0.72rem;">Show ${esc(selHotel.name)}</button>` : ""}
          <button type="button" class="chip-btn" id="gmapsBackToPinsBtn" style="padding:3px 9px;font-size:0.72rem;">Switch to Interactive Pins</button>
        </div>
      </div>
      <iframe
        class="gmaps-embed-frame"
        src="${esc(embedSrc)}"
        loading="lazy"
        referrerpolicy="no-referrer-when-downgrade"
        title="Google Maps View"
      ></iframe>
    </div>
  `;

  $("#gmapsShowRouteBtn")?.addEventListener("click", () => {
    state.gmapsFocusQuery = null;
    renderGoogleMapsEmbed(container, plan, cust);
  });
  $("#gmapsShowHotelBtn")?.addEventListener("click", () => {
    state.gmapsFocusQuery = `${selHotel.name}, ${dest}`;
    renderGoogleMapsEmbed(container, plan, cust);
  });
  $("#gmapsBackToPinsBtn")?.addEventListener("click", () => {
    state.mapStyle = "osm";
    if ($("#mapStyleSelect")) $("#mapStyleSelect").value = "osm";
    $("#mapLayerRow")?.classList.remove("hidden");
    drawMapOverlays(plan, cust, true);
  });
}

function drawMapOverlays(plan, cust, isFreshPlan = false, fitMode = null) {
  const container = document.getElementById("tripMapCanvas");
  if (!container) return;

  if (state.mapStyle === "gmaps") {
    renderGoogleMapsEmbed(container, plan, cust);
    return;
  }

  // Fallback to crisp interactive SVG map if user chose Offline Vector OR Leaflet CDN is unavailable
  if (state.mapStyle === "vector" || typeof window.L === "undefined") {
    renderOfflineSvgMap(container, plan, cust);
    return;
  }

  if (!state.leafletMap) {
    container.innerHTML = "";
    state.leafletMap = window.L.map(container, { zoomControl: true, scrollWheelZoom: true });
    state.leafletLayerGroup = window.L.layerGroup().addTo(state.leafletMap);
  }

  // Apply chosen zero-key tile layer only when map style changes (prevents tile flicker on clicks!)
  const provider = TILE_PROVIDERS[state.mapStyle] || TILE_PROVIDERS.osm;
  if (!state.leafletTileLayer || state.activeTileStyle !== state.mapStyle) {
    if (state.leafletTileLayer) {
      state.leafletMap.removeLayer(state.leafletTileLayer);
    }
    let tileErrors = 0;
    const desiredStyle = state.mapStyle;
    state.leafletTileLayer = window.L.tileLayer(provider.url, {
      attribution: provider.attribution,
      maxZoom: provider.maxZoom,
    });
    state.leafletTileLayer.on("tileerror", () => {
      tileErrors += 1;
      if (tileErrors === 4 && state.mapStyle === desiredStyle) {
        const nextFallback = desiredStyle === "osm" ? "carto" : "vector";
        state.mapStyle = nextFallback;
        if ($("#mapStyleSelect")) $("#mapStyleSelect").value = nextFallback;
        drawMapOverlays(state.lastPlan, state.customization, false);
      }
    });
    state.leafletTileLayer.addTo(state.leafletMap);
    state.activeTileStyle = state.mapStyle;
  }

  const group = state.leafletLayerGroup;
  group.clearLayers();
  state.spotMarkersByName = {};
  state.hotelMarkersByName = {};

  const route = plan.results["route-stopover-agent"] || {};
  const fuelStops = plan.results["fuel-optimizer-agent"]?.stops || [];
  const hotels = plan.results["hotel-scout-agent"]?.hotels || [];
  const activeOpt = cust.active_route_option || {};
  const selHotel = cust.selected_hotel;
  const destCity = plan.request?.destination || "";

  // 1. Route Polylines (draw non-active options faintly so user can visually compare Fastest vs Scenic!)
  if (state.mapLayers.route) {
    (cust.route_options || []).forEach((opt) => {
      const pts = (opt.waypoints || []).filter((p) => Array.isArray(p) && p.length === 2);
      if (pts.length < 2) return;
      const isAct = opt.id === activeOpt.id;
      const color = isAct ? (opt.id === "fastest" ? "#0f4c81" : "#059669") : "#94a3b8";
      const line = window.L.polyline(pts, {
        color,
        weight: isAct ? 5 : 3,
        opacity: isAct ? 0.92 : 0.45,
        dashArray: isAct ? (plan.request.mode === "flight" ? "8 6" : null) : "6 8",
      }).addTo(group);
      line.bindTooltip(`${opt.name} (${opt.one_way_miles} mi)`, { sticky: true });
    });
  }

  // 2. Hotel-to-Selected-Spot Proximity Spokes
  if (state.mapLayers.spokes && selHotel && selHotel.lat != null && selHotel.lng != null) {
    (cust.spots || []).forEach((sp) => {
      if (!sp.selected || sp.is_en_route || sp.lat == null || sp.lng == null) return;
      window.L.polyline(
        [[selHotel.lat, selHotel.lng], [sp.lat, sp.lng]],
        { color: "#f59e0b", weight: 2, opacity: 0.72, dashArray: "4 6" }
      )
        .bindTooltip(`${sp.distance_from_hotel_miles} mi (~${sp.drive_minutes_from_hotel} min) from ${selHotel.name}`)
        .addTo(group);
    });
  }

  // 3. Route Stopovers
  if (state.mapLayers.stopovers) {
    (route.stopovers || []).forEach((st) => {
      if (st.lat == null || st.lng == null) return;
      window.L.marker([st.lat, st.lng], { icon: makeDivIcon("pin-stop", String(st.order || "•"), 26) })
        .bindPopup(`
          <div class="popup-box">
            <h4>Stop #${esc(st.order)}: ${esc(st.city)}</h4>
            <p><strong>${esc(st.stop_type)}</strong> · ${esc(st.cumulative_miles)} mi · ${esc(st.cumulative_hours)}h</p>
            <p>${esc(st.why)}</p>
            <a class="book-link" style="margin-top:4px;" href="${esc(buildGoogleMapsPlaceUrl(st.city, st.lat, st.lng))}" target="_blank" rel="noopener noreferrer">📍 Open in Google Maps ↗</a>
          </div>
        `)
        .addTo(group);
    });
  }

  // 4. BMW X3 Winning Fuel Stops
  if (state.mapLayers.fuel) {
    fuelStops.forEach((fs) => {
      const sel = fs.selected;
      const lat = sel?.lat ?? fs.lat;
      const lng = sel?.lng ?? fs.lng;
      if (lat == null || lng == null || !sel) return;
      window.L.marker([lat, lng], { icon: makeDivIcon("pin-fuel", "⛽", 30) })
        .bindPopup(`
          <div class="popup-box">
            <h4>⛽ ${esc(sel.brand)} (${esc(sel.octane)} Oct · ${money(sel.price_per_gal)}/gal)</h4>
            <p>${esc(sel.name)} · ${esc(sel.address || sel.location)}</p>
            <p>${esc(fs.reason)}</p>
            <a class="book-link" style="margin-top:4px;" href="${esc(buildGoogleMapsPlaceUrl(sel.name, lat, lng, sel.location, sel.address))}" target="_blank" rel="noopener noreferrer">📍 Navigate in Google Maps ↗</a>
          </div>
        `)
        .addTo(group);
    });
  }

  // 5. Curated Restaurants (Chicken / Veg / Goat)
  if (state.mapLayers.restaurants) {
    (cust.restaurants || []).forEach((r) => {
      if (r.lat == null || r.lng == null) return;
      const dist = r.distance_from_hotel_miles != null ? `${r.distance_from_hotel_miles} mi (~${r.drive_minutes_from_hotel}m from hotel)` : r.location;
      window.L.marker([r.lat, r.lng], { icon: makeDivIcon("pin-rest", "🍽", 28) })
        .bindPopup(`
          <div class="popup-box">
            <h4>${esc(r.name)} ${r.effective_rating ? `(${esc(r.effective_rating)}★)` : ""}</h4>
            <p><strong>${esc(r.cuisine)}</strong> · ${esc(dist)}</p>
            <p><b>Chicken:</b> ${esc(r.chicken_pick)}<br/><b>Veg:</b> ${esc(r.veg_pick)}<br/><b>Goat:</b> ${esc(r.goat_pick)}</p>
            <a class="book-link" style="margin-top:4px;" href="${esc(buildGoogleMapsPlaceUrl(r.name, r.lat, r.lng, r.city || destCity, r.address))}" target="_blank" rel="noopener noreferrer">📍 Google Maps ↗</a>
          </div>
        `)
        .addTo(group);
    });
  }

  // 6. Spots to Visit (Clickable Include/Exclude directly from map!)
  if (state.mapLayers.spots) {
    (cust.spots || []).forEach((sp, idx) => {
      if (sp.lat == null || sp.lng == null) return;
      const cls = !sp.selected
        ? "pin-spot-off"
        : sp.is_nearby_city
          ? "pin-spot-nearby"
          : sp.is_scenic
            ? "pin-spot-scenic"
            : "pin-spot-on";
      const iconEmoji = sp.is_nearby_city ? "🏙" : sp.is_scenic ? "⛰" : "★";
      const dist = sp.distance_from_hotel_miles != null && !sp.is_en_route
        ? `${sp.distance_from_hotel_miles} mi (~${sp.drive_minutes_from_hotel} min from ${selHotel?.name || "hotel"})`
        : sp.area;
      const av = sp.availability || {};
      const primaryBook = (av.booking_links || [])[0];
      const marker = window.L.marker([sp.lat, sp.lng], { icon: makeDivIcon(cls, iconEmoji, sp.selected ? 31 : 25) })
        .bindPopup(`
          <div class="popup-box">
            <h4>${esc(sp.name)} ${sp.effective_rating ? `(${esc(sp.effective_rating)}★)` : ""}</h4>
            <p><strong>${esc(sp.category)}</strong> · ${esc(dist)} · ${sp.ticket_estimate ? money(sp.ticket_estimate) : "Free"}</p>
            ${av.status ? `<p><strong>Day ${esc(sp.scheduled_day)} (${esc(av.date_label)}):</strong> ${esc(av.status)}<br/><span>${esc(av.hours || "")}</span></p>` : ""}
            <p>${esc(sp.why)}</p>
            <button class="popup-btn ${sp.selected ? "remove" : ""}" onclick="window.__waypointActions.toggleSpotByIdx(${idx})">
              ${sp.selected ? "✕ Remove from Itinerary" : "+ Add Spot to Itinerary"}
            </button>
            ${primaryBook ? `<a class="book-link primary" style="margin-top:6px;width:100%;justify-content:center;" href="${esc(primaryBook.url)}" target="_blank" rel="noopener noreferrer">${esc(primaryBook.label)} ↗</a>` : ""}
            <a class="book-link" style="margin-top:5px;width:100%;justify-content:center;" href="${esc(buildGoogleMapsPlaceUrl(sp.name, sp.lat, sp.lng, sp.city || destCity, sp.address))}" target="_blank" rel="noopener noreferrer">📍 Open in Google Maps ↗</a>
          </div>
        `)
        .addTo(group);
      state.spotMarkersByName[sp.name] = marker;
    });
  }

  // 7. 3-Star+ Hotels (Clickable Set Base Hotel + Direct Booking directly from map!)
  if (state.mapLayers.hotels) {
    (cust.hotels || hotels).forEach((h, idx) => {
      if (h.lat == null || h.lng == null) return;
      const isAct = selHotel && h.name === selHotel.name;
      const hav = h.availability || {};
      const hBook = (hav.booking_links || [])[0];
      const marker = window.L.marker([h.lat, h.lng], {
        icon: makeDivIcon(isAct ? "pin-hotel-active" : "pin-hotel", "🏨", isAct ? 36 : 30),
        zIndexOffset: isAct ? 500 : 200,
      })
        .bindPopup(`
          <div class="popup-box">
            <h4>🏨 ${esc(h.name)} (${esc(h.star_rating)}★)</h4>
            <p><strong>${money(h.nightly_rate)}/night</strong> · ${esc(hav.status || "")}</p>
            <p>${esc(h.amenities?.heated_pool)} · ${esc(h.amenities?.free_parking)}</p>
            <button class="popup-btn ${isAct ? "selected" : ""}" onclick="window.__waypointActions.selectHotelByIdx(${idx})">
              ${isAct ? "✓ Active Base Hotel" : "Set as My Base Hotel"}
            </button>
            ${hBook ? `<a class="book-link primary" style="margin-top:6px;width:100%;justify-content:center;" href="${esc(hBook.url)}" target="_blank" rel="noopener noreferrer">${esc(hBook.label)} ↗</a>` : ""}
            <a class="book-link" style="margin-top:5px;width:100%;justify-content:center;" href="${esc(buildGoogleMapsPlaceUrl(h.name, h.lat, h.lng, destCity, h.address))}" target="_blank" rel="noopener noreferrer">📍 Open in Google Maps ↗</a>
          </div>
        `)
        .addTo(group);
      state.hotelMarkersByName[h.name] = marker;
    });
  }

  if (isFreshPlan || fitMode) {
    const targetScope = fitMode || (plan.request.mode === "flight" ? "destination" : "route");
    fitMapToScope(targetScope);
    if (isFreshPlan && state.leafletMap) {
      setTimeout(() => {
        if (state.leafletMap) {
          state.leafletMap.invalidateSize();
          fitMapToScope(targetScope);
        }
      }, 90);
    }
  }
}

function fitMapToScope(scope = "route") {
  if (!state.leafletMap || !state.customization) return;
  const cust = state.customization;
  const pts = [];

  if (scope === "destination") {
    if (cust.selected_hotel?.lat != null) pts.push([cust.selected_hotel.lat, cust.selected_hotel.lng]);
    (cust.spots || []).forEach((s) => {
      if (!s.is_en_route && s.lat != null && s.lng != null) pts.push([s.lat, s.lng]);
    });
    (cust.restaurants || []).forEach((r) => {
      if (!r.is_stopover && r.lat != null && r.lng != null) pts.push([r.lat, r.lng]);
    });
  } else {
    (cust.active_route_option?.waypoints || []).forEach((w) => {
      if (Array.isArray(w) && w.length === 2) pts.push(w);
    });
    (cust.spots || []).forEach((s) => {
      if (s.selected && s.lat != null && s.lng != null) pts.push([s.lat, s.lng]);
    });
  }

  if (pts.length >= 2) {
    state.leafletMap.fitBounds(window.L.latLngBounds(pts).pad(0.14), { maxZoom: 13 });
  } else if (pts.length === 1) {
    state.leafletMap.setView(pts[0], 12);
  }
}

function renderOfflineSvgMap(container, plan, cust) {
  const pts = [];
  const addPt = (lat, lng, label, color, type, idx = null) => {
    if (lat != null && lng != null) pts.push({ lat: +lat, lng: +lng, label, color, type, idx });
  };
  (cust.active_route_option?.waypoints || []).forEach((w) => addPt(w[0], w[1], "", "#0f4c81", "wp"));
  (cust.spots || []).forEach((s, i) => addPt(s.lat, s.lng, s.name, s.selected ? "#059669" : "#94a3b8", "spot", i));
  (plan.results["hotel-scout-agent"]?.hotels || []).forEach((h, i) => addPt(h.lat, h.lng, h.name, h.name === cust.selections.selected_hotel_name ? "#0f4c81" : "#334155", "hotel", i));
  if (!pts.length) {
    container.innerHTML = `<div style="padding:24px;" class="muted">No map coordinates available for this trip.</div>`;
    return;
  }
  const minLat = Math.min(...pts.map((p) => p.lat)) - 0.1;
  const maxLat = Math.max(...pts.map((p) => p.lat)) + 0.1;
  const minLng = Math.min(...pts.map((p) => p.lng)) - 0.1;
  const maxLng = Math.max(...pts.map((p) => p.lng)) + 0.1;
  const W = 760, H = 520, P = 45;
  const proj = (lat, lng) => [
    P + ((lng - minLng) / (maxLng - minLng || 1)) * (W - 2 * P),
    H - P - ((lat - minLat) / (maxLat - minLat || 1)) * (H - 2 * P),
  ];
  const poly = (cust.active_route_option?.waypoints || [])
    .map((w) => proj(w[0], w[1]).join(","))
    .join(" ");
  const pins = pts
    .filter((p) => p.type !== "wp")
    .map((p) => {
      const [x, y] = proj(p.lat, p.lng);
      const click = p.type === "spot"
        ? `window.__waypointActions.toggleSpotByIdx(${p.idx})`
        : `window.__waypointActions.selectHotelByIdx(${p.idx})`;
      return `<g style="cursor:pointer;" onclick="${click}">
        <circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${p.type === "hotel" ? 9 : 7}" fill="${p.color}" stroke="#fff" stroke-width="2.5"/>
        <text x="${(x + 11).toFixed(1)}" y="${(y + 4).toFixed(1)}" font-size="11" fill="#0f172a" font-weight="600">${esc(p.label.slice(0, 28))}</text>
      </g>`;
    })
    .join("");
  container.innerHTML = `
    <svg viewBox="0 0 ${W} ${H}" width="100%" height="100%" style="background:#eef4f8;">
      <polyline points="${poly}" fill="none" stroke="#0f4c81" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" opacity="0.8"/>
      ${pins}
    </svg>
  `;
}

// ---------------------------------------------------------------------------
// Remaining Tabs (All Synced with Live Customization!)
// ---------------------------------------------------------------------------

function renderOverview(plan, cust) {
  const r = plan.results;
  const req = plan.request;
  const route = r["route-stopover-agent"] || {};
  const cost = r["cost-estimator-agent"] || {};
  const reviews = r["review-aggregator-agent"] || {};

  const dur = cust.duration_recommendation;
  const reqBud = cust.budget;
  const modeCmp = cost.mode_comparison || {};
  const fuelBud = cust.fuel_budget;
  const selHotel = cust.selected_hotel;
  const selHotelAudit = selHotel ? findRating(reviews.hotels || [], selHotel.name) : null;

  const bannerCls = dur.verdict === "too_rushed" ? "banner-warn" : dur.verdict === "well_paced" ? "banner-good" : "banner-info";

  $("#tab-overview").innerHTML = `
    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Customized Total (${req.days}d / ${req.travelers} pax)</div>
        <div class="kpi-value">${money(reqBud.total_expected)}</div>
        <div class="kpi-sub">Range: ${money(reqBud.total_low)} – ${money(reqBud.total_high)} · ${money(reqBud.per_person_expected)}/person</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Optimal Trip Length</div>
        <div class="kpi-value">${esc(dur.recommended_days || req.days)} Days</div>
        <div class="kpi-sub">For ${esc(cust.selections.selected_spot_count)} spots &amp; ${esc(cust.active_route_option?.name)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">${req.mode === "road" ? `${esc(req.vehicle_name || "Vehicle")} Fuel Estimate` : "Flight + Local Transport"}</div>
        <div class="kpi-value">${req.mode === "road" ? money(fuelBud.estimated_fuel_cost) : money(reqBud.items?.transportation)}</div>
        <div class="kpi-sub">${req.mode === "road" ? `${fuelBud.total_miles || 0} mi · ${fuelBud.gallons_needed || 0} gal (${fuelBud.mpg || req.mpg} MPG) @ ${money(fuelBud.average_price_per_gal)}/gal` : `${route.one_way_flight_hours || 0}h flight · ${route.primary_corridor || ""}`}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Selected 3★+ Hotel</div>
        <div class="kpi-value">${selHotelAudit ? `${selHotelAudit.effective_rating} ★` : (selHotel ? `${selHotel.star_rating}★` : "—")}</div>
        <div class="kpi-sub">${selHotel ? `${esc(selHotel.name)} (${money(selHotel.nightly_rate)}/nt)` : "See Hotels tab"}</div>
      </div>
    </div>

    <div class="banner ${bannerCls}">
      <div>
        <strong>Trip Length Recommendation (${esc(dur.requested_days)}d requested → ${esc(dur.recommended_days)}d / ${esc(dur.recommended_nights)}n suggested):</strong>
        <div>${esc(dur.summary)}</div>
      </div>
      <span class="badge badge-blue">Travel: ${esc(dur.estimated_travel_days)}d · Explore: ${esc(dur.estimated_explore_days)}d</span>
    </div>

    <div class="grid-2">
      <div class="card">
        <h3>Selected Route &amp; Scenic Snapshot</h3>
        <p class="small"><strong>Active Option:</strong> ${esc(cust.active_route_option?.name)} — ${esc(cust.active_route_option?.corridor)}</p>
        <p class="small muted" style="margin-top:6px;">${esc(cust.active_route_option?.description)}</p>
        <p class="small" style="margin-top:10px;">
          <span class="badge badge-blue">${req.mode.toUpperCase()} MODE</span>
          <span class="badge badge-green">One-Way: ${esc(cust.active_route_option?.one_way_miles)} mi</span>
          ${req.mode === "road" ? `<span class="badge badge-amber">Drive: ~${esc(cust.active_route_option?.one_way_drive_hours)} hrs</span>` : `<span class="badge badge-amber">Flight: ~${esc(route.one_way_flight_hours)} hrs</span>`}
          <span class="badge badge-purple">${esc(route.time_zone_note)}</span>
        </p>
      </div>
      <div class="card">
        <h3>Road (${esc(req.vehicle_name || "Vehicle")}) vs. Flight Cost Comparison</h3>
        <p class="small">
          <strong>${esc((modeCmp.primary_mode || "").toUpperCase())}:</strong> ${money(reqBud.total_expected)}
          &nbsp;vs.&nbsp;
          <strong>${esc((modeCmp.alternate_mode || "").toUpperCase())}:</strong> ${money(modeCmp.alternate_expected)}
        </p>
        <p class="small muted" style="margin-top:8px;">
          Built-in savings: Free hotel parking ($0/night) + ${money(reqBud.breakfast_savings_applied)} free breakfast value.
        </p>
      </div>
    </div>
  `;
}

function renderRouteWeather(plan, cust) {
  const route = plan.results["route-stopover-agent"] || {};
  const weather = plan.results["weather-route-agent"] || {};

  const stopRows = (route.stopovers || [])
    .map((s) => `
      <tr>
        <td><strong>#${esc(s.order)}</strong></td>
        <td><strong>${esc(s.city)}</strong></td>
        <td><span class="badge badge-blue">${esc(s.stop_type)}</span></td>
        <td>${esc(s.cumulative_miles)} mi · ${esc(s.cumulative_hours)}h</td>
        <td>${s.dwell_minutes ? `${esc(s.dwell_minutes)} min` : "Arrival"}</td>
        <td>${esc(s.why)}</td>
      </tr>
    `)
    .join("");

  const segRows = (weather.route_segments || [])
    .map((w) => `
      <tr>
        <td><strong>${esc(w.location)}</strong></td>
        <td><strong>${esc(w.high_f)}°F</strong> / ${esc(w.low_f)}°F</td>
        <td>${esc(w.conditions)}</td>
        <td>${esc(w.precip_pct ?? "—")}%</td>
        <td>${esc(w.impact)}</td>
      </tr>
    `)
    .join("");

  const dailyCards = (weather.daily_outlook || [])
    .map((d) => `
      <div class="amenity-box">
        <strong>${esc(d.day)}</strong>
        <div><b>${esc(d.high_f)}°F</b> / ${esc(d.low_f)}°F — ${esc(d.conditions)}</div>
        <div class="muted xs">Best window: ${esc(d.best_window || "All day")}</div>
      </div>
    `)
    .join("");

  $("#tab-route").innerHTML = `
    <div class="card">
      <h3>Active Route &amp; Stopovers (${esc(cust.active_route_option?.name)})</h3>
      <p class="small muted" style="margin-bottom:12px;">${esc(cust.active_route_option?.corridor)} · ${esc(cust.active_route_option?.one_way_miles)} miles one-way</p>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Stop</th><th>Location</th><th>Type</th><th>Distance / Time</th><th>Dwell</th><th>Why Stop Here</th></tr></thead>
          <tbody>${stopRows}</tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h3>Weather Along the Route (${esc(weather.forecast_basis)})</h3>
      <div class="table-wrap" style="margin-top:10px;">
        <table>
          <thead><tr><th>Route Segment</th><th>High / Low</th><th>Conditions</th><th>Precip</th><th>Travel Impact</th></tr></thead>
          <tbody>${segRows}</tbody>
        </table>
      </div>
      <h3 style="margin-top:16px;">Destination Daily Outlook</h3>
      <div class="amenity-grid">${dailyCards}</div>
      <div class="grid-2" style="margin-top:12px;">
        <div>
          <h3>Weather Hazards &amp; Alerts</h3>
          <ul class="list-clean">${(weather.hazards || []).map((h) => `<li>${esc(h)}</li>`).join("")}</ul>
        </div>
        <div>
          <h3>Packing &amp; Prep Checklist</h3>
          <ul class="list-clean">${(weather.packing_tips || []).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
        </div>
      </div>
    </div>
  `;
}

function renderFuel(plan, cust) {
  const fuel = plan.results["fuel-optimizer-agent"] || {};
  const fb = cust.fuel_budget || fuel.fuel_budget || {};
  const vName = cust.preferences?.vehicle_name || plan.request.vehicle_name || "BMW X3";
  const minOct = cust.preferences?.min_octane || plan.request.min_octane || 89;

  const stopCards = (fuel.stops || [])
    .map((st) => {
      const sel = st.selected;
      if (!sel) return `<div class="fuel-stop-card"><h3>${esc(st.stop_name)}</h3><p class="muted">${esc(st.reason)}</p></div>`;
      const altRows = (st.alternatives || [])
        .map((a) => `
          <tr>
            <td>${esc(a.brand)} ${a.top_tier ? '<span class="badge badge-green">Top Tier</span>' : ""}</td>
            <td>${esc(a.name)}</td>
            <td><strong>${esc(a.octane)} oct</strong></td>
            <td>${money(a.price_per_gal)}/gal</td>
            <td>${a.delta_vs_cheapest === 0 ? `<span class="badge badge-green">Cheapest &gt;=${esc(minOct)}</span>` : `+${money(a.delta_vs_cheapest)}`}</td>
            <td>${a.within_spread ? '<span class="badge badge-blue">Within $0.20</span>' : '<span class="badge badge-red">&gt;$0.20 Over</span>'}</td>
          </tr>
        `)
        .join("");

      return `
        <div class="fuel-stop-card">
          <div class="card-head-row">
            <div>
              <h3>${esc(st.stop_name)}</h3>
              <p class="small muted">${esc(sel.name)} · ${esc(sel.address || sel.location)} ${st.hours_note ? `· ${esc(st.hours_note)}` : ""}</p>
            </div>
            <div class="rating-pill">
              <strong>${money(sel.price_per_gal)}/gal</strong>
              <span>${esc(sel.brand)} · ${esc(sel.octane)} Octane</span>
            </div>
          </div>
          <p class="small">
            <span class="badge badge-blue">Pref Rank #${esc(sel.brand_rank)}</span>
            ${sel.top_tier ? '<span class="badge badge-green">Top Tier Fuel</span>' : '<span class="badge badge-amber">Standard Detergent</span>'}
            ${st.price_override_triggered ? '<span class="badge badge-amber">⚡ &gt;$0.20/gal Price Override Triggered</span>' : '<span class="badge badge-green">✓ Within $0.20 Brand Rule</span>'}
            ${sel.membership_required ? '<span class="badge badge-purple">Club Membership</span>' : ""}
          </p>
          <p class="small" style="margin:8px 0 12px;"><strong>Decision Engine:</strong> ${esc(st.reason)}</p>
          ${altRows ? `
            <div class="table-wrap">
              <table>
                <thead><tr><th>Alternative Brand</th><th>Station</th><th>Grade</th><th>Price</th><th>vs. Cheapest</th><th>$0.20 Rule</th></tr></thead>
                <tbody>${altRows}</tbody>
              </table>
            </div>
          ` : ""}
        </div>
      `;
    })
    .join("");

  $("#tab-fuel").innerHTML = `
    <div class="banner banner-info">
      <div>
        <strong>${esc(vName)} Fuel Arbitrage Policy (Updated for ${esc(cust.active_route_option?.name)} &amp; ${esc(cust.selections.selected_spot_count)} Selected Spots)</strong>
        <div class="small">${esc(fuel.policy_summary)}</div>
      </div>
    </div>

    <div class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Total Miles (Route + Local)</div>
        <div class="kpi-value">${esc(fb.total_miles)} mi</div>
        <div class="kpi-sub">Route: ${esc(fb.route_miles)} mi + Hotel-to-Spots Local: ${esc(fb.estimated_local_miles)} mi</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Fuel Needed (${esc(fb.mpg)} MPG)</div>
        <div class="kpi-value">${esc(fb.gallons_needed)} gal</div>
        <div class="kpi-sub">Tank: ${esc(fb.tank_gallons)} gal (~${esc(fb.full_tank_range_miles)} mi range · refuel ~${esc(fb.safe_refuel_interval_miles)} mi)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Weighted Avg Price</div>
        <div class="kpi-value">${money(fb.average_price_per_gal)}/gal</div>
        <div class="kpi-sub">All stops verified &gt;=${esc(minOct)} octane</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Estimated Fuel Budget</div>
        <div class="kpi-value">${money(fb.estimated_fuel_cost)}</div>
        <div class="kpi-sub">Low ${money(fb.fuel_cost_low)} – High ${money(fb.fuel_cost_high)}</div>
      </div>
    </div>

    ${stopCards}

    <div class="card">
      <h3>Interactive ${esc(vName)} Fuel Arbitrage Tester</h3>
      <p class="small muted">Edit pump prices at any exit to test the Shell &gt; Costco &gt; Walmart &gt; Sam's &gt; Mobil &gt; Exxon + &gt;$0.20/gal override engine live.</p>
      <div class="sandbox-grid">
        <label class="field"><span>Shell 93 (Top Tier) $/gal</span><input id="sbShell93" type="number" step="0.01" value="3.89" /></label>
        <label class="field"><span>Shell 89 $/gal</span><input id="sbShell89" type="number" step="0.01" value="3.62" /></label>
        <label class="field"><span>Costco 93 (Top Tier) $/gal</span><input id="sbCostco93" type="number" step="0.01" value="3.45" /></label>
        <label class="field"><span>Walmart Gas 89 $/gal</span><input id="sbWalmart89" type="number" step="0.01" value="3.49" /></label>
        <label class="field"><span>Sam's Club 89 $/gal</span><input id="sbSams89" type="number" step="0.01" value="3.48" /></label>
        <label class="field"><span>Exxon 89 (Top Tier) $/gal</span><input id="sbExxon89" type="number" step="0.01" value="3.64" /></label>
      </div>
      <button id="runFuelSandboxBtn" class="btn btn-primary" type="button">Evaluate Best Fuel Stop</button>
      <div id="fuelSandboxOut" style="margin-top:12px;"></div>
    </div>
  `;

  $("#runFuelSandboxBtn").addEventListener("click", async () => {
    const candidates = [
      { brand: "Shell", name: "Shell Exit Station", location: "Route Stop", grades: { "89": parseFloat($("#sbShell89").value), "93": parseFloat($("#sbShell93").value) } },
      { brand: "Costco", name: "Costco Warehouse Gas", location: "Route Stop", grades: { "93": parseFloat($("#sbCostco93").value) } },
      { brand: "Walmart Gas", name: "Walmart / Murphy USA", location: "Route Stop", grades: { "89": parseFloat($("#sbWalmart89").value) } },
      { brand: "Sam's Club Gas", name: "Sam's Club Fuel", location: "Route Stop", grades: { "89": parseFloat($("#sbSams89").value) } },
      { brand: "Exxon", name: "Exxon Interstate", location: "Route Stop", grades: { "89": parseFloat($("#sbExxon89").value) } },
    ];
    const resp = await fetch("/api/tools/fuel", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ candidates, min_octane: state.settings.minOctane, max_spread: state.settings.maxSpread }),
    });
    const out = await resp.json();
    const s = out.selected;
    $("#fuelSandboxOut").innerHTML = s
      ? `<div class="banner ${out.price_override_triggered ? "banner-warn" : "banner-good"}">
          <div><strong>Winner: ${esc(s.brand)} (${esc(s.octane)} Octane @ ${money(s.price_per_gal)}/gal)</strong><div class="small">${esc(out.reason)}</div></div>
         </div>`
      : `<div class="banner banner-warn">${esc(out.reason)}</div>`;
  });
}

function renderPlatformBadges(audit) {
  if (!audit || !Array.isArray(audit.platform_breakdown)) return "";
  return audit.platform_breakdown
    .map((p) => `<span class="mini-pill">${esc(p.platform)}: <b>${esc(p.raw_rating)}/${esc(p.scale)}</b> (${p.review_count.toLocaleString()})</span>`)
    .join(" ");
}

function renderHotels(plan, cust) {
  const hotelData = plan.results["hotel-scout-agent"] || {};
  const hotelList = cust.hotels || hotelData.hotels || [];
  const reviewHotels = (plan.results["review-aggregator-agent"] || {}).hotels || [];
  const activeHotelName = cust.selections.selected_hotel_name;

  const cards = hotelList
    .map((h) => {
      const audit = findRating(reviewHotels, h.name);
      const am = h.amenities || {};
      const isAct = h.name === activeHotelName;
      return `
        <div class="hotel-card ${isAct ? "selected-hotel" : ""}">
          <div class="card-head-row">
            <div>
              <h3>
                ${esc(h.name)}
                <span class="badge badge-amber">${esc(h.star_rating)}★</span>
                ${isAct ? '<span class="badge badge-green">✓ Active Base Hotel</span>' : ""}
              </h3>
              <p class="small muted">${esc(h.address || h.location)} · Est. <strong>${money(h.nightly_rate)}/night</strong> (+${Math.round((h.tax_rate || 0.14) * 100)}% tax) · ${esc(h.best_for || "")}</p>
            </div>
            <div style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;">
              <button class="btn ${isAct ? "btn-ghost" : "btn-primary"} btn-sm" type="button" data-pick-hotel="${esc(h.name)}">
                ${isAct ? "✓ Selected" : "Select as My Hotel"}
              </button>
              ${audit ? `
                <div class="rating-pill">
                  <strong>${esc(audit.effective_rating)} / 5.0</strong>
                  <span>Effective (${esc(audit.effective_rating_10)}/10 · ${esc(audit.confidence)})</span>
                </div>
              ` : ""}
            </div>
          </div>

          <p class="small"><strong>Ambiance:</strong> ${esc(h.ambiance)}</p>

          <div class="amenity-grid">
            <div class="amenity-box"><strong>Heated Swimming Pool</strong>${esc(am.heated_pool)}</div>
            <div class="amenity-box"><strong>Breakfast / Restaurant</strong>${esc(am.dining)}</div>
            <div class="amenity-box"><strong>Parking &amp; Wi-Fi</strong>${esc(am.free_parking)} · ${esc(am.free_wifi)}</div>
          </div>

          ${renderAvailabilityCard(h.availability, false, "hotel:" + h.name)}

          ${audit ? `
            <div style="margin-top:10px;">
              <div class="small"><strong>Cross-Platform Recent Audit (${audit.total_reviews.toLocaleString()} reviews · Trend: ${esc(audit.trend)}):</strong></div>
              <div style="margin:6px 0;">${renderPlatformBadges(audit)}</div>
              <div class="grid-2 small" style="margin-top:6px;">
                <div><strong style="color:var(--green);">Recent Pros:</strong> ${(audit.pros || []).map(esc).join(" · ")}</div>
                <div><strong style="color:var(--amber);">Watch-Outs:</strong> ${(audit.red_flags || []).map(esc).join(" · ") || "None flagged"}</div>
              </div>
            </div>
          ` : ""}
        </div>
      `;
    })
    .join("");

  $("#tab-hotels").innerHTML = `
    ${cards}
    ${(hotelData.watch_outs || []).length ? `
      <div class="card">
        <h3>Hotel Verification Watch-Outs</h3>
        <ul class="list-clean">${hotelData.watch_outs.map((w) => `<li>${esc(w)}</li>`).join("")}</ul>
      </div>
    ` : ""}
  `;

  $$("#tab-hotels [data-pick-hotel]").forEach((btn) => {
    btn.addEventListener("click", () => {
      applyCustomization({ selected_hotel_name: btn.dataset.pickHotel }, "destination");
    });
  });
}

function renderDining(plan, cust) {
  const restaurants = cust.restaurants || (plan.results["restaurant-dining-agent"]?.restaurants) || [];
  const reviewRests = (plan.results["review-aggregator-agent"] || {}).restaurants || [];
  const hotelName = cust.selections.selected_hotel_name || "Selected Hotel";
  const prefDietary = cust.preferences?.dietary_options || plan.request.dietary_options || ["Chicken", "Vegetarian (Veg)", "Goat Meat"];
  const dietaryLow = prefDietary.map((d) => d.toLowerCase());
  const wantsSeafood = dietaryLow.some((d) => d.includes("seafood"));

  const seenGroups = [];
  restaurants.forEach((r) => {
    const g = r.cuisine_group || "Other";
    if (!seenGroups.includes(g)) seenGroups.push(g);
  });
  const groups = ["All", ...seenGroups];
  if (state.activeCuisineFilter !== "All" && !seenGroups.includes(state.activeCuisineFilter)) {
    state.activeCuisineFilter = "All";
  }

  const filterBtns = groups
    .map((g) => {
      const count = g === "All" ? restaurants.length : restaurants.filter((r) => (r.cuisine_group || "Other") === g).length;
      if (g !== "All" && count === 0) return "";
      const active = state.activeCuisineFilter === g ? "active" : "";
      return `<button type="button" class="chip-btn ${active}" data-cuisine-filter="${esc(g)}">${esc(g)} (${count})</button>`;
    })
    .join("");

  const visible =
    state.activeCuisineFilter === "All"
      ? restaurants
      : restaurants.filter((r) => (r.cuisine_group || "Other") === state.activeCuisineFilter);

  const cards = visible
    .map((r) => {
      const audit = findRating(reviewRests, r.name);
      const distBadge = r.distance_from_hotel_miles != null && !r.is_stopover
        ? `<span class="badge badge-green">${esc(r.distance_from_hotel_miles)} mi (~${esc(r.drive_minutes_from_hotel)} min from ${esc(hotelName)})</span>`
        : "";
      const dishBoxes = [
        `<div class="dish-box dish-chicken"><strong>Chicken Option</strong>${esc(r.chicken_pick)}</div>`,
        `<div class="dish-box dish-veg"><strong>Vegetarian (Veg) Option</strong>${esc(r.veg_pick)}</div>`,
        wantsSeafood && r.seafood_pick
          ? `<div class="dish-box dish-seafood"><strong>Seafood Option</strong>${esc(r.seafood_pick)}</div>`
          : `<div class="dish-box dish-goat"><strong>Goat / Signature Meat</strong>${esc(r.goat_pick)}</div>`,
      ];
      return `
        <div class="dining-card">
          <div class="card-head-row">
            <div>
              <h3>
                ${esc(r.name)}
                <span class="badge badge-purple">${esc(r.cuisine_group || r.cuisine)}</span>
                <span class="badge badge-blue">${esc(r.price_tier || "$$")}</span>
                ${distBadge}
              </h3>
              <p class="small muted">${esc(r.cuisine)} · ${esc(r.address || r.location)}${r.phone ? ` · 📞 ${esc(r.phone)}` : ""} · Est. ${money(r.avg_per_person || 26)}/person · ${esc(r.ambiance || "")}</p>
            </div>
            ${audit ? `
              <div class="rating-pill">
                <strong>${esc(audit.effective_rating)} / 5.0</strong>
                <span>${audit.total_reviews.toLocaleString()} reviews · ${esc(audit.trend)}</span>
              </div>
            ` : ""}
          </div>
          ${r.user_feedback_summary ? `
            <div class="feedback-quote">
              <strong>💬 User Feedback:</strong> ${esc(r.user_feedback_summary)}
            </div>
          ` : ""}
          <div class="dish-grid">${dishBoxes.join("")}</div>
          ${renderBookingLinks(r.booking_links)}
          ${audit ? `
            <div style="margin-top:8px;">
              ${renderPlatformBadges(audit)}
              ${(audit.red_flags || []).length ? `<p class="small muted" style="margin-top:6px;"><strong>Tip:</strong> ${esc(audit.red_flags.join(" · "))}</p>` : ""}
            </div>
          ` : ""}
        </div>
      `;
    })
    .join("");

  $("#tab-dining").innerHTML = `
    <div class="cuisine-filter-bar">
      <span class="small" style="font-weight:700;">Filter by Cuisine (Matching: ${esc(prefDietary.join(", "))}):</span>
      ${filterBtns}
    </div>
    ${cards || `<div class="card"><p class="muted">No restaurants match this filter.</p></div>`}
  `;

  $$("#tab-dining [data-cuisine-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeCuisineFilter = btn.dataset.cuisineFilter;
      renderDining(plan, cust);
    });
  });
}

function renderItinerary(plan, cust) {
  const itin = plan.results["itinerary-duration-agent"] || {};
  const spotAudits = (plan.results["review-aggregator-agent"] || {}).spots || [];
  const days = cust.custom_itinerary_days || itin.days || [];

  const dayCards = days
    .map((d) => `
      <div class="day-card">
        <div class="card-head-row">
          <div>
            <h3>
              Day ${esc(d.day)}${d.date_label ? ` (${esc(d.date_label)})` : ""} — ${esc(d.title)}
              ${d.nearby_city ? `<span class="badge badge-purple">🏙 ${esc(d.nearby_city)}</span>` : ""}
            </h3>
            ${(d.google_maps_stops || []).length ? `<div class="xs muted" style="margin-top:3px;"><strong>Drive Stops:</strong> ${d.google_maps_stops.map(esc).join(" → ")}</div>` : ""}
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
            ${d.weather ? `<span class="badge badge-blue">${esc(d.weather)}</span>` : ""}
            ${d.google_maps_url ? `
              <a class="book-link primary" href="${esc(d.google_maps_url)}" target="_blank" rel="noopener noreferrer">
                📱 Day ${esc(d.day)} Google Maps ↗
              </a>
              <button type="button" class="btn btn-ghost btn-sm" data-copy-day-map="${esc(d.google_maps_url)}">📋 Copy</button>
            ` : ""}
          </div>
        </div>
        <div class="timeline">
          ${(d.blocks || [])
            .map((b) => {
              const avCls =
                b.availability_severity === "danger"
                  ? "badge-red"
                  : b.availability_severity === "warn"
                    ? "badge-amber"
                    : "badge-green";
              return `
                <div class="timeline-item">
                  <span class="timeline-time">${esc(b.time)}</span>
                  <div>
                    <div class="small">${esc(b.activity)}</div>
                    ${b.availability_status ? `<span class="badge ${avCls}" style="margin-top:4px;">${esc(b.availability_status)}</span>` : ""}
                  </div>
                  <div style="display:flex;flex-direction:column;align-items:flex-end;gap:4px;">
                    <span class="badge badge-purple">${esc(b.tag)}</span>
                    ${b.book_url ? `<a class="book-link primary" style="padding:3px 8px;font-size:0.72rem;" href="${esc(b.book_url)}" target="_blank" rel="noopener noreferrer">${esc(b.book_label || "Book")} ↗</a>` : ""}
                  </div>
                </div>
              `;
            })
            .join("")}
        </div>
      </div>
    `)
    .join("");

  const spotRows = (cust.spots || [])
    .map((sp) => {
      const audit = findRating(spotAudits, sp.name);
      const av = sp.availability || {};
      const avCls = av.severity === "danger" ? "badge-red" : av.severity === "warn" ? "badge-amber" : "badge-green";
      const dist = sp.distance_from_hotel_miles != null && !sp.is_en_route
        ? `${esc(sp.distance_from_hotel_miles)} mi (~${esc(sp.drive_minutes_from_hotel)}m)`
        : "En-route";
      return `
        <tr style="${sp.selected ? "" : "opacity:0.55;"}">
          <td><input type="checkbox" data-table-spot="${esc(sp.name)}" ${sp.selected ? "checked" : ""} /></td>
          <td><strong>${esc(sp.name)}</strong> ${sp.is_scenic ? '<span class="badge badge-green">Scenic</span>' : ""}<div class="xs muted">${esc(sp.area)} · ${esc(sp.category)}</div></td>
          <td>${dist}</td>
          <td>
            <span class="badge ${avCls}">Day ${esc(sp.scheduled_day)} · ${esc(av.date_label || "")}</span>
            <div class="xs muted">${esc(av.status || "")}</div>
            ${renderBookingLinks(av.booking_links, true)}
          </td>
          <td>${audit ? `<strong>${esc(audit.effective_rating)} ★</strong> <span class="xs muted">(${audit.total_reviews.toLocaleString()})</span>` : "—"}</td>
          <td>${sp.ticket_estimate ? money(sp.ticket_estimate) : "Free"}</td>
        </tr>
      `;
    })
    .join("");

  $("#tab-itinerary").innerHTML = `
    <div class="banner banner-good">
      <div>
        <strong>Customized Around ${esc(cust.selections.selected_hotel_name)} + ${esc(cust.active_route_option?.name)}</strong>
        <div class="small">Showing ${esc(cust.selections.selected_spot_count)} selected spots with day-specific availability checks &amp; direct booking links.</div>
      </div>
    </div>
    ${dayCards}
    <div class="card">
      <h3>All Spots — Day Availability, Direct Booking &amp; Effective Ratings</h3>
      <div class="table-wrap">
        <table>
          <thead><tr><th>Include</th><th>Spot</th><th>From Hotel</th><th>Day Availability &amp; Booking</th><th>Rating</th><th>Ticket</th></tr></thead>
          <tbody>${spotRows}</tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <h3>Reservation Checklist</h3>
      <ul class="list-clean">${(itin.reservation_checklist || []).map((c) => `<li>${esc(c)}</li>`).join("")}</ul>
    </div>
  `;

  $$("#tab-itinerary [data-table-spot]").forEach((cb) => {
    cb.addEventListener("change", () => {
      const cur = new Set(state.selections.selected_spot_names);
      if (cb.checked) cur.add(cb.dataset.tableSpot);
      else cur.delete(cb.dataset.tableSpot);
      applyCustomization({ selected_spot_names: Array.from(cur) });
    });
  });

  $$("#tab-itinerary [data-copy-day-map]").forEach((btn) => {
    btn.addEventListener("click", () => {
      copyTextWithFeedback(btn.dataset.copyDayMap, btn, "📋 Copy");
    });
  });
}

function renderBudgetAndTools(plan, cust) {
  const cost = plan.results["cost-estimator-agent"] || {};
  const rb = cust.budget || cost.requested_budget || {};
  const ob = cost.optimal_duration_budget || rb;
  const items = rb.items || {};
  const total = rb.total_expected || 1;

  const bar = (label, amount) => {
    const pct = Math.min(100, Math.round(((amount || 0) / total) * 100));
    return `
      <div class="bar-row">
        <div class="bar-labels"><span>${esc(label)}</span><span>${money(amount)} (${pct}%)</span></div>
        <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
      </div>
    `;
  };

  const vName = cust.preferences?.vehicle_name || plan.request.vehicle_name || "BMW X3";
  const vMpg = cust.preferences?.mpg || plan.request.mpg || 30;
  const dietLabel = (cust.preferences?.dietary_options || plan.request.dietary_options || ["Chicken", "Veg", "Goat"]).slice(0, 3).join("/");

  $("#tab-budget").innerHTML = `
    <div class="grid-2">
      <div class="card">
        <h3>Customized Itemized Cost Breakdown (${esc(rb.days)}d / ${esc(rb.nights)}n · ${esc(rb.travelers)} pax)</h3>
        <p class="xs muted">Reflects <b>${esc(cust.selections.selected_hotel_name)}</b>, <b>${esc(cust.active_route_option?.name)}</b>, and <b>${esc(cust.selections.selected_spot_count)} selected spots</b>.</p>
        <div style="margin-top:14px;">
          ${bar("Transportation (" + (rb.mode === "road" ? `${vName} ${vMpg} MPG Fuel + Tolls` : "Flights + Rental/Transfers") + ")", items.transportation)}
          ${bar("3★+ Lodging (incl. Taxes, $0 Parking)", items.lodging)}
          ${bar(`Dining (${dietLabel}, Breakfast Adjusted)`, items.dining)}
          ${bar("Selected Spot Tickets & Passes", items.attractions)}
          ${bar("Contingency Buffer (10%)", items.contingency_10pct)}
        </div>
        <p class="small" style="margin-top:14px;">
          <strong>Low:</strong> ${money(rb.total_low)} ·
          <strong>Expected:</strong> ${money(rb.total_expected)} (${money(rb.per_person_expected)}/person) ·
          <strong>Comfort High:</strong> ${money(rb.total_high)}
        </p>
        <p class="small muted" style="margin-top:6px;">
          ${esc(rb.hotel_parking_savings_note)} Free breakfast savings applied: ${money(rb.breakfast_savings_applied)}.
        </p>
      </div>

      <div class="card">
        <h3>Duration Comparison &amp; Money-Saving Tips</h3>
        <div class="table-wrap" style="margin-bottom:14px;">
          <table>
            <thead><tr><th>Plan</th><th>Days / Nights</th><th>Expected Total</th><th>Per Person</th></tr></thead>
            <tbody>
              <tr><td><strong>Your Customized Plan</strong></td><td>${esc(rb.days)}d / ${esc(rb.nights)}n</td><td><strong>${money(rb.total_expected)}</strong></td><td>${money(rb.per_person_expected)}</td></tr>
              <tr><td><strong>Recommended Optimal Baseline</strong></td><td>${esc(ob.days)}d / ${esc(ob.nights)}n</td><td><strong>${money(ob.total_expected)}</strong></td><td>${money(ob.per_person_expected)}</td></tr>
            </tbody>
          </table>
        </div>
        <h3>Smart Savings Tips</h3>
        <ul class="list-clean">${(cost.money_saving_tips || []).map((t) => `<li>${esc(t)}</li>`).join("")}</ul>
      </div>
    </div>

    <div class="card">
      <h3>Interactive Cross-Platform Effective Rating Calculator</h3>
      <p class="small muted">Test any hotel, spot, or restaurant across Google (/5), Hotels.com (/10), TripAdvisor (/5), and Booking.com (/10) with recency weighting.</p>
      <div class="sandbox-grid">
        <label class="field"><span>Google Rating (/5)</span><input id="rtGoogle" type="number" step="0.1" max="5" value="4.6" /></label>
        <label class="field"><span>Hotels.com Rating (/10)</span><input id="rtHotels" type="number" step="0.1" max="10" value="9.1" /></label>
        <label class="field"><span>TripAdvisor Rating (/5)</span><input id="rtTA" type="number" step="0.1" max="5" value="4.5" /></label>
        <label class="field"><span>Booking.com Rating (/10)</span><input id="rtBooking" type="number" step="0.1" max="10" value="8.9" /></label>
        <label class="field"><span>Recent 6-12mo Trend</span>
          <select id="rtTrend">
            <option value="improving">Improving</option>
            <option value="stable" selected>Stable</option>
            <option value="mixed">Mixed</option>
            <option value="declining">Declining</option>
          </select>
        </label>
      </div>
      <button id="runRatingSandboxBtn" class="btn btn-primary" type="button">Calculate Effective Rating</button>
      <div id="ratingSandboxOut" style="margin-top:12px;"></div>
    </div>
  `;

  $("#runRatingSandboxBtn").addEventListener("click", async () => {
    const platforms = [
      { platform: "Google", rating: parseFloat($("#rtGoogle").value), scale: 5, review_count: 1500 },
      { platform: "Hotels.com", rating: parseFloat($("#rtHotels").value), scale: 10, review_count: 680 },
      { platform: "TripAdvisor", rating: parseFloat($("#rtTA").value), scale: 5, review_count: 920 },
      { platform: "Booking.com", rating: parseFloat($("#rtBooking").value), scale: 10, review_count: 490 },
    ];
    const resp = await fetch("/api/tools/rating", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ platforms, recent_trend: $("#rtTrend").value }),
    });
    const out = await resp.json();
    $("#ratingSandboxOut").innerHTML = `
      <div class="banner banner-good">
        <div>
          <strong>Effective Rating: ${esc(out.effective_rating)} / 5.0 (${esc(out.effective_rating_10)} / 10)</strong>
          <div class="small">Bayesian baseline: ${esc(out.baseline_bayesian_5)} · ${out.total_reviews.toLocaleString()} reviews across ${esc(out.platform_count)} platforms · Confidence: ${esc(out.confidence)} · Trend: ${esc(out.trend)}</div>
        </div>
      </div>
    `;
  });
}

document.addEventListener("DOMContentLoaded", init);
