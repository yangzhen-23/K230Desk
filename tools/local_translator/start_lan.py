"""Let the Windows user select a private interface before binding the service."""
import ipaddress
import socket
import sys
from server import main

private = [ipaddress.ip_network(c) for c in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")]
hosts = sorted({info[4][0] for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
                if any(ipaddress.ip_address(info[4][0]) in block for block in private)})
print("YZ  |  电脑英译中")
print("仅在可信局域网使用。明文 HTTP 服务不需要密码，同网设备可访问。")
for i, host in enumerate(hosts):
    print("[%d] %s" % (i+1, host))
choice = input("输入电脑所在网络的序号或本机局域网 IPv4 地址，回车启动。空白退出。\n> ").strip()
if not choice:
    raise SystemExit
if choice.isdecimal() and 1 <= int(choice) <= len(hosts):
    choice = hosts[int(choice)-1]
print("在板上打开翻译，点 MyMemory，输入 %s 并确认。按 Ctrl+C 关闭服务。" % choice)
sys.argv = [sys.argv[0], "--bind", choice]
main()
