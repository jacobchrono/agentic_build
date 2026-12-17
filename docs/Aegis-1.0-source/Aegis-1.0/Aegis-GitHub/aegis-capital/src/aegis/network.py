"""Process-wide default deny. Only a separately authorized source checkout can opt in."""

import ipaddress
import os
import socket
import sys

OFFLINE = os.environ.get("AEGIS_NETWORK") != "authorized"
BLOCKED = 0


def require_network():
    if OFFLINE:
        raise PermissionError("External requests disabled in Offline Stable")


def local(host):
    try:
        if isinstance(host, bytes):
            host = host.decode("ascii")
        return ipaddress.ip_address(host).is_loopback
    except (TypeError, ValueError):
        return False


def guard(event, args):
    global BLOCKED
    if event in ("socket.getaddrinfo", "socket.gethostbyname"):
        host = args[0]
    elif event in ("socket.getnameinfo", "socket.gethostbyaddr"):
        host = None  # Never initiate reverse lookups.
    elif event in ("socket.connect", "socket.sendto", "socket.sendmsg", "socket.bind"):
        sock, address = args[:2]
        if sock.family == getattr(socket, "AF_UNIX", None) or address is None:
            return
        host = address[0]
        if (
            event == "socket.bind"
            and host == "0.0.0.0"
            and os.getenv("AEGIS_CONTAINER") == "1"
        ):
            return
    else:
        return
    if not local(host):
        BLOCKED += 1
        raise PermissionError("Offline network boundary")


if OFFLINE:
    os.environ["OPENAI_AGENTS_DISABLE_TRACING"] = "1"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["UV_OFFLINE"] = "1"
    os.environ["UV_PYTHON_DOWNLOADS"] = "never"
    os.environ["PIP_NO_INDEX"] = "1"
    os.environ["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    sys.addaudithook(guard)
