import { frame, team, esc, maps, stage } from "./cast.js";
let pc;
export function disconnect() {
  if (pc) {
    pc.close();
    pc = null;
  }
}
function status(m, live, now) {
  if (m.status === "done") return "Карта завершена";
  if (m.closing) return "Сверка итога";
  if (
    live &&
    m.status === "playing" &&
    (now - m.last > 15 || m.map !== m.server_map)
  )
    return "Нет свежего сигнала CS2";
  if (m.paused) return "Игра на паузе";
  if (m.review === "requested") return "Судья запросил проверку";
  if (m.status === "duel") return "Дуэль";
  return m.status === "playing" ? "Игра идёт" : "Подготовка";
}
export function watch(main, t, url, role, now) {
  const m = t.matches[t.current];
  if (!main.querySelector("aside")) {
    const player = url && role === "watch";
    const content = !t.live
      ? '<div id="training"></div><p>Пробный матч · без видео и звука</p>'
      : player
        ? '<video playsinline controls autoplay muted></video><div class="bar"><p>Включите звук в плеере.</p><button class="accent" data-act="watch">Подключиться</button></div>'
        : `<article class="watchHelp"><small>ВИДЕО ДЛЯ КОММЕНТАТОРА</small>
           <h3>${url ? "Откройте ссылку комментатора" : "Видео не подключено"}</h3>
           <p>${
             url
               ? "Выдайте ссылку в разделе «Доступ» и откройте её в отдельной вкладке."
               : role === "owner"
                 ? "Чтобы передать видео и звук, настройте канал WHEP в STUDIO_WHEP_URL. Составы и статус игры доступны уже сейчас."
                 : "Организатор пока не настроил видеоканал. Здесь доступны составы и статус игры."
           }</p>
           ${url && role === "owner" ? '<button data-act="go:access" class="accent">Перейти к доступу</button>' : ""}</article>`;
    main.innerHTML = `<section>${content}<p role="status" id="signal"></p></section><aside></aside>`;
  }
  if (!t.live)
    main.querySelector("#training").innerHTML = frame(t, t.scene, now);
  main.querySelector("aside").innerHTML =
    `<article><small>${stage(m)}   /   ${maps[m.map]}</small><h3>${esc(t.name)}</h3><p>${status(m, t.live, now)}</p>${m.teams.map((n) => `<div class="squad"><h3>${team(t, n)}</h3>${t.teams[n].players.map((p) => `<div class="member"><b>${esc(p.nick)}</b>${esc(p.role)}</div>`).join("")}</div>`).join("")}</article>`;
}
export async function connect(url, token) {
  disconnect();
  const signal = document.querySelector("#signal"),
    video = document.querySelector("video");
  signal.textContent = "Подключение…";
  try {
    const dest = new URL(url);
    if (dest.protocol !== "https:") throw Error();
    const link = (pc = new RTCPeerConnection());
    const stream = new MediaStream();
    video.srcObject = stream;
    link.ontrack = (e) => stream.addTrack(e.track);
    link.onconnectionstatechange = () => {
      if (pc === link)
        signal.textContent =
          link.connectionState === "connected"
            ? "В эфире"
            : link.connectionState === "connecting"
              ? "Подключение…"
              : "Соединение прервано. Подключитесь снова.";
    };
    for (const kind of ["video", "audio"])
      link.addTransceiver(kind, { direction: "recvonly" });
    await link.setLocalDescription(await link.createOffer());
    if (link.iceGatheringState !== "complete")
      await new Promise((resolve) => {
        const timer = setTimeout(resolve, 3000);
        link.onicegatheringstatechange = () => {
          if (link.iceGatheringState === "complete") {
            clearTimeout(timer);
            resolve();
          }
        };
      });
    if (link !== pc) return;
    const res = await fetch(dest, {
      method: "POST",
      headers: {
        Authorization: "Bearer " + token,
        "Content-Type": "application/sdp",
      },
      body: link.localDescription.sdp,
      redirect: "error",
      signal: AbortSignal.timeout(10000),
    });
    if (!res.ok) throw Error();
    await link.setRemoteDescription({ type: "answer", sdp: await res.text() });
  } catch {
    if (signal.isConnected) {
      signal.textContent =
        "Канал недоступен. Проверьте публикацию и подключитесь снова.";
      disconnect();
    }
  }
}
