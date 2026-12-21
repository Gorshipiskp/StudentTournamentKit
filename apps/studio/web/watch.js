import { frame, team, esc, maps, stage } from "./cast.js";
let pc;
export function disconnect() {
  if (pc) {
    pc.close();
    pc = null;
  }
}
export function watch(main, t, url, role, now) {
  const m = t.matches[t.current];
  if (!main.querySelector("aside")) {
    main.innerHTML = `<section>${t.live ? "<video playsinline controls autoplay muted></video>" : '<div id="training"></div>'}<div class="bar"><p>${t.live ? "Включите звук в плеере." : "Репетиция · без видео и звука"}</p>${t.live && url && role === "watch" ? '<button class="accent" data-act="watch">Подключиться</button>' : ""}</div><p id="signal"></p></section><aside></aside>`;
    if (t.live)
      main.querySelector("#signal").textContent = !url
        ? "Канал WHEP не настроен."
        : role === "owner"
          ? "Для просмотра откройте ссылку комментатора."
          : "";
  }
  if (!t.live)
    main.querySelector("#training").innerHTML = frame(t, t.scene, now);
  main.querySelector("aside").innerHTML =
    `<article><small>${stage(m)}   /   ${maps[m.map]}</small><h3>${esc(t.name)}</h3>${m.paused ? "<p>Игра на паузе</p>" : m.review === "requested" ? "<p>Судья запросил проверку</p>" : ""}${m.teams.map((n) => `<div class="squad"><h3>${team(t, n)}</h3>${t.teams[n].players.map((p) => `<div class="member"><b>${esc(p.nick)}</b>${esc(p.role)}</div>`).join("")}</div>`).join("")}</article>`;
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
