"""Dify Chatflow client for the weather screen and pet conversations."""
import json
import os
import time
import connectivity
import deepseek

KEY_FILE = "/sdcard/kdesk/weather.key"
CA_FILE = "/sdcard/kdesk/dify.der"
OFFLINE = "请先连接 Wi-Fi"
_last_status = None
ERRORS = {
    400: "请检查天气 Chatflow 是否已发布",
    401: "请检查 weather.key 应用密钥",
    403: "请检查天气应用权限",
    404: "未找到天气应用，请检查发布状态",
    429: "天气请求受限，请稍后再试",
}


def installed():
    try:
        os.stat(KEY_FILE)
        return True
    except OSError:
        return False


def key_for(question):
    text = question.strip().lower()
    if not (text.startswith("weather ") or text == "weather" or
            any(word in text for word in ("天气", "气温", "会下雨", "下雨吗", "带伞", "几度", "会下雪"))):
        return None
    if not installed():
        return None
    return credentials()


def credentials():
    try:
        with open(KEY_FILE) as f:
            key = f.read(256).strip()
    except (OSError, ValueError):
        raise deepseek.ServiceError("请把 Dify 应用密钥放到 kdesk/weather.key")
    if not key.startswith("app-") or not 12 <= len(key) < 256 or any(
            ord(c) < 33 or ord(c) > 126 for c in key):
        raise deepseek.ServiceError("请检查 weather.key 应用密钥")
    if not connectivity.ifconnected():
        raise deepseek.ServiceError(OFFLINE)
    return key


def _number(value, low, high):
    return type(value) in (int, float) and low <= value <= high


def _date(value):
    return (isinstance(value, str) and len(value) == 10 and value[4] == value[7] == "-"
            and value[:4].isdigit() and value[5:7].isdigit() and value[8:].isdigit())


def _card(answer):
    # Only pass bounded numbers and fixed-width dates to the LCD.
    try:
        item = json.loads(answer)
        if item.get("error") == "unavailable":
            raise deepseek.ServiceError("天气数据暂时不可用，请稍后刷新")
        stamp = item["time"]
        if not (len(stamp) == 16 and _date(stamp[:10]) and stamp[10] == "T"
                and stamp[13] == ":" and stamp[11:13].isdigit() and stamp[14:].isdigit()
                and _number(item["temperature"], -100, 70) and _number(item["feels"], -150, 100)
                and _number(item["humidity"], 0, 100) and _number(item["wind"], 0, 500)
                and _number(item["code"], 0, 99) and item["daylight"] in (0, 1)
                and len(item["days"]) == 3 and item["days"][0]["date"] == stamp[:10]):
            raise ValueError()
        for day in item["days"]:
            if not (_date(day["date"]) and _number(day["min"], -100, 70)
                    and _number(day["max"], day["min"], 70) and _number(day["code"], 0, 99)
                    and (day["pop"] is None or _number(day["pop"], 0, 100))):
                raise ValueError()
        return item
    except (ValueError, TypeError, AttributeError, KeyError, IndexError):
        raise deepseek.ServiceError("天气格式异常，请检查已发布的 Dify 工作流")


def _record(trace, status):
    # Keep one connection summary. Never write credentials, queries or replies.
    global _last_status
    if _last_status == status:
        return
    try:
        lines = [status]
        for address, outcome in trace:
            if isinstance(address, tuple):
                ip = address[0]
            else:
                # CanMV returns a native IPv4 sockaddr (family, port, address).
                ip = ".".join(str(b) for b in address[4:8])
            lines.append("%s %s" % (ip, outcome))
        with open("/sdcard/kdesk/weather.log", "w") as f:
            f.write("\n".join(lines))
        _last_status = status
    except Exception:
        pass


def ask(question, key, mailbox, card=False):
    trace = []
    try:
        payload = {"inputs": {}, "query": question.strip(), "response_mode": "blocking",
                   "user": "k230-weather", "auto_generate_name": False}
        body = json.dumps(payload).encode()
        for attempt in range(2):
            try:
                data = deepseek.post_https("api.dify.ai", CA_FILE, key, "/v1/chat-messages",
                                           "application/json", (body,), http_errors=ERRORS,
                                           timeout=35, trace=trace)
                break
            except deepseek.ConnectError:
                if attempt:
                    raise
                time.sleep(1)
        answer = data.get("answer")
        if not isinstance(answer, str) or not answer.strip() or len(answer) > (1024 if card else 500):
            raise deepseek.ServiceError("天气回复异常，请检查 Dify 日志")
        result = (_card(answer) if card else answer.strip(), "")
    except deepseek.ServiceError as exc:
        result = ("", str(exc))
    except OSError:
        result = ("", "天气连接中断或超时，请刷新重试")
    except (ValueError, IndexError, AttributeError, TypeError):
        result = ("", "天气响应异常，请刷新重试")
    except Exception:
        result = ("", "天气查询异常，请稍后重试")
    _record(trace, result[1] or "OK")
    mailbox.append(result)


def motion(text):
    if "带伞" in text or "雨" in text or "雪" in text:
        return "bubbles"
    if "晴" in text:
        return "happy"
    return "look"
