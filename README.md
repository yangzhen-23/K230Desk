# K230Desk · 大肥鱼桌宠

大肥鱼住在 K230 的触摸屏里。点一下，它会在栈桥上挥手。点「陪我玩」翻到第二页，选「吐泡泡」，就能看到下面这一幕。

<p align="center">
  <img src="docs/images/pier-demo.gif" width="640" alt="大肥鱼在夜色中挥手，切换到白天后走到栈桥左侧，打开陪我玩并翻页选中吐泡泡，最后走回中央">
</p>

K230Desk 用 MicroPython 编写，从 SD 卡启动。适配 **01Studio K230 1G、CanMV v1.8-0 和 3.5 英寸 800 × 480 电容屏（ST7701）**。桌宠能听语音指令、调用摄像头做识别，也能陪你读书、查天气、下五子棋。

## 界面预览

| AI 视觉 · 选择识别任务 | 游戏 · 五子棋与贪吃蛇 |
| --- | --- |
| ![AI 视觉应用列表](docs/images/pier_vision.jpg) | ![五子棋和贪吃蛇入口](docs/images/pier_games.jpg) |
| **对话 · 大海为什么是蓝色的？** | **天气 · 武汉三日预报** |
| ![大肥鱼通过气泡回答问题](docs/images/pier_chat.jpg) | ![武汉气温、湿度、风速与三日预报](docs/images/weather.png) |

动图和截图均为电脑端预览，对话使用模拟回复，天气为示例数据。可单独查看 800 × 480 原图 [星夜](docs/images/pier.jpg) · [晨光](docs/images/pier_day.jpg)。

## 先和大肥鱼玩一会儿

- **单击**角色看反应。按住拖动，松手时带一点速度，它会弹起来，落地后晕一会儿。睡着时轻点就能叫醒。
- **长按**角色或点「陪我玩」，左右滑动翻看两页共 16 个动作。试试「拧魔方」「跳支舞」或「摆棋盘」。
- **双击**角色打开对话页。点「键盘输入」可以打字，首页的「说话」会直接开始一次录音。
- 点右上角的太阳或月亮切换昼夜。点「应用」或在空处向左滑，打开应用册，再点页签或左右滑动切换分类。

| 页签 | 能打开的应用 |
| --- | --- |
| 日常 | 相机、相册、图书、画板、[天气](dify/README.md) |
| AI 视觉 | 物体检测、物体识别、人脸识别、手部识别、文字识别、扫码 |
| 游戏 | 15 × 15 五子棋（人机或同屏双人）、贪吃蛇 |
| 工具 | 时钟、中英互译、计算器、计数器、Wi-Fi、设置 |

桌宠动作、两款游戏和 TXT 阅读都可离线使用。相机和视觉应用使用板载摄像头，识别模型从系统卡加载。文字识别结果和书页中的英文都能带到翻译页。

打开「应用 → 日常 → 天气」后，点选热门城市或按省份查找。城市会保存在 SD 卡上，重启后直接显示所选城市的天气和三日预报。[导入天气 Chatflow](dify/大肥鱼-天气助手.yml) · [配置天气应用](dify/README.md)

## 装到开发板上

1. 准备配套 CanMV 系统卡，先确认显示和触摸正常。备份原卡上的 `main.py` 及同名目录，保留 `libs/`、`res/` 和 `examples/`。[01Studio 开发板资料](https://wiki.01studio.cc/docs/canmv_k230/)
2. 在这份源码的根目录用 Python 3.12 运行 `python -B tools/pack.py`，生成 `YZ_K230_Ocean_SD.zip`。仓库已包含角色图集和背景，打包只用 Python 标准库。
3. 解压到电脑，将 `kdesk/`、`books/` 复制到卡根目录，最后复制 `main.py`。安全弹出，装回开发板并上电。已有 YZ 桌面的设备可以用 Windows 更新工具。[安装、升级和常见问题](docs/guide.md)

## 说一句试试

点右上角的信号图标连接 Wi-Fi，等日期和时间同步。在 SD 卡的 `kdesk/deepseek.key` 中单独写入一行个人 DeepSeek API Key。点「说话」后说一句，停顿约 0.8 秒或点「说好了」。转写结果会显示 **1.8 秒**，随后自动执行或发送。想先检查文字，点「暂停发送」或「修改」。

| 你说 | 大肥鱼的反应 |
| --- | --- |
| 打开相机 | 进入取景页，点快门才保存照片 |
| 打开 AI 视觉 | 打开视觉应用列表 |
| 我要看书 / 给我表演读书 | 打开书架 / 大肥鱼自己读书 |
| 陪我下一局五子棋 / 大肥鱼自己下棋 | 开始游戏 / 播放摆棋盘动作 |
| 伸个懒腰 / 吐几个泡泡 | 播放对应动作 |
| 大海为什么是蓝色的？ | 请求文字回答，长回复可以翻页 |

每次录音最长 10 秒。语音先交给 DeepSeek 转写，文字再在板上匹配 **41 个目标**，包括 19 个应用、3 个菜单、16 个动作、唤醒和两种场景。命中后直接执行，键盘输入 `camera`、`books`、`weather` 或 `snake` 也可离线打开应用。配好天气密钥后，带城市名的天气问题交给 Dify。其余文字交给 `deepseek-flash` 回答，符合条件的请求还可由模型从同一份名单里选择动作。对话只发送文字，摄像头画面留在板端。

语音转写和文字问答分别调用在线接口。翻译页的录音会先填入原文框，点「联网翻译」后才提交当前段落。[语音识别接口](https://api-docs.deepseek.com/zh-cn/guides/asr/) · [DeepSeek 计费说明](https://api-docs.deepseek.com/quick_start/pricing/) · [局域网英译中](tools/local_translator/README.md)

## 开发与验证

[应用入口](board/desktop.py) 负责触摸、计时和设备资源。[栈桥首页](board/pier.py) 和对话页共用[角色动画](board/whale.py)与[海面动效](board/sea.py)。角色有 25 段动画，共 1,280 帧，板端按需读取当前图集。

```sh
python -m pip install numpy Pillow
python -B -m unittest discover -s tests
python -B tools/preview.py
```

电脑预览写入 `preview/`，问答使用固定文本。板端复测方法和在线接口的验证范围见[测试说明](docs/testing.md)。添加应用、指定中文字体或用 FFmpeg 重建图集，参见[开发与打包](docs/development.md)。

## 角色署名

角色动画取自 [PC2005-cloud/dsh-pet 0.4.14](https://github.com/PC2005-cloud/dsh-pet)，原型「溟月」来自 [@上善无形](https://space.bilibili.com/4456176)，女仆鲸鱼娘由 [@ZipZipPipe](https://space.bilibili.com/4168597) 设计。本项目对原视频选段、抽帧、裁剪、缩放、镜像、变速并转换为图集。转换后的角色图集和遮罩沿用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)（署名、非商业性使用、相同方式共享）。[原许可说明](https://www.bilibili.com/opus/1247156596114456581) · [随包署名](board/PET-CREDITS.txt)
