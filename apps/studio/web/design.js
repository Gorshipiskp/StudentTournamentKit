import { frame, esc } from "./cast.js";

const palettes = [
  ["Арена", "#74ccff", "#ff8659", "#d4fc49"],
  ["Полярная ночь", "#7af1d1", "#b9a2ff", "#89e8ff"],
  ["Закат", "#ff7787", "#fdd270", "#ffb18d"],
  ["Мята", "#a6f97d", "#76d6ff", "#80f0bf"],
];
const base = {
  left: palettes[0][1],
  right: palettes[0][2],
  accent: palettes[0][3],
  players: true,
  weapons: true,
  money: true,
  bottom: false,
  caption: "",
};
const label = {
  left: "Слева",
  right: "Справа",
  accent: "Акцент",
  players: "Карточки игроков",
  weapons: "Силуэты оружия",
  money: "Деньги на закупке",
  bottom: "Счёт внизу кадра",
};
const choices = { game: "Закупка", teams: "Составы", break: "Пауза" };
const checkedColor = (s) => typeof s === "string" && /^#[a-f\d]{6}$/i.test(s);
function sanitize(style) {
  const out = {};
  for (const [key, def] of Object.entries(base)) {
    const value = style?.[key];
    if (
      typeof value !== typeof def ||
      (key === "caption"
        ? Array.from(value).length > 32 || /[\u0000-\u001f]/.test(value)
        : typeof value === "string" && !checkedColor(value))
    )
      throw new Error("Проверьте файл оформления Studio.");
    out[key] = value;
  }
  return out;
}
export function designEditor(cup, onSave, onClose, info) {
  let draft = { ...base, ...cup.design },
    mode = "game";
  const dialog = document.querySelector("dialog");
  dialog.classList.add("designDialog");
  dialog.innerHTML = `<section class="designer"><div class="bar"><div><small>${esc(cup.name)}</small><h3>Оформление эфира</h3></div><button type="button" class="soft" data-choice="close" aria-label="Закрыть">✕</button></div>
 <div class="workspace"><section><div class="bar"><div class="tabs">${Object.entries(
   choices,
 )
   .map(([v, n]) => `<button data-mode="${v}">${n}</button>`)
   .join("")}</div><small>ПРИМЕР • 16:9</small></div>
 <div id="look"></div><p>Изменения попадут в эфир только после сохранения. Для примера используем ваши составы и учебные игровые данные.</p>
 <div class="flex"><button data-choice="export" class="soft">Скачать стиль ↓</button><button data-choice="import" class="soft">Загрузить стиль ↑</button><input hidden type="file" accept=".json,application/json" id="designFile"></div></section>
 <aside><div class="presets">${palettes.map(([title, a, b, c], i) => `<button data-theme="${i}" style="--one:${a};--two:${b};--three:${c}"><i></i>${title}</button>`).join("")}</div>
 <div class="paints">${["left", "right", "accent"].map((k) => `<label>${label[k]}<input type="color" name="${k}"></label>`).join("")}</div>
 <label>Подпись партнёра<input maxlength="32" name="caption" placeholder="Например, клуб или факультет"></label>
 <div class="options">${["players", "money", "weapons", "bottom"].map((k) => `<label><input type="checkbox" name="${k}">${label[k]}</label>`).join("")}</div>
 </aside></div><output role="alert"></output><div class="bar"><button data-choice="reset">Сбросить</button><button data-choice="save" class="accent">Сохранить оформление</button></div></section>`;
  const q = (selector) => dialog.querySelector(selector);
  const inputs = Array.from(dialog.querySelectorAll("input[name]"));
  function preview() {
    const m = cup.matches[cup.current];
    const shown = {
      ...cup,
      live: false,
      design: draft,
      matches: [{ ...m, phase: "buy", paused: false, gap: false, fx: {} }],
      current: 0,
    };
    q("#look").innerHTML = frame(shown, mode, 0);
    dialog
      .querySelectorAll("[data-mode]")
      .forEach((x) => x.classList.toggle("on", x.dataset.mode === mode));
    dialog.querySelectorAll("[data-theme]").forEach((x) => {
      const [, a, b, c] = palettes[x.dataset.theme];
      x.classList.toggle(
        "chosen",
        draft.left === a && draft.right === b && draft.accent === c,
      );
    });
    inputs.forEach((el) => {
      el.disabled = ["money", "weapons"].includes(el.name) && !draft.players;
    });
  }
  function fill() {
    inputs.forEach((el) => {
      if (el.type === "checkbox") el.checked = draft[el.name];
      else el.value = draft[el.name];
    });
    preview();
  }
  const editor = q(".designer");
  editor.addEventListener("input", (e) => {
    const el = e.target;
    if (!el.name) return;
    draft[el.name] = el.type === "checkbox" ? el.checked : el.value;
    preview();
  });
  q("#designFile").onchange = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    try {
      if (file.size > 4096) throw new Error();
      const payload = JSON.parse(await file.text());
      if (payload.version !== 1) throw new Error();
      draft = sanitize(payload.design);
      q("output").textContent = "";
      fill();
    } catch {
      q("output").textContent =
        "Выберите JSON-файл стиля, экспортированный из Studio.";
    }
    e.target.value = "";
  };
  editor.addEventListener("click", async (e) => {
    const el = e.target.closest("button");
    if (!el) return;
    if (el.dataset.mode) mode = el.dataset.mode;
    if (el.hasAttribute("data-theme")) {
      const [, left, right, accent] = palettes[el.dataset.theme];
      Object.assign(draft, { left, right, accent });
    }
    switch (el.dataset.choice) {
      case "close":
        return onClose();
      case "reset":
        draft = { ...base };
        break;
      case "save": {
        el.disabled = true;
        try {
          await onSave(sanitize({ ...draft, caption: draft.caption.trim() }));
          onClose();
          info("Оформление сохранено");
        } catch (err) {
          q("output").textContent = err.message;
          el.disabled = false;
        }
        return;
      }
      case "import":
        q("#designFile").click();
        return;
      case "export": {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(
          new Blob([JSON.stringify({ version: 1, design: draft }, null, 2)], {
            type: "application/json",
          }),
        );
        a.download = "stk-style.json";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 3000);
        return;
      }
    }
    fill();
  });
  fill();
  dialog.addEventListener(
    "close",
    () => dialog.classList.remove("designDialog"),
    { once: true },
  );
  dialog.showModal();
}
