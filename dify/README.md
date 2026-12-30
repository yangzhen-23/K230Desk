# 大肥鱼天气应用

点「应用 → 日常 → 天气」查看当前气温、体感温度、湿度、风速和今天起三天的预报。首次打开选城市，之后点顶部城市名即可切换。天气页打开时每 15 分钟刷新一次，也可以点右上角「刷新」。

## 1. 发布 Dify 应用

1. 打开 [Dify Cloud 工作室](https://cloud.dify.ai/apps)，点「创建 → 导入应用」，选 [大肥鱼-天气助手.yml](大肥鱼-天气助手.yml)。这个 Chatflow 使用内置的代码、条件分支和 HTTP 请求节点，无需配置大模型、数据库或天气插件。
2. 点「预览」，发送 `武汉今天天气怎么样`，预期得到中文简报。再发 `K230 30.584 114.299`，预期得到包含 `temperature`、`time` 和三条 `days` 的 JSON。第二种结果供桌宠读取。
3. 点右上角「发布 → 更新发布」。从左侧「访问入口」进入 API 访问页面，创建并复制这款天气应用的 API 密钥。板端使用 Dify Cloud 的 `https://api.dify.ai/v1/chat-messages`。[导入应用](https://docs.dify.ai/en/cloud/use-dify/workspace/export-import-apps) · [获取应用密钥](https://docs.dify.ai/en/api-reference/guides/get-started)

## 2. 写入 SD 卡

1. 备份旧桌面。在仓库根目录运行 `python -B tools/pack.py`，解压生成的 `YZ_K230_Ocean_SD.zip`。已装大肥鱼的卡，把包里的 `kdesk` 文件夹合并到卡根目录，覆盖同名程序文件，保留已有配置。首次安装还要复制 `books` 和 `main.py`。[系统卡要求](../docs/guide.md)
2. 用记事本新建纯文本文件，只粘贴一行完整的天气应用密钥，通常以 `app-` 开头。另存为时选「所有文件」、编码选 UTF-8，保存到卡上 `kdesk/weather.key`。开启 Windows 的「文件扩展名」，确认文件名没有多出 `.txt`。请妥善保管存有明文密钥的 SD 卡，分享程序时移除密钥。
3. 安全弹出 SD 卡，装回开发板上电。点桌面右上角的信号图标连上 Wi-Fi，等时间同步。进「应用 → 日常 → 天气」点城市，或点「按省份选 → 湖北 → 武汉」。

## 3. 验证城市记忆

切换到另一座城市，等城市名出现后重启。重新打开天气页，应直接看到上次选的城市。离线也能选城，连网后再加载天气。

- 城市变化时轮流写入 `kdesk/weather_city0.json` 和 `kdesk/weather_city1.json`。首次选择后只有一份记录。启动时读取最新有效记录，天气刷新只更新内存。
- 提示「城市仅本次生效」时检查 SD 卡的写保护和剩余空间，处理后重新选城。
- 显示「天气格式异常」时，先用第 1 步的坐标指令检查返回格式，再确认已发布最新版本、卡内密钥来自同一应用。证书错误时检查桌面日期、Wi-Fi 和 `kdesk/dify.der`。
- 键盘输入 `weather` 会打开天气应用，输入 `weather wuhan` 会在对话页查询武汉。对话查询不改动已选城市。使用麦克风时沿用桌宠的 DeepSeek 语音转写设置。

## 数据来源

触屏列表收录 34 个省级地区的 381 个地点，发送所选地点的中心坐标。天气数据取自 Open-Meteo，右下角为当地数据时间，降水概率为当天逐小时概率的最大值。公开接口适用于非商业用途。[城市坐标与许可](../board/weather_cities.py) · [Open-Meteo 天气数据](https://open-meteo.com/en/docs) · [地名搜索](https://open-meteo.com/en/docs/geocoding-api) · [使用条款](https://open-meteo.com/en/terms)
