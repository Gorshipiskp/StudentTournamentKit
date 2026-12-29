import { btn, tag } from "./panels.js";
import { esc } from "./cast.js";

export function connections(t) {
  const stations = t.stations || { roles: {} },
    online = stations.roles || {};
  const roles = {
    ...(t.practice ? { server: "Сервер CS2" } : {}),
    ...(t.live ? { agent: "OBS", camera: "Камера" } : {}),
    overlay: "Табло",
    judge: "Судья",
    director: "Режиссёр",
    operator: "Оператор",
    watch: "Комментатор",
  };
  if (t.live && !t.practice) roles.archive = "Архив";
  return `<article class="rig"><div class="bar"><small>ПОДКЛЮЧЕНИЯ · ${stations.addresses || 0} СЕТЕВЫХ АДРЕСОВ</small>${btn("go:access", "Управлять доступом ↗")}</div>
    <div class="rig-grid">${Object.entries(roles)
      .map(
        ([id, name]) =>
          `<div class="rig-port ${online[id] ? "up" : ""}"><i></i><b>${name}</b><span>${online[id] ? "На связи" : "Нет связи"}</span></div>`,
      )
      .join("")}</div>
    <p>Статус обновляется по запросам за последние 12 секунд. Несколько ролей могут работать на одном устройстве.</p></article>`;
}

export function serverPanel(t, m, now) {
  const fresh = now - m.last < 15 && t.server_exit == null;
  const stopped = t.shutdown || t.server_exit != null;
  const gotv = m.demo
    ? "В архиве · " + (m.demo.size / 1048576).toFixed(1) + " МБ"
    : m.stopped_at
      ? "Ожидаем файл с сервера"
      : m.recording
        ? "Команда принята · " + m.recording
        : m.auto_demo
          ? "Автоматически при готовности составов"
          : "Запись вручную";
  const heading = stopped
    ? t.server_exit != null
      ? "Сервер остановлен"
      : "Останавливаем сервер…"
    : m.status === "done"
      ? "Репетиция завершена"
      : m.closing
        ? m.demo
          ? "Демо в архиве"
          : "Ожидаем демо"
        : !fresh
          ? "Подключите сервер"
          : !m.admitted
            ? "Собираем составы"
            : m.status === "ready"
              ? "Проверьте картинку и звук"
              : m.paused
                ? "Игра на паузе"
                : "Игра идёт";
  const tip = stopped
    ? t.server_exit
      ? "Код выхода 0x" +
        (t.server_exit >>> 0).toString(16).toUpperCase() +
        ". Проверьте журнал CounterStrikeSharp."
      : "Для новой игры создайте ещё одну репетицию."
    : m.status === "done"
      ? "Итог утверждён. Проверьте архив и остановите тестовый сервер."
      : m.closing
        ? m.demo
          ? "Сверьте итоговый счёт и утвердите победителя."
          : "Оставьте станцию открытой до окончания загрузки."
        : !fresh
          ? "На машине с сервером запустите STK Station.cmd и вставьте приглашение. Оставьте это окно открытым."
          : m.status === "ready"
            ? "В режиме наблюдения подключитесь к GOTV на порту 27156. Пароль показан в окне станции."
            : "Сначала сохраните демо, затем утвердите счёт. Запись эфира включается в OBS.";
  return `<article class="rig"><div class="bar"><small>СЕРВЕР · DUST II</small>${tag(fresh ? "Bridge " + esc(m.plugin) : "Нет сигнала", fresh ? "" : "gray")}</div>
    <h3>${heading}</h3><p>${tip}</p>
    ${!fresh && !stopped && m.status !== "done" && !m.closing ? btn("link:server", "Получить приглашение сервера", "ink") : ""}
    <div class="rig-media"><b>GOTV</b><span>${esc(gotv)}</span></div>
    ${t.rig_error && !m.demo ? '<p role="alert">' + esc(t.rig_error) + "</p>" : ""}
    <div class="flex">${m.marks?.length ? btn("moments", "Скачать метки") : ""}${m.demo ? btn("download:" + m.demo.key, "Скачать демо", "ink") : m.recording ? btn("stop_record", "Остановить только запись", "soft", !!m.pending) : m.stopped_at || m.status === "done" ? btn("archive", "Загрузить демо вручную") : fresh && m.status !== "done" ? btn("record", "Начать запись", "soft", !!m.pending) : ""}
    ${!stopped && t.stations?.roles?.server ? btn("shutdown", "Остановить сервер", "danger", !!m.pending || !!m.recording || !!(m.closing && !m.demo)) : ""}</div></article>`;
}

export function highlights(t, m, canReplay, now) {
  const online = now - t.obs?.at < 6;
  const obs = t.obs || {};
  const marks = m.marks || [];
  return `<div class="rack">
    ${btn("mark", "★ Отметить момент", "soft", m.status !== "playing" || m.closing)}
    ${canReplay && t.live ? btn("replay", online && obs.replaying ? "Идёт повтор" : "Повтор в эфир", "soft", !online || m.closing || m.status !== "playing" || !obs.saved || obs.saved !== t.save_clip || t.scene !== "game" || !!obs.replaying) : ""}
    <span>Отметок · ${marks.length}</span>${marks.length ? btn("moments", "Скачать метки") : ""}
    ${canReplay && t.live ? `<span>${esc(!online ? "Ожидаем OBS" : obs.issue || (obs.buffer ? "Буфер OBS включён" : "Буфер повтора выключен"))}</span>` : ""}</div>`;
}

function cameraNotice(t, now) {
  const c = t.camera,
    f = t.focus;
  if (!c)
    return [
      "Нет связи",
      "На ПК наблюдателя запустите STK Station.cmd со ссылкой «Станция наблюдателя».",
      "warn",
    ];
  if (!f)
    return c.automatic
      ? [
          "Станция на связи",
          c.telemetry
            ? "Выберите игрока. CS2 передаёт данные о камере."
            : "Выполните exec stk_camera один раз и оставьте окно CS2 активным.",
          "ok",
        ]
      : ["Ручной режим", "После выбора игрока примените exec stk_focus в CS2."];
  if (f.id !== c.cue)
    return now - f.at < 2
      ? ["Переключаем…", "Ждём ответ станции."]
      : ["Команда устарела", "Выберите игрока ещё раз.", "warn"];
  const notices = {
    manual: ["Файл готов", "Примените exec stk_focus в CS2."],
    sent: [
      "Команда отправлена",
      f.target === "auto"
        ? "Проверьте работу автокамеры по видео."
        : c.telemetry && now - f.at < 4
          ? "Ждём подтверждение от CS2."
          : "Нет подтверждения от CS2. Сверьте кадр в OBS и назначение F8.",
    ],
    confirmed: [
      "CS2 подтвердил игрока",
      "Для следующего переключения нажмите на другого игрока.",
      "ok",
    ],
    background: [
      "CS2 в фоне",
      "Верните игру на передний план и выберите игрока заново.",
      "warn",
    ],
    playing: ["Вы в составе команды", "Подключитесь как наблюдатель.", "warn"],
    busy: [
      "Клавиатура занята",
      "Отпустите F8 и клавиши-модификаторы, затем повторите выбор.",
      "warn",
    ],
    expired: ["Команда устарела", "Выберите игрока ещё раз.", "warn"],
    failed: [
      "Камера не переключилась",
      "Проверьте файлы в cfg и доступ к окну CS2.",
      "warn",
    ],
  };
  return notices[c.result] || ["Проверяем камеру", "Ждём ответ станции."];
}

export function operator(t, m, now) {
  const [label, tip, tone = ""] =
    m.status === "done" || m.closing
      ? [
          "Карта завершена",
          m.marks?.length
            ? "Метки доступны по кнопке «Скачать метки»."
            : "На этой карте нет меток.",
        ]
      : t.camera && now - m.last > 15
        ? [
            "Нет сигнала CS2",
            "Проверьте сервер и дождитесь обновления составов.",
            "warn",
          ]
        : cameraNotice(t, now);
  const hasVideo = t.obs.preview && now - t.obs.at < 5;
  const bomb = m.teams.some((n) =>
    t.teams[n].players.some((p) => p.now?.alive && p.now.weapon === "c4"),
  );
  const target = tone === "warn" ? null : t.focus?.target;
  const disabled =
    !t.camera || m.status === "done" || m.closing || now - m.last > 15;
  return `<div class="title"><div><small>${esc(t.name)}   /   ${esc(m.map)}</small><h1>Камера</h1></div>
    ${tag(m.status === "done" ? "Итог" : m.closing ? "Архив" : m.paused ? "Пауза" : m.status === "playing" ? "Игра" : "Подготовка")}</div>
    <div class="cameraGrid ${hasVideo ? "withPreview" : ""}"><section class="videoSide">${hasVideo ? `<img class="remoteShot" src="data:image/jpeg;base64,${esc(t.obs.preview)}" alt="Контрольный кадр программы OBS">` : ""}${highlights(t, m, false, now)}</section><article class="rig"><div class="bar"><h3>Наблюдатель</h3><div class="flex">${btn("focus:auto", "Автокамера", target === "auto" ? "accent" : "soft", disabled)}${btn("focus:bomb", "Бомба в руках", "soft", disabled || !bomb)}</div></div>
    <div role="status" class="camera-notice ${tone}"><b>${label}</b><span>${tip}</span></div>
    <div class="two">${m.teams
      .map(
        (n) =>
          `<section><h3>${esc(t.teams[n].name)}</h3>${t.teams[n].players
            .map((p) => {
              const slot = p.now?.slot;
              return btn(
                "focus:" + slot,
                `<b>${esc(p.nick)}</b><span>${esc(p.now?.weapon || "—")}</span><b>${esc(p.now?.hp ?? "—")} HP</b>`,
                "rig-player " +
                  (slot != null && target === slot ? "accent" : "soft"),
                disabled || slot == null || p.now?.alive !== true,
              );
            })
            .join("")}</section>`,
      )
      .join("")}</div></article>
    </div>`;
}
