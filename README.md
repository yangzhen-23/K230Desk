# K230Desk

K230Desk 是运行在 01Studio CanMV K230 上的 MicroPython 触屏桌面。程序从 SD 卡启动，打开相机可以扫码、识别文字或运行视觉模型。识别出的中英文能直接送到翻译页，读书时也可以选取当前页的英文段落。

实测硬件为 **01Studio K230 1G、3.5 英寸 800 × 480 电容屏（ST7701）**，固件为 **CanMV v1.8-0**。界面按这个分辨率布局。

| 桌面 | 双击左下角的“大肥鱼”后 |
| --- | --- |
| ![星夜桌面，左侧是时钟和半身角色，右侧是应用](docs/images/desktop.jpg) | ![晨光海面上的文字对话框、麦克风和键盘](docs/images/dawn.jpg) |

两张图均由开发板保存。[下载 SD 卡安装包](https://github.com/yangzhen-23/K230Desk/releases/latest/download/YZ_K230_Ocean_SD.zip) · [查看发布记录](https://github.com/yangzhen-23/K230Desk/releases) · [动画演示（电脑模拟回答，GIF）](https://github.com/yangzhen-23/K230Desk/releases/download/v0.1.0/whale.gif)

## 在板上运行

1. 先用配套的 CanMV 系统卡启动一次，确认屏幕和触摸可用。备份卡上的 `main.py` 及同名目录。视觉应用要用原卡上的 `libs/`、`res/` 和 `examples/`，固件和模型可从 [01Studio 开发板资料](https://wiki.01studio.cc/docs/canmv_k230/) 获取。
2. 解压 `YZ_K230_Ocean_SD.zip`。将 `kdesk/` 和 `books/` 复制到 SD 卡根目录，最后复制 `main.py`。卡上应能直接看到 `/sdcard/main.py` 和 `/sdcard/kdesk/desktop.py`。
3. 安全弹出 SD 卡，装回开发板后上电。在右侧应用区左右滑动或点下方圆点翻页。第三页的五子棋和贪吃蛇可以直接离线运行。
4. 需要语音输入或问答时，点右上角连接 Wi-Fi。把自己的 DeepSeek API Key 单独写成一行，保存为 `/sdcard/kdesk/deepseek.key`。等时间同步后双击左下角的角色，点“说话”开始录音。

从源码安装时，在仓库根目录执行 `python tools/pack.py`，生成同名安装包。已有 YZ 桌面可以用 Windows USB 工具更新。详见[安装、升级和常见问题](docs/guide.md)。

## 应用

| 位置 | 功能 | 运行条件 |
| --- | --- | --- |
| 底栏 | 相机、TXT 阅读、时钟、设置 | 本地运行，拍照需要摄像头 |
| 第一页 | 相册、扫码、文字识别、中英互译、计算器、画板 | OCR 使用板端模型，翻译使用 MyMemory 或局域网电脑 |
| 第二页 | 物体分类、目标检测、人脸识别、手部识别、Wi-Fi、计数器 | 视觉应用使用摄像头和 KPU |
| 第三页 | 15 × 15 五子棋、贪吃蛇 | 支持触摸操作，五子棋可选人机或双人 |
| 左下角 | 单击播放角色动作，双击进入全屏问答 | 动画在本地运行，语音识别和问答调用 DeepSeek |

语音输入和发送问题是两次独立操作。每段录音最长 10 秒，结束后提交给语音识别接口。确认文字再点“发送”或“联网翻译”。问答使用 `deepseek-flash`，关闭思考模式，每次最多附带前两轮对话，回复上限为 240 个 token。回答以文字显示，长文可以翻页。[语音识别接口](https://api-docs.deepseek.com/zh-cn/guides/asr/) · [服务计费](https://api-docs.deepseek.com/quick_start/pricing/) · [局域网英译中](tools/local_translator/README.md)

## 实现

桌面统一管理触摸、计时、显示和摄像头。打开应用时加载对应的 Python 模块，离开页面时释放占用的资源。视觉页共用取帧和暂停逻辑。五子棋、贪吃蛇和计数器都通过 `app_*.py` 接口加载。

屏幕左下角的角色由电脑端三维模型预渲染。48 个姿态分布在 12 张图集上，板端最多缓存两张，按遮罩逐行绘制。海浪用同一张背景的水平条带做偏移，星光、飞鸟和对话框由板端绘制。具体代码见[角色绘制](board/whale.py)、[海面动画](board/sea.py)和[模型生成](tools/whale_model.py)。

| 路径 | 内容 |
| --- | --- |
| [main.py](main.py)、[board/](board/) | 自启动入口、桌面、应用和随包资源 |
| [board/apps/](board/apps/) | 扩展应用，可参考 [计数器](board/apps/app_counter.py) |
| [books/](books/) | 中英混排的示例读物《山湖来信》 |
| [tools/](tools/) | 打包、USB 更新、图形生成、电脑预览和可选翻译服务 |
| [tests/](tests/) | 在电脑上运行的单元测试和安装测试 |

## 验证

使用 Python 3.12 在仓库根目录运行以下命令。

```sh
python -m pip install numpy Pillow
python -B -m unittest discover -s tests
python -B tools/pack.py
```

板端自检使用配套例程图片检查 KPU 推理，用模拟触摸检查桌面、两款游戏和录音流程。麦克风采集和 TLS 握手在开发板上完成，转写结果和对话回复由测试代码提供。识别准确率、长时间运行稳定性和在线问答延迟仍待实测。

[真机记录及复测步骤](docs/testing.md) · [添加应用和重建图形资源](docs/development.md)
