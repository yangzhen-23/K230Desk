# 开发与打包

[返回项目首页](../README.md)

## 应用入口

[main.py](../main.py) 把 `/sdcard/kdesk` 和 `/sdcard/kdesk/apps` 加入搜索路径，再运行 [desktop.run()](../board/desktop.py)。主循环用毫秒时间推进时钟和动画，轮询触摸，按页面状态决定是否重绘。屏幕使用 RGB565，桌面统一管理显示与媒体资源。

增加一个应用时，可以复制 [app_counter.py](../board/apps/app_counter.py) 为 `board/apps/app_example.py`。文件名以 `app_` 开头，模块提供 `TITLE` 和 `App` 类。返回首页时会扫描这个目录。已导入的模块会被缓存，修改后重新运行 `main.py`。

| 接口 | 调用时机 |
| --- | --- |
| `App(desk)` | 打开应用。用 `self.desk` 保存桌面引用。 |
| `draw(self, u)` | 绘制应用内容。普通应用从 y=70 开始绘制，标题栏和返回键由桌面负责。 |
| `tap(self, x, y)` | 手指按下，坐标原点在屏幕左上角。 |
| `move(self, x, y)`、`release(self)` | 可选。拖动与松手事件。五子棋在松手时才确认落子。 |
| `interval` | 可选。两次定时重绘之间的毫秒数，设为 0 后由事件触发重绘。 |
| `close(self)` | 可选。切换页面前释放应用占用的资源。 |

绘图封装在 [desk_ui.py](../board/desk_ui.py)。使用 `desk.toast("已保存")` 显示短提示，`desk.home()` 返回桌面。耗时的录音和 HTTP 请求在工作线程执行，由页面读取处理结果。进入应用时会导入并运行模块代码，扩展目录只放可信脚本。

## 生成安装包

在电脑上使用 Python 3.12。打包仅用标准库，运行全部测试还需 NumPy 和 Pillow。

```sh
python -m pip install numpy Pillow
python -B -m unittest discover -s tests
python -B tools/pack.py
```

[pack.py](../tools/pack.py) 将根目录的 `main.py`、`board/` 顶层 Python 模块、`board/apps/app_*.py`、指定图形和证书以及示例书打包为 `YZ_K230_Ocean_SD.zip`。构建时检查必要文件及 ZIP 完整性，成功后替换上次生成的文件。增加图标、图片或其他非代码资源时，同步更新 `ASSETS`。

## 图形与动画

安装包使用仓库内已渲染的素材。需要修改外观时，按需安装下列工具的依赖并运行对应脚本。

| 命令 | 依赖 | 输出 |
| --- | --- | --- |
| `python tools/preview.py` | Pillow、中文字体 | `preview/` 下的页面截图和模拟问答 GIF |
| `python tools/artwork.py` | NumPy、Pillow、Windows 微软雅黑和 Segoe UI | 两套桌面、底栏及应用网格 |
| `python tools/sea_art.py` | NumPy、Pillow、SciPy | 晨光和星夜海面底图 |
| `python tools/whale_model.py --preview` | NumPy、Numba、Pillow | `preview/poses.png` 中的五个姿态 |
| `python tools/whale_model.py` | 同上 | `board/fish0.jpg` 至 `board/fish11.jpg` 及 `board/fish.rle` |

预览脚本默认在 Windows 字体目录查找思源黑体或微软雅黑。在其他环境可将 `K230DESK_FONT` 设置为可读取的中文字体路径。重建壁纸和图集会覆盖 `board/` 中的对应资源。

每个角色姿态为 192 × 232，四帧拼成一张 384 × 464 图集。两张解码后的 RGB565 图集占用 696 KiB，另需遮罩和解码时的临时内存。`fish.rle` 逐行记录可见区间，绘制时只复制这些像素。角色动作由 [whale.py](../board/whale.py) 按时间选择姿态，双击判定窗口为 420 ms，走向对话页的过渡时长为 2350 ms。

## 语音链路

[voice_input.py](../board/voice_input.py) 在媒体初始化前预留音频缓冲区。开始录音后以 16 kHz、16 位、双声道采集，每帧 640 个采样点。适配的板卡使用右声道，上传前提取该声道组成单声道 WAV。10 秒原始缓冲区占 640000 字节。

[deepseek.py](../board/deepseek.py) 负责读取密钥、建立 TLS 连接、上传 WAV 和解析 HTTP 响应。`/v1/tools/asr` 返回的文字只写入草稿。确认发送后，问答页请求 `/chat/completions`，翻译页则走 [translate.py](../board/translate.py) 选择的服务。设备自检与电脑端模拟预览均使用固定回复。
