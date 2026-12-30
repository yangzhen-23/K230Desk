from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "board"), str(ROOT / "board" / "apps")]
import app_gomoku as go
import app_snake as snake
import desktop
from desk_ui import UI


def desk():
    return SimpleNamespace(uptime=0, clock=SimpleNamespace(alert=False))


class GameMenuTests(unittest.TestCase):
    def test_launch_play_and_return_through_the_guide(self):
        with patch.object(desktop, "ROOT", str(ROOT / "board")), patch.object(desktop.Desk, "load_paper"):
            device = desktop.Desk(Mock())

        def tap(x, y):
            device.touch("tap", x, y)
            device.touch("release", 0, 0)

        def launch(x, name):
            tap(210, 431)
            device.step(300)
            tap(571, 80)
            self.assertEqual(device.page.tab, 2)
            tap(x, 147)
            self.assertEqual(device.name, name)

        def back():
            tap(48, 35)
            self.assertEqual(device.name, "home")
            self.assertIsNone(device.page.drawer)

        launch(448, "app_gomoku")
        self.assertFalse(device.page.moves)
        tap(*go._xy(go._at(7, 7)))
        self.assertEqual(device.page.moves, [go._at(7, 7)])
        device.step(device.page.interval)
        device.draw()
        self.assertEqual(len(device.page.moves), 2)
        back()

        launch(650, "app_snake")
        self.assertEqual(device.page.state, "ready")
        tap(656, 193)
        self.assertEqual(device.page.state, "running")
        device.step(device.page.interval)
        device.draw()
        self.assertEqual(device.page.body[0], (9, 6))
        back()


class GomokuTests(unittest.TestCase):
    def setUp(self):
        self.game = go.App(desk())

    def test_drag_release_occupied_or_cancelled(self):
        g = self.game
        g.tap(650, 100)
        self.assertFalse(g.bot)
        g.tap(*go._xy(go._at(3, 3)))
        g.move(*go._xy(go._at(4, 4)))
        self.assertFalse(g.moves)
        g.draw(UI(Mock()))
        g.release()
        self.assertEqual(g.moves, [go._at(4, 4)])
        g.tap(*go._xy(go._at(4, 4)))
        g.release()
        g.tap(*go._xy(go._at(7, 7)))
        g.move(500, 200)
        g.release()
        self.assertEqual(len(g.moves), 1)
        g.tap(680, 430)
        self.assertEqual(g.moves, [])

    def test_lines_and_undo(self):
        g = self.game
        for dx, dy in ((1, 0), (0, 1), (1, 1), (-1, 1)):
            g.reset()
            g.bot = False
            x = 14 if dx < 0 else 0
            for i in range(5):
                g.play(go._at(x + i*dx, i*dy))
                g.play(go._at(i, 12))
            self.assertTrue(g.win)
            self.assertEqual(len(g.moves), 9)
            g.draw(UI(Mock(), True))
            g.undo()
            self.assertFalse(g.win)
            self.assertEqual(g.turn, 1)
            self.assertEqual(len(g.moves), 8)

    def test_machine_reply_and_pending_undo(self):
        g = self.game
        cell = go._at(7, 7)
        g.play(cell)
        self.assertGreater(g.interval, 0)
        g.tap(510, 440)
        self.assertFalse(g.moves)
        self.assertEqual(g.interval, 0)
        g.play(cell)
        g.desk.uptime += g.interval
        g.draw(UI(Mock()))
        self.assertEqual(g.turn, 1)
        self.assertEqual(len(g.moves), 2)
        g.undo()
        self.assertFalse(g.moves)
        self.assertEqual(g.board[cell], 0)

    def test_block_four_but_win_first(self):
        g = self.game
        g.bot = False
        for i in range(4):
            g.play(go._at(i, 0))
            if i < 3:
                g.play(go._at(6, i))
        self.assertEqual(go._choose(g.board, g.moves), go._at(4, 0))
        g.play(go._at(6, 3))
        g.play(go._at(13, 11))
        self.assertEqual(go._choose(g.board, g.moves), go._at(6, 4))


class SnakeTests(unittest.TestCase):
    def setUp(self):
        self.game = snake.App(desk())

    def test_swipe_turn_queue_no_reverse(self):
        g = self.game
        g.tap(100, 200)
        g.move(104, 160)
        g.release()
        self.assertEqual(g.state, "running")
        g.tap(656, 343)
        self.assertEqual(g.queue, [snake.UP])
        g.tap(577, 268)
        self.assertEqual(g.queue, [snake.UP, snake.LEFT])
        g._step()
        g._step()
        self.assertEqual(g.body[0], (8, 6))

    def test_no_extra_ticks_or_catch_up_and_pause_for_alarm(self):
        g, ui = self.game, UI(Mock(), True)
        g.tap(580, 430)
        g.desk.uptime = 40
        g.draw(ui)
        self.assertEqual(g.body[0], (9, 7))
        self.assertEqual(g.interval, g.due - 40)
        g.desk.uptime = 10000
        g.draw(ui)
        self.assertEqual(g.body[0], (10, 7))
        g.tap(580, 430)
        self.assertEqual(g.interval, 0)
        g.desk.uptime += 8000
        g.draw(ui)
        self.assertEqual(g.body[0], (10, 7))
        g.tap(580, 430)
        self.assertEqual(g.state, "running")
        g.desk.clock.alert = True
        g.draw(ui)
        self.assertEqual(g.state, "paused")
        self.assertEqual(g.interval, 0)

    def test_growth_best_and_restart(self):
        g = self.game
        g.tap(735, 268)
        length = len(g.body)
        g.food = (10, 7)
        g._step()
        self.assertEqual(len(g.body), length + 1)
        self.assertEqual(g.score, 1)
        self.assertNotIn(g.food, g.body)
        g.tap(710, 425)
        self.assertEqual(g.state, "ready")
        self.assertEqual(g.score, 0)
        self.assertEqual(snake.App(g.desk).best, 1)

    def test_tail_self_and_wall_collision(self):
        g = self.game
        g._start()
        g.body = [(0, 0), (0, 1), (1, 1), (1, 0)]
        g._step()
        self.assertEqual(g.state, "running")
        g.body = [(0, 0), (0, 1), (1, 1), (1, 0), (2, 0)]
        g._step()
        self.assertEqual(g.state, "lost")
        g.tap(580, 430)
        g.body = [(snake.COLS - 1, 3)]
        g._step()
        self.assertEqual(g.state, "lost")
        g.draw(UI(Mock()))

    def test_last_empty_cell_then_win(self):
        g = self.game
        g._start()
        g.body = [(x, y) for y in range(snake.ROWS) for x in range(snake.COLS)
                  if (x, y) != (1, 0)]
        g._scatter()
        self.assertEqual(g.food, (1, 0))
        g._step()
        self.assertEqual(g.state, "won")
        self.assertIsNone(g.food)


if __name__ == "__main__":
    unittest.main()
