import { guide, connections, serverPanel, highlights } from "./rig.js";
import { word, wave } from "./graphics.js";
import { frame, team, esc, stage, maps, scenes } from "./cast.js";
export const btn = (action, text, cls = "soft", disabled = false) =>
  `<button type="button" class="${cls}" data-act="${action}" ${disabled ? "disabled" : ""}>${text}</button>`;
export const tag = (text, color = "") =>
  `<span class="tag ${color}"><i></i>${text}</span>`;
const title = (hint, name, controls = "") =>
  `<div class="title"><div><small>${hint}</small><h1>${name}</h1></div><div>${controls}</div></div>`;
const playerRoles = ["Капитан", "Снайпер", "Стрелок", "Стрелок", "Поддержка"];
const mode = (t) =>
  t.practice ? "Репетиция CS2" : t.live ? "Турнир" : "Репетиция";
const type = (t) =>
  t.format === "show" ? "Три дуэли" : t.format.toUpperCase();
const pair = (t, m) =>
  m.teams
    .map((n) => (n == null ? "Победитель пары" : esc(t.teams[n].name)))
    .join("  /  ");
const result = (t, m) => esc(t.teams[m.teams[m.winner]].name);
const score = (m) =>
  m.status === "duel"
    ? [0, 1].map((n) => m.duel.filter((x) => x === n).length).join(":")
    : m.gap
      ? "—"
      : m.score.join(":");
export const names = {
  cup: "Турнир",
  director: "Режиссёр",
  operator: "Оператор",
  judge: "Судья",
  watch: "Комментатор",
  overlay: "Табло",
  access: "Доступ",
};
export const checkNames = {
  video: "Видно игру и табло на внешнем плеере",
  audio: "Слышно комментаторов и игру",
  delay: "Проверена задержка площадок",
  record: "Проверена локальная запись",
};
export function top(t, page, owner) {
  return `<div class="brandWrap">${owner ? btn("home", word + "<span>Studio</span>", "brandBtn") : word}</div><nav>${Object.entries(
    names,
  )
    .filter(([id]) => owner && (t.matches.length || id === "cup"))
    .map(([id, name]) => btn("go:" + id, name, id === page ? "on" : ""))
    .join(
      "",
    )}</nav><div>${tag(mode(t), t.live ? "" : "warn")}${owner ? btn("list", "Турниры ⌄", "") : ""}</div>`;
}
export function home(data) {
  return (
    title(
      "STK STUDIO  /  COUNTER-STRIKE 2",
      "Турниры",
      btn("new", "＋ Создать турнир", "ink"),
    ) +
    guide(data) +
    `<div class="tiles">${data.cups.map((t) => `<button data-act="open:${t.id}" class="feature">${wave()}<small>${mode(t)}   /   ${type(t)}</small><h2>${esc(t.name)}</h2><span>${t.size} × ${t.size}   ·   ${t.champion === null ? "Открыть" : "Завершён"} ↗</span></button>`).join("")}<button class="practice" data-act="sample"><b>Пробный матч →</b>Изучите пульт и пройдите проверку судьи на готовых составах.</button></div>` +
    (data.local ? "" : btn("logout", "Выйти"))
  );
}
export const field = (title, key, value = "", options = "") =>
  `<label>${title}<input autocomplete="off" name="${key}" value="${esc(value)}" ${options}></label>`;
export const select = (title, key, items, value) =>
  `<label>${title}<select name="${key}">${Object.entries(items)
    .map(
      ([v, n]) =>
        `<option value="${v}" ${value == v ? "selected" : ""}>${esc(n)}</option>`,
    )
    .join("")}</select></label>`;
export function cupForm(live) {
  return (
    field(
      "Название турнира",
      "name",
      "",
      'required maxlength="42" placeholder="Например, Кубок факультетов"',
    ) +
    `<div class="fields">${select("Команд", "count", Object.fromEntries(Array.from({ length: 15 }, (_, i) => [i + 2, i + 2])), 4)}${select("В команде", "size", { 1: "1 игрок", 2: "2 игрока", 3: "3 игрока", 4: "4 игрока", 5: "5 игроков" }, 5)}</div>` +
    select(
      "Формат каждого матча",
      "format",
      {
        bo1: "Одна карта",
        bo3: "До двух побед",
        bo5: "До трёх побед",
        show: "Три дуэли и три карты",
      },
      "bo1",
    ) +
    (live
      ? select(
          "Режим",
          "mode",
          { training: "Репетиция без сервера", live: "Живой сервер CS2" },
          "training",
        )
      : "<p>Доступна репетиция. Для живой игры подключите сервер CS2 и задайте пароль в настройках запуска.</p>")
  );
}
export function teamForm(t, i) {
  const group = t.teams[i];
  return (
    field(
      "Команда " + (i + 1),
      "name",
      group?.name,
      'maxlength="18" required',
    ) +
    `<p>Порядок посева определяет пары. Первый игрок — капитан. ${t.live ? "Укажите SteamID64 каждого игрока." : ""}</p>` +
    Array.from({ length: t.size }, (_, j) => {
      const p = group?.players[j];
      return `<div class="fields">${field("Ник " + (j + 1), "nick" + j, p?.nick, 'required maxlength="20"')}${field("Роль", "role" + j, p?.role || playerRoles[j], 'required maxlength="22"')}${t.live ? field("SteamID64", "id" + j, p?.steam, 'required inputmode="numeric" pattern="[0-9]{17}"') : ""}</div>`;
    }).join("") +
    '<details><summary>Логотип команды · необязательно</summary><label>PNG до 128 КБ, до 1024 × 1024<input type="file" name="badge" accept="image/png"></label>' +
    (group?.badge
      ? '<label><input type="checkbox" name="reset">Вернуть стандартную эмблему</label>'
      : "") +
    "</details>"
  );
}
function squad(t) {
  const count = t.teams.filter(Boolean).length;
  const limit =
    2 * (t.teams.length - 2 ** (Math.ceil(Math.log2(t.teams.length)) - 1));
  return `<div class="bar"><h3>Заявки   ${count} / ${t.teams.length}</h3>${!t.matches.length ? btn("seed", "Сформировать сетку", "ink", count < t.teams.length) : tag("Составы зафиксированы")}</div>
 <div class="tiles">${t.teams
   .map(
     (
       x,
       n,
     ) => `<article class="squad"><div class="bar"><small>${n >= limit ? "ПРОХОД БЕЗ ИГРЫ" : "ПАРА " + (Math.floor(n / 2) + 1)}   /   МЕСТО ${n + 1}</small>${!t.matches.length ? btn("team:" + n, x ? "Изменить" : "＋ Добавить", x ? "soft" : "ink") : ""}</div>
 ${x ? `<h3>${team(t, n)}</h3>${x.players.map((p) => `<div class="member"><strong>${esc(p.nick)}</strong><em>${esc(p.role)}</em></div>`).join("")}` : "<p>Введите название и ники игроков.</p>"}</article>`,
   )
   .join("")}</div>`;
}
function fixtures(t, grid) {
  const ms = t.matches;
  const date = (m) =>
    m.scheduled
      ? `<br><time>${new Date(m.scheduled * 1000).toLocaleString("ru-RU", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}</time>`
      : "";
  const series = (m) =>
    m.status === "done" && m.maps.length > 1
      ? [0, 1].map((n) => m.maps.filter((r) => r.winner === n).length)
      : m.score;
  const status = (m) =>
    m.status === "done"
      ? tag("Победа · " + result(t, m))
      : m === ms[t.current]
        ? tag(
            m.paused ? "Пауза" : m.status === "playing" ? "В игре" : "Сейчас",
            "warn",
          )
        : tag("Далее", "gray");
  if (!grid)
    return `<h3>Ход турнира</h3><div class="rows">${ms.map((m, i) => `<button data-act="match:${i}"><b>№ ${i + 1}</b><span>${stage(m)}${date(m)}</span><strong>${pair(t, m)}</strong>${status(m)}<b>↗</b></button>`).join("")}</div>`;
  return `<div class="ladder">${[...new Set(ms.map((m) => m.stage))]
    .map(
      (s, k) =>
        `<section>${ms
          .filter((m) => m.stage === s)
          .map(
            (m) =>
              `<button class="slot ${m === ms[t.current] ? "current" : ""}" data-act="match:${ms.indexOf(m)}"><small>${stage(m)}${date(m)}</small>${m.teams.map((id, j) => `<div class="bar ${m.winner === j ? "won" : ""}">${id == null ? "Победитель матча " + (ms.indexOf(ms.find((x) => x.stage === s * 2 && x.number === 2 * m.number - 1 + j)) + 1) : team(t, id)}<b>${id == null || m.gap ? "–" : series(m)[j]}</b></div>`).join("")}${status(m)}</button>`,
          )
          .join("")}</section>`,
    )
    .join("")}</div>`;
}
export function detail(t, i) {
  const m = t.matches[i];
  const mapRow = (r) =>
    `<div class="bar"><b>${maps[r.name]}</b>${r.score.join(" : ")} ${r.demo ? btn("download:" + r.demo.key, "Скачать демо") : t.live && r.id ? btn("archive:" + r.id, "Загрузить демо") : ""}</div>`;
  return `<p>${stage(m)} · ${pair(t, m)}</p>${m.status === "ready" ? btn("schedule:" + i, m.scheduled ? "Изменить время" : "Назначить время") : ""}${m.maps.map(mapRow).join("")}${!m.maps.length || m.status !== "done" || m.reason === "Техническое поражение" ? mapRow({ ...m, name: m.map }) : ""}<p>${m.winner !== null ? "Победитель · " + result(t, m) + " · " + m.reason : "Итог пока не утверждён"}</p>`;
}
const tournamentChecks = (t) =>
  `<article><small>РУЧНЫЕ ПРОВЕРКИ  /  КАРТА ${t.matches[t.current].maps.length + 1}</small>${Object.entries(
    checkNames,
  )
    .map(
      ([id, label]) =>
        `<button class="task" data-act="check:${id}"><b>${t.ready[id] ? "✓" : "○"}</b>${label}</button>`,
    )
    .join("")}</article>`;
function demoControls(t, m) {
  if (t.live || m.status !== "playing") return "";
  return `<article><small>РЕПЕТИЦИЯ   /   СОБЫТИЯ ИГРЫ</small><h3>Кто выиграл раунд?</h3><div class="flex">${m.teams.map((id, i) => btn("point:" + i, "+1   " + esc(t.teams[id].name), "ink", m.paused)).join("")}</div><div class="flex">${btn("buy", "Закупка") + btn("round", "Начать раунд", "soft", m.paused) + btn("bomb", "Бомба", "soft", m.paused) + btn("mvp", "MVP", "soft", m.paused)}</div></article>`;
}
function liveOptions(t, m) {
  if (!t.live || (m.status === "done" && !m.recording)) return "";
  return `<article><div class="bar"><small>ИГРОВОЙ СЕРВЕР</small>${tag(m.blocks.includes("Нет свежего сигнала CS2") ? "Нет связи" : "Bridge " + esc(m.plugin || "на связи"), m.blocks.includes("Нет свежего сигнала CS2") ? "bad" : "")}</div><h3>${maps[m.map]}</h3><p>Свяжите сервер с этой картой. Введите в консоли сервера</p><div class="flex"><code>stk_matchid ${m.id}</code>${btn("copyid", "Скопировать команду")}</div>
 ${m.blocks.map((s) => `<p>•  ${esc(s)}</p>`).join("") || "<p>Составы и карта совпадают.</p>"}
 <div class="flex">${m.status === "ready" ? btn("staff", "Настроить допуск") + btn("load", "Загрузить карту", "soft", !m.admitted) : ""}
 </div><hr><small>ЗАПИСЬ GOTV</small>${m.status === "ready" && !m.recording ? btn("auto_demo", m.auto_demo ? "Автозапись включена" : "Включить автозапись", "soft", !!m.pending) : ""}<p>${m.recording ? "Запрос принят. Проверьте на сервере файл " + esc(m.recording) : m.demo ? "Файл прикреплён. Проверьте воспроизведение." : "Включите GOTV на сервере. После остановки загрузите готовый файл."}</p>
 <div class="flex">${m.recording ? btn("stop_record", "Остановить запись", "ink", !!m.pending) : btn("record", "Начать запись", "ink", !!m.pending || m.status === "duel" || !!m.demo || !!m.stopped_at)}
 ${m.demo ? btn("download:" + m.demo.key, "Скачать демо") : btn("archive", "Загрузить демо", "soft", !!m.recording)}</div></article>`;
}
function duel(t, m) {
  const list = Object.keys(maps).filter(
    (x) => !m.bans.includes(x) && !m.maps.some((r) => r.name === x),
  );
  return `<article><small>ДУЭЛЬ   ${m.maps.length + 1}  /  ${m.duel.length} ИЗ 7</small>
 <h3>${m.veto ? esc(t.teams[m.teams[m.chooser]].name) + " исключает карту" : "Кто выиграл раунд?"}</h3><div class="flex">${m.veto ? list.map((x) => btn("ban:" + x, maps[x])).join("") : m.teams.map((n, j) => btn("duel_point:" + j, esc(t.teams[n].players[m.pair[j]].nick) + "  ·  " + m.duel.filter((x) => x === j).length)).join("")}</div><p>Результат дуэли отмечает оператор. Баны после 3, 6 и 7 раундов.</p></article>`;
}
function actions(t, m) {
  if (m.status === "duel") return duel(t, m);
  if (m.status === "done")
    return `<article class="next"><small>${t.champion !== null ? "ЧЕМПИОН ТУРНИРА" : "ПОБЕДИТЕЛЬ МАТЧА"}</small>${team(t, m.teams[m.winner])}${t.live && !m.demo ? btn("archive", "Загрузить демо") : ""}${t.champion !== null ? btn("export", "Скачать протокол", "ink") : btn("next", "Следующий матч →", "ink")}</article>`;
  if (m.status === "ready") {
    const pairNeeded = t.format === "show" && !m.bans.length;
    return `<article class="next"><small>КАРТА ${m.maps.length + 1}  /  ${type(t)}</small><h3>${maps[m.map]}</h3>${!t.practice && !pairNeeded && !m.bans.length ? btn("map", "Сменить карту") : ""}${pairNeeded ? btn("duel", "Выбрать дуэлянтов", "ink") : btn("start", "Начать игру →", "ink", m.blocks.length > 0 || (m.auto_demo && !m.recording) || t.shutdown || t.server_exit != null)}${m.blocks.length ? esc(m.blocks[0]) : ""}</article>`;
  }
  return `<article class="next"><small>КАРТА ${m.maps.length + 1}  /  ${maps[m.map].toUpperCase()}</small>${m.review !== "none" ? btn("go:judge", "Открыть проверку →", "ink") : btn("go:director", "Пульт режиссёра →", "ink")}
 ${btn("score", "Сверить счёт")}${m.recording ? btn("close_map", "Завершить карту и сохранить демо", "ink", !!m.pending) : btn("result", "Утвердить итог карты", "soft", m.review !== "none" || m.gap || !!m.recording || (m.closing && !m.demo) || !!m.pending || m.score[0] === m.score[1])}</article>`;
}
export function notice(m) {
  const warning =
    m.error ||
    (m.pending
      ? "Ждём подтверждения сервера…"
      : m.notice ||
        (m.review === "requested"
          ? "Судья запросил проверку"
          : m.paused
            ? "Игра остановлена"
            : ""));
  return warning ? `<div class="notice">${esc(warning)}</div>` : "";
}

function setup(t, m, now, catalog, media) {
  const checked = Object.values(t.ready).filter(Boolean).length;
  const tasks = [
    [
      "Игровой сервер",
      t.live ? now - m.last < 15 : catalog.live,
      t.live
        ? "Проверьте сигнал Bridge, стороны и карту."
        : "Для живой игры настройте адрес, секрет и ID сервера.",
    ],
    [
      "Доступ штаба",
      !catalog.local,
      catalog.local
        ? "Репетиция только на этом компьютере. Для сети задайте пароль и HTTPS."
        : "Выдайте отдельную ссылку каждой роли.",
    ],
    [
      "OBS",
      t.live && now - t.obs.at < 6,
      "Добавьте табло поверх захвата и подключите агент режиссёра.",
    ],
    [
      "Канал комментатора",
      Boolean(media),
      "Для просмотра нужен адрес WHEP. Картинку и звук проверьте отдельно.",
    ],
  ];
  if (t.live) {
    const roles = t.stations?.roles || {};
    tasks.push(
      [
        "Две команды",
        m.admitted && m.side !== null && now - m.last < 15,
        "На сервере есть оба состава и определены стороны.",
      ],
      [
        "Судья и режиссёр",
        !!roles.judge && !!roles.director,
        "Откройте обе персональные ссылки, в том числе на ноутбуках.",
      ],
      [
        "Табло и программа",
        !!roles.overlay && now - t.obs.at < 6 && t.obs.scene === t.scene,
        "Сверьте картинку на выходе OBS. Открытая ссылка сама по себе не подтверждает видео.",
      ],
      [
        "Запись эфира",
        now - t.obs.at < 6 && t.obs.record,
        "Начните локальную запись в OBS. Файл демо сохраняется отдельно.",
      ],
    );
  }
  return `<section class="preflight"><div class="bar"><h3>${t.live ? "Подключения" : "Подготовка к живой игре"}</h3>${tag(t.live ? "Проверка карты" : "Репетиция", "warn")}</div>
 <div class="setupCards">${tasks.map(([name, ok, help], i) => `<article><div class="bar"><b>${name}</b>${tag(ok ? (t.live && i !== 1 && i !== 3 ? "Есть связь" : "Настроено") : i === 2 && !t.live ? "Вне репетиции" : "Проверить", ok ? "" : "gray")}</div><p>${help}</p></article>`).join("")}</div></section>
 <div class="two space">${tournamentChecks(t)}${(t.practice ? serverPanel(t, m, now) : liveOptions(t, m)) || `<article class="guide"><small>ПРОВЕРЕНО ВРУЧНУЮ   /   ${checked} ИЗ 4</small><progress max="4" value="${checked}"></progress><h3>${checked === 4 ? "Проверки отмечены" : "Следующий шаг"}</h3><p>${t.live ? "Проверьте результат и файлы матча." : "Попробуйте переключить сцену и запросить паузу с другой вкладки. Для игры на сервере создайте отдельный турнир."}</p><div class="flex">${btn("go:director", "Открыть пульт", "ink")}${btn("go:judge", "Экран судьи")}</div></article>`}</div>`;
}
export function organizer(t, m, tab, log, now, catalog, media) {
  const tabs = ["Обзор", "Сетка", "Участники", "Проверки", "Журнал"];
  if (!m) tab = 2;
  const header = title(
    `${mode(t).toUpperCase()}   /   CS2   /   ${t.size} × ${t.size}   /   ${type(t)}`,
    esc(t.name),
    m
      ? btn("design", "Оформление", "soft") +
          btn("go:access", "Пригласить команду эфира ↗", "ink")
      : "",
  );
  const bar = m
    ? `<div class="bar"><div class="tabs">${tabs.map((x, i) => btn("tab:" + i, x, i === tab ? "on" : "")).join("")}</div><small>МАТЧ ${t.current + 1} ИЗ ${t.matches.length}</small></div>`
    : "";
  if (tab === 2) return header + bar + squad(t);
  if (tab === 1) return header + bar + fixtures(t, true);
  if (tab === 3) return header + bar + setup(t, m, now, catalog, media);
  if (tab === 4)
    return (
      header +
      bar +
      `<div class="space">${btn("export", "Скачать протокол") + (m.marks?.length ? btn("moments", "Скачать метки") : "") + journal(log)}</div>`
    );
  return (
    header +
    bar +
    notice(m) +
    `<div class="adminrow"><section class="feature">${wave()}<small>${stage(m)}   /   ${m.status === "done" ? "ЗАВЕРШЁН" : m.status === "ready" ? "ПОДГОТОВКА" : m.status === "duel" ? "ДУЭЛЬ" : m.paused ? "ПАУЗА" : "В ИГРЕ"}</small><div class="face">${team(t, m.teams[0])}<b>${score(m)}</b>${team(t, m.teams[1])}</div><span>${maps[m.map]}   /   ${type(t)} ${m.maps.length ? "   /   По картам " + [0, 1].map((n) => m.maps.filter((r) => r.winner === n).length).join(":") : ""}</span></section>${actions(t, m)}</div>${t.practice ? serverPanel(t, m, now) + connections(t) : liveOptions(t, m)}${demoControls(t, m)}${fixtures(t, false)}`
  );
}
function journal(log) {
  return `<article><small>ПОСЛЕДНИЕ ДЕЙСТВИЯ</small>${
    log
      .filter((x) => x.text)
      .map(
        (x) =>
          `<p><time>${new Date(x.time * 1000).toLocaleTimeString("ru-RU")}</time>     ${esc(x.text)}</p>`,
      )
      .join("") || "<p>Действий пока нет.</p>"
  }</article>`;
}
export function director(t, m, preview, log, now) {
  const obs = t.obs,
    online = now - obs.at < 6;
  const actual = t.live ? (online ? obs.scene : null) : t.scene;
  const program =
    online && obs.preview
      ? `<div class="frame"><img class="programShot" src="data:image/jpeg;base64,${esc(obs.preview)}" alt="Кадр из OBS"></div>`
      : Object.hasOwn(scenes, actual)
        ? frame(t, actual, now)
        : '<div class="frame blank">Нет подтверждения OBS</div>';
  const choices = Object.entries(scenes).filter(
    ([s]) =>
      !(
        (["duel", "veto"].includes(s) && m.status !== "duel") ||
        (s === "winner" && m.status !== "done")
      ),
  );
  const status = t.live
    ? [
        tag(
          now - m.last < 15 ? "CS2 на связи" : "Нет CS2",
          now - m.last < 15 ? "" : "bad",
        ),
        tag(online ? "OBS на связи" : "Нет OBS", online ? "" : "bad"),
        tag(
          online && obs.stream ? "Выход включён" : "Выход не подтверждён",
          "warn",
        ),
        tag(
          online && obs.record ? "Идёт запись" : "Запись не подтверждена",
          online && obs.record ? "" : "warn",
        ),
      ]
    : [tag("Репетиция без OBS", "warn")];
  return (
    title(
      esc(t.name) + "   /   " + stage(m),
      "Пульт режиссёра",
      btn("delay", "Сдвиг графики · " + t.delay + " с"),
    ) +
    `<div class="strip">${status.join("")}${tag("Запрошено · " + scenes[t.scene], "gray")}</div>${notice(m)}${highlights(t, m, true)}
 <div class="two"><section><div class="label">${tag(t.live ? (online && obs.preview ? "OBS · контрольный кадр" : "Сцена OBS · схема") : "Программа", "red")}<b>${esc(scenes[actual] || actual || "—")}</b></div>${program}</section><section><div class="label">${tag("Предпросмотр", "lime")}<b>${scenes[preview]}</b></div>${frame(t, preview, now)}</section></div>
 <div class="bar switch"><div class="tabs">${choices.map(([s, name]) => btn("preview:" + s, name, preview === s ? "on" : "")).join("")}</div>${btn("cut", actual === preview ? "В программе" : t.live ? "Переключить OBS →" : "Показать →", "accent", actual === preview && t.scene === preview)}</div>
 <div class="two">${m.status === "duel" ? duel(t, m) : tournamentChecks(t)}${journal(log.slice(0, 4))}</div>`
  );
}
export function judge(t, m) {
  const state =
    m.status === "done"
      ? "done"
      : m.status !== "playing" || m.closing
        ? "waiting"
        : m.review;
  const info = {
    done: [
      "Итог утверждён",
      "Победитель · " + (m.winner === null ? "" : result(t, m)),
    ],
    waiting: ["Ждём начала", "Проверка доступна во время игры."],
    none: [
      "Нужна проверка?",
      "Пауза будет запрошена в начале следующего раунда.",
    ],
    requested: ["Запрос отправлен", "Дождитесь подтверждения паузы."],
    paused: [
      "Игра на паузе",
      t.practice
        ? "Продолжите игру после проверки."
        : "Продолжите игру или укажите проигравшую команду.",
    ],
  }[state];
  return `<article class="phone"><div class="bar">${word}<small>СУДЬЯ   /   ${stage(m)}</small></div><div class="mobileScore">${m.teams.map((n, i) => `<div>${team(t, n)}<b>${m.gap ? "—" : m.score[i]}</b></div>`).join("")}</div>
 <div>${maps[m.map]}  /  ${mode(t)}</div><hr>${notice(m)}<h3>${info[0]}</h3><p>${info[1]}</p>
 <div class="cta">${m.pending ? "Ждём сервер…" : state === "none" ? btn("review", "Запросить проверку", "accent") : state === "requested" ? (m.error ? "" : btn("cancel", "Отменить запрос")) + btn("pause", t.live ? "Запросить паузу сейчас" : "Репетиция · начало закупки", "soft") : state === "paused" ? btn("resume", "Продолжить игру", "accent") + (t.practice ? [] : m.teams).map((n, i) => btn("loss:" + i, "Техпоражение · " + esc(t.teams[n].name), "danger")).join("") : ""}</div></article>`;
}
export function access(t, m, links, hours) {
  const list = {
    judge: "Судья",
    operator: "Оператор камеры",
    director: "Режиссёр",
    watch: "Комментатор · WHEP",
    overlay: "Табло · источник браузера OBS",
    ...(t.practice
      ? { server: "Сервер с ботами · STK Station.cmd" }
      : t.live
        ? { archive: "Архив GOTV · STK Station.cmd" }
        : {}),
    ...(t.live ? { camera: "Станция наблюдателя · STK Station.cmd" } : {}),
    ...(t.live
      ? { agent: "Управление OBS · STK OBS.cmd", publish: "Публикация WHIP" }
      : {}),
  };
  return (
    title(stage(m) + "   /   " + pair(t, m), "Доступ к карте") +
    connections(t, true) +
    `<div class="accessHeader"><div><h3>Срок новых ссылок</h3><p>${links.local ? "Локальная репетиция. Ссылки открываются на этом компьютере." : "Доступ прекращается при смене карты. Передавайте ссылки лично."}</p></div><div class="tabs">${[1, 4, 12, 24].map((h) => btn("hours:" + h, h + " ч", h === hours ? "on" : "")).join("")}</div></div>
 ${Object.entries(list)
   .map(
     ([id, label]) =>
       `<div class="checkrow"><strong>${label}</strong><span>${links.counts[id] ? tag("Выдано · " + links.counts[id]) : tag("Не выдано", "gray")}</span>${btn("link:" + id, ["publish"].includes(id) ? "Выдать ключ" : "Получить ссылку")}${btn("revoke:" + id, "Отозвать", "danger", !links.counts[id])}</div>`,
   )
   .join(
     "",
   )}<p>Отзыв закрывает новые запросы. Активную видеосессию завершите в медиасервере.</p><p>ID турнира   ${t.id}   /   ID карты   ${m.id}</p>`
  );
}
