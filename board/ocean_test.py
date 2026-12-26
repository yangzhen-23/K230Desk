"""Optional first-boot checks, triggered only by /sdcard/kdesk/oceancheck.start."""
import gc
import sys
import time
from media.display import Display
import deepseek

ROOT = "/sdcard/kdesk/oceancheck"


def log(*args):
    with open(ROOT+".log","a") as stream:
        stream.write(" ".join(str(x) for x in args)+"\n")


def capture(desk,name):
    desk.draw()
    screen = desk.ui.img
    Display.show_image(screen)
    screen.save(ROOT+"_"+name+".jpg",quality=93)
    log(name,desk.name,"sprites",bool(desk.sprites),getattr(desk,"whale_error",""))
    time.sleep_ms(180)


def tap(desk,x,y):
    desk.touch("tap",x,y)
    desk.touch("release",x,y)


def walk(desk):
    desk.step(500)
    capture(desk,"home")
    tap(desk,94,420)
    desk.step(470)
    desk.step(1080)
    capture(desk,"wave")
    desk.step(1500)
    desk.draw()
    tap(desk,94,420)
    desk.step(180)
    tap(desk,94,420)
    for i in range(33):
        desk.step(95)
        desk.draw()
        Display.show_image(desk.ui.img)
        if i==13:
            capture(desk,"walk")
        time.sleep_ms(30)
    assert desk.name=="assistant"
    capture(desk,"sea")
    tap(desk,719,32)
    t = time.ticks_ms()
    for _ in range(8):
        desk.step(80)
        desk.draw()
        Display.show_image(desk.ui.img)
    log("sea strips",desk.page.sea.strips,"frame ms",time.ticks_diff(time.ticks_ms(),t)//8)
    capture(desk,"other")
    desk.page.question="hello"
    tap(desk,640,410)
    for _ in range(30):
        time.sleep_ms(40)
        desk.step(40)
        desk.draw()
        if desk.page.pending is None:
            break
    log("mock reply",desk.page.lines==["OK"])
    tap(desk,45,33)


def games(desk):
    tap(desk,598,295)
    capture(desk,"games")
    tap(desk,438,116)
    tap(desk,232,268)
    desk.step(500)
    capture(desk,"gomoku")
    log("stones",len(desk.page.moves))
    tap(desk,55,35)


def snake(desk):
    tap(desk,598,295)
    tap(desk,568,116)
    tap(desk,583,420)
    desk.step(300)
    desk.draw()
    tap(desk,654,194)
    desk.step(300)
    capture(desk,"snake")
    log("snake moved",desk.page.body[0])
    tap(desk,55,35)


def stub(path,kind,parts,cancelled=None):
    if path.endswith("/asr"):
        log("mic bytes",len(parts[2]),"nonzero",any(parts[2]))
        return {"text":"蓝鲸"}
    return {"choices":[{"message":{"content":"OK"}}]}


def audio(desk):
    desk.index=0
    desk.open("translate","Hello")
    capture(desk,"en")
    tap(desk,606,28)
    tap(desk,430,436)
    time.sleep_ms(750)
    capture(desk,"record")
    tap(desk,510,420)
    for _ in range(60):
        desk.step(50)
        desk.draw()
        if desk.page.rec is None:
            break
        time.sleep_ms(50)
    log("transcript",desk.draft=="蓝鲸",desk.page.error)
    capture(desk,"zh")


def check_connection():
    # Check only the HTTPS handshake, without a request or Authorization header.
    import socket
    import ssl
    log("tls api",hasattr(ssl, "wrap_socket"),hasattr(getattr(ssl,"SSLContext",None),"load_verify_locations"))
    try:
        sock = socket.socket()
        try:
            sock.settimeout(8)
            sock.connect(socket.getaddrinfo(deepseek.HOST,443)[0][-1])
            sock = deepseek._secure(sock)
            log("TLS OK","readline",hasattr(sock,"readline"))
        finally:
            sock.close()
    except Exception as ex:
        log("TLS error",type(ex),ex)


def run(desk):
    with open(ROOT+".log","w") as f:
        f.write("Ocean hardware check\n")
    ready, send = deepseek.check_ready, deepseek._post
    deepseek._post = stub
    deepseek.check_ready = lambda: None
    try:
        log("key configured",bool(deepseek._key()))
        for check in (walk,games,snake,audio):
            desk.index=0
            desk.home()
            try:
                check(desk)
            except Exception as ex:
                log(check.__name__,type(ex),ex)
                sys.print_exception(ex)
            gc.collect()
    finally:
        deepseek._post = send
        deepseek.check_ready = ready
        desk.index=0
        desk.draft=""
        desk.translator_lang="en"
        desk.home()
        log("done",gc.mem_free())
    import connectivity
    import _thread
    def wait_network():
        for _ in range(45):
            time.sleep_ms(1000)
            if connectivity.ifconnected() and not connectivity.busy():
                check_connection()
                return
        log("offline")
    _thread.start_new_thread(wait_network,())
