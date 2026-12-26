# 安装与使用

[返回项目首页](../README.md)

## 首次安装

安装包适用于已有 CanMV v1.8-0 环境的 01Studio K230 1G。更换系统卡时，先按 [01Studio 的资料](https://wiki.01studio.cc/docs/canmv_k230/) 准备固件及配套文件。启动脚本固定初始化 ST7701 和 800 × 480 帧缓冲区。

从 [Releases](https://github.com/yangzhen-23/K230Desk/releases) 下载 `YZ_K230_Ocean_SD.zip`，或在源码根目录运行 `python tools/pack.py`。先备份原启动脚本和同名目录，解压后将文件放到下列位置。最后写入 `main.py`，传输结束后重新上电。

```text
/sdcard/
├── main.py
├── kdesk/
│   ├── desktop.py
│   ├── apps/
│   ├── deepseek.der
│   └── … 其余脚本、壁纸、图集和遮罩
├── books/
│   └── 山湖来信.txt
├── examples/      原卡例程、模型和字典
├── libs/          原卡 CanMV 库
└── res/           原卡资源
```

电脑上的 `board/` 对应卡上的 `kdesk/`。若直接下载 GitHub 的 Source code 压缩包，先解压到电脑再运行打包脚本。

### 视觉模型

程序按固定文件名查找模型。下表的模型均放在 `/sdcard/examples/kmodel/`，辅助文件放在 `/sdcard/examples/utils/`。

| 功能 | 模型文件 | 辅助文件 |
| --- | --- | --- |
| 中英文文字识别 | `ocr_det_int16.kmodel`、`ocr_rec_int16.kmodel` | `dict.txt` |
| 通用物体识别和检测 | `yolov8n_320.kmodel` | |
| 水果分类 | `fruit_cls_yolov8n_224.kmodel` | |
| 人脸检测与特征提取 | `face_detection_320.kmodel`、`face_recognition_mobile.kmodel` | `prior_data_320.bin` |
| 手部检测与关键点 | `hand_det.kmodel`、`handkp_det.kmodel` | |

## 更新已有桌面

Windows 上安装 Python 3.12，在源码根目录执行以下命令。USB 传输使用 Windows 的便携设备接口和 PowerShell。

```powershell
python -m pip install pywin32
python tools/pack.py
```

关闭占用串口的 IDE，接入一块板卡，等“此电脑”中出现 CanMV，再双击 [安装大肥鱼桌面.cmd](../安装大肥鱼桌面.cmd)。用读卡器时可改用 `python tools/install_ocean.py --card G:/`，把 G 换成 SD 卡盘符。

工具会核对启动代码，比较 `kdesk/` 下的文件，把有差异的旧文件按内容摘要保存到 `tools/device_backup/`，再写入新版。看到“校验完成”后，等待传输结束，断电 5 秒再上电。重复执行会跳过内容相同的文件。若提示启动文件不同，先查看原卡的 `main.py` 做了哪些初始化，再决定如何合并。

## 联网与语音

- 点右上角 Wi-Fi，选择 2.4 GHz 网络，输入密码。启动后桌面尝试连接保存过的加密网络，并通过 NTP 同步北京时间。时钟显示“运行时长”时可点时间区域手动校准。要清除已保存的密码，先断开连接，再选中已保存的网络并点“忘记密码”。
- 在卡上新建 `kdesk/deepseek.key`，内容为一行个人 API Key。Windows 用户也可以运行 `python tools/install_ocean.py --key` 交互输入。电脑端用当前用户的 DPAPI 保存，随后运行更新工具可给尚未配置密钥的板卡写入密钥。更换板卡上的密钥时直接编辑卡内文件。
- 在“中英互译”选择方向，点“说英文”或“说中文”，说完点“结束录音”。转写结果填入原文框。点“联网翻译”只发送当前段落，每段最多 480 个 UTF-8 字节。默认使用 [MyMemory](https://mymemory.translated.net/doc/spec.php)，英译中也可切换为[电脑端翻译](../tools/local_translator/README.md)。
- 点一下左下角的“大肥鱼”会播放挥手或转圈。连续点两下，角色走到屏幕中间后显示全屏海景。右上角可以切换晨光和星夜。录音转写后可重录，或用屏幕键盘修改英文、数字和符号。点“发送”提交问题，点左上角“桌面”退出并清空当前对话。

| 单击后的动作 | 双击后的行走过程 |
| --- | --- |
| ![角色全身挥手](images/wave.jpg) | ![角色走向屏幕中间](images/walk.jpg) |
| **星夜问答界面** | **中译英语音输入** |
| ![星夜背景下的问答](images/night.jpg) | ![正在录制中文](images/recording.jpg) |

音频缓存在内存中。结束录音或录满 10 秒就会提交转写，录音过程中可以取消。即使译文由局域网电脑生成，语音识别仍通过 DeepSeek 完成。转写按音频时长计费，文字问答按 token 计费。[DeepSeek 计费说明](https://api-docs.deepseek.com/quick_start/pricing/)

## 阅读、视觉和游戏

- 将 UTF-8 编码的 TXT 放进 `/sdcard/books/`，进入图书后点“刷新”。点正文左右半屏翻页，顶部调整字号或添加书签。“译本页”会提取本页英文并打开翻译页。
- 相机拍照后可在相册查看原图。扫码页显示二维码内容。文字识别页对准印刷文字后点“识别文字”，再点“中英互译”带入文字。
- 第二页的“物体识别”显示类别，“物体检测”画出目标框。水果模式对画面中央区域分类，候选为苹果、香蕉和橙子。手部识别绘制 21 个关键点。右上角可以暂停画面。
- 人脸页中，未匹配到已登记成员时显示“访客”。征得本人同意后，让一人正对镜头，点“登记人脸”并确认。可以在“成员”中逐项删除特征。人脸比对仅用于演示，未实现活体检测。
- 五子棋支持人机和同屏双人。按住棋盘滑动时，右侧放大选点附近的棋子。松手落子，移出棋盘再松手可取消。贪吃蛇支持滑动和方向键，吃到果实后增长，每得 4 分加快一次，步进间隔最低为 110 毫秒。
- 秒表和倒计时可以在回到桌面后继续运行，到时弹出屏幕提醒。画板在退出时清空。

| 第三页 | 贪吃蛇 |
| --- | --- |
| ![五子棋和贪吃蛇入口](images/games.jpg) | ![贪吃蛇的棋盘、分数和方向键](images/snake.jpg) |

## 数据位置

| SD 卡路径 | 内容 |
| --- | --- |
| `kdesk/deepseek.key`、`kdesk/networks.json` | 明文 API Key 和已保存网络的连接信息 |
| `kdesk_faces/` | 已登记的人脸特征向量 |
| `DCIM/` | 相机拍摄的 JPEG 文件 |
| `books/.reader0.json`、`books/.reader1.json` | 交替写入的阅读进度和书签 |
| `kdesk/theme.txt` | 当前桌面主题 |

分享文件时可直接使用发布包。若从用过的卡上复制文件，请排除上表中的个人数据、临时副本和个人书籍。

## 常见问题

| 现象 | 检查方法 |
| --- | --- |
| 上电后没有桌面 | 核对 `main.py` 和 `kdesk/` 所在层级。用 CanMV 终端运行 `/sdcard/main.py` 查看异常。IDE 停止脚本会释放显示资源，重新运行入口即可恢复。 |
| 只有部分视觉应用启动失败 | 根据上表核对模型、字典、`libs/` 和摄像头连接。先试配套固件中的原始例程。 |
| 语音提示安全连接失败 | 确认已获取 IP，检查日期和时间，核对 `kdesk/deepseek.der`。该文件是 TLS 验证用的 DigiCert Global Root G2 根证书。 |
| USB 更新工具找不到板卡 | 确认 Windows 能浏览 CanMV 内的 `sdcard/kdesk/apps/`，并且只接了一块 K230。也可以使用读卡器。 |
| 需要恢复之前的程序 | 断电后将卡上的当前 `main.py` 改名留存，恢复备份的脚本及应用目录。若只想关闭自启动，移走 `main.py` 即可。 |
