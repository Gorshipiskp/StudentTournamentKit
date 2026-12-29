import { btn, tag } from "./panels.js";
import { esc, maps, stage } from "./cast.js";
import { word } from "./graphics.js";

const status = {
  draft: "Регистрация",
  ready: "Подготовка",
  duel: "Дуэль",
  playing: "В игре",
  review: "Проверка судьи",
  paused: "Пауза",
  archive: "Сверка итога",
  next: "Между матчами",
  stopped: "Сервер остановлен",
  done: "Завершён",
};
function dateOf(t) {
  return new Date(t.created * 1000).toLocaleString("ru-RU", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}
export function home(data) {
  return `<div class="title"><div><small>STK STUDIO  /  COUNTER-STRIKE 2</small><h1>Турниры</h1></div>${btn("new", "＋ Создать турнир", "ink")}</div>
  <div class="launches">
  <button type="button" class="withBots" data-act="practice"><small>СЕРВЕР CS2 · DUST II</small><b>Генеральная репетиция</b><span>10 ботов, пульты команды, OBS и запись GOTV</span><strong>Создать репетицию →</strong></button>
  <button type="button" class="tryStudio" data-act="sample"><small>БЕЗ СЕРВЕРА</small><b>Пробный матч</b><span>Готовые составы и ручной счёт. Попробуйте сцены и судейскую паузу.</span><strong>Открыть новый пример →</strong></button>
  </div>
  ${data.local ? '<p class="networkNote">Для работы с ноутбуков откройте <b>STK Network.cmd</b> на одном компьютере. Сетевой режим хранит турниры отдельно.</p>' : ""}
  <section class="library"><div class="bar"><h3>Сохранённые турниры <small>${data.cups.length}</small></h3>
  ${data.cups.length ? '<input id="findCup" type="search" aria-label="Поиск по турниру или команде" placeholder="Турнир или команда" autocomplete="off">' : ""}</div>
  <div id="cupRows">${cupRows(data)}</div></section>`;
}
export function homeHeader(local) {
  return `<div class="brandWrap">${word}<span>Studio</span></div><div>${tag(local ? "Только на этом ПК" : "Сетевой режим", local ? "gray" : "")}${local ? "" : btn("logout", "Выйти", "")}</div>`;
}
export function cupRows(data, query = "") {
  const rows = data.cups.filter((t) =>
    [t.name, ...t.teams].some((v) =>
      v.toLowerCase().includes(query.trim().toLowerCase()),
    ),
  );
  if (!rows.length)
    return `<p class="emptyList">${data.cups.length ? "Совпадений нет. Попробуйте другое название." : "Здесь появятся турниры, репетиции и примеры. Выберите вариант выше."}</p>`;
  return rows
    .map((t) => {
      const mode = t.practice
        ? "Боты 5 × 5"
        : t.live
          ? "Сервер CS2"
          : "Без сервера";
      const label = t.format === "show" ? "Дуэли" : t.format.toUpperCase();
      const who = t.winner
        ? "Победитель · " + esc(t.winner)
        : t.pair.length
          ? t.pair.map(esc).join("  /  ")
          : `Заявок · ${t.registered} из ${t.total}`;
      return `<button type="button" data-act="open:${t.id}" class="cupRow">
  <span><b>${esc(t.name)}</b><small>${dateOf(t)} · ${mode}</small></span>
  <span>${who}<small>${label}${t.pair.length ? " · Матч " + t.current + " из " + (t.total - 1) : ""}</small></span>
  ${tag(status[t.state], ["stopped", "done", "draft"].includes(t.state) ? "gray" : ["review", "paused", "archive", "ready"].includes(t.state) ? "warn" : "")}<span aria-hidden="true">↗</span></button>`;
    })
    .join("");
}

export const roles = {
  server: ["Сервер с ботами", "STK Station.cmd на сервере"],
  agent: ["Управление OBS", "STK OBS.cmd на ПК трансляции"],
  overlay: ["Табло", "Источник «Браузер» в OBS"],
  camera: ["Станция наблюдателя", "STK Station.cmd на ПК с клиентом CS2"],
  archive: ["Архив GOTV", "STK Station.cmd на сервере"],
  publish: ["Ключ публикации", "Для отправки видео комментаторам"],
  judge: ["Судья", "Проверка, пауза и продолжение игры"],
  director: ["Режиссёр", "Сцены, графика и повторы"],
  operator: ["Оператор камеры", "Выбор игрока и метки моментов"],
  watch: ["Комментатор", "Просмотр матча и составов"],
};
export function access(t, m, links, hours) {
  const live = t.live;
  const connected = t.stations?.roles || {};
  const row = (id) => {
    const [label, help] = roles[id],
      count = links.counts[id] || 0;
    const station = ["agent", "server", "archive", "camera"].includes(id);
    const get =
      id === "publish"
        ? "Выдать ключ"
        : station
          ? "Пригласить"
          : "Выдать ссылку";
    return `<div class="accessRole"><div><b>${label}</b><span>${help}</span></div>
     <div class="roleState">${id === "publish" ? "" : tag(connected[id] ? "На связи" : "Не подключён", connected[id] ? "" : "gray")}<span>${count ? "Действует · " + count : "Доступ не выдан"}</span></div>
     <div class="roleActions">${btn("link:" + id, get, count ? "soft" : "ink")}${count ? btn("revoke:" + id, "Отозвать", "revoke") : ""}</div></div>`;
  };
  const people = ["judge", "director", ...(live ? ["operator"] : []), "watch"];
  const apps = live
    ? [
        ...(t.practice ? ["server"] : []),
        "agent",
        "overlay",
        "camera",
        ...(!t.practice ? ["archive"] : []),
        "publish",
      ]
    : ["overlay"];
  return `<div class="title"><div><small>${stage(m)} · ${m.teams.map((n) => esc(t.teams[n].name)).join(" / ")} · ${maps[m.map]}</small><h1>Доступ к карте</h1></div>${btn("go:cup", "← К турниру")}</div>
 <div class="invites"><div><b>Срок новых приглашений</b><p>${links.local ? "Только для этого ПК. Для других устройств запустите STK Network.cmd." : "После смены карты выдайте новые приглашения. Передавайте их лично."}</p></div>
 <div class="tabs">${[1, 4, 12, 24].map((h) => btn("hours:" + h, h + " ч", h === hours ? "on" : "")).join("")}</div></div>
 <div class="roleGroups"><section><h3>Команда <small>ОТКРЫТЬ В БРАУЗЕРЕ</small></h3>${people.map(row).join("")}
 <div class="roleHelp"><b>${live ? "Как распределить роли" : "Ручной режим"}</b><p>${live ? "Основной ПК — сервер, CS2 и OBS. На первом ноутбуке откройте режиссёра и оператора в разных вкладках. На втором — судью." : "Репетиция без CS2. Попробуйте судейскую паузу и смену сцен. Для управления камерой создайте репетицию с ботами."}</p></div></section>
 <section><h3>Программы <small>ВСТАВИТЬ В ПРИЛОЖЕНИЕ</small></h3>${apps.map(row).join("")}</section></div>
 <p class="mutedInfo">Подключения за последние 12 секунд · сетевых адресов ${t.stations?.addresses || 0}. Отзыв запрещает новые запросы. Активную видеосессию завершите в медиасервере.</p>
 <p class="mutedInfo">Турнир <code>${t.id}</code> · Карта <code>${m.id}</code></p>`;
}
export function mapGrid(m, duel = false) {
  return `<div class="mapPicker">${Object.entries(maps)
    .map(([id, name], i) => {
      const used = m.maps.some((x) => x.name === id),
        banned = m.bans.includes(id);
      const art = `<span class="mapPhoto" style="--column:${i % 4};--row:${Math.floor(i / 4)}"></span><b>${name}</b>`;
      const hint = used
        ? "Сыграна"
        : banned
          ? "Исключена"
          : duel
            ? "Исключить"
            : m.map === id
              ? "Выбрана"
              : "";
      if (duel)
        return btn(
          "ban:" + id,
          art + `<span>${hint}</span>`,
          "mapTile",
          used || banned,
        );
      return `<label class="mapTile"><input type="radio" name="map" value="${id}" ${id === m.map ? "checked" : ""} ${used ? "disabled" : ""}>${art}<span>${used ? "Сыграна" : ""}</span></label>`;
    })
    .join("")}</div>`;
}
