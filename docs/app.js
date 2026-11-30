"use strict";
/* Gramleagues – Website. Liest data/league.json (vom Bot geschrieben). */

const POS_NAME = { GK: "Torwart", LB: "Linker Verteidiger", RB: "Rechter Verteidiger", CB: "Innenverteidiger", CM: "Zentrales Mittelfeld", LW: "Linker Flügel", RW: "Rechter Flügel", ST: "Sturm" };
const POS_KURZ = { GK: "TW", LB: "LV", RB: "RV", CB: "IV", CM: "ZM", LW: "LF", RW: "RF", ST: "ST" };
const pk = (p) => POS_KURZ[p] || p;
const FORMATION = { GK: [0.07, 0.5], LB: [0.29, 0.12], CB1: [0.2, 0.39], CB2: [0.2, 0.61], RB: [0.29, 0.88], CM1: [0.48, 0.26], CM2: [0.43, 0.5], CM3: [0.48, 0.74], LW: [0.74, 0.16], ST: [0.81, 0.5], RW: [0.74, 0.84] };
const FARBEN = ["#00C46A", "#FF4D6D", "#00B4D8", "#F2B705", "#9B5DE5", "#FF8C42", "#3DDC97", "#F15BB5", "#4CC9F0", "#C3F73A"];
const app = document.getElementById("app");
let D = null;
let uhr = null;

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const zahl = (n) => Number(n || 0).toLocaleString("de-CH");
const team = (id) => D.teams.find((t) => t.id === id);
const teamName = (id) => (team(id) || {}).name || "–";
function farbe(t) {
  let h = 0;
  for (const c of t.name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return FARBEN[h % FARBEN.length];
}
const zeit = (iso) => new Date(iso);
const offen = (key) => D.saison && Date.now() >= zeit(D.saison.reveal[key]).getTime();
const datum = (iso) => zeit(iso).toLocaleString("de-CH", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Zurich" });
const lvl = (p) => `<span class="lvl l${Math.min(5, Math.max(1, Math.ceil(p / 5)))}" title="${p} Punkte">${p}</span>`;
const igLink = (u) => `<a href="https://www.instagram.com/${encodeURIComponent(u)}/" target="_blank" rel="noopener">@${esc(u)}</a>`;

async function laden() {
  try {
    const r = await fetch("data/league.json?t=" + Date.now(), { cache: "no-store" });
    D = await r.json();
  } catch (e) {
    app.innerHTML = `<p>Die Ligadaten konnten nicht geladen werden. Bitte versuche es später nochmal.</p>`;
    return;
  }
  document.getElementById("demo").hidden = !D.demo;
  document.getElementById("stand").textContent = "Stand: " + datum(D.stand);
  route();
}

/* ---------- Routing ---------- */
function route() {
  if (!D) return;
  clearInterval(uhr);
  const teile = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
  const [seite, a, b] = teile;
  document.querySelectorAll("[data-nav]").forEach((n) => n.classList.toggle("aktiv", n.dataset.nav === (seite || "start") || (seite === "team" && n.dataset.nav === "start")));
  if (seite === "team" && team(a)) seiteTeam(team(a), b);
  else if (seite === "turnier") seiteTurnier();
  else if (seite === "suche") seiteSuche(a || "");
  else if (seite === "regeln") seiteRegeln();
  else if (seite === "archiv") seiteArchiv();
  else seiteStart();
  if (seite) window.scrollTo(0, 0);
}
window.addEventListener("hashchange", route);
document.getElementById("suchform").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = document.getElementById("suchfeld").value.trim().replace(/^@/, "");
  if (q) location.hash = "#/suche/" + encodeURIComponent(q);
});

/* ---------- Status ---------- */
function statusBox() {
  const s = D.saison;
  if (D.status === "anmeldung") {
    return `<div class="status"><span class="punkt"></span><span>Anmeldung offen ·</span>
      <span class="countdown" data-bis="${esc(s.anmeldeschluss)}"></span><span class="leise">bis Anmeldeschluss</span></div>`;
  }
  if (D.status === "turnier" && D.turnier) {
    if (offen("final") && D.turnier.meister) {
      return `<div class="status"><span class="punkt gold"></span><span>Meister der Saison ${s.nr}: <b>${esc(teamName(D.turnier.meister))}</b></span><a href="#/turnier">Zum Turnier</a></div>`;
    }
    const naechst = !offen("gruppen") ? ["Gruppenphase", s.reveal.gruppen] : !offen("playoffs") ? ["Playoffs", s.reveal.playoffs] : ["Finale", s.reveal.final];
    return `<div class="status"><span class="punkt gold"></span><span>Spieltag! ${naechst[0]} in</span><span class="countdown" data-bis="${esc(naechst[1])}"></span><a href="#/turnier">Zum Turnier</a></div>`;
  }
  const n = D.naechste_saison;
  return `<div class="status"><span class="punkt"></span><span>Die nächste Saison startet bald. Anmeldeschluss: ${n ? datum(n.anmeldeschluss) : "vorletzter Tag des Monats, 23:59"}</span></div>`;
}

function uhrStarten() {
  const tick = () => {
    document.querySelectorAll("[data-bis]").forEach((el) => {
      let ms = zeit(el.dataset.bis).getTime() - Date.now();
      if (ms <= 0) { el.textContent = "now"; return; }
      const t = Math.floor(ms / 86400000); ms %= 86400000;
      const h = Math.floor(ms / 3600000); ms %= 3600000;
      const m = Math.floor(ms / 60000); const sek = Math.floor((ms % 60000) / 1000);
      el.textContent = (t ? t + "d " : "") + [h, m, sek].map((x) => String(x).padStart(2, "0")).join(":");
    });
  };
  tick();
  uhr = setInterval(tick, 1000);
}

/* ---------- Startseite ---------- */
function teamKarte(t) {
  const f = farbe(t);
  const quote = Math.min(100, (t.fans / t.kapazitaet) * 100);
  const chips = [];
  if (t.behalten) chips.push(`<span class="marke-chip gold">Top 3 · bleibt</span>`);
  chips.push(t.komplett ? `<span class="marke-chip gruen">Bereit</span>` : `<span class="marke-chip">Startelf ${t.stammelf}/11</span>`);
  if (D.turnier && D.turnier.meister === t.id && offen("final")) chips.push(`<span class="marke-chip gold">Meister</span>`);
  return `<a class="karte" href="#/team/${encodeURIComponent(t.id)}" style="--team:${f}">
    <span class="leise klein">${esc(t.stadion)} · Stufe ${t.stufe}</span>
    <h3>${esc(t.name)}</h3>
    <div class="werte">
      <div class="wert"><span>Stärke</span><strong>${t.staerke}</strong></div>
      <div class="wert"><span>Fans</span><strong>${zahl(t.fans)}</strong></div>
      <div class="wert"><span>Kader</span><strong>${t.slots.reduce((n, s) => n + (s.stamm ? 1 : 0) + (s.aw ? 1 : 0), 0)}</strong></div>
    </div>
    <div class="balken" title="${t.fans} von ${t.kapazitaet} Fans"><i style="width:${quote}%"></i></div>
    <div class="marken">${chips.join("")}</div>
  </a>`;
}

function seiteStart() {
  const teams = [...D.teams].sort((a, b) => b.komplett - a.komplett || b.staerke - a.staerke || b.fans - a.fans);
  const post = D.saison && D.saison.permalink ? `<a class="knopf" href="${esc(D.saison.permalink)}" target="_blank" rel="noopener">Saison-Post</a>` : "";
  app.innerHTML = `
  <section class="hero">
    <div>
      <h1>Die Liga in den Kommentaren</h1>
      <p>Gründe auf Instagram ein Team, sichere dir deine Position und sammle Likes. Jeder Like macht deinen Spieler stärker und füllt das Stadion. Das Turnier steigt am letzten Tag des Monats.</p>
      <div style="display:flex;flex-wrap:wrap;gap:12px;align-items:center">${statusBox()} ${post}</div>
    </div>
    <img src="logo.svg" alt="Gramleagues Adler">
  </section>
  <div class="schritte">
    <div class="schritt"><b>1 · Team gründen</b>Kommentiere <code>TEAM Dein Teamname</code> unter einem unserer Beiträge oder Reels.</div>
    <div class="schritt"><b>2 · Position sichern</b>Antworte auf einen Team-Kommentar mit <code>TW</code> <code>IV</code> <code>ZM</code> <code>ST</code> … oder <code>FAN</code>.</div>
    <div class="schritt"><b>3 · Likes sammeln</b>Likes auf deine Antwort = Level. Likes auf den Teamnamen = Fans im Stadion.</div>
  </div>
  <div class="abschnitt"><h2>Teams${D.saison ? " · Saison " + D.saison.nr : ""}</h2><span class="leise">${D.teams.length} Teams, ${D.teams.filter((t) => t.komplett).length} spielbereit</span></div>
  ${teams.length ? `<div class="raster">${teams.map(teamKarte).join("")}</div>` : `<p class="leise">Noch keine Teams. Sei der Erste: Kommentiere <b>TEAM Dein Teamname</b> unter einem unserer Beiträge.</p>`}`;
  uhrStarten();
}

/* ---------- Stadion ---------- */
const STAND = [
  { boden: "#17482A", tribuene: "#24683B", leer: "#2D7A48", t: 40 },
  { boden: "#1A3A2C", tribuene: "#3A4357", leer: "#4A5470", t: 50 },
  { boden: "#1A1C44", tribuene: "#30366E", leer: "#3E4585", t: 62 },
  { boden: "#16183C", tribuene: "#353C80", leer: "#454D99", t: 74 },
  { boden: "#131433", tribuene: "#3B2F7E", leer: "#4C3F98", t: 88 },
];

function sitze(t, W, H, x0, y0, n) {
  const P = 6;
  const flaeche = (W + 2 * t) * (H + 2 * t) - W * H;
  let s = Math.sqrt(flaeche / Math.max(n, 1));
  const rects = (s) => {
    const zellen = [];
    const feld = (x, y, w, h, nahe) => {
      const cols = Math.floor(w / s), rows = Math.floor(h / s);
      const ox = x + (w - cols * s) / 2, oy = y + (h - rows * s) / 2;
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
        const cx = ox + c * s, cy = oy + r * s;
        zellen.push({ x: cx, y: cy, reihe: nahe(r, c, rows, cols), ord: cx + cy });
      }
    };
    const innen = t - P - 4;
    feld(x0 - t + 4, y0 - t + 4, W + 2 * t - 8, innen, (r, c, rows) => rows - 1 - r);
    feld(x0 - t + 4, y0 + H + P, W + 2 * t - 8, innen, (r) => r);
    feld(x0 - t + 4, y0, innen, H, (r, c, rows, cols) => cols - 1 - c);
    feld(x0 + W + P, y0, innen, H, (r, c) => c);
    return zellen;
  };
  let z = rects(s);
  let guard = 0;
  while (z.length < n && guard++ < 200) { s *= 0.97; z = rects(s); }
  z.sort((a, b) => a.reihe - b.reihe || a.ord - b.ord);
  return { zellen: z.slice(0, n), s };
}

function stadionSVG(t, hl) {
  const f = farbe(t);
  const st = STAND[t.stufe - 1];
  const VW = 760, VH = 500, W = 380, H = 240, x0 = 190, y0 = 130, T = st.t;
  const { zellen, s } = sitze(T, W, H, x0, y0, t.kapazitaet);
  const benannt = t.fans_benannt;
  const anz = Math.min(t.fans, t.kapazitaet);
  const g = Math.max(1.6, s - Math.max(1, s * 0.22));
  let ring = "";
  let svg = `<svg viewBox="0 0 ${VW} ${VH}" role="img" aria-label="${esc(t.stadion)} von ${esc(t.name)} mit ${t.fans} Fans und der Aufstellung">`;
  svg += `<rect width="${VW}" height="${VH}" rx="16" fill="${st.boden}"/>`;
  if (t.stufe >= 5) svg += `<rect x="${x0 - T - 12}" y="${y0 - T - 12}" width="${W + 2 * T + 24}" height="${H + 2 * T + 24}" rx="34" fill="none" stroke="#CFD3F5" stroke-opacity=".35" stroke-width="10"/>`;
  svg += `<rect x="${x0 - T}" y="${y0 - T}" width="${W + 2 * T}" height="${H + 2 * T}" rx="${t.stufe >= 3 ? 26 : 10}" fill="${st.tribuene}"/>`;
  zellen.forEach((c, i) => {
    if (i < benannt.length) {
      const u = benannt[i];
      const treffer = hl && hl.toLowerCase() === u.toLowerCase();
      svg += `<rect class="seat named" data-fan="${esc(u)}" x="${c.x.toFixed(1)}" y="${c.y.toFixed(1)}" width="${g.toFixed(1)}" height="${g.toFixed(1)}" rx="${(g / 4).toFixed(1)}" fill="${treffer ? "#F2B705" : f}"><title>@${esc(u)}</title></rect>`;
      if (treffer) ring = `<circle class="treffer" cx="${(c.x + g / 2).toFixed(1)}" cy="${(c.y + g / 2).toFixed(1)}" r="${(g / 2 + 7).toFixed(1)}" fill="none" stroke="#F2B705" stroke-width="3.5" pointer-events="none"/>`;
    } else if (i < anz) {
      svg += `<rect class="seat" x="${c.x.toFixed(1)}" y="${c.y.toFixed(1)}" width="${g.toFixed(1)}" height="${g.toFixed(1)}" rx="${(g / 4).toFixed(1)}" fill="#AEB3D9" fill-opacity=".85"/>`;
    } else {
      svg += `<rect x="${c.x.toFixed(1)}" y="${c.y.toFixed(1)}" width="${g.toFixed(1)}" height="${g.toFixed(1)}" rx="${(g / 4).toFixed(1)}" fill="${st.leer}"/>`;
    }
  });
  // Rasen
  for (let i = 0; i < 10; i++) svg += `<rect x="${x0 + (i * W) / 10}" y="${y0}" width="${W / 10 + 0.5}" height="${H}" fill="${i % 2 ? "#2A9150" : "#2F9E57"}"/>`;
  const L = `fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="2"`;
  svg += `<rect x="${x0 + 8}" y="${y0 + 8}" width="${W - 16}" height="${H - 16}" ${L}/>
    <line x1="${x0 + W / 2}" y1="${y0 + 8}" x2="${x0 + W / 2}" y2="${y0 + H - 8}" ${L}/>
    <circle cx="${x0 + W / 2}" cy="${y0 + H / 2}" r="34" ${L}/>
    <rect x="${x0 + 8}" y="${y0 + H / 2 - 60}" width="58" height="120" ${L}/>
    <rect x="${x0 + W - 66}" y="${y0 + H / 2 - 60}" width="58" height="120" ${L}/>
    <rect x="${x0 + 8}" y="${y0 + H / 2 - 28}" width="22" height="56" ${L}/>
    <rect x="${x0 + W - 30}" y="${y0 + H / 2 - 28}" width="22" height="56" ${L}/>
    <rect x="${x0 + 1}" y="${y0 + H / 2 - 14}" width="7" height="28" fill="#fff" fill-opacity=".9"/>
    <rect x="${x0 + W - 8}" y="${y0 + H / 2 - 14}" width="7" height="28" fill="#fff" fill-opacity=".9"/>`;
  // Flutlicht
  const ecken = [[x0 - T - 4, y0 - T - 4], [x0 + W + T + 4, y0 + H + T + 4], [x0 + W + T + 4, y0 - T - 4], [x0 - T - 4, y0 + H + T + 4]];
  const lichter = t.stufe >= 4 ? 4 : t.stufe === 3 ? 2 : 0;
  ecken.slice(0, lichter).forEach(([x, y]) => { svg += `<circle cx="${x}" cy="${y}" r="16" fill="#F2B705" fill-opacity=".18"/><circle cx="${x}" cy="${y}" r="7" fill="#F2B705"/>`; });
  // Spieler
  t.slots.forEach((sl) => {
    const [fx, fy] = FORMATION[sl.slot];
    const x = x0 + fx * W, y = y0 + fy * H;
    const m = sl.spielt === "aw" ? sl.aw : sl.stamm;
    if (!m) {
      svg += `<g><circle cx="${x}" cy="${y}" r="15" fill="none" stroke="#fff" stroke-opacity=".7" stroke-width="2" stroke-dasharray="4 3"/><text x="${x}" y="${y + 4}" text-anchor="middle" font-size="11" font-weight="700" fill="#fff" fill-opacity=".8">${pk(sl.pos)}</text></g>`;
      return;
    }
    const treffer = hl && [sl.stamm, sl.aw].some((p) => p && p.user.toLowerCase() === hl.toLowerCase());
    const name = m.user.length > 13 ? m.user.slice(0, 12) + "…" : m.user;
    const breite = name.length * 6.4 + 14;
    svg += `<g class="spieler${treffer ? " treffer" : ""}" data-slot="${sl.slot}" tabindex="0" role="button" aria-label="${esc(sl.pos)} @${esc(m.user)}, ${m.punkte} points">
      <circle class="koerper" cx="${x}" cy="${y}" r="15" fill="${treffer ? "#F2B705" : f}" stroke="#fff" stroke-width="2.5"/>
      <text x="${x}" y="${y + 5}" text-anchor="middle" font-size="14" font-weight="800" fill="#0D0E2B">${m.punkte}</text>
      <rect x="${x - breite / 2}" y="${y + 19}" width="${breite}" height="17" rx="8.5" fill="#0D0E2B" fill-opacity=".82"/>
      <text x="${x}" y="${y + 31}" text-anchor="middle" font-size="11" font-weight="600" fill="#fff">@${esc(name)}</text>
      ${sl.spielt === "aw" ? `<rect x="${x + 9}" y="${y - 22}" width="22" height="13" rx="4" fill="#FF4D6D"/><text x="${x + 20}" y="${y - 12}" text-anchor="middle" font-size="9" font-weight="800" fill="#fff">AW</text>` : ""}
    </g>`;
  });
  svg += ring;
  svg += `<text x="${VW - 18}" y="${VH - 14}" text-anchor="end" font-size="12" fill="#A9ADD6">${esc(t.stadion)} · ${Math.min(t.fans, t.kapazitaet)}/${t.kapazitaet} Plätze besetzt</text>`;
  return svg + "</svg>";
}

/* ---------- Teamseite ---------- */
function seiteTeam(t, hl) {
  const f = farbe(t);
  const naechste = D.stadien[t.stufe] || null;
  const quote = Math.min(100, (t.fans / t.kapazitaet) * 100);
  const imTurnier = D.turnier && D.turnier.staerken && t.id in D.turnier.staerken;
  const zeilen = t.slots.map((sl) => {
    const zelle = (m, rolle) => m ? `<span class="${sl.spielt === rolle ? "spielt" : ""}">${lvl(m.punkte)}${igLink(m.user)}</span> <span class="leise klein">${zahl(m.likes)} Likes</span>` : `<span class="leise">frei</span>`;
    return `<tr><td><b>${pk(sl.pos)}</b> <span class="leise klein">${POS_NAME[sl.pos]}</span></td><td>${zelle(sl.stamm, "stamm")}</td><td>${zelle(sl.aw, "aw")}</td></tr>`;
  }).join("");
  app.innerHTML = `
  <div class="teamkopf" style="--team:${f}">
    <div><div class="linie"></div><h1>${esc(t.name)}</h1>
      <span class="leise">Gegründet von ${t.gruender ? igLink(t.gruender) : "–"}${t.behalten ? ` · seit ${t.behalten + 1} Saisons in der Liga` : ""}</span></div>
    <div class="marken">${t.behalten ? `<span class="marke-chip gold">Top 3 · bleibt</span>` : ""}${t.komplett ? `<span class="marke-chip gruen">Bereit</span>` : `<span class="marke-chip pink">${11 - t.stammelf} Stammplätze frei</span>`}${imTurnier ? `<span class="marke-chip">Im Turnier</span>` : ""}</div>
  </div>
  <div class="statreihe" style="--team:${f}">
    <div class="wert"><span>Teamstärke</span><strong>${t.staerke}</strong> <span class="leise klein" style="display:inline">von 275</span></div>
    <div class="wert"><span>Likes der Spieler</span><strong>${zahl(t.likes_total)}</strong></div>
    <div class="wert"><span>Fans</span><strong>${zahl(t.fans)}</strong> <span class="leise klein" style="display:inline">${t.fans_benannt.length} mit Namen</span></div>
    <div class="wert"><span>${esc(t.stadion)} · Stufe ${t.stufe}/5</span><strong>${zahl(Math.min(t.fans, t.kapazitaet))}/${zahl(t.kapazitaet)}</strong>
      <div class="balken"><i style="width:${quote}%"></i></div>
      <span class="leise klein" style="margin-top:4px">${naechste ? `Voll = Aufstieg zum ${esc(naechste.name)}` : "Höchste Stufe erreicht"}</span></div>
  </div>
  <div class="stadion-box" style="--team:${f}">${stadionSVG(t, hl)}</div>
  <div class="info" id="info" aria-live="polite"><span class="leise">Tippe auf einen Spieler oder einen farbigen Sitz, um zu sehen, wer es ist.</span></div>
  <div class="legende">
    <span><i style="background:${f}"></i>Fan mit Namen (Antwort FAN)</span>
    <span><i style="background:#AEB3D9"></i>Fan (Like)</span>
    <span><i style="background:${STAND[t.stufe - 1].leer}"></i>leerer Sitz</span>
    <span><i style="background:#FF4D6D"></i>Ersatz spielt (mehr Likes)</span>
  </div>
  <div class="abschnitt"><h2>Kader</h2><span class="leise">Hervorgehoben = spielt am Spieltag</span></div>
  <div class="tabelle-wrap"><table class="kader"><thead><tr><th>Pos.</th><th>Stamm</th><th>Ersatz</th></tr></thead><tbody>${zeilen}</tbody></table></div>
  <div class="abschnitt"><h2>Fans mit Namen</h2><span class="leise">${t.fans_benannt.length} von ${zahl(t.fans)} Fans</span></div>
  ${t.fans_benannt.length ? `<div class="fans-liste">${t.fans_benannt.map((u) => `<a href="#/team/${encodeURIComponent(t.id)}/${encodeURIComponent(u)}" class="${hl && hl.toLowerCase() === u.toLowerCase() ? "hl" : ""}">@${esc(u)}</a>`).join("")}</div>` : `<p class="leise">Noch keine. Antworte <b>FAN</b> auf den Team-Kommentar, um einen Sitz mit deinem Namen zu bekommen.</p>`}
  `;
  const info = document.getElementById("info");
  const zeigeSpieler = (slot) => {
    const sl = t.slots.find((s) => s.slot === slot);
    const teil = (m, rolle) => m ? `${igLink(m.user)} <span class="leise">${rolle}</span> ${lvl(m.punkte)}<span class="leise">${zahl(m.likes)} Likes</span>` : "";
    info.innerHTML = `<b>${pk(sl.pos)} · ${POS_NAME[sl.pos]}</b> ${teil(sl.stamm, "Stamm")} ${sl.aw ? "· " + teil(sl.aw, "Ersatz") : ""} <span class="spielt">Spielt: @${esc((sl.spielt === "aw" ? sl.aw : sl.stamm).user)}</span>`;
  };
  app.querySelectorAll(".spieler").forEach((el) => {
    el.addEventListener("click", () => zeigeSpieler(el.dataset.slot));
    el.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); zeigeSpieler(el.dataset.slot); } });
  });
  app.querySelectorAll(".seat.named").forEach((el) => el.addEventListener("click", () => {
    const u = el.dataset.fan;
    info.innerHTML = `<b>Fan</b> ${igLink(u)} <span class="leise">sitzt im ${esc(t.stadion)} von ${esc(t.name)}</span>`;
  }));
  if (hl) {
    const sl = t.slots.find((s) => [s.stamm, s.aw].some((p) => p && p.user.toLowerCase() === hl.toLowerCase()));
    if (sl) {
      const rolle = sl.stamm && sl.stamm.user.toLowerCase() === hl.toLowerCase() ? "Stammspieler" : "Ersatz";
      info.innerHTML = `<b>Gefunden:</b> ${igLink(hl)} ist ${rolle} auf ${pk(sl.pos)} (${POS_NAME[sl.pos]}).`;
    } else if (t.fans_benannt.some((u) => u.toLowerCase() === hl.toLowerCase())) {
      info.innerHTML = `<b>Gefunden:</b> ${igLink(hl)} sitzt als Fan im ${esc(t.stadion)} (gelb markiert).`;
    }
    setTimeout(() => app.querySelector(".stadion-box").scrollIntoView({ block: "center" }), 50);
  }
}

/* ---------- Turnier ---------- */
function seiteTurnier() {
  const tu = D.turnier;
  if (!tu) {
    const bereit = D.teams.filter((t) => t.komplett);
    app.innerHTML = `<h1>Turnier</h1>
      <p class="leise">Am letzten Tag des Monats spielt jedes Team mit kompletter Startelf. Die Gruppen werden ausgelost, die zwei Besten jeder Gruppe kommen in die Playoffs. Gruppenphase ab 14:00, Playoffs ab 18:00, Siegerehrung um 20:00.</p>
      ${statusBox()}
      <div class="abschnitt"><h2>Spielbereit</h2><span class="leise">${bereit.length} Teams</span></div>
      ${bereit.length ? `<div class="raster">${bereit.map(teamKarte).join("")}</div>` : `<p class="leise">Noch kein Team hat 11 Stammspieler.</p>`}`;
    uhrStarten();
    return;
  }
  const og = offen("gruppen"), op = offen("playoffs"), of = offen("final");
  const tor = (sp, sichtbar) => sichtbar ? `${sp.tore[0]}:${sp.tore[1]}` : "–:–";
  const gruppen = tu.gruppen.map((g) => `
    <div class="gruppe"><h3>${esc(g.name)}</h3>
      <table><thead><tr><th>#</th><th>Team</th><th class="zahl">Sp</th><th class="zahl">Tore</th><th class="zahl">Pkt</th></tr></thead><tbody>
      ${(og ? g.tabelle : g.teams.map((id) => ({ team: id }))).map((r, i) => `<tr class="${og && i < 2 && (tu.gruppen.length > 1 || i < 2) ? "weiter" : ""}"><td>${og ? i + 1 : "–"}</td><td><a href="#/team/${encodeURIComponent(r.team)}">${esc(teamName(r.team))}</a> <span class="leise klein">${tu.staerken[r.team]}</span></td><td class="zahl">${og ? r.sp : 0}</td><td class="zahl">${og ? r.tore + ":" + r.gegen : "0:0"}</td><td class="zahl"><b>${og ? r.pkt : 0}</b></td></tr>`).join("")}
      </tbody></table>
      <div class="spiele">${g.spiele.map((sp) => `<div class="spiel"><span>${esc(teamName(sp.heim))}</span><span class="score">${tor(sp, og)}</span><span>${esc(teamName(sp.gast))}</span></div>`).join("")}</div>
    </div>`).join("");

  const matchBox = (sp, sichtbar) => {
    if (sp.freilos) return `<div class="match"><div class="sieger"><span>${esc(teamName(sp.heim))}</span><b>Freilos</b></div></div>`;
    const zeile = (id, t) => `<div class="${sichtbar && sp.sieger === id ? "sieger" : ""}"><span>${esc(teamName(id))} <span class="leise klein">${tu.staerken[id]}</span></span><b>${sichtbar ? t : "–"}</b></div>`;
    return `<div class="match">${zeile(sp.heim, sp.tore[0])}${zeile(sp.gast, sp.tore[1])}${sichtbar && sp.penalty ? `<small>Draw – decided by more likes</small>` : ""}</div>`;
  };
  const runden = tu.playoffs.map((r) => {
    const sichtbar = r.name === "Finale" ? of : op;
    return `<div class="runde"><h3>${esc(r.name)}${sichtbar ? "" : ` <span class="verdeckt">ab ${r.name === "Finale" ? "20:00" : "18:00"}</span>`}</h3>${r.spiele.map((sp) => matchBox(sp, sichtbar)).join("")}</div>`;
  }).join("");
  const p3 = tu.platz3 ? `<div class="runde"><h3>Spiel um Platz 3${of ? "" : ` <span class="verdeckt">ab 20:00</span>`}</h3>${matchBox(tu.platz3, of)}</div>` : "";

  const meister = of && tu.meister ? `<div class="meister"><div class="pokal"><svg width="38" height="38" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 21h8M12 17v4M7 4h10v5a5 5 0 0 1-10 0V4z"/><path d="M17 5h3v2a3 3 0 0 1-3 3M7 5H4v2a3 3 0 0 0 3 3"/></svg></div>
    <div><span class="leise">Meister der Saison ${D.saison.nr}</span><h2 style="margin:2px 0 6px"><a href="#/team/${encodeURIComponent(tu.meister)}" style="color:var(--text)">${esc(teamName(tu.meister))}</a></h2>
    <div class="podest">${tu.top3.map((id, i) => `<span>${i + 1}. ${esc(teamName(id))}</span>`).join("")}<span>· Die Top 3 bleiben für die nächste Saison zusammen.</span></div></div></div>` : "";

  app.innerHTML = `<h1>Turnier · Saison ${D.saison.nr}</h1>
    ${meister || `<div style="margin-bottom:18px">${statusBox()}</div>`}
    <div class="abschnitt"><h2>Gruppenphase</h2><span class="leise">${og ? "Zahl neben dem Team = Teamstärke" : "Resultate ab 14:00"}</span></div>
    <div class="gruppen">${gruppen}</div>
    ${tu.playoffs.length ? `<div class="abschnitt"><h2>Playoffs</h2><span class="leise">Bei Unentschieden gewinnt das Team mit mehr Likes</span></div><div class="klammer">${runden}${p3}</div>` : ""}`;
  uhrStarten();
}

/* ---------- Suche ---------- */
function seiteSuche(q) {
  document.getElementById("suchfeld").value = q;
  const ql = q.toLowerCase();
  const treffer = [];
  D.teams.forEach((t) => {
    t.slots.forEach((sl) => [["stamm", "Stamm"], ["aw", "Ersatz"]].forEach(([k, rolle]) => {
      const m = sl[k];
      if (m && m.user.toLowerCase().includes(ql)) treffer.push({ t, u: m.user, text: `${rolle} · ${pk(sl.pos)} · ${m.punkte} Punkte · ${zahl(m.likes)} Likes`, exakt: m.user.toLowerCase() === ql });
    }));
    t.fans_benannt.forEach((u) => { if (u.toLowerCase().includes(ql)) treffer.push({ t, u, text: `Fan im ${t.stadion}`, exakt: u.toLowerCase() === ql }); });
  });
  treffer.sort((a, b) => b.exakt - a.exakt || a.u.localeCompare(b.u));
  app.innerHTML = `<h1>Suche</h1><p class="leise">${treffer.length} Treffer für “@${esc(q)}”</p>
    ${treffer.length ? `<div class="treffer-liste">${treffer.slice(0, 100).map((x) => `<a href="#/team/${encodeURIComponent(x.t.id)}/${encodeURIComponent(x.u)}" style="--team:${farbe(x.t)}"><span><b>@${esc(x.u)}</b> · ${esc(x.t.name)}</span><span class="leise">${esc(x.text)}</span></a>`).join("")}</div>`
      : `<p>Niemand gefunden. Spieler und Fans mit Namen erscheinen, sobald der Bot ihre Antwort verarbeitet hat (etwa alle 15 Minuten). Likes allein sind anonym.</p>`}`;
}

/* ---------- Regeln & Archiv ---------- */
function seiteRegeln() {
  const st = D.stadien.map((s) => `<li><b>${esc(s.name)}</b> voll bei ${zahl(s.voll)} Fans</li>`).join("");
  app.innerHTML = `<h1>Regeln</h1><p class="leise">Kurzfassung. Eine Saison dauert einen Monat: Anmeldung vom 1. bis zum vorletzten Tag um 23:59, Turnier am letzten Tag, Siegerehrung um 20:00. Der Bot liest die Kommentare etwa alle 15 Minuten ein und bestätigt jedes neue Team.</p>
  <div class="regeln">
    <div class="karte"><h3>Team gründen</h3><ul><li>Kommentiere unter einem beliebigen Beitrag oder Reel von uns: <b>TEAM Name</b> oder einfach <b>FC Name</b></li><li>Deine Position kannst du gleich dazuschreiben, Freunde mit <b>@name ZM</b> markieren</li><li>Name 3–20 Zeichen, darf noch nicht vergeben sein</li><li>Likes auf den Team-Kommentar = Fans</li></ul></div>
    <div class="karte"><h3>Mitspielen</h3><ul><li>Antworte auf den Team-Kommentar: <b>TW, LV, IV, RV, ZM, LF, RF, ST</b> (auch „Torwart“, „Stürmer“ usw.)</li><li>Markierte Freunde sind sofort dabei; antworten sie selbst, zählen ihre Likes</li><li>Stammplatz frei? Dann bist du Stammspieler, sonst Ersatz auf dieser Position.</li><li>Ein Team pro Saison. Spielbereit mit 11 Stammspielern.</li></ul></div>
    <div class="karte"><h3>Level</h3><ul><li>Likes auf deine Antwort = Level 0–20 (Level 20 ab 500 Likes)</li><li>+1 Punkt pro Stadionstufe (max. +5)</li><li>Max. 25 Punkte pro Spieler</li></ul></div>
    <div class="karte"><h3>Wechsel</h3><ul><li>Hat der Ersatz mehr Likes als der Stammspieler, spielt der Ersatz</li><li>Bei Gleichstand spielt der Stammspieler</li><li>Löscht ein Stammspieler seine Antwort, rückt der Ersatz nach</li></ul></div>
    <div class="karte"><h3>Fans & Stadion</h3><ul><li>Like auf den Teamnamen = Fan, Antwort <b>FAN</b> = Fan mit Namen</li>${st}<li>Jede Stadionstufe gibt jedem Spieler +1 Punkt</li></ul></div>
    <div class="karte"><h3>Spieltag</h3><ul><li>Teamstärke = Summe der Punkte der 11 Spieler (max. 275)</li><li>Zufällige Gruppen, die Top 2 kommen in die Playoffs</li><li>Unentschieden in der K.-o.-Runde: mehr Likes gewinnt</li><li>Die Top 3 bleiben eine weitere Saison zusammen</li></ul></div>
  </div>`;
}

function seiteArchiv() {
  const a = [...(D.archiv || [])].reverse();
  app.innerHTML = `<h1>Archiv</h1>${a.length ? `<div class="tabelle-wrap"><table><thead><tr><th>Saison</th><th>Ende</th><th>Meister</th><th>2.</th><th>3.</th><th class="zahl">Teams</th></tr></thead><tbody>
    ${a.map((s) => `<tr><td>${s.nr}</td><td>${datum(s.ende)}</td><td><b>${esc(s.meister || "–")}</b></td><td>${esc(s.top3[1] || "–")}</td><td>${esc(s.top3[2] || "–")}</td><td class="zahl">${s.teams}</td></tr>`).join("")}
    </tbody></table></div>` : `<p class="leise">Noch keine abgeschlossene Saison.</p>`}`;
}

laden();
setInterval(() => { if (document.visibilityState === "visible") fetch("data/league.json?t=" + Date.now(), { cache: "no-store" }).then((r) => r.json()).then((d) => { if (d.stand !== D.stand) { D = d; document.getElementById("stand").textContent = "Stand: " + datum(D.stand); } }).catch(() => {}); }, 120000);
