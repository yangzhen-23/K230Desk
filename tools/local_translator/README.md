# 局域网英译中

K230 通过 HTTP 把英文发到同一局域网中的电脑。电脑用 CPU 运行 Argos 英译中模型，返回中文。模型和依赖装好后，文本翻译可在局域网内完成。中译英使用桌面上的 MyMemory，语音输入仍需联网转写。

## 准备模型

在 Windows x64、Python 3.12 环境中，打开 `tools/local_translator/` 目录。下载 [English → Chinese 1.9](https://argos-net.com/v1/translate-en_zh-1_9.argosmodel)，将原始文件 `translate-en_zh-1_9.argosmodel` 放在 `server.py` 旁边。下载地址来自 [Argos 模型索引](https://github.com/argosopentech/argospm-index/blob/main/index.json)。模型说明和许可见模型包内的 README。

本次验证所用模型文件的 SHA-256 为 `433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab`。

```powershell
python -m pip install --target ./packages --only-binary=:all: --no-deps -r requirements.txt
python -B -S -X utf8 server.py --self-test
```

自测在 `127.0.0.1` 启动临时服务，发送 “The camera is ready.”，收到“摄像头准备好了”后检查错误请求并退出。推理使用 [CTranslate2](https://pypi.org/project/ctranslate2/) 和 [SentencePiece](https://pypi.org/project/sentencepiece/)。

## 连接开发板

1. 把电脑和板卡接入同一可信局域网。双击仓库根目录的 [启动局域网翻译.cmd](../../启动局域网翻译.cmd)，选择电脑当前使用的局域网 IPv4 地址。也可运行 `python -B -S -X utf8 server.py --bind 192.168.1.23`，将示例地址换成电脑的地址。
2. 打开“中英互译”，选择“英译中”，点左上角的“MyMemory”，输入电脑的 IPv4 地址并确认。服务名称变成“局域网”后，输入英文，点“联网翻译”。
3. 翻译期间保持服务窗口打开，结束时按 Ctrl+C。连接失败时检查地址、网络隔离和电脑防火墙是否允许局域网访问 TCP 5000 端口。

## 接口

服务监听指定地址的 5000 端口。`POST /translate` 接受 UTF-8 JSON，返回 `translatedText` 字段。

```json
{"q":"The camera is ready.","source":"en","target":"zh","format":"text"}
```

请求体上限为 16 KiB，原文最多 2048 个字符，分词后最多 64 段。服务使用明文 HTTP，同一网络中能连接该端口的设备都可以提交翻译请求。请在可信局域网使用。
