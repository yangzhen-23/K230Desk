# 开发与打包

[返回项目首页](../README.md) · [安装与使用](guide.md) · [测试说明](testing.md)

## 从现有素材启动

在项目根目录用 Python 3.12 运行下面的命令。打包只用标准库。单元测试和预览需要 NumPy、Pillow，预览还需要中文字体。

```sh
python -m pip install numpy Pillow
python -B -m unittest discover -s tests
python -B tools/preview.py
python -B tools/pack.py
```

[preview.py](../tools/preview.py) 用 Pillow 模拟屏幕，调用实际的桌面和对话页代码，将截图和 `whale.gif` 写到 `preview/`。脚本模拟日期、联网状态和文字回复。默认从 Windows 字体目录查找思源黑体或微软雅黑，其他环境可以将 `K230DESK_FONT` 设为中文字体文件的完整路径。

[pack.py](../tools/pack.py) 将 `main.py`、`board/` 顶层 Python 模块、`board/apps/app_*.py`、指定图形和证书、`PET-CREDITS.txt` 以及示例书《山湖来信》打包为 `YZ_K230_Ocean_SD.zip`。构建时先检查必要文件，再校验临时 ZIP，成功后替换旧包。新增非代码资源需要同步更新 `ASSETS`。部署时，电脑上的 `board/` 对应板上的 `/sdcard/kdesk/`。

## 启动、触摸与应用

[main.py](../main.py) 把 `/sdcard/kdesk` 和 `/sdcard/kdesk/apps` 加入模块搜索路径，再调用 [desktop.run()](../board/desktop.py)。主循环用毫秒时间推进时钟和动画，轮询触摸，按页面状态决定是否重绘。屏幕使用 800 × 480 RGB565，桌面管理显示、触摸和摄像头资源。

[首页](../board/pier.py) 负责应用册、动作册和场景控件。[角色](../board/whale.py) 负责手势判定、运动和选帧。单击先等 370 毫秒，以区分双击。按住约 580 毫秒打开动作册。拖动时记录位置和速度，松手后分步计算弹跳。离开首页或对话页进入普通应用时，桌面释放当前角色图集，给摄像头和模型留出空间。

要增加应用，可以把 [app_counter.py](../board/apps/app_counter.py) 复制为 `board/apps/app_example.py`。文件名以 `app_` 开头，模块提供 `TITLE` 和可调用的 `App`。桌面在创建 `Desk` 时扫描并导入扩展，标题最多显示七个字符。写入后重新运行 `main.py`。新扩展按模块名排序，追加到「工具」页，每页显示八项。希望把应用归到其他页签时，还需调整 `pier.GROUPS` 和 `Home.__init__` 中的扩展筛选，避免出现重复入口。

| 接口 | 调用时机 |
| --- | --- |
| `App(desk)` | 打开应用时构造实例，用 `self.desk` 保存桌面引用。 |
| `draw(self, u)` | 绘制页面。普通应用从 y=70 开始绘制，标题栏和返回键由桌面负责。 |
| `tap(self, x, y)` | 手指按下时调用，坐标原点在屏幕左上角。 |
| `move(self, x, y)`、`release(self)` | 可选。处理拖动与松手。五子棋在松手时确认落子。 |
| `interval` | 可选。两次定时重绘之间的毫秒数，设为 0 后由事件触发重绘。 |
| `close(self)` | 可选。切换页面前释放应用占用的资源。 |

绘图封装在 [desk_ui.py](../board/desk_ui.py)。使用 `desk.toast("已保存")` 显示短提示，`desk.home()` 返回桌面。扩展目录只放可信脚本。注册到应用册后，若还需要语音入口，应在 [pet_commands.py](../board/pet_commands.py) 的 `_ACTIONS` 中明确添加标识和别名，并同步补充测试。

## 角色图集和海面

[pet_frames.py](../board/pet_frames.py) 的 `CLIPS` 为每个片段记录起始帧、总帧数和每帧毫秒数。当前 25 个片段共 1,280 帧，包含待机、左右行走、拖动、眩晕、入睡和醒来等过渡状态。「陪我玩」的 16 项由 `pier.TRICKS` 定义，其他状态由触摸、待机和对话流程触发。

每帧 240 × 256 像素，按 4 × 4 拼成 960 × 1024 的 JPEG 图集。板端一次只缓存一张解码后的 RGB565 图集，像素数据约 1.88 MiB。切换图集时根据 `OFFSETS` 从 `pet.rle` 读出对应的遮罩，逐行复制可见区间。需要另计行索引、遮罩和 JPEG 解码的临时内存。

[sea.py](../board/sea.py) 按主题加载 `dawn_pier.jpg` 或 `night_pier.jpg`。两张底图都为 800 × 480，海面用四像素高的水平条带做周期偏移。日间绘制海鸥，夜间绘制星光、灯塔闪烁、萤火和流星。替换背景时要核对水面高度、前景遮挡范围和灯塔坐标。

两张底图使用内置 ImageGen 生成。[日景](../board/dawn_pier.jpg)以夏日渔港、木栈桥、红顶灯塔和水粉笔触为主题，中央留出角色的活动空间。[夜景](../board/night_pier.jpg)沿用日景构图，加入月牙、暖色灯光和海面倒影。

### 用 FFmpeg 重建角色动画

仓库已含板端资源。修改动作片段、抽帧密度或裁剪范围时才需要重建。

1. 准备 [PC2005-cloud/dsh-pet 0.4.14](https://github.com/PC2005-cloud/dsh-pet) 的透明 WebM 素材。将 [pet_atlas.py](../tools/pet_atlas.py) 的 `CLIPS` 第二列所列文件放进同一目录，保留中文文件名和 `.webm` 后缀。左右行走共用「螃蟹走路.webm」，脚本会镜像生成右行帧。
2. 安装包含 `libvpx-vp9` 解码器的 FFmpeg，以及前面的 NumPy 和 Pillow。运行 `ffmpeg -decoders` 可检查解码器列表。
3. 下面假设素材目录是 `./webm`，FFmpeg 位于环境变量 `PATH` 中。也可以在第一条命令末尾追加 `--ffmpeg "D:/tools/ffmpeg/bin/ffmpeg.exe"`，替换为本机可执行文件路径。

```sh
python -B tools/pet_atlas.py "./webm"
python -B -m unittest discover -s tests -p test_companion.py
python -B tools/preview.py
python -B tools/pack.py
```

脚本在 `board/` 中直接写入 `pet000.jpg` 至 `pet079.jpg`、`pet.rle` 和 `pet_frames.py`。这三类文件必须配套。调整 `CLIPS` 时，每段的帧数应为 16 的整数倍。若图集数量变化，同步修改打包清单和帧数测试。生成中断时应完整重跑，再检查预览中的轮廓、气泡和左右行走方向。

角色原型「溟月」来自 [@上善无形](https://space.bilibili.com/4456176)，女仆鲸鱼娘由 [@ZipZipPipe](https://space.bilibili.com/4168597) 设计。选段、抽帧、裁剪、缩放、镜像、变速和转换后的角色图集及遮罩沿用 [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)。重新分发时请保留[随包署名与来源](../board/PET-CREDITS.txt)，注明改动，遵守非商业性使用及相同方式共享要求。[原许可说明](https://www.bilibili.com/opus/1247156596114456581)

## 从录音到执行

1. **采集**　[voice_input.py](../board/voice_input.py) 在媒体初始化前预留音频缓冲区。用户点「说话」后，工作线程以 16 kHz、16 位、双声道采集，每帧每声道 640 个采样点，约 40 毫秒。10 秒原始缓冲区占 640,000 字节。对话页用右声道音量判断语音起止，约 5 秒没有检测到开口时结束等待，约 800 毫秒静音后收尾。
2. **转写**　[deepseek.py](../board/deepseek.py) 从卡上读取个人密钥，使用 `deepseek.der` 校验证书。有效录音取右声道，封装成单声道 WAV，发往 `/v1/tools/asr`。音频缓存在内存中。翻译页手动结束录音或达到时限后转写，结果只填入草稿，点「联网翻译」后由 [translate.py](../board/translate.py) 发送当前段落。
3. **本地匹配**　[对话页](../board/ocean_chat.py) 展示转写结果，1.8 秒后自动处理。暂停、编辑和退出会取消倒计时。键盘输入需主动发送。两条路径都会先调用 `pet_commands.local()` 匹配整句。41 个目标由 19 个应用、3 个菜单、16 个表演动作、唤醒和 2 个主题组成。
4. **文字请求**　配好 [天气应用](../dify/README.md) 后，`weather.key_for()` 识别的天气问题发给 Dify Chatflow，只发送本次问题。其他未命中的文字通过 `/chat/completions` 请求 `deepseek-flash`。当前代码关闭思考模式，最多带前两轮问答，回复上限 240 个 token。只有符合 `routing_prompt()` 条件的短请求才向模型提供可选动作。问句、否定和部分敏感操作以关键词过滤。
5. **执行**　`decode()` 只接受完整的 `@pet:标识`，标识必须在预设名单内。涉及摄像头的动作还会检查用户原话中的相关词。主循环调用 `desk.open()` 打开应用，或回到首页执行动作、换主题和打开菜单。其他正常文字回复按每页四行显示。退出对话会清空本轮草稿和历史。

[板端自检](../board/ocean_test.py) 使用模拟转写和模拟问答。实际网络接口、触摸与板端表现的验证范围见[测试说明](testing.md)。
