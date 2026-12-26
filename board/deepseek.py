"""DeepSeek HTTPS client for CanMV. Credentials and audio stay out of the logs."""

import json
import struct

HOST = "api.deepseek.com"
KEY_FILE = "/sdcard/kdesk/deepseek.key"
CA_FILE = "/sdcard/kdesk/deepseek.der"
MODEL = "deepseek-flash"
RATE = 16000
MAX_AUDIO = RATE * 4 * 10  # 10 seconds of 16-bit stereo PCM
_LIMIT = 32768
_BOUNDARY = "----YZ-K230-Voice-7ec0b42a"


class ServiceError(Exception):
    """Only user-facing messages may be put in this exception."""


def _key():
    try:
        with open(KEY_FILE) as f:
            value = f.read(256).strip()
    except (OSError, ValueError):
        raise ServiceError("请先在 kdesk/deepseek.key 配置密钥")
    if not value.startswith("sk-") or not 12 <= len(value) < 256 or any(
            ord(c) < 33 or ord(c) > 126 for c in value):
        raise ServiceError("请检查 deepseek.key 文件格式")
    return value


def _credentials():
    from connectivity import ifconnected
    if not ifconnected():
        raise ServiceError("请先连接 Wi-Fi")
    return _key()


def check_ready():
    _credentials()


def _secure(sock):
    try:
        import ssl
    except ImportError:
        import ussl as ssl
    try:
        with open(CA_FILE, "rb") as f:
            root = f.read()
    except OSError:
        raise ServiceError("缺少 deepseek.der，请重新安装")
    try:
        # CanMV v1.8 exposes SSLContext but takes CA data via module-level wrap_socket.
        if hasattr(ssl, "SSLContext") and hasattr(ssl.SSLContext, "load_verify_locations"):
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.verify_mode = ssl.CERT_REQUIRED
            context.load_verify_locations(cadata=root)
            return context.wrap_socket(sock, server_hostname=HOST)
        return ssl.wrap_socket(sock, cert_reqs=ssl.CERT_REQUIRED, cadata=root,
                               server_hostname=HOST)
    except (AttributeError, TypeError):
        raise ServiceError("当前固件不支持证书验证")
    except (OSError, ValueError):
        raise ServiceError("安全连接失败，请检查时间、证书和网络")


def _write(stream, data, cancelled):
    buf = memoryview(data)
    pos = 0
    while pos < len(buf):
        if cancelled and cancelled():
            raise ServiceError("已取消")
        count = stream.write(buf[pos:pos+4096])
        if not count:
            raise OSError("write failed")
        pos += count


def _read_exact(stream, size):
    if not 0 <= size <= _LIMIT:
        raise ServiceError("回复过长，请缩短问题")
    data = bytearray()
    while len(data) < size:
        part = stream.read(size-len(data))
        if not part:
            raise OSError("incomplete response")
        data.extend(part)
    return data


def _reply(stream):
    # CanMV's requests module lacks CA selection and some versions reject
    # chunked responses. DeepSeek can use either HTTP message framing.
    status = int(stream.readline().split()[1])
    if status != 200:
        errors = {400: "请求格式有误，请检查输入或模型",
                  401: "密钥无效，请检查 deepseek.key",
                  402: "DeepSeek 余额不足",
                  403: "请检查 DeepSeek 接口权限",
                  429: "请求频繁，请稍后再试",
                  503: "服务繁忙，请稍后再试"}
        raise ServiceError(errors.get(status, "服务请求失败，HTTP %d" % status))
    length = None
    chunked = False
    for _ in range(80):
        line = stream.readline()
        if not line:
            raise OSError("headers truncated")
        if not line.strip():
            break
        name, value = line.lower().split(b":", 1)
        if name == b"content-length":
            length = int(value.strip())
        elif name == b"transfer-encoding":
            chunked = b"chunked" in value
    else:
        raise OSError("excessive headers")
    if chunked:
        data = bytearray()
        while True:
            size = int(stream.readline().split(b";", 1)[0].strip(), 16)
            if size == 0:
                break
            if size + len(data) > _LIMIT:
                raise ServiceError("回复过长，请缩短问题")
            data.extend(_read_exact(stream, size))
            if stream.readline() != b"\r\n":
                raise OSError("invalid chunk")
    elif length is not None:
        data = _read_exact(stream, length)
    else:
        data = stream.read(_LIMIT+1)
        if not data or len(data) > _LIMIT:
            raise ServiceError("未收到有效回复")
    return json.loads(bytes(data).decode("utf-8"))


def _post(path, kind, parts, cancelled=None):
    import socket
    key = _credentials()
    length = sum(len(part) for part in parts)
    address = socket.getaddrinfo(HOST, 443)[0][-1]
    sock = socket.socket()
    try:
        sock.settimeout(20)
        sock.connect(address)
        sock = _secure(sock)
        header = ("POST %s HTTP/1.1\r\nHost: %s\r\n"
                  "Authorization: Bearer %s\r\nContent-Type: %s\r\n"
                  "Content-Length: %d\r\nAccept: application/json\r\n"
                  "Connection: close\r\n\r\n") % (path, HOST, key, kind, length)
        _write(sock, header.encode(), cancelled)
        for part in parts:
            _write(sock, part, cancelled)
        return _reply(sock)
    finally:
        sock.close()


def transcribe(pcm, cancelled):
    # The 01Studio microphone is wired to R. DeepSeek reads only L in a stereo WAV.
    if not len(pcm) or len(pcm) > MAX_AUDIO or len(pcm) % 4:
        raise ServiceError("录音数据异常，请重新录音")
    size = len(pcm)//2
    mono = bytearray(size)
    for i in range(0, size, 2):
        mono[i] = pcm[i*2+2]
        mono[i+1] = pcm[i*2+3]
        if not i % 8192 and cancelled and cancelled():
            raise ServiceError("已取消")
    wav = struct.pack("<4sI4s4sIHHIIHH4sI", b"RIFF", size+36, b"WAVE", b"fmt ",
                      16, 1, 1, RATE, RATE*2, 2, 16, b"data", size)
    prefix = ('--%s\r\nContent-Disposition: form-data; name="file"; '
              'filename="voice.wav"\r\nContent-Type: audio/wav\r\n\r\n' % _BOUNDARY)
    end = "\r\n--%s--\r\n" % _BOUNDARY
    data = _post("/v1/tools/asr", "multipart/form-data; boundary="+_BOUNDARY,
                 (prefix.encode(), wav, mono, end.encode()), cancelled)
    value = (data.get("text") or "").strip()
    if not value:
        raise ServiceError("没听清，请靠近麦克风再说一次")
    return value


def ask(text, history, out):
    """Append exactly one (answer, error) tuple to the caller's mailbox."""
    answer, error = "", "请求失败，请检查网络或稍后再试"
    try:
        question = text.strip()
        if not question:
            raise ServiceError("请先说出问题")
        messages = [{"role": "system", "content":
                     "你是大肥鱼。用用户的语言简短、亲切地回答，尽量在100字内，使用纯文本。"}]
        for q, a in history[-2:]:
            messages.append({"role": "user", "content": q[:300]})
            messages.append({"role": "assistant", "content": a[:400]})
        messages.append({"role": "user", "content": question})
        body = {"model": MODEL, "messages": messages, "max_tokens": 240,
                "thinking": {"type": "disabled"}, "stream": False}
        data = _post("/chat/completions", "application/json",
                     (json.dumps(body).encode("utf-8"),))
        choice = data["choices"][0]
        value = choice["message"]["content"].strip()
        if not value:
            raise ServiceError("没有收到文字回复")
        if choice.get("finish_reason") == "length":
            value += "…"
        answer, error = value, ""
    except ServiceError as exc:
        error = str(exc)
    except Exception:
        pass
    finally:
        out.append((answer, error))
