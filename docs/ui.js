/* Gramleagues – Inhalte der Panels in der 3D-Welt (Turnier, Kader, Regeln, Archiv, Teamliste). */
export const POS_NAME = { GK: "Torwart", LB: "Linker Verteidiger", RB: "Rechter Verteidiger", CB: "Innenverteidiger", CM: "Zentrales Mittelfeld", LW: "Linker Flügel", RW: "Rechter Flügel", ST: "Sturm" };
export const POS_KURZ = { GK: "TW", LB: "LV", RB: "RV", CB: "IV", CM: "ZM", LW: "LF", RW: "RF", ST: "ST" };
export const pk = (p) => POS_KURZ[p] || p;
const FARBEN = ["#00C46A", "#FF4D6D", "#00B4D8", "#F2B705", "#9B5DE5", "#FF8C42", "#3DDC97", "#F15BB5", "#4CC9F0", "#C3F73A"];

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const zahl = (n) => Number(n || 0).toLocaleString("de-CH");
export function farbe(t) {
  let h = 0;
  for (const c of t.name) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return FARBEN[h % FARBEN.length];
}
export const datum = (iso) => new Date(iso).toLocaleString("de-CH", { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: "Europe/Zurich" });
export const ig = (u) => `<a href="https://www.instagram.com/${encodeURIComponent(u)}/" target="_blank" rel="noopener">@${esc(u)}</a>`;
const lvl = (p) => `<span class="lvl l${Math.min(5, Math.max(1, Math.ceil(p / 5)))}" title="${p} Stärkepunkte">${p}</span>`;

export function offen(D, key) {
  return D.saison && Date.now() >= new Date(D.saison.reveal[key]).getTime();
}
const teamName = (D, id) => (D.teams.find((t) => t.id === id) || {}).name || "–";

/* Status line with countdown (data-bis is filled by tick) */
export function statusHTML(D) {
  const s = D.saison;
  if (D.status === "anmeldung") return `<span class="pkt"></span>Anmeldung offen · noch <b class="cd" data-bis="${esc(s.anmeldeschluss)}"></b>`;
  if (D.status === "turnier" && D.turnier) {
    if (offen(D, "final") && D.turnier.meister) return `<span class="pkt gold"></span>Meister des Monats: <b>${esc(teamName(D, D.turnier.meister))}</b>`;
    const n = !offen(D, "gruppen") ? ["Gruppenphase", s.reveal.gruppen] : !offen(D, "playoffs") ? ["Playoffs", s.reveal.playoffs] : ["Finale", s.reveal.final];
    return `<span class="pkt gold"></span>Spieltag · ${n[0]} in <b class="cd" data-bis="${esc(n[1])}"></b>`;
  }
  const n = D.naechste_saison;
  return `<span class="pkt"></span>Die nächste Saison startet bald${n ? " · Anmeldeschluss " + datum(n.anmeldeschluss) : ""}`;
}

export function tick() {
  document.querySelectorAll("[data-bis]").forEach((el) => {
    let ms = new Date(el.dataset.bis).getTime() - Date.now();
    if (ms <= 0) { el.textContent = "jetzt"; return; }
    const t = Math.floor(ms / 86400000); ms %= 86400000;
    const h = Math.floor(ms / 3600000); ms %= 3600000;
    const m = Math.floor(ms / 60000); const sek = Math.floor((ms % 60000) / 1000);
    el.textContent = (t ? t + " T " : "") + [h, m, sek].map((x) => String(x).padStart(2, "0")).join(":");
  });
}

export function teamListeHTML(D) {
  const teams = [...D.teams].sort((a, b) => b.komplett - a.komplett || b.staerke - a.staerke || b.fans - a.fans);
  if (!teams.length) return `<h2>Teams</h2><p class="leise">Noch keine Teams. Kommentiere <b>TEAM Dein Teamname</b> unter einem unserer Beiträge.</p>`;
  return `<h2>Teams${D.saison ? " · Saison " + D.saison.nr : ""}</h2>
  <p class="leise">${teams.length} Teams, ${teams.filter((t) => t.komplett).length} spielbereit. Tippe auf ein Team, um in sein Stadion zu fliegen.</p>
  <div class="liste">${teams.map((t) => `<button class="zeile" data-team="${esc(t.id)}" style="--team:${farbe(t)}">
    <span class="farbe"></span><span class="name"><b>${esc(t.name)}</b><small>${esc(t.stadion)} · ${zahl(t.fans)} Fans${t.behalten ? " · Top 3" : ""}</small></span>
    <span class="werte"><b>${t.staerke}</b><small>${t.komplett ? "bereit" : t.stammelf + "/11"}</small></span></button>`).join("")}</div>`;
}

export function kaderHTML(D, t) {
  const zeilen = t.slots.map((sl) => {
    const z = (m, rolle) => m ? `<span class="${sl.spielt === rolle ? "spielt" : ""}">${lvl(m.punkte)}${ig(m.user)}</span> <small class="leise">${zahl(m.likes)} Likes · Lvl ${m.level}</small>` : `<span class="leise">frei</span>`;
    return `<tr><td><b>${pk(sl.pos)}</b></td><td>${z(sl.stamm, "stamm")}</td><td>${z(sl.aw, "aw")}</td></tr>`;
  }).join("");
  const naechste = D.stadien[t.stufe];
  return `<h2 style="--team:${farbe(t)}"><span class="balkenfarbe"></span>${esc(t.name)}</h2>
  <p class="leise">Gegründet von ${t.gruender ? ig(t.gruender) : "–"}${t.behalten ? ` · Top 3, seit ${t.behalten + 1} Saisons in der Liga` : ""}</p>
  <div class="kacheln">
    <div><small>Teamstärke</small><b>${t.staerke}</b><small>von 275 · Stadion +${t.bonus ?? 0}/Spieler</small></div>
    <div><small>Startelf</small><b>${t.stammelf}/11</b><small>${t.komplett ? "spielbereit" : "noch nicht komplett"}</small></div>
    <div><small>${esc(t.stadion)}</small><b>${zahl(Math.min(t.fans, t.kapazitaet))}/${zahl(t.kapazitaet)}</b><small>${naechste ? "voll = " + esc(naechste.name) : "höchste Stufe"}</small></div>
  </div>
  <h3>Kader <small class="leise">Punkte = Level aus Likes + ${t.bonus ?? 0} Stadionbonus · hervorgehoben = spielt am Spieltag</small></h3>
  <div class="tab"><table><thead><tr><th>Pos</th><th>Stamm</th><th>Ersatz</th></tr></thead><tbody>${zeilen}</tbody></table></div>
  <h3>Fans mit Namen <small class="leise">${t.fans_benannt.length} von ${zahl(t.fans)}</small></h3>
  ${t.fans_benannt.length ? `<div class="chips">${t.fans_benannt.map((u) => `<button class="chip" data-finde="${esc(u)}">@${esc(u)}</button>`).join("")}</div>` : `<p class="leise">Noch keine. Antworte <b>FAN</b> auf den Team-Kommentar.</p>`}`;
}

export function turnierHTML(D) {
  const tu = D.turnier;
  if (!tu) {
    const bereit = D.teams.filter((t) => t.komplett);
    return `<h2>Turnier</h2><p class="leise">Das Turnier findet am letzten Tag des Monats statt. Jedes Team mit kompletter Startelf spielt mit. Die Gruppen werden ausgelost, die zwei Besten jeder Gruppe kommen in die Playoffs. Gruppenphase ab 14:00, Playoffs ab 18:00, Siegerehrung um 20:00.</p>
    <p><b>${bereit.length}</b> Teams sind spielbereit${bereit.length ? ": " + bereit.map((t) => esc(t.name)).join(", ") : "."}</p>`;
  }
  const og = offen(D, "gruppen"), op = offen(D, "playoffs"), of = offen(D, "final");
  const n = (id) => esc(teamName(D, id));
  let html = `<h2>Turnier · Saison ${D.saison.nr}</h2>`;
  if (of && tu.meister) html += `<div class="meister"><small>Meister des Monats</small><b>${n(tu.meister)}</b><span>${tu.top3.map((id, i) => `${i + 1}. ${n(id)}`).join(" · ")}</span><small>Die Top 3 bleiben für die nächste Saison zusammen.</small></div>`;
  html += `<h3>Gruppenphase ${og ? "" : '<small class="leise">Resultate ab 14:00</small>'}</h3>`;
  html += tu.gruppen.map((g) => `<div class="gruppe"><b>${esc(g.name)}</b>
    <div class="tab"><table><thead><tr><th>#</th><th>Team</th><th class="r">Tore</th><th class="r">Pkt</th></tr></thead><tbody>
    ${(og ? g.tabelle : g.teams.map((id) => ({ team: id }))).map((r, i) => `<tr class="${og && i < 2 ? "weiter" : ""}"><td>${og ? i + 1 : "–"}</td><td>${n(r.team)} <small class="leise">${tu.staerken[r.team]}</small></td><td class="r">${og ? r.tore + ":" + r.gegen : "–"}</td><td class="r"><b>${og ? r.pkt : "–"}</b></td></tr>`).join("")}
    </tbody></table></div>
    ${g.spiele.map((sp) => `<div class="spiel"><span>${n(sp.heim)}</span><b>${og ? sp.tore.join(":") : "–:–"}</b><span>${n(sp.gast)}</span></div>`).join("")}</div>`).join("");
  const box = (sp, sicht) => sp.freilos ? `<div class="match"><div class="sieger"><span>${n(sp.heim)}</span><b>Freilos</b></div></div>`
    : `<div class="match">${[[sp.heim, sp.tore[0]], [sp.gast, sp.tore[1]]].map(([id, g]) => `<div class="${sicht && sp.sieger === id ? "sieger" : ""}"><span>${n(id)} <small class="leise">${tu.staerken[id]}</small></span><b>${sicht ? g : "–"}</b></div>`).join("")}${sicht && sp.penalty ? "<small>Unentschieden – mehr Likes entscheiden</small>" : ""}</div>`;
  if (tu.playoffs.length) {
    html += `<h3>Playoffs</h3>`;
    html += tu.playoffs.map((r) => {
      const sicht = r.name === "Finale" ? of : op;
      return `<div class="runde"><b>${esc(r.name)}</b> ${sicht ? "" : `<small class="leise">ab ${r.name === "Finale" ? "20:00" : "18:00"}</small>`}${r.spiele.map((sp) => box(sp, sicht)).join("")}</div>`;
    }).join("");
    if (tu.platz3) html += `<div class="runde"><b>Spiel um Platz 3</b> ${of ? "" : '<small class="leise">ab 20:00</small>'}${box(tu.platz3, of)}</div>`;
  }
  return html;
}

export function regelnHTML(D) {
  return `<h2>Regeln</h2><p class="leise">Eine Saison dauert einen Monat: Anmeldung vom 1. um 00:00 bis zum vorletzten Tag um 23:59. Am letzten Tag ist das Turnier, die Siegerehrung um 20:00 (Zürcher Zeit). Kommentare werden etwa alle 15 Minuten eingelesen, jedes neue Team bekommt eine Bestätigung.</p>
  <h3>Team gründen</h3><ul><li>Kommentiere unter einem unserer Beiträge oder Reels: <b>TEAM Name</b> oder einfach <b>FC Name</b> (3–20 Zeichen)</li><li>Deine Position kannst du gleich dazuschreiben; markierte Freunde antworten selbst</li><li>Likes auf den Team-Kommentar = Fans im Stadion</li></ul>
  <h3>Mitspielen</h3><ul><li>Antworte auf einen Team-Kommentar mit deiner Position: <b>TW, LV, IV, RV, ZM, LF, RF, ST</b> (auch „Torwart“, „Stürmer“ usw.)</li><li>Stammplatz frei = Stammspieler, sonst wirst du Ersatz auf dieser Position</li><li>Ein Team pro Saison, spielbereit mit 11 Stammspielern</li><li>Antwort <b>FAN</b> = Fan mit eigenem Platz und Namen</li></ul>
  <h3>Level & Punkte</h3><ul><li>Likes auf deine Antwort ergeben ein Level von 0 bis 20 (Level 20 ab 500 Likes)</li><li>Level ab: ${D.level.slice(1).map((l) => `${l.level} = ${l.ab}`).join(", ")} Likes</li><li>Stadionbonus: +1 Punkt pro Stadionstufe (${esc(D.stadien[0].name)} +1 … ${esc(D.stadien[D.stadien.length - 1].name)} +5)</li><li>Stärkepunkte = Level + Stadionbonus, max. 25 pro Spieler</li><li>Hat der Ersatz mehr Likes als der Stammspieler, spielt der Ersatz</li></ul>
  <h3>Stadion</h3><ul>${D.stadien.map((s) => `<li>${esc(s.name)}: voll bei ${zahl(s.voll)} Fans</li>`).join("")}<li>Jede Stadionstufe gibt jedem Spieler +1 Stärkepunkt</li></ul>
  <h3>Spieltag (letzter Tag des Monats)</h3><ul><li>Teamstärke = Summe der Punkte der 11 Spieler (max. 275)</li><li>Zufällige Gruppen, die zwei Besten kommen in die Playoffs; bei Unentschieden in der K.-o.-Runde gewinnt das Team mit mehr Likes</li><li>Die Top 3 bleiben für die nächste Saison zusammen</li></ul>`;
}

export function archivHTML(D) {
  const a = [...(D.archiv || [])].reverse();
  if (!a.length) return `<h2>Archiv</h2><p class="leise">Noch keine abgeschlossene Saison.</p>`;
  return `<h2>Archiv</h2><div class="tab"><table><thead><tr><th>Saison</th><th>Meister</th><th>2.</th><th>3.</th></tr></thead><tbody>
  ${a.map((s) => `<tr><td>${s.nr}</td><td><b>${esc(s.meister || "–")}</b></td><td>${esc(s.top3[1] || "–")}</td><td>${esc(s.top3[2] || "–")}</td></tr>`).join("")}</tbody></table></div>`;
}
