import { operator } from "./rig.js";
import { designEditor } from "./design.js";
import { frame, esc, maps, scenes } from "./cast.js";
import {
  btn,
  field,
  select,
  top,
  names,
  cupForm,
  teamForm,
  detail,
  organizer,
  director,
  judge,
} from "./panels.js";
import {
  home,
  homeHeader,
  cupRows,
  access,
  roles,
  mapGrid,
} from "./workspace.js";
import { watch, disconnect, connect } from "./watch.js";
const $ = (s) => document.querySelector(s);
const header = $("header"),
  main = $("main"),
  dialog = $("dialog"),
  notice = $("#alert");
const isSource = new URLSearchParams(location.search).has("source");
if (isSource) {
  document.body.className = "source";
  main.replaceChildren();
}
const guest = new URLSearchParams(location.hash.slice(1)).get("access");
let token = guest || sessionStorage.studio || "",
  catalog,
  role = "",
  t,
  id = "",
  page = "",
  tab = 0,
  preview = "teams",
  log = [],
  media,
  offset = 0;
let links = { counts: {} },
  hours = 12;
let busy = false,
  loading = false,
  online = true,
  epoch = 0,
  toast,
  submit,
  shown,
  queue = [],
  lastTick = 0;
const now = () => Date.now() / 1000 + offset;
const match = () => t?.matches[t.current];
const path = () => "/cups/" + id;
function flash(message, sticky = false) {
  clearTimeout(toast);
  notice.hidden = !message;
  notice.textContent = message;
  if (!sticky) toast = setTimeout(() => (notice.hidden = true), 4700);
}
async function api(url, data, blob = false) {
  const headers = token ? { Authorization: "Bearer " + token } : {};
  const options = {
    headers,
    signal: AbortSignal.timeout(data instanceof FormData ? 180000 : 9000),
  };
  if (data) {
    options.method = "POST";
    if (data instanceof FormData) options.body = data;
    else {
      headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(data);
    }
  }
  const res = await fetch(url, options);
  if (!res.ok) {
    const detail = (await res.json().catch(() => ({}))).detail;
    throw Object.assign(
      new Error(
        typeof detail === "string" ? detail : "Не удалось выполнить операцию.",
      ),
      { status: res.status },
    );
  }
  return blob ? res.blob() : res.json();
}
function clear() {
  epoch++;
  flash("");
  id = "";
  t = null;
  shown = null;
  queue = [];
  disconnect();
  dialog.close();
  main.replaceChildren();
  main.lastMarkup = null;
  header.lastMarkup = null;
  header.hidden = true;
  document.body.className = "";
  main.className = "";
}
function fail(err) {
  if (isSource) {
    online = false;
    main.replaceChildren();
    if (err.status === 401) {
      clear();
      document.body.className = "source";
    }
    return;
  }
  if (err.status === 401) {
    clear();
    if (guest) {
      if (role === "overlay") document.body.className = "source";
      else main.textContent = err.message;
      return;
    }
    delete sessionStorage.studio;
    token = "";
    main.innerHTML = "<h1>STK Studio</h1>" + btn("login", "Войти", "accent");
    login(err.message);
    return;
  }
  if (dialog.open) {
    const output = dialog.querySelector("output");
    if (output) {
      output.textContent = err.status
        ? err.message
        : "Нет ответа. Проверьте соединение и данные.";
      output.scrollIntoView({ block: "nearest" });
    }
  } else if (role !== "overlay")
    flash(
      err.status ? err.message : "Нет ответа. Проверяем связь…",
      !err.status,
    );
  if (!err.status) {
    online = false;
    disconnect();
    if (role === "overlay") main.replaceChildren();
  }
}
function modal(title, text, button = "", fn = null) {
  submit = fn;
  dialog.innerHTML = `<form><h3>${esc(title)}</h3>${text}<output role="alert"></output><div class="flex">${btn("close", button ? "Отмена" : "Закрыть")}${button ? `<button class="accent">${button}</button>` : ""}</div></form>`;
  if (!dialog.open) dialog.showModal();
  dialog
    .querySelector(".mapPicker input:checked")
    ?.focus({ preventScroll: true });
}
function login(message = "") {
  modal(
    "Вход организатора",
    field("Пароль", "password", "", 'type="password" required') +
      "<p>" +
      esc(message) +
      "</p>",
    "Войти",
    async (f) => {
      token = sessionStorage.studio = (await api("/session", f)).token;
      await list(true);
    },
  );
}
function remember(replace = false) {
  if (guest || isSource) return;
  const state = { studio: true, id, page, tab };
  if (
    !replace &&
    id === history.state?.id &&
    page === history.state?.page &&
    tab === history.state?.tab
  )
    return;
  history[replace ? "replaceState" : "pushState"](state, "", location.pathname);
}
async function list(restore = false) {
  clear();
  catalog = await api("/cups");
  const dest = restore && history.state?.studio ? history.state : null;
  if (dest?.id && catalog.cups.some((c) => c.id === dest.id))
    return openCup(dest.id, dest);
  page = "list";
  tab = 0;
  document.title = "Турниры · STK Studio";
  document.body.className = "light";
  main.className = "cup lobby";
  header.hidden = false;
  header.innerHTML = homeHeader(catalog.local);
  main.innerHTML = home(catalog);
  const search = $("#findCup");
  if (search)
    search.oninput = () =>
      ($("#cupRows").innerHTML = cupRows(catalog, search.value));
  remember(restore);
  window.scrollTo(0, 0);
}
async function openCup(key, dest = null) {
  clear();
  id = key;
  role = "";
  tab = dest?.tab ?? 0;
  preview = "teams";
  page = dest && Object.hasOwn(names, dest.page) ? dest.page : "cup";
  await refresh(true);
  if (!guest) remember(!!dest);
  window.scrollTo(0, 0);
}
window.addEventListener("popstate", () => {
  if (!guest && !isSource) guard(() => list(true), true);
});
async function refresh(force = false) {
  if (!id) return;
  const seq = ++epoch;
  const res = await api(
    path() + (t && !force && online ? "?since=" + t.rev : ""),
  );
  if (seq !== epoch) return;
  offset = res.now - Date.now() / 1000;
  if (!online) flash("");
  online = true;
  if (!res.cup) {
    if (t && JSON.stringify(res.camera) !== JSON.stringify(t.camera)) {
      t.camera = res.camera;
      if (page === "operator") render();
    }
    if (
      t &&
      res.stations &&
      JSON.stringify(res.stations) !== JSON.stringify(t.stations)
    ) {
      t.stations = res.stations;
      render();
    }
    if (
      t?.live &&
      match() &&
      now() - match().last > 15 &&
      match().blocks &&
      !match().blocks.includes("Нет свежего сигнала CS2")
    )
      return refresh(true);
    return;
  }
  const old = match()?.id;
  t = res.cup;
  t.camera = res.camera;
  t.stations = res.stations;
  role = res.role;
  log = res.log;
  media = res.media;
  if (role !== "owner") page = role;
  else if (!match() || (page === "operator" && !t.live)) page = "cup";
  if (old !== match()?.id) {
    if (old && dialog.open) {
      dialog.close();
      flash("Карта сменилась. Откройте настройки заново.");
    }
    if (old && role === "owner" && t.live)
      flash("Новая карта. Обновите приглашения и ссылку табло.", true);
    if (page === "access") links = await api(path() + "/links");
    queue = [];
    shown = null;
    preview = "teams";
    disconnect();
  }
  if (
    (["veto", "duel"].includes(preview) && match()?.status !== "duel") ||
    (preview === "winner" && match()?.status !== "done")
  )
    preview = "teams";
  if (role === "overlay") {
    if (queue.length && queue.at(-1).data.delay !== t.delay) queue = [];
    queue.push({ at: now() + t.delay, data: t });
  }
  render();
}
function paint(element, markup) {
  if (element.lastMarkup !== markup || !element.firstChild) {
    element.innerHTML = markup;
    element.lastMarkup = markup;
  }
}
function render() {
  if (!t) return;
  const m = match();
  document.title = (names[page] || "Studio") + " · " + t.name;
  if (role === "overlay") {
    document.body.className = "source";
    while (queue.length && queue[0].at <= now()) shown = queue.shift().data;
    if (shown && online) {
      const output = frame(shown, shown.scene, now() - shown.delay, true);
      if (main.output !== output || !main.firstChild) {
        main.innerHTML = output;
        main.output = output;
      }
    }
    return;
  }
  const owner = role === "owner";
  header.hidden = !owner;
  if (owner) paint(header, top(t, page, owner));
  document.body.className = ["cup", "access"].includes(page) ? "light" : "";
  main.className = { director: "desk", overlay: "air" }[page] || page;
  if (["watch", "overlay"].includes(page)) main.lastMarkup = null;
  if (page === "watch") return watch(main, t, media, role, now());
  if (page === "cup")
    paint(main, organizer(t, m, tab, log, now(), catalog, media));
  if (page === "access") paint(main, access(t, m, links, hours));
  if (page === "director") paint(main, director(t, m, preview, log, now()));
  if (page === "operator") paint(main, operator(t, m, now()));
  if (page === "judge") paint(main, judge(t, m, now()));
  if (page === "overlay") {
    let body = frame(t, t.scene, now());
    if (!document.fullscreenElement)
      main.innerHTML = `<div class="bar"><h3>${scenes[t.scene]}</h3>${btn("full", "На весь экран ↗")}</div>${body}`;
    else
      document.fullscreenElement.innerHTML = body.slice(
        '<div class="frame">'.length,
        -6,
      );
  }
}
async function change(action, data = {}, version = t.version) {
  const key = crypto.randomUUID();
  const applied = await api(path() + "/action", {
    key,
    version,
    action,
    ...data,
  });
  if (action === "focus") {
    const current = id;
    setTimeout(() => {
      if (id === current && !busy && !loading && page === "operator")
        refresh().catch(fail);
    }, 230);
  }
  if (action === "seed") {
    tab = 0;
    remember(true);
  }
  await refresh(true);
  return applied;
}
async function download(url, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await api(url, null, true));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
async function act(button) {
  const [a, v] = button.dataset.act.split(":");
  const m = match(),
    ver = t?.version;
  const send = (a, d) => change(a, d, ver);
  const confirm = (title, body, action, data = {}, label = "Подтвердить") =>
    modal(title, `<p>${body}</p>`, label, () => send(action, data));
  switch (a) {
    case "close":
      return dialog.close();
    case "login":
      return login();
    case "logout":
      await api("/logout", {});
      token = "";
      delete sessionStorage.studio;
      return list();
    case "list":
    case "home":
      return list();
    case "open":
      return openCup(v);
    case "practice":
      return openCup((await api("/cups", { practice: true })).id);
    case "focus":
      return send("focus", {
        target: ["auto", "bomb"].includes(v) ? v : Number(v),
      });
    case "close_map":
      return confirm(
        "Завершить карту " + maps[m.map] + "?",
        esc(t.teams[m.teams[0]].name) +
          " " +
          m.score.join(" : ") +
          " " +
          esc(t.teams[m.teams[1]].name) +
          ". Studio остановит запись и перестанет учитывать новые раунды этой карты. Итог утверждается после сохранения демо.",
        "close_map",
      );
    case "shutdown":
      return confirm(
        "Остановить тестовый сервер?",
        m.status === "done"
          ? "Для следующего запуска создайте новую репетицию."
          : "Матч ещё не завершён. После остановки продолжить эту репетицию будет нельзя.",
        "shutdown",
      );
    case "mark":
      await send("mark");
      return flash("Момент отмечен");
    case "moments": {
      const saved = v
        ? t.matches.flatMap((game) => game.maps).find((r) => r.id === v)
        : m;
      if (!saved?.marks?.length) return flash("Для этой карты нет меток.");
      const blob = new Blob(
        [
          JSON.stringify(
            {
              match: saved.id,
              map: saved.map || saved.name,
              started: saved.started_at,
              record: saved.record_at,
              marks: saved.marks,
            },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      );
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = saved.id + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
      return;
    }
    case "replay":
      return confirm(
        "Показать повтор в эфире?",
        "После ролика OBS вернётся к выбранной сцене.",
        "replay",
      );
    case "sample":
      return openCup((await api("/cups", { demo: true })).id);
    case "new":
      return modal(
        "Новый турнир",
        cupForm(catalog.live),
        "Создать",
        async (f) =>
          openCup((await api("/cups", { ...f, live: f.mode === "live" })).id),
      );
    case "go":
      if (v === "access") links = await api(path() + "/links");
      disconnect();
      page = v;
      if (v === "cup") tab = 0;
      remember();
      render();
      window.scrollTo(0, 0);
      return;
    case "full":
      return main.querySelector(".frame").requestFullscreen();
    case "design": {
      const saved = JSON.stringify(t.design);
      return designEditor(
        t,
        async (design) => {
          if (t.matches[t.current].id !== m.id)
            throw new Error("Сменилась карта. Откройте настройки заново.");
          if (JSON.stringify(t.design) !== saved)
            throw new Error("Стиль изменился. Откройте настройки заново.");
          return change("design", { design });
        },
        () => dialog.close(),
        flash,
      );
    }
    case "hours":
      hours = +v;
      return render();
    case "copyid":
      try {
        await navigator.clipboard.writeText("stk_matchid " + m.id);
        return flash("Команда скопирована");
      } catch {
        return modal(
          "Команда сервера",
          field(
            "Скопируйте через Ctrl+C",
            "command",
            "stk_matchid " + m.id,
            "readonly",
          ),
        );
      }
    case "tab":
      tab = +v;
      remember();
      return render();
    case "preview":
      preview = v;
      return render();
    case "cut":
      return send("scene", { scene: preview });
    case "watch":
      return connect(media, token);
    case "team":
      return modal(
        "Заявка на турнир",
        teamForm(t, +v),
        "Сохранить",
        async (f) => {
          let badge = f.reset ? "" : t.teams[v]?.badge;
          if (f.badge.size) {
            const data = new FormData();
            data.append("file", f.badge);
            badge = (await api("/badges", data)).badge;
          }
          return send("team", {
            badge,
            name: f.name,
            index: +v,
            players: Array.from({ length: t.size }, (_, i) => ({
              nick: f["nick" + i],
              role: f["role" + i],
              steam: f["id" + i] || "",
            })),
          });
        },
      );
    case "seed":
      return confirm(
        "Зафиксировать составы?",
        "После посева нельзя изменить игроков и порядок пар.",
        "seed",
      );
    case "match":
      return modal("Матч № " + (+v + 1), detail(t, +v));
    case "download":
      return download("/archive/" + v, v + ".dem");
    case "export":
      return download(path() + "/protocol", "protocol-" + id + ".json");
    case "delay":
      return modal(
        "Сдвиг графики",
        field(
          "Задержка в секундах · 0–120",
          "seconds",
          t.delay,
          'type="number" min="0" max="120" required',
        ) +
          "<p>Применяется к источнику OBS и переключению сцен. Меняйте до игры.</p>",
        "Сохранить",
        (f) => send("delay", { seconds: +f.seconds }),
      );
    case "staff":
      return modal(
        "Допуск к серверу",
        field("SteamID64 наблюдателей через пробел", "ids", t.staff.join(" ")) +
          "<p>Игроки обеих команд добавятся автоматически.</p>",
        "Отправить",
        (f) =>
          send("admit", { staff: f.ids.trim().split(/\s+/).filter(Boolean) }),
      );
    case "record":
      return confirm(
        "Начать запись GOTV?",
        "Проверьте, что сервер уже загрузил нужную карту и другая запись не запущена.",
        "record",
      );
    case "stop_record":
      return confirm(
        "Остановить запись GOTV?",
        m.status === "ready"
          ? "В демо останется только разминка. Для этой карты начать запись заново не получится."
          : "Команда остановит текущую запись на сервере. Дождитесь сохранения файла.",
        "stop_record",
      );
    case "load":
      return confirm(
        "Загрузить " + maps[m.map] + "?",
        "Игра на сервере прервётся.",
        "load",
      );
    case "map":
      return modal("Выбор карты", mapGrid(m), "Выбрать", (f) => send("map", f));
    case "duel":
      return modal(
        "Участники дуэли",
        m.teams
          .map((n, i) =>
            select(
              esc(t.teams[n].name),
              "p" + i,
              t.teams[n].players.map((p) => p.nick),
              0,
            ),
          )
          .join(""),
        "Начать",
        (f) => send("duel", { pair: [+f.p0, +f.p1] }),
      );
    case "point":
    case "duel_point":
      return send(a, { team: +v });
    case "check":
      return send(a, { check: v });
    case "ban":
      return send(a, { map: v });
    case "loss":
      return confirm(
        "Техническое поражение",
        "Команда " +
          esc(t.teams[m.teams[v]].name) +
          " проиграет весь матч. Итог попадёт в сетку.",
        "forfeit",
        { loser: +v },
        "Засчитать поражение",
      );
    case "score":
      return modal(
        "Сверка счёта",
        (m.observed
          ? "<p>Последние данные с сервера · " + m.observed.join(" : ") + "</p>"
          : "") +
          '<div class="fields">' +
          m.teams
            .map((n, i) =>
              field(
                esc(t.teams[n].name),
                "s" + i,
                m.score[i],
                'type="number" min="0" max="99" required',
              ),
            )
            .join("") +
          "</div>" +
          field(
            "Причина для журнала",
            "reason",
            "",
            'required maxlength="120"',
          ),
        "Сохранить",
        (f) => send("score", { score: [+f.s0, +f.s1], reason: f.reason }),
      );
    case "result":
      return confirm(
        "Утвердить итог карты?",
        maps[m.map] +
          " · " +
          esc(t.teams[m.teams[0]].name) +
          " " +
          m.score.join(" : ") +
          " " +
          esc(t.teams[m.teams[1]].name) +
          ". Исправить итог после утверждения нельзя." +
          (t.live && t.format !== "bo1"
            ? " Для следующей карты потребуются новые ссылки."
            : "") +
          (t.live && !m.demo
            ? " Демо пока не загружено. Сохраните его до смены карты."
            : ""),
        "result",
      );
    case "schedule": {
      const seconds = t.matches[v].scheduled;
      const date = new Date(seconds * 1000);
      const local = seconds
        ? new Date(date - date.getTimezoneOffset() * 60000)
            .toISOString()
            .slice(0, 16)
        : "";
      return modal(
        "Матч № " + (+v + 1),
        field(
          "Начало по вашему времени",
          "start",
          local,
          'type="datetime-local"',
        ) + "<p>Оставьте поле пустым, чтобы снять время.</p>",
        "Сохранить",
        (f) =>
          send("schedule", {
            index: +v,
            seconds: f.start ? new Date(f.start).getTime() / 1000 : 0,
          }),
      );
    }
    case "archive":
      return modal(
        "Запись CS2",
        '<input required type="file" name="file" accept=".dem"><p>До 2 ГБ. После загрузки скачайте файл и проверьте его в CS2.</p>',
        "Загрузить",
        async (_, data) => {
          await api(path() + "/demo/" + (v || m.id), data);
          await refresh(true);
        },
      );
    case "revoke":
      return modal(
        "Отозвать доступ · " + roles[v][0] + "?",
        "Перестанут действовать все приглашения этой роли на текущую карту. Активную видеосессию нужно завершить отдельно.",
        "Отозвать",
        async () => {
          await api(path() + "/links", { role: v, match: m.id, revoke: true });
          links = await api(path() + "/links");
          render();
          flash("Доступ отозван");
        },
      );
    case "link": {
      const { token: key, fingerprint } = await api(path() + "/links", {
        role: v,
        match: m.id,
        hours,
      });
      links = await api(path() + "/links");
      render();
      const station = ["agent", "server", "archive", "camera"].includes(v);
      const raw = v === "publish";
      const url = raw
        ? key
        : location.origin +
          "/?cup=" +
          id +
          (v === "overlay" ? "&source=obs" : "") +
          (station ? "&station=" + v + "&match=" + m.id : "") +
          "#access=" +
          key +
          (station && fingerprint ? "&pin=" + fingerprint : "");
      return modal(
        roles[v][0] + " · " + hours + " ч",
        field(
          station ? "Приглашение для программы" : raw ? "Ключ" : "Ссылка",
          "share",
          url,
          "readonly",
        ) +
          btn("copy", "Скопировать", "accent") +
          (links.local && !raw
            ? "<p><b>Только на этом компьютере.</b> Для ноутбуков запустите STK Network.cmd и создайте репетицию в сетевом режиме.</p>"
            : "") +
          (station
            ? "<p>Вставьте приглашение в окно " +
              (v === "agent" ? "STK OBS.cmd" : "STK Station.cmd") +
              " на нужной машине. Не открывайте его в браузере.</p>"
            : "") +
          (v === "camera"
            ? "<p>На ПК наблюдателя перед запуском CS2 выберите режим 1. В консоли игры один раз выполните <b>exec stk_camera</b>. Это назначит F8 для команд с ноутбука. Оставьте CS2 активной.</p>"
            : "") +
          "<p>Только для этой карты. Передайте лично.</p>",
      );
    }
    case "copy": {
      const input = dialog.querySelector("input");
      input.select();
      try {
        await navigator.clipboard.writeText(input.value);
        button.textContent = "Скопировано";
      } catch {
        dialog.querySelector("output").textContent =
          "Ссылка выделена. Скопируйте её вручную через Ctrl+C.";
      }
      return;
    }
    default:
      return send(a);
  }
}
let queuedNavigation = null;
async function guard(fn, navigation = false) {
  if (busy) {
    // Keep only the latest destination. Never replay a command against a new state.
    if (navigation) queuedNavigation = { id, fn };
    else if (!dialog.open) flash("Дождитесь ответа на предыдущее действие.");
    return;
  }
  busy = true;
  document.body.setAttribute("aria-busy", "true");
  try {
    await fn();
    while (queuedNavigation) {
      const next = queuedNavigation;
      queuedNavigation = null;
      if (next.id === id && !dialog.open) await next.fn();
    }
  } catch (err) {
    fail(err);
    if (err.status === 409 && id) await refresh(true).catch(fail);
  } finally {
    queuedNavigation = null;
    busy = false;
    document.body.removeAttribute("aria-busy");
  }
}
header.addEventListener("change", (e) => {
  if (e.target.id === "mobileView") {
    const destination = "go:" + e.target.value;
    guard(() => act({ dataset: { act: destination } }), true);
  }
});
document.addEventListener("click", (e) => {
  const button = e.target.closest("button[data-act]");
  if (button)
    guard(
      () => act(button),
      /^(go:|tab:|list$|home$)/.test(button.dataset.act),
    );
});
dialog.addEventListener("submit", (e) => {
  e.preventDefault();
  const data = new FormData(e.target);
  guard(async () => {
    const button = e.submitter;
    if (button) {
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
    }
    try {
      await submit(Object.fromEntries(data), data);
      dialog.close();
    } finally {
      if (button) {
        button.disabled = false;
        button.removeAttribute("aria-busy");
      }
    }
  });
});
dialog.addEventListener("close", () => {
  if (!dialog.open) {
    dialog.replaceChildren();
    submit = null;
  }
});
document.addEventListener("fullscreenchange", () => {
  if (!document.fullscreenElement) render();
});
if (!isSource || guest)
  await guard(() =>
    guest
      ? openCup(new URLSearchParams(location.search).get("cup"))
      : list(true),
  );
setInterval(async () => {
  if (!id || busy || loading) return;
  loading = true;
  const seq = epoch + 1;
  try {
    await refresh();
  } catch (e) {
    if (epoch === seq) fail(e);
  } finally {
    loading = false;
  }
}, 800);
setInterval(() => {
  if (!online || !t || busy) return;
  const tick = Math.floor(now());
  if (
    role === "overlay" ||
    (tick !== lastTick &&
      (t.live || match()?.fx?.end) &&
      (["overlay", "director", "watch", "operator"].includes(page) ||
        (page === "cup" && tab === 3)))
  )
    render();
  lastTick = tick;
}, 250);
