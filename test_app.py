import csv
from io import StringIO
from pathlib import Path
from random import Random
import unittest

try:
    from streamlit.testing.v1 import AppTest
except ModuleNotFoundError as error:
    if error.name != "streamlit":
        raise
    AppTest = None

from cpu import RandomCpu
from river import Phase


class CountingCpu(RandomCpu):
    def __init__(self):
        super().__init__(Random(5))
        self.calls = 0

    def choose(self, decision):
        self.calls += 1
        return super().choose(decision)


@unittest.skipIf(AppTest is None, "Streamlitをインストールすると画面テストを実行できます")
class AppTests(unittest.TestCase):
    def test_callbacks_and_reruns(self):
        app = AppTest.from_file(str(Path(__file__).with_name("main.py"))).run()
        self.assertFalse(app.exception)
        match = app.session_state["match"]
        cpu = CountingCpu()
        app.session_state["cpu"] = cpu
        first_deal = match.round.deal

        def click(label):
            next(button for button in app.button if button.label == label).click().run()
            self.assertFalse(app.exception)

        app.run()
        self.assertEqual(match.round.deal, first_deal)
        self.assertEqual(match.round.stacks, (19, 19))
        self.assertEqual(cpu.calls, 0)
        click("2チップをベット")
        self.assertEqual(match.round.phase, Phase.FACING_RAISE)
        self.assertEqual(match.round.stacks, (17, 15))
        self.assertEqual({button.label for button in app.button},
                         {"フォールド", "2チップでコール"})
        app.run()
        self.assertEqual(cpu.calls, 1)
        self.assertEqual(match.round.pot, 8)
        click("2チップでコール")
        settled_stacks = match.round.stacks
        app.run()
        self.assertEqual(match.round.stacks, settled_stacks)
        self.assertEqual(len(list(csv.DictReader(StringIO(match.csv_text())))), 1)
        click("次のラウンド")
        self.assertEqual(match.round.number, 2)
        self.assertEqual(match.round.stacks, tuple(chips - 1 for chips in settled_stacks))
        click("フォールド")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(cpu.calls, 1)
        self.assertEqual(len(match.results), 2)
        click("最初からやり直す")
        self.assertEqual(app.session_state["match"].round.stacks, (19, 19))
        self.assertEqual(app.session_state["match"].results, ())
