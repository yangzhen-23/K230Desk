# 01Studio K230 v1.8 | YZ
import sys

for folder in ("/sdcard/kdesk", "/sdcard/kdesk/apps"):
    if folder not in sys.path:
        sys.path.append(folder)

from desktop import run
run()
