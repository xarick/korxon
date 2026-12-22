"""Login urinishlarini cheklash (parolni tanlab topishdan himoya).

Hisob xotirada yuritiladi: backend bitta jarayonda ishlaydi (Docker'da ham). Bir nechta jarayon
yoki server ishlatilsa, har biri o'z hisobini yuritadi — cheklov shunchaki yumshoqroq bo'ladi.

Faqat muvaffaqiyatsiz urinishlar sanaladi, muvaffaqiyatli kirish shu IP+login hisobini
tozalaydi. Uchta chegara bor:
- bir IP'dan bitta loginga (asosiy himoya),
- bir IP'dan istalgan loginlarga (ko'p hisobni birdaniga sinash),
- istalgan IP'dan bitta loginga (ko'p IP'li hujum).
"""

import math
import time
from collections import deque

from app.core.exceptions import TooManyRequests

WINDOW_SECONDS = 15 * 60
# Xotira cheksiz o'smasligi uchun: shuncha kalitdan oshsa, eskirganlari tozalanadi
_MAX_KEYS = 50_000


class SlidingWindow:
    """Oxirgi `window` soniya ichidagi hodisalar soni `limit` dan oshmasin."""

    def __init__(self, limit: int, window: float = WINDOW_SECONDS) -> None:
        self.limit = limit
        self.window = window
        self._hits: dict[str, deque[float]] = {}

    def _alive(self, key: str, now: float) -> deque[float] | None:
        hits = self._hits.get(key)
        if hits is None:
            return None
        while hits and hits[0] <= now - self.window:
            hits.popleft()
        if not hits:
            del self._hits[key]
            return None
        return hits

    def retry_after(self, key: str) -> float:
        """Qancha soniyadan keyin yana urinish mumkin (0 — hozir mumkin)."""
        now = time.monotonic()
        hits = self._alive(key, now)
        if hits is None or len(hits) < self.limit:
            return 0
        return hits[-self.limit] + self.window - now

    def add(self, key: str) -> None:
        now = time.monotonic()
        if len(self._hits) > _MAX_KEYS:
            for k in list(self._hits):
                self._alive(k, now)
        self._hits.setdefault(key, deque()).append(now)

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)

    def clear(self) -> None:
        self._hits.clear()


class LoginGuard:
    """Bitta kirish shakli (xodim yoki nomzod) uchun cheklovlar."""

    def __init__(self, per_pair: int = 5, per_ip: int = 50, per_login: int = 30) -> None:
        self.pair = SlidingWindow(per_pair)
        self.ip = SlidingWindow(per_ip)
        self.login = SlidingWindow(per_login)

    @staticmethod
    def _keys(ip: str | None, login: str) -> tuple[str, str, str]:
        ip = ip or "-"
        login = login.strip().lower()
        return f"{ip}|{login}", ip, login

    def check(self, ip: str | None, login: str) -> None:
        """Chegara oshgan bo'lsa — 429 (parol tekshirilmaydi ham)."""
        pair, ip_key, login_key = self._keys(ip, login)
        wait = max(
            self.pair.retry_after(pair),
            self.ip.retry_after(ip_key),
            self.login.retry_after(login_key),
        )
        if wait > 0:
            raise TooManyRequests(
                "auth.too_many_attempts",
                minutes=max(1, math.ceil(wait / 60)),
                retry_after=math.ceil(wait),
            )

    def failed(self, ip: str | None, login: str) -> None:
        pair, ip_key, login_key = self._keys(ip, login)
        self.pair.add(pair)
        self.ip.add(ip_key)
        self.login.add(login_key)

    def succeeded(self, ip: str | None, login: str) -> None:
        self.pair.reset(self._keys(ip, login)[0])

    def clear(self) -> None:
        for window in (self.pair, self.ip, self.login):
            window.clear()


employee_login_guard = LoginGuard()
candidate_login_guard = LoginGuard()
# Parolni tiklash so'rovlari: birovning pochtasini xabarga to'ldirib bo'lmasin
reset_guard = LoginGuard(per_pair=3, per_ip=20, per_login=5)
