import { logo, word, wave, weapons } from "./graphics.js";
export const esc = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
export const maps = {
  inferno: "Inferno",
  dust2: "Dust II",
  ancient: "Ancient",
  mirage: "Mirage",
  nuke: "Nuke",
  anubis: "Anubis",
  train: "Train",
  overpass: "Overpass",
};
export const scenes = {
  game: "Игра",
  waiting: "Ожидание",
  teams: "Составы",
  duel: "Дуэль",
  veto: "Выбор карт",
  break: "Пауза",
  winner: "Победа",
};
export const stage = (m) =>
  ({ 1: "Финал", 2: "Полуфинал", 4: "¼ финала", 8: "⅛ финала" })[m.stage] +
  (m.stage > 1 ? " " + m.number : "");
const badge = (t, id) =>
  t.teams[id]?.badge
    ? '<img alt="" class="mark badge" src="/badges/' + t.teams[id].badge + '">'
    : logo((id % 4) + 1);
export const team = (t, id) =>
  id == null
    ? "Победитель пары"
    : `<span class="team">${badge(t, id)}<span>${esc(t.teams[id]?.name || "Команда " + (id + 1))}</span></span>`;
const equipment = [
  ["M4A1-S", "AWP", "M4A1-S", "MP9", "FAMAS"],
  ["AK-47", "AWP", "AK-47", "AK-47", "MAC-10"],
];
const hp = [
  [100, 74, 26, 0, 0],
  [89, 100, 100, 58, 0],
];
const cash = [
  [650, 1300, 450, 2500, 900],
  [1150, 400, 250, 850, 1950],
];
function weapon(name) {
  if (!name) return "";
  const id =
    { m4a1_silencer: "M4A1-S", ak47: "AK-47", mac10: "MAC-10" }[name] ||
    String(name).toUpperCase();
  const types = {
    PISTOL:
      "glock hkp2000 usp_silencer p250 fiveseven deagle tec9 cz75a elite revolver",
    RIFLE: "m4a1 galilar aug sg556",
    SNIPER: "ssg08 scar20 g3sg1",
    SMG: "mp7 ump45 bizon mp5sd p90",
    HEAVY: "m249 negev",
    SHOTGUN: "nova xm1014 mag7 sawedoff",
  };
  const silhouette =
    weapons[id] ||
    weapons[
      Object.keys(types).find((k) =>
        types[k].split(" ").includes(String(name).toLowerCase()),
      )
    ];
  if (!silhouette) return `<i class="unknown">${esc(name)}</i>`;
  return `<svg class="gun" role="img" aria-label="${esc(name)}" viewBox="0 0 120 33"><title>${esc(name)}</title><path fill="currentColor" fill-rule="evenodd" d="${silhouette}"/></svg>`;
}
function side(m, i) {
  return m.side === null ? "—" : m.side === i ? "CT" : "T";
}
function hud(t, m, i) {
  const buy = m.phase === "buy" && t.design?.money !== false,
    players = t.teams[m.teams[i]].players;
  let count = 0, unknown = false;
  const rows = players
    .map((p, j) => {
      const data = t.live
        ? p.now
        : {
            hp: buy ? 100 : hp[i][j],
            weapon: equipment[i][j],
            money: cash[i][j],
          };
      const health = data?.hp != null
        ? Math.max(
            0,
            Math.min(100, data.alive === false ? 0 : Number(data.hp) || 0),
          )
        : null;
      if (health === null) unknown = true;
      if (health) count++;
      return `<div class="pl ${health === 0 ? "out" : ""}"><b>${health === null ? "—" : health || "×"}</b><div class="identity"><strong>${esc(p.nick)}</strong>${buy && data?.money != null ? `<span class="cash">$${esc(data.money)}</span>` : ""}</div>${health && t.design?.weapons !== false ? weapon(data.weapon) : ""}<u style="width:${health || 0}%"></u></div>`;
    })
    .join("");
  return `<div class="hud h${i + 1} ${buy ? "buy" : ""}"><div class="hudTop"><b>${unknown ? "—" : count} В ИГРЕ</b>${side(m, i)}</div>${rows}</div>`;
}
function game(t, m, duel, now) {
  const teams = m.teams.map((n) => t.teams[n]);
  const title = (i) =>
    esc(duel ? teams[i].players[m.pair[i]].nick : teams[i].name);
  const score = duel
    ? [0, 1].map((n) => m.duel.filter((x) => x === n).length)
    : m.score;
  const sync =
    m.gap || (t.live && (now - m.last > 15 || m.server_map !== m.map));
  const label = duel
    ? "ДУЭЛЬ " + (m.maps.length + 1)
    : "РАУНД " + (score[0] + score[1] + 1);
  const left = duel ? "" : side(m, 0),
    right = duel ? "" : side(m, 1);
  const board = `<div class="board"><div>${badge(t, m.teams[0])}<span>${title(0)}</span><small>${left}</small></div><b>${sync && !duel ? "–" : score[0]}</b><section>${label}<strong>${duel ? m.duel.length + " / 7" : maps[m.map].toUpperCase()}</strong></section><b>${sync && !duel ? "–" : score[1]}</b><div><small>${right}</small><span>${title(1)}</span>${badge(t, m.teams[1])}</div></div>`;
  let msg = m.paused
    ? "ИГРА НА ПАУЗЕ"
    : sync && !duel
      ? "СВЕРЯЕМ СЧЁТ"
      : m.phase === "buy"
        ? "ЗАКУПКА"
        : m.phase === "warmup"
          ? "РАЗМИНКА"
          : "";
  let fx = msg ? `<div class="buyNote">${msg}</div>` : "";
  const event = m.fx;
  if (!msg && event.end > now && event.type === "bomb")
    fx = `<div class="bomb"><b>${esc(event.site)}</b>БОМБА УСТАНОВЛЕНА<span>${Math.floor(Math.ceil(event.end - now) / 60)}:${String(Math.ceil(event.end - now) % 60).padStart(2, "0")}</span><u style="width:${Math.min(100, ((event.end - now) * 100) / (event.duration || 40))}%"></u></div>`;
  if (!msg && event.type === "mvp" && event.end > now)
    fx = `<div class="medal"><div><small>ИГРОК РАУНДА</small><strong>${esc(event.nick)}</strong></div></div>`;
  return (
    board +
    `<div class="corner"><b>${esc(t.name)}</b>${stage(m)}</div>` +
    fx +
    (!duel && !sync && t.design?.players !== false
      ? hud(t, m, 0) + hud(t, m, 1)
      : "")
  );
}
export function frame(t, scene, now, source = false) {
  const m = t.matches[t.current],
    play = ["game", "duel"].includes(scene);
  const title = {
    waiting: "СКОРО НАЧНЁМ",
    teams: "СТАРТОВЫЕ СОСТАВЫ",
    veto: "ВЫБОР КАРТ",
    break: m.paused ? "ТЕХНИЧЕСКАЯ ПАУЗА" : "ПЕРЕРЫВ",
    winner: m.reason?.toUpperCase(),
  };
  const pair = `<div class="vs">${team(t, m.teams[0])}<em>VS</em>${team(t, m.teams[1])}</div>`;
  let body = "";
  if (play) body = game(t, m, scene === "duel", now);
  else {
    let content = pair;
    if (scene === "teams")
      content = `<div class="lineups">${m.teams.map((n) => `<section>${team(t, n)}${t.teams[n].players.map((p, j) => `<div class="member"><span>0${j + 1}</span><strong>${esc(p.nick)}</strong><em>${esc(p.role)}</em></div>`).join("")}</section>`).join("")}</div>`;
    if (scene === "break")
      content = `<h2>${m.paused ? "ИГРА НА ПАУЗЕ" : "СКОРО ВЕРНЁМСЯ"}</h2><div class="result">${team(t, m.teams[0])}<b>${m.gap || (t.live && now - m.last > 15) ? "—" : m.score.join(" : ")}</b>${team(t, m.teams[1])}</div>`;
    if (scene === "winner" && m.winner !== null)
      content = `<div class="champ">${team(t, m.teams[m.winner])}</div><div class="result">${t.champion !== null ? "ЧЕМПИОН ТУРНИРА" : "ПОБЕДИТЕЛЬ МАТЧА"}</div>`;
    if (scene === "veto")
      content = `<h2>${m.chooser == null ? "ПУЛ КАРТ" : esc(t.teams[m.teams[m.chooser]].name) + " <em>БАНИТ КАРТЫ</em>"}</h2><div class="maps">${Object.entries(
        maps,
      )
        .map(([id, name], i) => {
          const status = m.bans.includes(id)
            ? "× БАН"
            : m.maps.some((r) => r.name === id)
              ? "СЫГРАНА"
              : "ДОСТУПНА";
          return `<div class="mapCard ${status === "ДОСТУПНА" ? "" : "banned"}" style="--column:${i % 4};--row:${Math.floor(i / 4)}"><div class="mapArt"><span>0${i + 1}</span><strong>${name}</strong></div><div class="mapStatus">${status}</div></div>`;
        })
        .join("")}</div>`;
    body = `${wave()}<div class="stamp">${word}  /  ${esc(t.name)}</div><div class="stage">${stage(m)}  /  ${t.format === "show" ? "3 КАРТЫ" : t.format.toUpperCase()}</div><div class="show"><small>${esc(title[scene])}</small>${content}</div><div class="base">CS2   /   ${maps[m.map].toUpperCase()}</div>`;
  }
  const theme = t.design || {};
  const ink = (c) =>
    /^#[a-f0-9]{6}$/i.test(c) &&
    parseInt(c.slice(1, 3), 16) * 0.299 +
      parseInt(c.slice(3, 5), 16) * 0.587 +
      parseInt(c.slice(5, 7), 16) * 0.114 <
      135
      ? "#fff"
      : "#101116";
  const colors = [
    ["scoreLeft", ink(theme.left)],
    ["scoreRight", ink(theme.right)],
    ["cold", theme.left],
    ["hot", theme.right],
    ["acid", theme.accent],
  ]
    .filter(([, v]) => /^#[a-f0-9]{6}$/i.test(v))
    .map(([k, v]) => "--" + k + ":" + v)
    .join(";");
  const partner = theme.caption
    ? '<div class="partner">' + esc(theme.caption) + "</div>"
    : "";
  return `<div class="frame"><div style="${colors}" class="cast ${theme.bottom ? "lower" : ""} ${play ? (source ? "transparent" : t.live ? "plain" : "play") : "studio s" + Object.keys(scenes).indexOf(scene)}">${body}${partner}<div class="water">${word}</div></div></div>`;
}
