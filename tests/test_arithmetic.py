import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "board"))
from arithmetic import Calculator


class CalculatorTests(unittest.TestCase):
    def setUp(self):
        self.calc = Calculator()

    def keys(self, sequence):
        for key in sequence:
            self.calc.press(key)
        return self.calc.display

    def test_operations_are_immediate(self):
        self.assertEqual(self.keys("2+3*"), "5")
        self.assertEqual(self.calc.op, "*")
        self.assertEqual(self.keys("4-6/2="), "7")
        self.assertEqual(self.calc.op, "")

    def test_replacing_operator_and_repeating_equals(self):
        self.assertEqual(self.keys("12+*3="), "36")
        self.assertEqual(self.keys("="), "108")
        self.assertEqual(self.keys("9="), "9")
        self.assertEqual(self.keys("+=="), "27")

    def test_exact_decimals(self):
        self.assertEqual(self.keys(".1+.2="), "0.3")
        self.assertEqual(self.keys("1/3="), "0.3333333333")
        self.assertEqual(self.keys("*3="), "1")
        self.assertEqual(self.keys("2/3="), "0.6666666667")
        self.assertEqual(self.keys("0.03*0.03="), "0.0009")

    def test_negative_operand_and_sign(self):
        self.assertEqual(self.keys(["+/-", "3", "*", "+/-", "4", "="]), "12")
        self.assertEqual(self.keys(["+/-", "/", "5", "="]), "-2.4")
        self.assertEqual(self.keys(["+/-"]), "2.4")

    def test_percent(self):
        self.assertEqual(self.keys("25%"), "0.25")
        self.assertEqual(self.keys("200+10%="), "220")
        self.assertEqual(self.keys("200-10%="), "180")
        self.assertEqual(self.keys("200*10%="), "20")
        self.assertEqual(self.keys("200/10%="), "2000")

    def test_editing(self):
        self.assertEqual(self.keys("0001..20"), "1.20")
        self.assertEqual(self.keys(["back", "back"]), "1.")
        self.assertEqual(self.keys(["5", "+/-", "back", "back", "back"]), "0")
        self.assertEqual(self.keys(["3", "+", "back", "4", "="]), "7")
        self.assertEqual(self.keys(["5", "*", "AC"]), "0")
        self.assertEqual(self.calc.op, "")
        self.assertEqual(self.keys("2="), "2")

    def test_division_by_zero_recovers(self):
        self.assertEqual(self.keys("5/0="), "除数不能为零")
        self.assertEqual(self.calc.op, "")
        self.assertEqual(self.keys("2+2="), "4")
        self.assertEqual(self.keys("2/0+"), "除数不能为零")
        self.assertEqual(self.keys(["AC"]), "0")

    def test_display_bounds(self):
        self.assertEqual(self.keys("1234567890123"), "123456789012")
        self.assertEqual(self.keys("*10="), "超出范围")
        self.assertEqual(self.keys(".1234567890123"), "0.1234567890")
        self.assertEqual(self.keys(["AC"]), "0")
        self.assertEqual(self.keys("999999999999+1="), "超出范围")


if __name__ == "__main__":
    unittest.main()
