/** Lightweight toast bus for admin pages. */
export type ToastKind = 'ok' | 'err' | 'info';

export type ToastItem = {
  id: number;
  kind: ToastKind;
  text: string;
};

type Listener = (items: ToastItem[]) => void;

let seq = 0;
let items: ToastItem[] = [];
const listeners = new Set<Listener>();

function emit() {
  for (const l of listeners) l(items);
}

export function subscribeToasts(listener: Listener): () => void {
  listeners.add(listener);
  listener(items);
  return () => listeners.delete(listener);
}

export function pushToast(kind: ToastKind, text: string, ms = 4200) {
  const id = ++seq;
  items = [...items, { id, kind, text }];
  emit();
  window.setTimeout(() => {
    items = items.filter((t) => t.id !== id);
    emit();
  }, ms);
}

export function toastOk(text: string) {
  pushToast('ok', text);
}

export function toastErr(text: string) {
  pushToast('err', text, 6000);
}

export function humanApiError(raw: string): string {
  const t = (raw || '').trim();
  if (!t) return 'Что-то пошло не так. Обновите страницу.';

  if (/failed to fetch|networkerror|load failed|err_connection|econnrefused|network request failed/i.test(t)) {
    return 'Нет связи с сервером. Проверьте, что платформа запущена, и обновите страницу.';
  }

  const brace = t.indexOf('{');
  if (brace >= 0) {
    try {
      const j = JSON.parse(t.slice(brace));
      if (typeof j.detail === 'string' && j.detail) {
        if (/[а-яё]/i.test(j.detail)) return j.detail;
      }
      if (Array.isArray(j.detail)) {
        const joined = j.detail.map((d: { msg?: string }) => d.msg || String(d)).join('; ');
        if (joined && /[а-яё]/i.test(joined)) return joined;
      }
    } catch {
      /* ignore */
    }
  }

  if (t.startsWith('401') || /unauthorized/i.test(t)) {
    if (/missing Authorization|invalid session|invite revoked/i.test(t)) {
      return 'Нет доступа. Откройте ссылку от организатора или войдите в админку.';
    }
    return 'Неверный логин или пароль, либо сессия истекла.';
  }
  if (t.startsWith('403') || /forbidden/i.test(t)) {
    return 'Недостаточно прав для этого действия.';
  }
  if (t.startsWith('404')) return 'Не найдено. Обновите страницу.';
  if (t.startsWith('409') || /conflict/i.test(t)) {
    return 'Состояние изменилось. Обновите страницу и попробуйте снова.';
  }
  if (/^429\b|too many/i.test(t)) {
    return 'Слишком много запросов. Подождите и попробуйте снова.';
  }
  if (/^5\d\d\b|internal server|bad gateway|service unavailable/i.test(t)) {
    return 'Сервер не ответил. Подождите минуту и обновите страницу.';
  }
  if (/[а-яё]/i.test(t) && t.length <= 180) return t;
  if (t.length > 180) return t.slice(0, 180) + '…';
  return 'Что-то пошло не так. Обновите страницу.';
}
