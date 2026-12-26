"""Local English-to-Chinese translation with the Argos en_zh 1.9 model."""

import argparse
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from ipaddress import IPv4Address, IPv4Network
import json
from pathlib import Path
import sys
from threading import Thread
from zipfile import ZipFile

HOME = Path(__file__).resolve().parent
MODEL = "translate-en_zh-1_9"
MAX_BODY = 16384
MAX_TEXT = 2048
sys.path.insert(0, str(HOME / "packages"))


class Engine:
    def __init__(self):
        path = HOME / (MODEL + ".argosmodel")
        if not path.is_file():
            raise SystemExit(f"请按 tools/local_translator/README.md 下载模型并放在 {path}")
        import ctranslate2
        import sentencepiece

        # Read just the tokenizer and the three inference files. No model code
        # is loaded and no extraction to a user profile or temporary path occurs.
        with ZipFile(path) as package:
            self.tokenizer = sentencepiece.SentencePieceProcessor(
                model_proto=package.read(MODEL + "/sentencepiece.model"))
            files = {name: package.read(MODEL + "/model/" + name)
                     for name in ("model.bin", "config.json", "shared_vocabulary.json")}
        self.model = ctranslate2.Translator(
            "model", files=files, device="cpu", compute_type="int8", intra_threads=4)

    def translate(self, text):
        # Bound individual sequences without silently truncating a long request.
        inputs = []
        for line in text.splitlines():
            pieces = self.tokenizer.encode(line.strip(), out_type=str)
            while pieces:
                n = min(160, len(pieces))
                if n < len(pieces):
                    for i in range(n, n // 2, -1):
                        if pieces[i].startswith("▁"):
                            n = i
                            break
                inputs.append(pieces[:n])
                pieces = pieces[n:]
        if not 1 <= len(inputs) <= 64:
            raise ValueError("Empty input or too many lines")
        outputs = self.model.translate_batch(inputs, beam_size=3, max_batch_size=8,
                                             max_decoding_length=320)
        return "\n".join("".join(item.hypotheses[0]).replace("▁", " ").strip()
                         for item in outputs)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # No request logs, including the request URL and headers.

    def reply(self, status, **fields):
        body = json.dumps(fields, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/translate":
            return self.reply(404, error="Unknown endpoint")
        lengths = self.headers.get_all("Content-Length", [])
        if (self.headers.get("Transfer-Encoding") is not None or len(lengths) != 1
                or not lengths[0].isdecimal() or len(lengths[0]) > 6):
            return self.reply(400, error="Invalid Content-Length")
        length = int(lengths[0])
        if length > MAX_BODY:
            return self.reply(413, error="Body too large")
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, error="Expected application/json")
        try:
            obj = json.loads(self.rfile.read(length).decode("utf-8"))
            if (not isinstance(obj, dict) or obj.get("source") != "en"
                    or obj.get("target") != "zh" or obj.get("format", "text") != "text"
                    or not isinstance(obj.get("q"), str) or not obj["q"].strip()):
                return self.reply(400, error="Expected English text for Chinese translation")
            if len(obj["q"]) > MAX_TEXT:
                return self.reply(413, error="Text too long")
            translated = self.server.engine.translate(obj["q"])
        except (ValueError, RecursionError):
            return self.reply(400, error="Invalid input")
        except Exception:
            return self.reply(500, error="Translation failed")
        self.reply(200, translatedText=translated)


class Service(HTTPServer):
    def get_request(self):
        request, address = super().get_request()
        request.settimeout(8)
        return request, address

    def handle_error(self, *args):
        pass  # A disconnected client should not generate a traceback.


def self_test(server):
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        def post(path, data):
            client = HTTPConnection(*server.server_address, timeout=30)
            try:
                client.request("POST", path, data, {"Content-Type": "application/json"})
                response = client.getresponse()
                return response.status, json.loads(response.read())
            finally:
                client.close()

        data = json.dumps(dict(q="The camera is ready.", source="en", target="zh",
                               format="text")).encode("utf-8")
        status, result = post("/translate", data)
        if status != 200 or "摄像头" not in result.get("translatedText", ""):
            raise RuntimeError("Loopback translation failed")
        for path, body, expected in [("/", data, 404), ("/translate", b"{", 400),
                                    ("/translate", b"x" * (MAX_BODY + 1), 413)]:
            if post(path, body)[0] != expected:
                raise RuntimeError("Invalid request was not rejected")
        print("Loopback OK. The camera is ready. ->", result["translatedText"])
    finally:
        server.shutdown()
        thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", type=IPv4Address, default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    local = ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    if not any(args.bind in IPv4Network(net) for net in local):
        parser.error("Use a loopback or private LAN IPv4 address")
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535")
    address = ("127.0.0.1", 0) if args.self_test else (str(args.bind), args.port)
    engine = Engine()
    with Service(address, Handler) as server:
        server.engine = engine
        if args.self_test:
            return self_test(server)
        print("POST http://%s:%s/translate   Ctrl+C to stop" % address, flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
