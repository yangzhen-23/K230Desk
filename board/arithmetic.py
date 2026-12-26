"""可独立运行的四则计算器。按键按输入顺序运算，内部用整数定点数。"""

_WIDTH = 12  # 小数点占一格，负号另计
_SCALE = 10 ** 16  # 比屏幕多保留几位，使 1 / 3 * 3 等连续运算能正确舍入
_OPS = ("+", "-", "*", "/")


def _divide(n, d):
    """将有符号分数舍入到最近的整数，中点向远离零的方向取整。"""
    if d == 0:
        raise ZeroDivisionError
    q = (abs(n) + abs(d) // 2) // abs(d)
    return -q if (n < 0) != (d < 0) else q


def _apply(left, op, right):
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return _divide(left * right, _SCALE)
    return _divide(left * _SCALE, right)


def _format(value):
    whole = abs(value) // _SCALE
    places = max(0, _WIDTH - len(str(whole)) - 1)
    factor = 10 ** places
    rounded = _divide(abs(value), _SCALE // factor)
    whole, fraction = divmod(rounded, factor)
    text = str(whole)
    if len(text) > _WIDTH:
        raise OverflowError
    if fraction:
        # 在小数部分前加一位 1，再去掉，保留前导零。
        text += "." + str(factor + fraction)[1:].rstrip("0")
    if value < 0 and rounded:
        text = "-" + text
    return text


class Calculator:
    """press() 接收一个按键，界面通过 display 和 op 读取状态。"""

    def __init__(self):
        self._clear()

    def _clear(self):
        self._text = "0"
        self._value = 0
        self._left = 0
        self._op = ""
        self._repeat = ""
        self._right = 0
        self._editing = False
        self._waiting = False
        self._error = False

    @property
    def display(self):
        return self._text

    @property
    def op(self):
        return self._op

    def _enter(self, text):
        # 录入时保留末尾的小数点和零，直到开始计算。
        digits = text.lstrip("-")
        if len(digits) > _WIDTH:
            return
        places = len(digits) - digits.index(".") - 1 if "." in digits else 0
        self._value = int(text.replace(".", "")) * (_SCALE // 10 ** places)
        self._text = text
        self._editing = True
        self._waiting = False
        self._repeat = ""

    def _result(self, value):
        self._text = _format(value)
        # 屏幕已经舍入为零时，后续除法也应把它当零。
        self._value = value if self._text != "0" else 0
        self._editing = False
        self._waiting = False

    def _handle(self, key):
        if len(key) == 1 and "0" <= key <= "9":
            text = self._text if self._editing else ""
            if text in ("0", "-0"):
                text = text[:-1]
            self._enter(text + key)
        elif key == ".":
            text = self._text if self._editing else "0"
            if "." not in text:
                self._enter(text + ".")
        elif key == "back":
            if not self._waiting:
                text = self._text[:-1]
                self._enter("0" if text in ("", "-") else text)
        elif key == "+/-":
            self._repeat = ""
            if self._waiting or (not self._editing and self._value == 0):
                self._enter("-0")
            elif self._editing:
                text = self._text
                self._enter(text[1:] if text[0] == "-" else "-" + text)
            else:
                self._result(-self._value)
        elif key == "%" and not self._waiting:
            # 加减时，百分比相对于左操作数。乘除时，按普通百分数处理。
            self._repeat = ""
            if self._op in ("+", "-"):
                self._result(_divide(self._left * self._value, 100 * _SCALE))
            else:
                self._result(_divide(self._value, 100))
        elif key in _OPS:
            if self._op and not self._waiting:
                self._result(_apply(self._left, self._op, self._value))
            self._left = self._value
            self._op = key
            self._repeat = ""
            self._editing = False
            self._waiting = True
        elif key == "=":
            if self._op:
                self._repeat = self._op
                self._right = self._value
                self._op = ""
                self._result(_apply(self._left, self._repeat, self._right))
            elif self._repeat:
                self._result(_apply(self._value, self._repeat, self._right))
            else:
                self._result(self._value)

    def press(self, key):
        if key == "AC" or self._error:
            self._clear()
            if key == "AC" or len(key) != 1 or key not in "0123456789.":
                return
        try:
            self._handle(key)
        except (ZeroDivisionError, OverflowError) as error:
            self._clear()
            self._error = True
            self._text = "除数不能为零" if isinstance(error, ZeroDivisionError) else "超出范围"
