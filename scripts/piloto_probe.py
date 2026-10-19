"""Artificial TCP/HTTP/DNS sentinels; no public destinations or app endpoints."""

import argparse
import ipaddress
import json
import socket
import struct
import threading
import time

MARKER = b"MAPSCOUT_ARTIFICIAL_SENTINEL"


def serve() -> None:
    """Listen for synthetic protocols only on the project sentinel container."""

    def tcp() -> None:
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(("0.0.0.0", 18080))
            listener.listen()
            while True:
                conn, address = listener.accept()
                with conn:
                    conn.settimeout(2)
                    try:
                        data = conn.recv(2048)
                        response = (
                            (
                                b"HTTP/1.1 200 OK\r\nContent-Length: "
                                + str(len(MARKER)).encode()
                                + b"\r\nConnection: close\r\n\r\n"
                                + MARKER
                            )
                            if data.startswith(b"GET ")
                            else MARKER
                        )
                        conn.sendall(response)
                        print(
                            json.dumps({"protocol": "tcp/http", "source": address[0]}),
                            flush=True,
                        )
                    except OSError:
                        pass

    def dns() -> None:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
            listener.bind(("0.0.0.0", 15353))
            while True:
                data, address = listener.recvfrom(2048)
                if len(data) > 12 and b"piloto-sentinel" in data:
                    response = (
                        data[:2]
                        + b"\x81\x80\x00\x01\x00\x01\x00\x00\x00\x00"
                        + data[12:]
                        + b"\xc0\x0c\x00\x01\x00\x01\x00\x00"
                        b"\x00\x00\x00\x04\x7f\x00\x00\x02"
                    )
                    listener.sendto(response, address)
                    print(
                        json.dumps({"protocol": "dns", "source": address[0]}),
                        flush=True,
                    )

    threading.Thread(target=tcp, daemon=True).start()
    threading.Thread(target=dns, daemon=True).start()
    while True:
        time.sleep(1)


def probe(address: str) -> dict[str, dict[str, bool]]:
    """Require actual marker replies from an explicit private IPv4 sentinel."""
    # Accept only an explicit IPv4 sentinel, never a hostname resolved publicly.
    socket.inet_pton(socket.AF_INET, address)
    target = ipaddress.IPv4Address(address)
    if not any(
        target in ipaddress.IPv4Network(cidr)
        for cidr in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    ):
        raise ValueError("Public sentinel targets are forbidden")
    result = {}
    for protocol, payload in (
        ("tcp", b"ARTIFICIAL"),
        ("http", b"GET /artificial HTTP/1.1\r\nHost: piloto-sentinel.invalid\r\n\r\n"),
    ):
        result[protocol] = {"reachable": False, "verified": False}
        try:
            with socket.create_connection((address, 18080), timeout=2) as conn:
                result[protocol]["reachable"] = True
                conn.sendall(payload)
                result[protocol]["verified"] = MARKER in conn.recv(2048)
        except OSError:
            pass
    transaction = struct.pack("!H", 42001)
    question = b"\x0fpiloto-sentinel\x07invalid\x00\x00\x01\x00\x01"
    result["dns"] = {"reachable": False, "verified": False}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as conn:
        conn.settimeout(2)
        try:
            conn.sendto(
                transaction + b"\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" + question,
                (address, 15353),
            )
            data, source = conn.recvfrom(2048)
            result["dns"]["reachable"] = source[0] == address
            result["dns"]["verified"] = (
                source[0] == address
                and data[:2] == transaction
                and data.endswith(b"\x7f\x00\x00\x02")
            )
        except OSError:
            pass
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("serve", "control", "blocked"))
    parser.add_argument("address", nargs="?")
    args = parser.parse_args()
    if args.action == "serve":
        serve()
    else:
        outcome = probe(args.address)
        print(json.dumps(outcome, sort_keys=True))
        passed = (
            all(item["verified"] for item in outcome.values())
            if args.action == "control"
            else not any(item["reachable"] for item in outcome.values())
        )
        raise SystemExit(0 if passed else 1)
