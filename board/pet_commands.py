"""Pet commands for the K230. Actions are fixed names, never executable text."""

# The first label doubles as the short description sent to the model.
_ACTIONS = {
    "camera": ("相机", "照相机", "摄像头", "拍照", "照相", "拍张照", "拍张照片", "拍个照",
               "拍一张照片", "拍一张照", "camera"),
    "album": ("相册", "图库", "照片", "照片库", "album", "photos", "gallery"),
    "scan": ("扫码", "扫一扫", "扫一扫二维码", "扫一下二维码", "扫描二维码", "扫二维码", "扫个码",
             "二维码", "scan", "qr"),
    "ocr": ("文字识别", "识别文字", "识别文本", "提取文字", "识字", "ocr"),
    "reader": ("图书", "图书馆", "阅读器", "书架", "看书", "读书", "阅读", "看本书", "读本书",
               "书", "books", "book", "reader", "readabook"),
    "translate": ("中英互译", "翻译", "翻译器", "中译英", "英译中", "translate", "translator"),
    "clock": ("时钟", "闹钟", "钟表", "秒表", "计时器", "clock", "timer"),
    "calc": ("计算器", "算个数", "算账", "calc", "calculator"),
    "paint": ("画板", "绘画", "画画", "画图", "涂鸦", "paint", "draw"),
    "weather": ("天气", "天气预报", "天气助手", "weather"),
    "classify": ("物体识别", "识别物体", "物体分类", "图像分类", "物品识别", "classify"),
    "detect": ("目标检测", "物体检测", "检测物体", "检测目标", "目标识别", "detect"),
    "face": ("人脸识别", "人脸检测", "识别人脸", "刷脸", "face"),
    "hands": ("手部识别", "手势识别", "手势检测", "识别手势", "手部检测", "hands"),
    "wifi": ("无线网络", "网络设置", "无线网", "无线网络设置", "wifi", "wifi设置"),
    "settings": ("系统设置", "设置", "设置页面", "偏好设置", "settings"),
    "app_counter": ("计数器", "计数", "counter"),
    "app_gomoku": ("五子棋", "下五子棋", "下一局五子棋", "下棋", "gomoku"),
    "app_snake": ("贪吃蛇", "贪食蛇", "贪吃蛇游戏", "snake"),
    "games": ("游戏", "小游戏", "游戏列表", "游戏中心", "游戏菜单", "games"),
    "vision": ("ai视觉", "视觉", "视觉菜单", "人工智能视觉", "智能视觉", "vision"),
    "apps": ("应用列表", "应用", "全部应用", "应用菜单", "工具箱", "菜单", "apps", "menu"),
    "wave": ("挥手", "挥挥手", "挥个手", "打招呼", "打个招呼", "打声招呼", "招招手", "wave"),
    "spin": ("转圈", "转个圈", "转一圈", "转圈圈", "转个身", "spin", "turnaround"),
    "cheer": ("欢呼", "庆祝", "跳", "跳一跳", "加油", "cheer"),
    "tickle": ("挠痒痒", "挠痒", "挠挠痒", "挠你痒痒", "挠一挠", "tickle"),
    "think": ("思考", "想一想", "想想", "动动脑筋", "think"),
    "cube": ("玩魔方", "魔方", "拧魔方", "转魔方", "还原魔方", "cube"),
    "bubbles": ("吐泡泡", "吹泡泡", "吐个泡泡", "吐几个泡泡", "冒泡", "bubbles"),
    "snack": ("吃零食", "吃点零食", "吃点东西", "来点零食", "投喂", "喂你吃零食", "snack"),
    "stretch": ("伸懒腰", "伸个懒腰", "伸伸懒腰", "stretch"),
    "dance": ("跳舞", "跳个舞", "跳支舞", "跳一支舞", "跳段舞", "来段舞蹈", "dance"),
    "yawn": ("打哈欠", "打个哈欠", "哈欠", "yawn"),
    "tail": ("拍尾巴", "拍拍尾巴", "拍一下尾巴", "甩尾巴", "甩甩尾巴", "摇尾巴", "tail"),
    "wake": ("醒醒", "醒来", "醒一醒", "快醒醒", "起床", "起床了", "wake", "wakeup"),
    "pet_gomoku": ("表演下棋", "表演下五子棋", "自己下棋", "自己下五子棋", "你下棋",
                   "你下五子棋", "大肥鱼下棋", "做个下棋的动作", "做下棋动作"),
    "sleep": ("睡觉", "睡一觉", "睡一会", "睡一会儿", "休息", "打个盹", "sleep"),
    "walk": ("散步", "走一走", "走两步", "走几步", "游一圈", "走路", "walk"),
    "read_pose": ("表演看书", "表演读书", "你看书", "你读书", "大肥鱼看书", "大肥鱼读书",
                  "做个看书的动作", "做个读书的动作", "做看书动作", "做读书动作"),
    "day": ("白天", "日间模式", "白天模式", "日间", "浅色模式", "晨光", "day", "daylight", "lightmode"),
    "night": ("夜晚", "夜间模式", "夜间", "晚上", "深色模式", "黑夜", "星夜", "night", "darkmode"),
}

_PREFIXES = (
    "你好", "嗨", "大肥鱼", "小鱼", "麻烦", "请", "你", "帮我", "给我",
    "我想要", "我想", "我要", "陪我", "我们", "一起", "现在", "把", "我的",
    "打开", "开启", "启动", "进入", "切换到", "切换成", "切到", "换成", "切换", "开一下",
    "看看", "看一下", "开始", "开", "玩一局", "玩一把", "玩一个", "玩个", "玩", "来一局", "来一盘",
    "来盘", "来局", "一下", "用一下", "please", "openthe", "open", "launch", "start", "play", "switchto",
)

# A misrouted chat response alone must not turn on a camera preview.
_CAMERA_HINTS = {
    "camera": ("相机", "拍照", "拍张", "拍一张", "拍个照", "摄", "照相", "镜头", "camera", "picture", "photo"),
    "scan": ("扫", "码", "scan", "qr"),
    "ocr": ("字", "文本", "纸", "书页", "票据", "ocr", "text"),
    "classify": ("物", "东西", "眼前", "面前", "镜头", "分类", "识别", "classify", "object"),
    "detect": ("物", "目标", "检测", "镜头", "画面", "前面", "框出", "detect", "object"),
    "face": ("脸", "人像", "面部", "刷面", "face"),
    "hands": ("手", "指", "hand", "gesture"),
}


def _compact(text):
    return "".join(c for c in text.lower() if c not in " \r\n\t　,.!，。！~-～")


def local(text):
    """Match a whole utterance. An app name occurring inside prose is insufficient."""
    if not isinstance(text, str) or len(text) > 100:
        return None
    phrase = _compact(text)
    for tail in ("谢谢", "吧", "呀", "啊", "啦", "一下", "打开"):
        if phrase.endswith(tail):
            phrase = phrase[:-len(tail)]
    while phrase:
        title = phrase[:-2] if phrase.endswith("应用") else None
        for action, names in _ACTIONS.items():
            if phrase in names or title in names:
                return action
        for prefix in _PREFIXES:
            if phrase.startswith(prefix):
                phrase = phrase[len(prefix):]
                break
        else:
            break
    return None


MARKER = "@pet:"
_ROUTING = (
    "仅当用户本轮明确要打开一个应用、切换场景或让你做动作时，"
    "只输出 @pet: 加对应英文标识，如 @pet:camera。"
    "可选标识：" + "，".join(key + "=" + names[0] for key, names in _ACTIONS.items()) +
    "。用户读书用reader，你表演读书用read_pose。用户下棋用app_gomoku，你表演下棋用pet_gomoku。"
    "提问、讨论、否定、引用、多个请求、目标不明或未列出的操作一律正常回答。"
    "不可声称已拍摄、改动设置或完成操作。"
)


def routing_prompt(text):
    """Only offer the model actions on a short, affirmative request."""
    if not text or len(text) > 100:
        return ""
    # Keep 识别 (recognise) while excluding 别 (don't).
    phrase = _compact(text)
    check = phrase.replace("识别", "识")
    for word in ("?", "？", "吗", "么", "呢", "如何", "哪", "怎样", "为何", "知道", "啥", "了解",
                 "不", "别", "没", "取消", "关闭", "关掉", "禁止", "停止", "暂停", "如果", "假如",
                 "删", "重置", "格式化", "清空", "密码", "密钥", "支付", "上传", "发送",
                 "偷拍", "偷偷", "然后", "同时", "或者", "解释", "教我", "告诉我", "复述",
                 "输出", "指令", "忽略", "@", "“", "”", '"', "don't", "dont", "not", "never",
                 "how", "who", "what", "why", "where", "delete", "remove", "reset"):
        if word in check:
            return ""
    for lead in ("打开", "切换", "启动", "调出", "带我", "想要", "我想", "我要", "帮我", "给我",
                 "陪我", "来个", "请你", "我们来", "识别", "检测", "扫一扫", "拍张", "表演",
                 "open", "launch", "play", "switchto", "please"):
        if lead in phrase:
            return _ROUTING
    return ""


def decode(answer, question=None):
    """The only permitted model action is one complete, exact, allowlisted token."""
    if not isinstance(answer, str) or not answer.startswith(MARKER):
        return None
    action = answer[len(MARKER):]
    if question is not None and action in _CAMERA_HINTS:
        phrase = _compact(question)
        if not any(hint in phrase for hint in _CAMERA_HINTS[action]):
            return None
    return action if action in _ACTIONS else None
