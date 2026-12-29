# SPDX-License-Identifier: MIT
"""Loopback only. Pass --ranges to print every request in order."""
import gc
import hashlib
import http.client
import io
import json
import os
import socket
import sys
import threading
import urllib.request
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np


def product():
    data = io.BytesIO()
    beam = np.arange(4 * 65 * 1024, dtype="c8").reshape(4, 65, 1024, 1, 1)
    names = [f"m{i:03d}".encode() for i in range(64)] + [b"array_average"]
    np.savez(data, beam=beam, pols=np.array([b"HH", b"HV", b"VH", b"VV"]),
             antnames=np.array(names), freq_MHz=900.0 + 0.5 * np.arange(1024),
             margin_deg=np.zeros(1), extra=np.array([42]))
    return data.getvalue()


class Server(ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        exc = sys.exception()
        print("server", type(exc).__name__, str(exc))


class Request(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_HEAD(self):
        self.respond(False)

    def do_GET(self):
        self.respond(True)

    def respond(self, send):
        data = self.server.data
        mode = self.server.mode
        key = self.headers.get("Range", "-")
        self.server.calls.append((self.command, key))
        part = key.startswith("bytes=") and mode != "ignore"
        start, end = 0, len(data) - 1
        if part:
            a, z = key[6:].split("-")
            start = int(a) if a else len(data) - int(z)
            end = min(end, int(z)) if a and z else end
            if start > end:
                self.send_error(416)
                return
        body = data[start:end + 1]
        self.send_response(206 if part else 200)
        if part:
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("ETag", '"fixture-01"')
        self.send_header("Last-Modified", "Wed, 02 Jan 2019 03:04:05 GMT")
        if send and mode == "short":
            body = body[:-1]
        if mode == "missing":
            self.send_header("Connection", "close")
        else:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if send:
            if mode == "cut" or (mode == "mid" and start == 524474 + 8 * 512):
                self.wfile.write(body[:len(body) // 2])
                self.close_connection = True
                self.connection.shutdown(socket.SHUT_WR)
            else:
                self.wfile.write(body)


def offline_http(server):
    """Extra protocol-only test. Run the same HTTP parser and handler over byte streams.

    The real loopback test uses the default opener. No socket or network in this test.
    """
    class Stream:
        def __init__(self, buf=b""):
            self.request = io.BytesIO(buf)
            self.reply = io.BytesIO()

        def makefile(self, *args):
            return self.request

        def sendall(self, buf):
            self.reply.write(buf)

        def shutdown(self, how):
            pass

        def close(self):
            pass

    class Client(Stream):
        def makefile(self, *args):
            peer = Stream(self.reply.getvalue())
            Request(peer, ("127.0.0.1", 0), server)
            return io.BytesIO(peer.reply.getvalue())

    class Connection(http.client.HTTPConnection):
        def connect(self):
            self.sock = Client()

    class Handler(urllib.request.HTTPHandler):
        def http_open(self, req):
            if req.host != "127.0.0.1:8080":
                raise ValueError("unexpected request target")
            return self.do_open(Connection, req)

    urllib.request.install_opener(urllib.request.build_opener(urllib.request.ProxyHandler({}), Handler()))


def files(root, value):
    manifest = root / "manifest.json"
    info = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else {}
    if info:
        print("matches return", info == json.loads(json.dumps(value)))
        print("metadata", {k: v for k, v in info.items() if k not in ("blocks", "channels_sampled")})
        print("channels", len(info["channels_sampled"]), info["channels_sampled"][-3:])
        print("blocks", len(info["blocks"]), list(info["blocks"].items())[:2])
    if not list(root.glob("*")):
        print("no files", root.exists())
    for file in sorted(root.glob("**/*")):
        if not file.is_file():
            continue
        with file.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        print(file.relative_to(root), file.stat().st_size, digest,
              "hash match", info[file.name]["sha256"] == digest if file.name in info else "n/a")
        if file.suffix == ".npz":
            with np.load(file) as small:
                print([(k, small[k].shape, str(small[k].dtype)) for k in small.files])
        elif file.suffix == ".npy":
            a = np.load(file, mmap_mode="r")
            print(a.shape, a.dtype, a.ravel()[:3], a.ravel()[-3:])
            if info:
                for p in range(4):
                    ants = info["antennas_sampled"] if a.ndim == 5 else [64]
                    for i, ant in enumerate(ants):
                        part = a[p, i] if a.ndim == 5 else a[p]
                        kind = "sampled" if a.ndim == 5 else "native"
                        key = f"pol{p}_ant{ant}_{kind}"
                        ch = np.array(info["channels_sampled"]) if a.ndim == 5 else np.arange(1024)
                        expected = ((p * 65 + ant) * 1024 + ch).astype("c8")
                        if not np.all(part == expected[:, None, None]):
                            print("unexpected values", key)
                        if info["blocks"][key] != hashlib.sha256(part).hexdigest():
                            print("unexpected block hash", key)
            else:
                print("nonzero plane origins", np.count_nonzero(a[..., 0, 0]))


def probe(b, server, url, root, mode, **kw):
    print("trial", mode, kw, flush=True)
    server.mode = mode
    server.calls = []
    value = None
    try:
        if mode == "reader":
            r = b.http_reader(url)
            print("reader", type(r).__name__)
            if isinstance(r, tuple):
                print([type(x).__name__ if callable(x) else x for x in r])
                r = next(x for x in r if callable(x))
            print("properties", [k for k in dir(r) if not k.startswith("_")], r.size)
            print("read", r(1, 2))
        else:
            value = b.fetch_product(root, url=url, threads=1, **kw)
            print("returned", type(value).__name__, type(value["layout"]["shape"]).__name__)
    except Exception as exc:
        print(type(exc).__name__, str(exc))
    finally:
        calls = server.calls
        if not calls:
            server.blocked = True
        print("requests", len(calls), calls[:19], calls[-4:])
        if len(calls) >= 19:
            ranges = []
            for p in range(4):
                for c in range(0, 1024, 64):
                    pos = 186 + ((p * 65 + 64) * 1024 + c) * 8
                    ranges.append(("GET", f"bytes={pos}-{pos + 511}"))
            ants = kw.get("antennas", range(64))
            if mode == "mid" or any(a < 0 or a >= 65 for a in ants):
                ants = []
            for p in range(4):
                for a in ants:
                    for c in b.PRODUCT_CHANNELS:
                        pos = 186 + ((p * 65 + a) * 1024 + c) * 8
                        ranges.append(("GET", f"bytes={pos}-{pos + 7}"))
            print("count expected", len(ranges), "match", calls[19:] == ranges,
                  "multiset", Counter(calls[19:]) == Counter(ranges))
            print("first deviations", [(i, actual, expected) for i, (actual, expected)
                                       in enumerate(zip(calls[19:], ranges)) if actual != expected][:3])
        if "--ranges" in sys.argv:
            print(server.calls)
        gc.collect()
        files(root, value)


def run(b, server, url, root):
    server.blocked = False
    cases = dict(reader=("reader", None), default=("good", None), chosen=("good", [2, 0]),
                 repeated=("good", [2, 0, 2]), high=("good", [65]), negative=("good", [-1]),
                 sentinel=("good", [64]), short=("short", [2]), ignore=("ignore", [2]),
                 missing=("missing", [2]), cut=("cut", [2]), mid=("mid", [2]))
    for name, (mode, ants) in cases.items():
        if "--case" in sys.argv and name not in sys.argv[sys.argv.index("--case") + 1:]:
            continue
        print("case", name)
        with TemporaryDirectory(dir=root) as tmp:
            output = Path(tmp) / "product"
            kw = {} if ants is None else {"antennas": ants}
            probe(b, server, url, output, mode, **kw)
            if name == "chosen":
                probe(b, server, url, output, mode, **kw)
            if name == "mid":
                probe(b, server, url, output, "good", **kw)
    if server.blocked:
        raise RuntimeError("no HTTP traffic in at least one trial")


def main():
    os.environ["NO_PROXY"] = "127.0.0.1"
    from snel import beam_holography as b

    if "--offline" in sys.argv:
        server = SimpleNamespace(data=product())
        print("in-memory HTTP only", len(server.data))
        offline_http(server)
        with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            run(b, server, "http://127.0.0.1:8080/fixture.npz", Path(tmp))
        return
    with Server(("127.0.0.1", 0), Request) as server:
        server.data = product()
        print("product", len(server.data))
        url = f"http://127.0.0.1:{server.server_port}/fixture.npz"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
                run(b, server, url, Path(tmp))
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        print(type(exc).__name__, str(exc))
        sys.exit(1)
