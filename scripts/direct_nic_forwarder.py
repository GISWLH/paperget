#!/usr/bin/env python3
"""Standalone local HTTP/CONNECT forwarder bound to a physical NIC (e.g., macOS en0).

Purpose:
- Binds ONLY to 127.0.0.1:<port> so a debugging browser (--proxy-server=http://127.0.0.1:18080)
  exits via the institutional physical interface without altering host-wide proxy/TUN settings.
- Rejects Clash Fake-IP ranges (198.18.0.0/15) and queries DHCP campus/LAN DNS directly.
- Zero TLS interception: CONNECT tunnels raw encrypted bytes directly.
"""
from __future__ import annotations

import argparse
import ipaddress
import os
import random
import re
import selectors
import signal
import socket
import socketserver
import struct
import subprocess
import sys
import threading
import time
from urllib.parse import urlsplit

for _proxy_var in (
    "HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy",
    "ALL_PROXY", "all_proxy", "FTP_PROXY", "ftp_proxy",
):
    os.environ.pop(_proxy_var, None)

MACOS_IP_BOUND_IF = 25
FAKE_IP_V4_NET = ipaddress.ip_network("198.18.0.0/15")

BLOCKED_NETS = (
    ipaddress.ip_network("127.0.0.0/8"),
    FAKE_IP_V4_NET,
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("0.0.0.0/8"),
)

_dns_cache: dict[str, tuple[list[str], float]] = {}
_dns_lock = threading.Lock()
_bound_iface_idx: int | None = None
_iface_dns_servers: list[str] = []


def is_forbidden_host(host: str) -> bool:
    """Block loopback, link-local, unspecified, and Clash Fake-IP addresses."""
    hl = host.strip().lower().rstrip(".")
    if hl in ("", "localhost", "ip6-localhost", "::1"):
        return True
    try:
        ip = ipaddress.ip_address(hl)
        if ip.is_loopback or ip.is_link_local or ip.is_unspecified:
            return True
        if ip.version == 4 and any(ip in net for net in BLOCKED_NETS):
            return True
    except ValueError:
        pass
    return False


def discover_iface_dns(iface: str) -> list[str]:
    """Read DHCP DNS servers from macOS physical interface, falling back to public resolvers."""
    servers: list[str] = []
    if sys.platform == "darwin":
        try:
            out = subprocess.check_output(["ipconfig", "getpacket", iface], text=True, timeout=5)
            m = re.search(r"domain_name_server[^\{]*\{([^\}]+)\}", out)
            if m:
                for item in m.group(1).split(","):
                    ip_s = item.strip()
                    try:
                        ipaddress.IPv4Address(ip_s)
                        servers.append(ip_s)
                    except ValueError:
                        pass
        except Exception:
            pass
    if not servers:
        servers = ["223.5.5.5", "114.114.114.114", "1.1.1.1"]
    return servers


def _bind_socket_to_iface(sock: socket.socket, ifidx: int | None, iface_name: str | None) -> None:
    if ifidx is not None and sys.platform == "darwin":
        sock.setsockopt(socket.IPPROTO_IP, MACOS_IP_BOUND_IF, struct.pack("I", ifidx))
    elif iface_name and hasattr(socket, "SO_BINDTODEVICE"):
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, iface_name.encode("ascii"))
        except OSError:
            pass


def _parse_dns_name(data: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    jumped = False
    orig_offset = offset
    for _ in range(64):
        if offset >= len(data):
            break
        length = data[offset]
        if length == 0:
            offset += 1
            break
        if (length & 0xC0) == 0xC0:
            if offset + 1 >= len(data):
                break
            ptr = ((length & 0x3F) << 8) | data[offset + 1]
            if not jumped:
                orig_offset = offset + 2
                jumped = True
            offset = ptr
        else:
            offset += 1
            labels.append(data[offset : offset + length].decode("ascii", errors="ignore"))
            offset += length
    return ".".join(labels), (orig_offset if jumped else offset)


def _dns_query_raw(pkt: bytes, dns_ip: str, ifidx: int | None, use_tcp: bool = False) -> bytes:
    if use_tcp:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            _bind_socket_to_iface(s, ifidx, None)
            s.settimeout(4.0)
            s.connect((dns_ip, 53))
            s.sendall(struct.pack("!H", len(pkt)) + pkt)
            hdr = b""
            while len(hdr) < 2:
                chunk = s.recv(2 - len(hdr))
                if not chunk:
                    raise OSError("dns_tcp_eof")
                hdr += chunk
            msg_len = struct.unpack("!H", hdr)[0]
            body = b""
            while len(body) < msg_len:
                chunk = s.recv(msg_len - len(body))
                if not chunk:
                    break
                body += chunk
            return body
        finally:
            s.close()

    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        _bind_socket_to_iface(s, ifidx, None)
        s.settimeout(3.0)
        s.sendto(pkt, (dns_ip, 53))
        data, _ = s.recvfrom(4096)
        return data
    finally:
        s.close()


def resolve_direct_ipv4(host: str) -> list[str]:
    """Resolve A records via physical-NIC DNS, rejecting Fake-IP (198.18.0.0/15)."""
    host_l = host.strip().lower().rstrip(".")
    if host_l in ("localhost", "127.0.0.1"):
        return ["127.0.0.1"]
    try:
        ip = ipaddress.IPv4Address(host_l)
        if ip in FAKE_IP_V4_NET:
            raise socket.gaierror(f"Refusing Fake-IP literal: {host_l}")
        return [host_l]
    except ValueError:
        pass

    now = time.monotonic()
    with _dns_lock:
        ent = _dns_cache.get(host_l)
        if ent and ent[1] > now:
            if not ent[0]:
                raise socket.gaierror(f"cached_nxdomain:{host_l}")
            return ent[0]

    servers = _iface_dns_servers or ["223.5.5.5", "1.1.1.1"]
    txid = struct.pack("!H", random.randint(1, 65534))
    qname = b"".join(bytes([len(p)]) + p.encode("idna") for p in host_l.split(".")) + b"\x00"
    pkt = txid + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" + qname + b"\x00\x01\x00\x01"

    last_err: Exception | None = None
    saw_nxdomain = False
    for dns_ip in servers:
        for attempt in range(2):
            try:
                data = _dns_query_raw(pkt, dns_ip, _bound_iface_idx, use_tcp=False)
                if len(data) < 12 or data[:2] != txid:
                    continue
                if data[2] & 0x02:
                    data = _dns_query_raw(pkt, dns_ip, _bound_iface_idx, use_tcp=True)
                    if len(data) < 12 or data[:2] != txid:
                        continue
                if (data[3] & 0x0F) == 3:
                    saw_nxdomain = True
                    break
                qdcount, ancount = struct.unpack("!HH", data[4:8])
                off = 12
                for _ in range(qdcount):
                    _, off = _parse_dns_name(data, off)
                    off += 4
                ips: list[str] = []
                min_ttl = 300
                for _ in range(ancount):
                    if off >= len(data):
                        break
                    _, off = _parse_dns_name(data, off)
                    if off + 10 > len(data):
                        break
                    rtype, _rclass, ttl, rdlen = struct.unpack("!HHIH", data[off : off + 10])
                    off += 10
                    if rtype == 1 and rdlen == 4 and off + 4 <= len(data):
                        ip_str = socket.inet_ntoa(data[off : off + 4])
                        if ipaddress.IPv4Address(ip_str) not in FAKE_IP_V4_NET:
                            ips.append(ip_str)
                            min_ttl = min(min_ttl, max(60, min(ttl, 900)))
                    off += rdlen
                if ips:
                    with _dns_lock:
                        _dns_cache[host_l] = (ips, time.monotonic() + min_ttl)
                    return ips
            except Exception as exc:
                last_err = exc
                if attempt == 0:
                    time.sleep(0.1)

    if saw_nxdomain:
        with _dns_lock:
            _dns_cache[host_l] = ([], time.monotonic() + 120.0)
        raise socket.gaierror(f"nxdomain:{host_l}")
    raise socket.gaierror(f"direct_dns_failed:{host_l}:{last_err}")


def validate_resolved_ips(ips: list[str]) -> None:
    """Raise ValueError if any resolved IP belongs to blocked/Fake-IP ranges."""
    for ip_s in ips:
        ip = ipaddress.ip_address(ip_s)
        if any(ip in net for net in BLOCKED_NETS):
            raise ValueError(f"forbidden_target_ip:{ip_s}")


def bound_create_connection(host: str, port: int, timeout: float = 15.0) -> socket.socket:
    """Create a TCP connection directly bound to the physical NIC."""
    ips = resolve_direct_ipv4(host)
    validate_resolved_ips(ips)
    err: Exception | None = None
    for ip in ips[:3]:
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            _bind_socket_to_iface(sock, _bound_iface_idx, None)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.settimeout(timeout)
            sock.connect((ip, port))
            return sock
        except OSError as exc:
            err = exc
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
    raise err or OSError(f"direct_connect_failed:{host}:{port}")


def parse_host_port(authority: str, default_port: int) -> tuple[str, int]:
    """Parse HTTP CONNECT authority string safely."""
    parsed = urlsplit("//" + authority.strip())
    host = (parsed.hostname or "").strip()
    port = parsed.port or default_port
    if not host or not (1 <= port <= 65535):
        raise ValueError(f"invalid_authority:{authority}")
    return host, port


def _relay_bidirectional(
    sock_a: socket.socket,
    sock_b: socket.socket,
    initial_b: bytes = b"",
    idle_timeout: float = 120.0,
) -> None:
    sel = selectors.DefaultSelector()
    sock_a.setblocking(False)
    sock_b.setblocking(False)
    buf_to_a = bytearray()
    buf_to_b = bytearray(initial_b)
    eof_a = False
    eof_b = False

    def _update_events(sock: socket.socket, want_read: bool, want_write: bool) -> None:
        mask = (selectors.EVENT_READ if want_read else 0) | (selectors.EVENT_WRITE if want_write else 0)
        try:
            key = sel.get_key(sock)
        except KeyError:
            if mask:
                sel.register(sock, mask)
            return
        if mask == 0:
            sel.unregister(sock)
        elif key.events != mask:
            sel.modify(sock, mask)

    _update_events(sock_a, True, bool(buf_to_a))
    _update_events(sock_b, True, bool(buf_to_b))
    try:
        while sel.get_map():
            events = sel.select(timeout=idle_timeout)
            if not events:
                break
            for key, mask in events:
                s = key.fileobj
                is_a = s is sock_a
                peer = sock_b if is_a else sock_a
                if mask & selectors.EVENT_READ:
                    try:
                        chunk = s.recv(65536)
                    except BlockingIOError:
                        chunk = None
                    except OSError:
                        chunk = b""
                    if chunk == b"":
                        if is_a:
                            eof_a = True
                        else:
                            eof_b = True
                        if not (buf_to_b if is_a else buf_to_a):
                            try:
                                peer.shutdown(socket.SHUT_WR)
                            except OSError:
                                pass
                        _update_events(s, False, bool(buf_to_a if is_a else buf_to_b))
                    elif chunk:
                        out_buf = buf_to_b if is_a else buf_to_a
                        out_buf.extend(chunk)
                        peer_eof = eof_b if is_a else eof_a
                        _update_events(peer, not peer_eof, True)
                        if len(out_buf) > 4 * 1024 * 1024:
                            _update_events(s, False, bool(buf_to_a if is_a else buf_to_b))
                if mask & selectors.EVENT_WRITE:
                    out_buf = buf_to_a if is_a else buf_to_b
                    if out_buf:
                        try:
                            sent = s.send(out_buf)
                            del out_buf[:sent]
                        except BlockingIOError:
                            pass
                        except OSError:
                            out_buf.clear()
                            if is_a:
                                eof_b = True
                            else:
                                eof_a = True
                    self_eof = eof_a if is_a else eof_b
                    peer_eof = eof_b if is_a else eof_a
                    if not out_buf and peer_eof:
                        try:
                            s.shutdown(socket.SHUT_WR)
                        except OSError:
                            pass
                    _update_events(s, not self_eof, bool(out_buf))
                    if len(out_buf) < 1024 * 1024 and not peer_eof:
                        _update_events(peer, True, bool(buf_to_b if is_a else buf_to_a))
            if eof_a and eof_b and not buf_to_a and not buf_to_b:
                break
    finally:
        sel.close()


class ForwardHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return
        client_sock: socket.socket = self.request
        client_sock.settimeout(30.0)
        upstream: socket.socket | None = None
        try:
            raw = bytearray()
            while b"\r\n\r\n" not in raw and len(raw) < 65536:
                chunk = client_sock.recv(8192)
                if not chunk:
                    return
                raw.extend(chunk)
            sep = raw.find(b"\r\n\r\n")
            if sep < 0:
                client_sock.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
                return
            head_bytes, extra_bytes = bytes(raw[:sep]), bytes(raw[sep + 4 :])
            lines = head_bytes.decode("latin-1", errors="replace").split("\r\n")
            parts = lines[0].strip().split() if lines else []
            if len(parts) < 3:
                client_sock.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
                return
            method, target, version = parts[0].upper(), parts[1], parts[2]
            if method == "CONNECT":
                host, port = parse_host_port(target, 443)
                if is_forbidden_host(host):
                    client_sock.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                    return
                upstream = bound_create_connection(host, port, timeout=15.0)
                client_sock.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                _relay_bidirectional(client_sock, upstream, initial_b=extra_bytes, idle_timeout=120.0)
                return

            u = urlsplit(target)
            if u.scheme.lower() != "http" or not u.hostname:
                client_sock.sendall(b"HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n")
                return
            host, port = u.hostname, (u.port or 80)
            if is_forbidden_host(host):
                client_sock.sendall(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
                return
            rel_path = (u.path or "/") + (f"?{u.query}" if u.query else "")
            filtered = [
                hl for hl in lines[1:]
                if hl.split(":", 1)[0].strip().lower() not in ("proxy-connection", "proxy-authorization", "connection")
            ]
            filtered.append("Connection: close")
            out_req = f"{method} {rel_path} {version}\r\n" + "\r\n".join(filtered) + "\r\n\r\n"
            upstream = bound_create_connection(host, port, timeout=15.0)
            _relay_bidirectional(client_sock, upstream, initial_b=out_req.encode("latin-1") + extra_bytes)
        except Exception as exc:
            try:
                msg = f"Forwarder error: {type(exc).__name__}\n".encode("ascii", errors="ignore")
                client_sock.sendall(
                    b"HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\nContent-Type: text/plain\r\n"
                    + f"Content-Length: {len(msg)}\r\n\r\n".encode("ascii")
                    + msg
                )
            except OSError:
                pass
        finally:
            if upstream is not None:
                try:
                    upstream.close()
                except OSError:
                    pass


class ThreadingDirectProxyServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


def init_physical_binding(iface: str) -> dict[str, object]:
    """Initialize physical interface index and DHCP DNS servers."""
    global _bound_iface_idx, _iface_dns_servers
    _bound_iface_idx = socket.if_nametoindex(iface) if iface.lower() != "none" else None
    _iface_dns_servers = discover_iface_dns(iface) if iface.lower() != "none" else ["223.5.5.5", "1.1.1.1"]
    return {"iface": iface, "ifindex": _bound_iface_idx, "dns": _iface_dns_servers}


def main() -> int:
    ap = argparse.ArgumentParser(description="Loopback HTTP/CONNECT forwarder bound to a physical NIC.")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--bind-iface", default="en0")
    ap.add_argument("--check-network", action="store_true", help="Resolve an external domain via physical NIC DNS and exit.")
    args = ap.parse_args()

    if args.host not in ("127.0.0.1", "::1"):
        raise SystemExit("Refusing to bind forwarder to non-loopback address.")

    info = init_physical_binding(args.bind_iface)
    if args.check_network:
        ips = resolve_direct_ipv4("api.openalex.org")
        validate_resolved_ips(ips)
        print(f"[CHECK] iface={info['iface']} dns={info['dns']} api.openalex.org={ips}")
        return 0

    print(f"[FORWARDER] info={info} listen={args.host}:{args.port}", flush=True)
    server = ThreadingDirectProxyServer((args.host, args.port), ForwardHandler)

    def _shutdown(_sig, _frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, _shutdown)
    signal.signal(signal.SIGINT, _shutdown)
    try:
        server.serve_forever()
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
