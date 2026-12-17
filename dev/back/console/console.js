/* Riveo test console: the Android app's screens wired to the real API, plus a backstage of simulators.
   Plain JS, no build. Every call goes through api() and is shown in the call log. */
"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const store = {
  get: (k, d = null) => { try { const v = localStorage.getItem("riveo." + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set: (k, v) => localStorage.setItem("riveo." + k, JSON.stringify(v)),
  del: (k) => localStorage.removeItem("riveo." + k),
};

const S = {
  base: store.get("base", ""),
  token: store.get("token"),
  userId: store.get("userId"),
  adminKey: store.get("adminKey", ""),
  merchants: store.get("merchants", {}), // merchant_id -> {name, key}
  tab: "explore",
  filter: "all",
  zones: [], events: [], stops: [],
  me: null,
  zone: null,        // zone detail currently open
  passage: null,     // passage on the "Mon passage" screen
  departure: null,   // stop_id chosen as departure (badge)
  lastReading: null,
  pickedPos: null,
  stepError: {},     // step -> {code, message}
  qr: null,          // {zone_id, qr, valid_until}
};

/* ---------- formatting ---------- */
const TZ = "Europe/Paris";
const fmtTime = (iso) => new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: TZ });
const dayKey = (d) => d.toLocaleDateString("fr-CA", { timeZone: TZ });
function fmtDay(iso) {
  const d = new Date(iso), today = new Date(), tomorrow = new Date(Date.now() + 864e5);
  if (dayKey(d) === dayKey(today)) return "Aujourd'hui";
  if (dayKey(d) === dayKey(tomorrow)) return "Demain";
  return d.toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short", timeZone: TZ });
}
const fmtWhen = (iso) => `${fmtDay(iso)} · ${fmtTime(iso)}`;
const euros = (cents) => (cents / 100).toLocaleString("fr-FR", { style: "currency", currency: "EUR" });
const bankLabel = (b) => (b === "right" ? "Rive droite" : "Rive gauche");
const tierClass = (z) => (z.affluence.data_status !== "ok" ? "tu" : "t" + z.affluence.tier);
const KIND = {
  bus: { label: "Bus", icon: "bus", bubble: "sky", color: "#8ED1FC" },
  metro: { label: "Métro", icon: "train-front", bubble: "lav", color: "#C9B6FF" },
  lovelo: { label: "Lovélo", icon: "bike", bubble: "cit", color: "#DBF36A" },
};
const STATUS = {
  open: ["À terminer", "coral"], transport_ok: ["Transport validé", "lav"],
  credited: ["Validé", ""], expired: ["Expiré", "grey"],
};
function distanceM(aLat, aLon, bLat, bLon) {
  const R = 6371000, r = Math.PI / 180;
  const dLat = (bLat - aLat) * r, dLon = (bLon - aLon) * r;
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(aLat * r) * Math.cos(bLat * r) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}
const icons = () => window.lucide && lucide.createIcons();

/* ---------- API + call log ---------- */
class ApiFailure extends Error {
  constructor(code, message, status = 0) { super(message); this.code = code; this.status = status; }
}

async function api(method, path, { body, auth, admin, merchantKey, quiet } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    if (!S.token) throw new ApiFailure("no_user", "Créez d'abord un utilisateur dans les coulisses (Compte et accès).");
    headers.Authorization = "Bearer " + S.token;
  }
  if (admin) {
    if (!S.adminKey) throw new ApiFailure("no_admin_key", "Renseignez la clé d'administration dans les coulisses : le badge et l'écran sont simulés par le serveur.");
    headers["X-Admin-Key"] = S.adminKey;
  }
  if (merchantKey) headers["X-Merchant-Key"] = merchantKey;
  const started = performance.now();
  let res, data = null, text = "";
  try {
    res = await fetch((S.base || "") + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    text = await res.text();
    try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  } catch (e) {
    logCall({ method, path, status: 0, ms: performance.now() - started, headers, body, data: String(e) });
    throw new ApiFailure("network", `API injoignable (${S.base || location.origin}).`);
  }
  if (!quiet || !res.ok) logCall({ method, path, status: res.status, ms: performance.now() - started, headers, body, data });
  if (!res.ok) {
    const message = data && data.message ? data.message
      : data && data.detail ? "Requête refusée par la validation (422) : " + data.detail.map((d) => d.loc.join(".") + " " + d.msg).join(" ; ")
      : `Erreur ${res.status}`;
    throw new ApiFailure(data && data.error ? data.error : "http_" + res.status, message, res.status);
  }
  return data;
}

const mask = (v) => (v.length > 10 ? v.slice(0, 4) + "…" + v.slice(-3) : "•••");
function logCall({ method, path, status, ms, headers, body, data }) {
  const shown = {};
  for (const [k, v] of Object.entries(headers)) {
    shown[k] = k === "Authorization" ? "Bearer " + mask(v.slice(7)) : /Key$/.test(k) ? mask(v) : v;
  }
  const cls = status === 0 || status >= 500 ? "e" : status >= 400 ? "w" : "";
  const li = document.createElement("li");
  li.innerHTML = `<details><summary><span class="m">${esc(method)}</span><span class="p" title="${esc(path)}">${esc(path)}</span>
    <span class="s ${cls}">${status || "—"}</span><span class="t">${Math.round(ms)} ms</span></summary>
    <div class="lbl">En-têtes</div><pre>${esc(JSON.stringify(shown, null, 2))}</pre>
    ${body !== undefined ? `<div class="lbl">Corps envoyé</div><pre>${esc(JSON.stringify(body, null, 2))}</pre>` : ""}
    <div class="lbl">Réponse</div><pre>${esc(typeof data === "string" ? data : JSON.stringify(data, null, 2))}</pre></details>`;
  const log = $("#log");
  log.prepend(li);
  while (log.children.length > 80) log.lastChild.remove();
}

/* ---------- small UI helpers ---------- */
let snackTimer;
function snack(msg) {
  const el = $("#snackbar");
  el.textContent = msg; el.hidden = false;
  clearTimeout(snackTimer); snackTimer = setTimeout(() => (el.hidden = true), 3800);
}
async function busy(btn, fn) {
  btn && btn.classList.add("is-busy");
  try { return await fn(); } finally { btn && btn.classList.remove("is-busy"); }
}
const errHtml = (e) => e ? `<p class="err"><i data-lucide="circle-alert"></i><span>${esc(e.message)} <code>${esc(e.code)}</code></span></p>` : "";

/* ---------- map ---------- */
let map, layers;
function initMap() {
  map = L.map("map", { zoomControl: false, attributionControl: true }).setView([49.4354, 1.089], 13.4);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, attribution: "© OpenStreetMap contributors",
  }).addTo(map);
  layers = { zones: L.layerGroup().addTo(map), events: L.layerGroup().addTo(map), stops: L.layerGroup().addTo(map), me: L.layerGroup().addTo(map) };
  map.on("click", (e) => {
    if (gpsMode() !== "pick") return;
    S.pickedPos = { lat: e.latlng.lat, lon: e.latlng.lng };
    renderGps();
  });
}
const TIER_COLORS = { t1: "#4CAF7A", t2: "#B7CF2E", t3: "#FF7A6B", tu: "#9AA79F" };
function drawMap() {
  layers.zones.clearLayers(); layers.events.clearLayers(); layers.stops.clearLayers();
  for (const z of S.zones) {
    const c = TIER_COLORS[tierClass(z)];
    L.circle([z.lat, z.lon], { radius: z.radius_m, color: c, weight: 2, fillColor: c, fillOpacity: 0.18 })
      .on("click", () => openZone(z.zone_id))
      .bindTooltip(`${z.name} · ×${z.multiplier_preview}`, { direction: "top" })
      .addTo(layers.zones);
  }
  const f = S.filter;
  if (f === "all" || f === "events") {
    for (const ev of S.events) {
      if (ev.lat == null) continue;
      L.marker([ev.lat, ev.lon], { icon: L.divIcon({ className: "", html: '<div class="mk-event"></div>', iconSize: [12, 12] }) })
        .bindPopup(`<strong>${esc(ev.title)}</strong><br>${esc(fmtWhen(ev.begins_at))} – ${esc(fmtTime(ev.ends_at))}<br>${esc(ev.venue_name || "")}
          ${ev.zone_id ? `<br><button class="pop-link" data-zone="${esc(ev.zone_id)}">Voir la zone</button>` : "<br><span>Hors zone Riveo</span>"}`)
        .addTo(layers.events);
    }
  }
  if (f !== "events") {
    for (const s of S.stops) {
      if (f !== "all" && s.kind !== f) continue;
      const k = KIND[s.kind];
      const detail = s.kind === "lovelo"
        ? `${s.bikes_available ?? "?"} vélos · ${s.docks_available ?? "?"} places${s.reported_at ? " · relevé " + fmtTime(s.reported_at) : ""}`
        : (s.lines.length ? "Lignes " + s.lines.join(", ") : "");
      L.circleMarker([s.lat, s.lon], { radius: 5, color: "#12372A", weight: 1.2, fillColor: k.color, fillOpacity: 1 })
        .bindPopup(`<strong>${esc(s.name)}</strong><br>${k.label} · ${bankLabel(s.bank)}<br>${esc(detail)}${s.tag_id ? `<br>Badge ${esc(s.tag_id)}` : ""}`)
        .addTo(layers.stops);
    }
  }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest(".pop-link");
  if (b) { map.closePopup(); openZone(b.dataset.zone); }
});

/* ---------- data loading ---------- */
async function loadCatalog() {
  try {
    const [zones, events, stops] = await Promise.all([
      api("GET", "/zones"), api("GET", "/events?limit=500"), api("GET", "/stops?limit=1000"),
    ]);
    S.zones = zones.sort((a, b) => b.points_preview - a.points_preview || b.events_today - a.events_today);
    S.events = events; S.stops = stops;
    $("#mapFlag").textContent = `${zones.length} zones · ${events.length} événements · ${stops.length} arrêts`;
    drawMap(); renderZoneStrip();
  } catch (e) { snack(e.message); }
}
async function loadMe() {
  if (!S.token) { S.me = null; renderBalance(); return; }
  try { S.me = await api("GET", "/me", { auth: true, quiet: true }); }
  catch (e) { if (e.status === 401) forgetUser(true); }
  renderBalance();
}
async function checkDb() {
  try {
    const h = await api("GET", "/health/db", { quiet: true });
    $("#dbState").innerHTML = `<span class="ok">joignable</span> · ${h.zones} zones · heure base ${esc(fmtTime(h.database_time))}`;
  } catch (e) { $("#dbState").innerHTML = `<span class="ko">${esc(e.message)}</span>`; }
}

/* ---------- data sources (D31) ---------- */
const FIGURE_LABELS = {
  stations_lovelo: "stations Lovélo", releves_lovelo_estimes: "relevés (estimation)", dernier_releve: "dernier relevé",
  evenements: "événements", dates_a_venir: "dates à venir", parkings_velo: "parkings vélo",
  compteurs: "compteurs", heures_estimees: "heures de comptage (estimation)", derniere_heure: "dernière heure comptée",
  version_gtfs: "version du réseau", arrets_estimes: "arrêts (estimation)", horaires_estimes: "horaires (estimation)",
  positions_temps_reel_estimees: "positions temps réel (estimation)",
  zones: "zones", stations_transport: "stations bus et métro", stations_astuce: "dont stations Astuce",
  badges_actifs: "badges actifs", utilisateurs: "utilisateurs", passages: "passages",
};
const fmtFigure = (v) => v == null ? "—" : (typeof v === "string" && /^\d{4}-\d\d-\d\dT/.test(v) ? fmtWhen(v) : typeof v === "number" ? v.toLocaleString("fr-FR") : String(v));
async function loadSources() {
  const box = $("#sources");
  if (!S.adminKey) { box.innerHTML = `<p class="muted small">Collez la clé d'administration pour voir les sources.</p>`; return; }
  try {
    const list = await api("GET", "/admin/sources", { admin: true, quiet: true });
    box.innerHTML = list.map((src) => `
      <div class="source">
        <div class="source-top"><strong>${esc(src.label)}</strong>
          <span class="${src.loaded ? "ok" : "ko"} small">${src.loaded ? "chargé" : "pas encore chargé"} · schéma <code>${esc(src.schema)}</code></span></div>
        ${Object.entries(src.figures).map(([k, v]) => `<div class="kv"><span>${esc(FIGURE_LABELS[k] || k)}</span><code>${esc(fmtFigure(v))}</code></div>`).join("")}
      </div>`).join("");
  } catch (e) { box.innerHTML = errHtml(e); icons(); }
}
async function runSync(btn) {
  await busy(btn, async () => {
    try {
      const r = await api("POST", "/admin/sync", { admin: true });
      snack(`${r.transit_stations ?? 0} stations Astuce, ${r.transit_tags_created + (r.lovelo_tags_created ?? 0)} badges posés`);
      await Promise.all([loadSources(), loadCatalog()]);
    } catch (e) { snack(e.message); }
  });
}

/* ---------- header + tabs ---------- */
function renderBalance() {
  $("#balanceText").textContent = S.me ? `${S.me.balance} pts` : "— pts";
  $("#userId").textContent = S.userId || "aucun";
}
function setTab(tab) {
  S.tab = tab;
  $$(".tab").forEach((t) => t.classList.toggle("is-on", t.dataset.tab === tab));
  for (const v of ["explore", "passages", "wallet", "passage"]) $("#view-" + v).hidden = v !== tab;
  $("#tabbar").hidden = tab === "passage";
  $("#appHead").hidden = tab === "passage";
  if (tab === "explore") setTimeout(() => map.invalidateSize(), 30);
  if (tab === "passages") renderPassages();
  if (tab === "wallet") renderWallet();
}

/* ---------- Explorer ---------- */
function renderZoneStrip() {
  $("#zoneCount").textContent = `${S.zones.length} zones`;
  $("#zoneStrip").innerHTML = S.zones.map((z) => `
    <button class="zone-card" type="button" data-zone="${esc(z.zone_id)}">
      <span class="zc-top"><span class="badge ${z.events_today ? "coral" : ""}">${z.events_today ? `${z.events_today} événement${z.events_today > 1 ? "s" : ""} aujourd'hui` : "Affluence " + esc(z.affluence.label)}</span>
      <span class="zc-mult">×${z.multiplier_preview}</span></span>
      <span class="zc-name">${esc(z.name)}</span>
      <span class="zc-place"><i data-lucide="map-pin"></i>${bankLabel(z.bank)} · rayon ${z.radius_m} m</span>
      <span class="zc-foot"><span>${z.points_preview} points, ${z.base_points * (z.multiplier_preview + 1)} depuis l'autre rive</span><i data-lucide="arrow-right"></i></span>
    </button>`).join("");
  icons();
}

function affluenceCard(z, tierOverride) {
  const a = z.affluence, tier = tierOverride ?? z.multiplier_preview;
  const notes = {
    ok: `${a.live_arrivals ?? 0} arrivées de vélos sur 1 h, ${a.reference_arrivals ?? 0} d'habitude à cette heure`,
    no_station: "Aucune station Lovélo dans la zone : affluence inconnue, ×1",
    stale: "Aucun relevé Lovélo depuis 1 h : affluence inconnue, ×1",
    no_history: "Moins de 2 semaines d'historique : affluence inconnue, ×1",
  };
  return `<div class="affluence"><div class="aff-main">
      <span class="aff-kicker">${tierOverride != null ? "PALIER FIGÉ À L'OUVERTURE" : "LA ZONE EN CE MOMENT"}</span>
      <span class="aff-title">Affluence ${esc(a.label)}</span>
      <span class="aff-calc">${z.base_points} points × ${tier} = ${z.base_points * tier} points</span>
      <span class="aff-note">${esc(notes[a.data_status] || "")}</span>
    </div><span class="aff-mult">×${tier}</span></div>`;
}

function stopRow(s, extra = "") {
  const k = KIND[s.kind];
  const detail = s.kind === "lovelo"
    ? `${s.bikes_available ?? "?"} vélos · ${s.docks_available ?? "?"} places`
    : (s.lines.length ? "Lignes " + s.lines.join(", ") : k.label);
  return `<div class="stop-row"><span class="bubble ${k.bubble}"><i data-lucide="${k.icon}"></i></span>
    <span class="li-main"><strong>${esc(s.name)}</strong><span>${esc(detail)}${s.distance_m != null ? " · " + Math.round(s.distance_m) + " m" : ""}${extra}</span></span>
    ${s.tag_id ? '<span class="badge lav" title="Badge NFC posé">NFC</span>' : ""}</div>`;
}

async function openZone(zoneId) {
  try {
    const z = await api("GET", "/zones/" + encodeURIComponent(zoneId));
    S.zone = z; S.pickedPos = null;
    renderGps(); refreshQr();
    const sheet = $("#sheet");
    sheet.innerHTML = `<div class="sheet-grip"></div>
      <div class="p-top"><span class="badge coral">${bankLabel(z.bank)}</span><span class="small"><strong>Rayon ${z.radius_m} m</strong></span></div>
      <h2>${esc(z.name)}</h2>
      ${z.description ? `<p class="muted">${esc(z.description)}</p>` : ""}
      ${affluenceCard(z)}
      <div class="section-title">Événements</div>
      <div>${z.events.length ? z.events.map((ev) => `<div class="ev-row"><span class="ev-time">${esc(fmtTime(ev.begins_at))}<span>${esc(fmtDay(ev.begins_at))}</span></span>
        <span class="li-main"><strong>${esc(ev.title)}</strong><span>${esc(ev.venue_name || ev.address || "")}${ev.keywords.length ? " · " + esc(ev.keywords.slice(0, 3).join(", ")) : ""}</span></span></div>`).join("")
        : '<p class="muted small">Aucun événement aujourd\'hui ni demain. Le passage reste récompensé.</p>'}</div>
      <div class="section-title">Pour vous y rendre</div>
      <div class="stack" style="padding:0;gap:8px">${z.stops.slice(0, 8).map((s) => stopRow(s)).join("") || '<p class="muted small">Aucun arrêt à proximité.</p>'}</div>
      <p class="fine">Votre passage dans la zone est récompensé. Aucune participation à l'événement n'est vérifiée.</p>
      <button class="btn big" id="startPassage" type="button">Valider mon passage <i data-lucide="arrow-right"></i></button>`;
    $("#sheetScrim").hidden = false; sheet.hidden = false; sheet.scrollTop = 0;
    icons();
    $("#startPassage").onclick = (e) => busy(e.currentTarget, startPassage);
    map.flyTo([z.lat, z.lon], 15, { duration: 0.6 });
  } catch (e) { snack(e.message); }
}
function closeSheet() { $("#sheet").hidden = true; $("#sheetScrim").hidden = true; }
$("#sheetScrim").onclick = closeSheet;

/* ---------- Mon passage ---------- */
async function startPassage() {
  try {
    const p = await api("POST", "/passages", { auth: true, body: { zone_id: S.zone.zone_id } });
    closeSheet(); showPassage(p);
  } catch (e) { snack(e.message); }
}

async function openPassage(p) {
  if (!S.zone || S.zone.zone_id !== p.zone_id) {
    try { S.zone = await api("GET", "/zones/" + encodeURIComponent(p.zone_id)); S.pickedPos = null; renderGps(); refreshQr(); }
    catch (e) { snack(e.message); return; }
  }
  showPassage(p);
}

function showPassage(p) {
  if (S.tab !== "passage") S.prevTab = S.tab; // back button returns there
  S.passage = p; S.stepError = {};
  if (!S.departure || !S.stops.some((s) => s.stop_id === S.departure && s.tag_id)) {
    const tagged = S.stops.filter((s) => s.tag_id);
    tagged.sort((a, b) => distanceM(S.zone.lat, S.zone.lon, a.lat, a.lon) - distanceM(S.zone.lat, S.zone.lon, b.lat, b.lon));
    S.departure = tagged[0] ? tagged[0].stop_id : null;
  }
  setTab("passage"); renderPassage();
}

function departureOptions(z) {
  const tagged = S.stops.filter((s) => s.tag_id);
  const groups = { other: [], same: [] };
  for (const s of tagged) groups[s.bank !== z.bank ? "other" : "same"].push(s);
  const opt = (s) => `<option value="${esc(s.stop_id)}" ${s.stop_id === S.departure ? "selected" : ""}>${KIND[s.kind].label} · ${esc(s.name)} (${Math.round(distanceM(z.lat, z.lon, s.lat, s.lon) / 100) / 10} km)</option>`;
  const by = (a, b) => a.name.localeCompare(b.name, "fr");
  return `<optgroup label="${bankLabel(z.bank === "right" ? "left" : "right")} : autre rive, +1 au multiplicateur">${groups.other.sort(by).map(opt).join("")}</optgroup>
          <optgroup label="${bankLabel(z.bank)} : même rive">${groups.same.sort(by).map(opt).join("")}</optgroup>`;
}

function renderPassage() {
  const p = S.passage, z = S.zone;
  const credited = p.status === "credited", expired = p.status === "expired";
  const tOk = !!p.transport, closed = credited || expired;
  const dep = S.stops.find((s) => s.stop_id === S.departure);
  const t = p.transport;
  $("#view-passage").innerHTML = `<div class="pass">
    <div class="pass-bar"><button class="icon-btn" id="passBack" type="button" aria-label="Retour"><i data-lucide="arrow-left"></i></button><strong>Mon passage</strong></div>
    <span class="badge">${esc(p.zone_name)} · ${bankLabel(z.bank)}</span>
    <h1 class="pass-title">${credited ? "Bien joué,<br>vous faites bouger Rouen." : expired ? "Ce passage<br>a expiré." : "Deux gestes,<br>un passage récompensé."}</h1>
    <p class="muted">Ouvert ${esc(fmtWhen(p.opened_at))} · ${closed ? (credited ? "crédité " + esc(fmtTime(p.credited_at)) : "sans points") : "expire à " + esc(fmtTime(p.expires_at))}</p>
    ${credited ? `<div class="win"><i data-lucide="circle-check" style="width:46px;height:46px"></i><b>+${p.points}</b><span>points ajoutés à votre solde</span>
      <span class="small">${p.base_points} points × multiplicateur ${p.multiplier}${t && t.crossing_bonus ? " (palier " + p.affluence.tier + " + 1 autre rive)" : ""}</span></div>` : ""}

    <div class="step ${tOk ? "done" : ""} ${closed && !tOk ? "locked" : ""}">
      <div class="step-top"><span class="bubble ${tOk ? "" : "lav"}"><i data-lucide="${tOk ? "check" : "nfc"}"></i></span>
        <span class="li-main"><strong>Valider mon transport</strong><span>${tOk
          ? `Validé ${esc(fmtTime(t.at))} · ${esc((S.stops.find((s) => s.stop_id === t.stop_id) || {}).name || t.stop_id)}${t.crossing_bonus ? " · autre rive +1" : ""}`
          : "Au départ, approchez le téléphone du badge Riveo de l'arrêt."}</span></span><span class="step-num">01</span></div>
      ${!tOk && !closed ? `<label class="field"><span>Arrêt de départ (badge NFC)</span><select id="depSelect">${departureOptions(z)}</select></label>
        ${dep ? `<p class="fine">${dep.bank !== z.bank ? "Départ de l'autre rive : +1 au multiplicateur." : "Même rive que la zone : pas de bonus."}</p>` : ""}
        <button class="btn outline" id="readTag" type="button">Lire le badge NFC</button>${errHtml(S.stepError.transport)}` : ""}
    </div>

    <div class="step ${credited ? "done" : ""} ${!tOk && !credited ? "locked" : ""}">
      <div class="step-top"><span class="bubble ${credited ? "" : "lav"}"><i data-lucide="${credited ? "check" : "scan-qr-code"}"></i></span>
        <span class="li-main"><strong>Confirmer ma présence</strong><span>${credited ? "Validé " + esc(fmtTime(p.presence_at))
          : tOk ? "Dans la zone, scannez le QR de l'écran Riveo, dans l'heure qui suit le transport." : "Après le transport : le serveur refuse la présence d'abord."}</span></span><span class="step-num">02</span></div>
      ${!credited && !expired ? `<button class="btn outline" id="scanQr" type="button">Scanner le QR code</button>
        <p class="fine" id="posLine"></p>${errHtml(S.stepError.presence)}` : ""}
    </div>

    ${credited ? `<button class="btn big" id="toWallet" type="button">Voir mes points <i data-lucide="arrow-right"></i></button>`
      : `${affluenceCard(z, p.affluence.tier)}<p class="fine">Le palier d'affluence est figé à l'ouverture du passage ; le bonus de rive est figé au transport. Un crédit par zone et par jour, trois par jour au plus.</p>`}
  </div>`;
  icons();
  $("#passBack").onclick = () => setTab(S.prevTab || "explore");
  const sel = $("#depSelect");
  if (sel) sel.onchange = () => { S.departure = sel.value; renderPassage(); };
  const rt = $("#readTag"); if (rt) rt.onclick = (e) => busy(e.currentTarget, readTag);
  const sq = $("#scanQr"); if (sq) sq.onclick = (e) => busy(e.currentTarget, scanQr);
  const tw = $("#toWallet"); if (tw) tw.onclick = () => setTab("wallet");
  renderGps();
}

async function sendTransport(reading) {
  try {
    const p = await api("POST", `/passages/${S.passage.passage_id}/transport`, { auth: true, body: reading });
    S.passage = p; S.stepError.transport = null;
    snack(p.transport.crossing_bonus ? "Transport validé · autre rive, +1 au multiplicateur" : "Transport validé");
  } catch (e) { S.stepError.transport = e; }
  if (S.tab === "passage") renderPassage();
}

async function readTag() {
  const stop = S.stops.find((s) => s.stop_id === S.departure);
  if (!stop) { S.stepError.transport = new ApiFailure("no_stop", "Choisissez un arrêt équipé d'un badge."); return renderPassage(); }
  try {
    const r = await api("POST", `/admin/tags/${encodeURIComponent(stop.tag_id)}/tap`, { admin: true });
    S.lastReading = { tag_id: r.tag_id, counter: r.counter, signature: r.signature, stop: stop.name };
    renderReading();
    await sendTransport({ tag_id: r.tag_id, counter: r.counter, signature: r.signature });
  } catch (e) { S.stepError.transport = e; renderPassage(); }
}

function phonePosition() {
  const z = S.zone; if (!z) return null;
  const mode = gpsMode();
  const north = (m) => ({ lat: z.lat + m / 111320, lon: z.lon });
  if (mode === "edge") return north(z.radius_m + 40);
  if (mode === "out") return north(z.radius_m + 500);
  if (mode === "pick") return S.pickedPos || { lat: z.lat, lon: z.lon };
  return { lat: z.lat, lon: z.lon };
}

async function scanQr() {
  const pos = phonePosition();
  try {
    let qr;
    const mode = $("#qrMode").value;
    if (mode === "fake") qr = `riveo:zone:${S.zone.zone_id}:AAAAAAAA`;
    else {
      const target = mode === "other" ? (S.zones.find((z) => z.zone_id !== S.zone.zone_id) || S.zone).zone_id : S.zone.zone_id;
      qr = (await api("GET", `/admin/zones/${encodeURIComponent(target)}/display-code`, { admin: true })).qr;
    }
    const p = await api("POST", `/passages/${S.passage.passage_id}/presence`, { auth: true, body: { qr, lat: pos.lat, lon: pos.lon } });
    S.passage = p; S.stepError.presence = null;
    await loadMe();
    snack(`+${p.points} points`);
  } catch (e) { S.stepError.presence = e; }
  renderPassage();
}

/* ---------- Mes passages ---------- */
async function renderPassages() {
  const box = $("#passageList");
  if (!S.token) { box.innerHTML = emptyCard("compass", "Votre premier passage vous attend", "Créez un utilisateur dans les coulisses, puis choisissez une zone sur la carte."); return icons(); }
  try {
    const list = await api("GET", "/me/passages", { auth: true });
    S.passageCache = list;
    box.innerHTML = list.length ? list.map((p, i) => {
      const [label, cls] = STATUS[p.status];
      return `<button class="p-card" type="button" data-i="${i}">
        <span class="p-top"><span class="badge ${cls}">${label}</span><strong>${p.status === "credited" ? "+" + p.points + " pts" : "×" + p.multiplier}</strong></span>
        <span class="p-title">${esc(p.zone_name)}</span>
        <span class="muted small">${esc(fmtWhen(p.opened_at))}</span>
        <span class="p-steps">Transport ${p.transport ? "✓" + (p.transport.crossing_bonus ? " (autre rive)" : "") : "à valider"} · Présence ${p.presence_at ? "✓" : "à valider"}</span>
      </button>`;
    }).join("") : emptyCard("compass", "Votre premier passage vous attend", "Choisissez une zone sur la carte, puis validez votre transport et votre présence.");
    $$(".p-card", box).forEach((b) => (b.onclick = () => openPassage(S.passageCache[+b.dataset.i])));
  } catch (e) { box.innerHTML = errHtml(e); }
  icons();
}
const emptyCard = (icon, title, text) => `<div class="empty"><i data-lucide="${icon}"></i><strong>${esc(title)}</strong><span class="muted small">${esc(text)}</span></div>`;

/* ---------- Mes points ---------- */
async function renderWallet() {
  const box = $("#walletBody");
  if (!S.token) { box.innerHTML = emptyCard("sparkles", "Tout commence par une sortie", "Créez un utilisateur dans les coulisses : vos points apparaîtront ici après un passage validé."); return icons(); }
  try {
    const [pts, offers, vouchers] = await Promise.all([
      api("GET", "/me/points", { auth: true }), api("GET", "/offers"), api("GET", "/me/vouchers", { auth: true }),
    ]);
    S.me = { ...(S.me || {}), balance: pts.balance }; renderBalance();
    const credits = pts.history.filter((h) => h.reason === "passage").length;
    const affordable = offers.filter((o) => o.active).sort((a, b) => a.points_cost - b.points_cost);
    box.innerHTML = `
      <div class="balance-card"><span class="label">VOTRE SOLDE RIVEO</span>
        <div class="balance-num"><b>${pts.balance}</b><span>points</span></div>
        <span class="small">${credits} passage${credits > 1 ? "s" : ""} validé${credits > 1 ? "s" : ""}</span></div>

      <div class="section-title">Mes bons</div>
      <div class="stack" style="padding:0">${vouchers.length ? vouchers.map((v) => `<div class="voucher ${v.status !== "issued" ? "done" : ""}">
          <span class="p-top"><span class="badge ${v.status === "issued" ? "citron" : "grey"}">${{ issued: "À utiliser", redeemed: "Encaissé", expired: "Expiré" }[v.status]}</span><strong>${euros(v.value_cents)}</strong></span>
          <span class="voucher-code">${esc(v.code)}</span>
          <span class="small muted">${esc(v.title)} · ${esc(v.merchant_name)} · ${v.status === "redeemed" ? "encaissé " + esc(fmtWhen(v.redeemed_at)) : "jusqu'au " + new Date(v.expires_at).toLocaleDateString("fr-FR")}</span>
          ${v.status === "issued" ? `<button class="btn ghost sm" type="button" data-present="${esc(v.code)}" data-merchant="${esc(v.merchant_id)}">Présenter en caisse</button>` : ""}
        </div>`).join("") : '<p class="muted small">Aucun bon pour l\'instant.</p>'}</div>

      <div class="section-title">Échanger mes points</div>
      <div>${affordable.slice(0, 8).map((o) => `<div class="line-item"><span class="bubble coral"><i data-lucide="gift"></i></span>
          <span class="li-main"><strong>${esc(o.title)}</strong><span>${esc(o.merchant_name)} · ${esc(o.category)} · ${euros(o.value_cents)}</span></span>
          <button class="btn sm ${pts.balance >= o.points_cost ? "" : "ghost"}" type="button" data-offer="${esc(o.offer_id)}" ${pts.balance >= o.points_cost ? "" : "disabled"}>${o.points_cost} pts</button></div>`).join("")}
        <p class="fine">${affordable.length} offres actives, les moins chères d'abord (8 affichées). Un bon vaut 30 jours.</p></div>

      <div class="section-title">Historique</div>
      <div>${pts.history.length ? pts.history.map((h) => `<div class="line-item"><span class="bubble ${h.amount > 0 ? "" : "coral"}"><i data-lucide="${h.amount > 0 ? "check" : "gift"}"></i></span>
          <span class="li-main"><strong>${esc(h.label || h.reason)}</strong><span>${esc(fmtWhen(h.created_at))}${h.multiplier ? " · ×" + h.multiplier : ""}</span></span>
          <span class="li-amt ${h.amount < 0 ? "neg" : ""}">${h.amount > 0 ? "+" : ""}${h.amount}</span></div>`).join("") : '<p class="muted small">Vos points apparaîtront ici après un passage validé.</p>'}</div>`;
    $$("[data-offer]", box).forEach((b) => (b.onclick = () => busy(b, async () => {
      try { const v = await api("POST", "/me/vouchers", { auth: true, body: { offer_id: b.dataset.offer } }); snack(`Bon ${v.code} émis`); await loadMe(); renderWallet(); }
      catch (e) { snack(e.message); }
    })));
    $$("[data-present]", box).forEach((b) => (b.onclick = () => {
      $("#tillCode").value = b.dataset.present;
      if (S.merchants[b.dataset.merchant]) $("#tillMerchant").value = b.dataset.merchant;
      else $("#tillMerchant").value = "";
      $("#tillResult").innerHTML = S.merchants[b.dataset.merchant] ? "Code reporté dans la caisse." : "Code reporté. La clé de ce commerce n'est pas connue ici : collez-la, ou utilisez un commerce de test.";
      $("#sec-till").scrollIntoView({ behavior: "smooth", block: "center" });
    }));
  } catch (e) { box.innerHTML = errHtml(e); }
  icons();
}

/* ---------- Backstage ---------- */
const gpsMode = () => ($("input[name=gps]:checked") || {}).value || "center";
function renderGps() {
  const z = S.zone, el = $("#gpsText");
  layers && layers.me.clearLayers();
  if (!z) { el.textContent = "Ouvrez une zone pour situer le téléphone."; return; }
  const pos = phonePosition(), d = distanceM(z.lat, z.lon, pos.lat, pos.lon);
  const inside = d <= z.radius_m + 50;
  el.innerHTML = `${pos.lat.toFixed(5)}, ${pos.lon.toFixed(5)} · <strong>${Math.round(d)} m</strong> du centre de ${esc(z.name)} ·
    <span class="${inside ? "ok" : "ko"}">${inside ? "accepté (rayon + 50 m)" : "refusé : hors zone"}</span>${gpsMode() === "pick" && !S.pickedPos ? " · cliquez sur la carte" : ""}`;
  const line = $("#posLine"); if (line) line.innerHTML = `Position envoyée : ${Math.round(d)} m du centre (${inside ? "dans la zone" : "hors zone"}).`;
  L.circleMarker([pos.lat, pos.lon], { radius: 7, color: "#fff", weight: 3, fillColor: "#12372A", fillOpacity: 1 }).bindTooltip("Téléphone").addTo(layers.me);
}
$$("input[name=gps]").forEach((r) => (r.onchange = () => { renderGps(); if (gpsMode() === "pick") snack("Cliquez sur la carte (onglet Explorer) pour placer le téléphone."); }));

function renderReading() {
  const r = S.lastReading;
  $("#reading").innerHTML = r ? `<span class="small">${esc(r.stop)}</span>
    <code>tag ${esc(r.tag_id)} · compteur ${r.counter}</code><code>signature ${esc(r.signature)}</code>` : '<span class="muted small">Aucune lecture.</span>';
  $("#replayTag").disabled = $("#forgeTag").disabled = !r;
}
$("#replayTag").onclick = async () => {
  if (!S.passage) return snack("Ouvrez un passage pour rejouer la lecture.");
  const { tag_id, counter, signature } = S.lastReading;
  await sendTransport({ tag_id, counter, signature });
  if (S.stepError.transport) snack(S.stepError.transport.message);
};
$("#forgeTag").onclick = async () => {
  if (!S.passage) return snack("Ouvrez un passage pour tester une signature fausse.");
  const { tag_id, counter, signature } = S.lastReading;
  const forged = (signature[0] === "A" ? "B" : "A") + signature.slice(1);
  await sendTransport({ tag_id, counter: counter + 1, signature: forged });
  if (S.stepError.transport) snack(S.stepError.transport.message);
};

let qrTimer;
async function refreshQr() {
  clearTimeout(qrTimer);
  const box = $("#qrScreen");
  if (!S.zone) return;
  if (!S.adminKey) { box.innerHTML = '<span class="muted small">Renseignez la clé d\'administration pour afficher l\'écran de la zone.</span>'; return; }
  try {
    S.qr = await api("GET", `/admin/zones/${encodeURIComponent(S.zone.zone_id)}/display-code`, { admin: true, quiet: true });
    tickQr();
  } catch (e) { box.innerHTML = errHtml(e); icons(); }
}
function tickQr() {
  const q = S.qr; if (!q) return;
  const left = Math.max(0, Math.ceil((new Date(q.valid_until) - Date.now()) / 1000));
  const c = 2 * Math.PI * 19;
  $("#qrScreen").innerHTML = `<svg class="qr-ring" viewBox="0 0 46 46" aria-label="${left} secondes"><circle class="bg" cx="23" cy="23" r="19"/>
    <circle class="fg" cx="23" cy="23" r="19" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - left / 30)}"/><text x="23" y="27" text-anchor="middle">${left}</text></svg>
    <span><span class="small muted">Écran de ${esc(S.zone.name)} · nouveau code toutes les 30 s (le précédent reste accepté 30 s)</span><br><span class="qr-code">${esc(q.qr)}</span></span>`;
  qrTimer = left <= 0 ? setTimeout(refreshQr, 400) : setTimeout(tickQr, 1000);
}

function renderTillMerchants() {
  const sel = $("#tillMerchant");
  const entries = Object.entries(S.merchants);
  sel.innerHTML = `<option value="">Clé collée ci-dessous</option>` + entries.map(([id, m]) => `<option value="${esc(id)}">${esc(m.name)}</option>`).join("");
  if (entries.length) sel.value = entries[entries.length - 1][0];
}
$("#newMerchant").onclick = (e) => busy(e.currentTarget, async () => {
  try {
    const stamp = new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
    const m = await api("POST", "/admin/merchants", { admin: true, body: { name: `Commerce de test ${stamp}`, category: "test", address: "Rouen", lat: 49.4432, lon: 1.0999 } });
    await api("POST", "/admin/offers", { admin: true, body: { merchant_id: m.merchant_id, title: "Bon de test 3 €", value_cents: 300, points_cost: 100 } });
    S.merchants[m.merchant_id] = { name: `Commerce de test ${stamp}`, key: m.api_key };
    store.set("merchants", S.merchants); renderTillMerchants();
    $("#tillResult").innerHTML = `<span class="ok">Commerce créé, offre « Bon de test 3 € » à 100 points.</span> Elle apparaît dans Mes points.`;
    if (S.tab === "wallet") renderWallet();
  } catch (err) { $("#tillResult").innerHTML = errHtml(err); icons(); }
});
$("#redeem").onclick = (e) => busy(e.currentTarget, async () => {
  const id = $("#tillMerchant").value;
  const key = id ? S.merchants[id].key : $("#tillKey").value.trim();
  const code = $("#tillCode").value.trim();
  const out = $("#tillResult");
  if (!key) { out.innerHTML = '<span class="ko">Choisissez un commerce ou collez sa clé.</span>'; return; }
  if (!code) { out.innerHTML = '<span class="ko">Saisissez le code du bon.</span>'; return; }
  try {
    const v = await api("POST", `/merchant/vouchers/${encodeURIComponent(code)}/redeem`, { merchantKey: key });
    out.innerHTML = `<span class="ok">Encaissé : ${esc(v.title)}, ${euros(v.value_cents)}.</span> Un deuxième encaissement sera refusé.`;
    if (S.tab === "wallet") renderWallet();
  } catch (err) { out.innerHTML = errHtml(err); icons(); }
});

async function newUser(btn) {
  await busy(btn, async () => {
    try {
      const u = await api("POST", "/users");
      S.token = u.token; S.userId = u.user_id;
      store.set("token", u.token); store.set("userId", u.user_id);
      await loadMe(); snack("Nouvel utilisateur créé : solde 0.");
      if (S.tab !== "explore" && S.tab !== "passage") setTab(S.tab);
    } catch (e) { snack(e.message); }
  });
}
function forgetUser(silent) {
  S.token = S.userId = S.me = null; store.del("token"); store.del("userId");
  renderBalance(); if (!silent) snack("Compte oublié sur ce navigateur.");
  if (S.tab === "passage") setTab("explore"); else setTab(S.tab);
}
$("#newUser").onclick = (e) => newUser(e.currentTarget);
$("#forgetUser").onclick = () => forgetUser(false);
$("#adminKey").value = S.adminKey;
$("#adminKey").onchange = () => { S.adminKey = $("#adminKey").value.trim(); store.set("adminKey", S.adminKey); refreshQr(); loadSources(); };
$("#refreshSources").onclick = () => loadSources();
$("#runSync").onclick = (e) => runSync(e.currentTarget);
$("#apiBase").value = S.base;
$("#apiBase").onchange = () => { S.base = $("#apiBase").value.trim().replace(/\/$/, ""); store.set("base", S.base); boot(); };
$$("[data-toggle]").forEach((b) => (b.onclick = () => {
  const input = $("#" + b.dataset.toggle), show = input.type === "password";
  input.type = show ? "text" : "password";
  b.setAttribute("aria-label", show ? "Masquer la clé" : "Afficher la clé");
  b.innerHTML = `<i data-lucide="${show ? "eye-off" : "eye"}"></i>`; icons();
}));
$("#clearLog").onclick = () => ($("#log").innerHTML = "");

/* ---------- wiring ---------- */
$$(".tab").forEach((t) => (t.onclick = () => setTab(t.dataset.tab)));
$("#balancePill").onclick = () => setTab("wallet");
$$(".chip").forEach((c) => (c.onclick = () => {
  S.filter = c.dataset.filter;
  $$(".chip").forEach((x) => x.classList.toggle("is-on", x === c));
  drawMap();
}));
$("#zoneStrip").addEventListener("click", (e) => { const b = e.target.closest("[data-zone]"); if (b) openZone(b.dataset.zone); });

async function boot() {
  await Promise.all([checkDb(), loadCatalog(), loadMe(), loadSources()]);
}
initMap(); renderTillMerchants(); renderReading(); icons(); boot();
