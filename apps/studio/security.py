"""Shared guards for Studio requests and uploaded team marks."""

import io
import re
from collections import deque
from threading import Lock
from time import monotonic

from PIL import Image

from .rules import Conflict, need

MAX_JSON = 256 * 1024
MAX_DEMO = 2 * 1024**3
HEX_ID = re.compile(r"[a-f0-9]{16}")
LINK_HOURS = (1, 4, 12, 24)


def permitted_size(request):
    if request.method != "POST":
        return True
    is_demo = re.fullmatch(r"/cups/[a-f0-9]{16}/demo/[a-f0-9]{16}", request.url.path)
    cap = MAX_DEMO + 1024**2 if is_demo else MAX_JSON
    length = request.headers.get("content-length", "")
    return (
        length.isascii()
        and length.isdecimal()
        and len(length) <= 10
        and int(length) <= cap
        and "transfer-encoding" not in request.headers
    )


def validate_png(raw):
    need(24 <= len(raw) <= 131072, "Загрузите PNG до 128 КБ.")
    try:
        with Image.open(io.BytesIO(raw), formats=("PNG",)) as image:
            need(max(image.size) <= 1024, "Размер логотипа до 1024 × 1024.")
            need(not image.is_animated, "Выберите статичный PNG.")
            image.verify()
        with Image.open(io.BytesIO(raw), formats=("PNG",)) as image:
            image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise Conflict("Не удалось прочитать PNG. Проверьте файл.") from exc


class LoginAttempts:
    """Bounded counters. Ignore client-supplied forwarding headers."""

    def __init__(self):
        self.by_host = {}
        self.lock = Lock()

    def allow(self, host, valid):
        now = monotonic()
        with self.lock:
            self.by_host = {
                k: v for k, v in self.by_host.items() if v and now - v[-1] < 60
            }
            if host not in self.by_host and len(self.by_host) >= 1024:
                return False
            failures = self.by_host.setdefault(host, deque(maxlen=32))
            while failures and now - failures[0] >= 60:
                failures.popleft()
            if len(failures) >= failures.maxlen:
                return False
            if valid:
                self.by_host.pop(host, None)
            else:
                failures.append(now)
            return True
