#!/usr/bin/env python3
"""Minimal raw WebSocket probe for tests/test_net.c (stdlib only).

Connects to ws://host:port/ws or wss://..., completes the RFC 6455 handshake,
optionally sends one JDM1 binary packet or a JSON text packet, and verifies
server feedback frames.  Exits 0 on success.
"""

import argparse
import base64
import hashlib
import json
import os
import socket
import ssl
import struct
import sys
import time
import urllib.parse

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


PENDING = b""


def recv_exact(sock, n):
    global PENDING
    buf = PENDING
    PENDING = b""
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise EOFError("connection closed during frame")
        buf += chunk
    if len(buf) > n:
        PENDING = buf[n:]
    return buf[:n]


def masked_frame(opcode, payload):
    head = bytearray([0x80 | opcode])
    n = len(payload)
    if n < 126:
        head.append(0x80 | n)
    else:
        head.append(0x80 | 126)
        head += struct.pack(">H", n)
    mask = os.urandom(4)
    head += mask
    return bytes(head) + bytes(b ^ mask[i & 3] for i, b in enumerate(payload))


def recv_frame(sock):
    b1, b2 = recv_exact(sock, 2)
    opcode = b1 & 0x0F
    masked = bool(b2 & 0x80)
    n = b2 & 0x7F
    if n == 126:
        n = struct.unpack(">H", recv_exact(sock, 2))[0]
    elif n == 127:
        n = struct.unpack(">Q", recv_exact(sock, 8))[0]
    mask = recv_exact(sock, 4) if masked else b""
    payload = recv_exact(sock, n)
    if masked:
        payload = bytes(b ^ mask[i & 3] for i, b in enumerate(payload))
    return opcode, payload


def connect(url):
    u = urllib.parse.urlsplit(url)
    host = u.hostname or "127.0.0.1"
    port = u.port or (443 if u.scheme == "wss" else 80)
    raw = socket.create_connection((host, port), timeout=5)
    if u.scheme == "wss":
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        sock = ctx.wrap_socket(raw, server_hostname=host)
    else:
        sock = raw
    key = base64.b64encode(os.urandom(16)).decode()
    req = (
        "GET /ws HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n\r\n"
    )
    sock.sendall(req.encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = sock.recv(4096)
        if not chunk:
            raise EOFError("closed during handshake")
        resp += chunk
    head, rest = resp.split(b"\r\n\r\n", 1)
    if not head.startswith(b"HTTP/1.1 101"):
        raise RuntimeError(f"bad handshake: {head[:120]!r}")
    want = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode().encode()
    if want not in head:
        raise RuntimeError("bad Sec-WebSocket-Accept")
    global PENDING
    PENDING = rest
    return sock


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--player", type=int, default=0)
    ap.add_argument("--pad", type=int, default=0)
    ap.add_argument("--btn", type=int, default=0)
    ap.add_argument("--mode", choices=["binary", "text"], default="binary")
    ap.add_argument("--expect-feedback", type=int, default=-1)
    ap.add_argument("--stay", type=float, default=0.0)
    args = ap.parse_args()

    sock = connect(args.url)
    try:
        if args.mode == "binary":
            jdm = struct.pack(
                "<IBBHBBHffffff",
                0x314D444A,
                args.player,
                3,  # JDM_SOURCE_PHONE
                args.btn,
                0,
                0,
                args.pad,
                0.0,
                9.80665,
                0.0,
                0.0,
                0.0,
                0.0,
            )
            sock.sendall(masked_frame(0x2, jdm))
        else:
            msg = json.dumps({
                "p": args.player, "ax": 0.0, "ay": 9.80665, "az": 0.0,
                "gx": 0.0, "gy": 0.0, "gz": 0.0,
                "btn": args.btn, "pad": args.pad, "mode": 3,
            })
            sock.sendall(masked_frame(0x1, msg.encode()))

        if args.expect_feedback >= 0:
            deadline = time.time() + 3.0
            got = False
            sock.settimeout(0.5)
            while time.time() < deadline:
                try:
                    opcode, payload = recv_frame(sock)
                except socket.timeout:
                    continue
                if opcode == 0x9:
                    sock.sendall(masked_frame(0xA, payload))
                elif opcode == 0x1:
                    try:
                        doc = json.loads(payload.decode())
                    except Exception:
                        continue
                    f = doc.get("f")
                    if isinstance(f, list) and len(f) > args.player and f[args.player][0] == args.expect_feedback:
                        got = True
                        break
                elif opcode == 0x8:
                    break
            if not got:
                raise RuntimeError(f"feedback {args.expect_feedback} for player {args.player} not received")
        else:
            time.sleep(0.15)
    finally:
        try:
            sock.close()
        except Exception:
            pass
    print("ws ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
