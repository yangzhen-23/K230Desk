"""Shared between the K230 touch handler and the PC artwork builder."""

DOCK = ("camera", "reader", "clock", "settings")
FIRST = ("album", "scan", "ocr", "translate", "calc", "paint")
LABELS = ("相机", "图书", "时钟", "设置", "相册", "扫码", "文字识别", "中英互译", "计算器", "画板")
DOCK_X = (244, 348, 452, 556)
PANEL = (366, 68, 770, 315)
GRID = tuple((438+130*(i % 3), 116+104*(i//3)) for i in range(6))
