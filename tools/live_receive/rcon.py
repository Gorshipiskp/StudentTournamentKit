"""Пакет команды на игровой сервер. Пароль в журнал не попадает."""

from __future__ import annotations

import socket
import struct

AUTH = 3
EXEC = 2
AUTH_RESPONSE = 2


def encode_packet(req_id: int, kind: int, body: str) -> bytes:
    payload = body.encode("utf-8") + b"\x00\x00"
    size = 8 + len(payload)
    return struct.pack("<iii", size, req_id, kind) + payload


def _recv_packet(sock: socket.socket) -> tuple[int, int, str]:
    raw = _read_exact(sock, 4)
    size = struct.unpack("<i", raw)[0]
    if size < 10 or size > 4096:
        raise OSError("rcon packet size")
    body = _read_exact(sock, size)
    req_id, kind = struct.unpack("<ii", body[:8])
    text = body[8:-2].decode("utf-8", errors="replace")
    return req_id, kind, text


def _read_exact(sock: socket.socket, n: int) -> bytes:
    chunks = []
    left = n
    while left:
        part = sock.recv(left)
        if not part:
            raise OSError("rcon closed")
        chunks.append(part)
        left -= len(part)
    return b"".join(chunks)


def _read_auth(sock: socket.socket) -> None:
    """Ждёт ответ авторизации и не держит паузу раунда на лишнем пакете."""
    sock.settimeout(1)
    saw_auth = False
    for _ in range(3):
        try:
            req_id, kind, _ = _recv_packet(sock)
        except TimeoutError:
            break
        if req_id == -1:
            raise PermissionError("rcon refused")
        if kind == AUTH_RESPONSE:
            saw_auth = True
            break
    if not saw_auth:
        raise PermissionError("rcon refused")


def exec_command(host: str, port: int, password: str, command: str, timeout: float = 5) -> str:
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(encode_packet(1, AUTH, password))
        _read_auth(sock)
        sock.settimeout(timeout)
        sock.sendall(encode_packet(2, EXEC, command))
        _, _, text = _recv_packet(sock)
        return text
