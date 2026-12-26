import csv
import unittest
from io import StringIO
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
except ModuleNotFoundError as error:
    if error.name != "streamlit":
        raise
    AppTest = None

import numpy as np

from python.cpu import QLearningCpu, RandomCpu
from python.river import Action, Phase


class CountingCpu(RandomCpu):
    def __init__(self):
        super().__init__(Random(5))
        self.calls = 0

    def choose(self, decision):
        self.calls += 1
        return super().choose(decision)


@unittest.skipIf(
    AppTest is None, "Streamlitをインストールすると画面テストを実行できます"
)
class AppTests(unittest.TestCase):
    @patch("python.cpu.CPU_MODE", "q_learning")
    def test_loads_policy_and_plays_a_legal_action(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "q_table.npy"
            np.save(path, np.zeros((9, 2, 3)), allow_pickle=False)
            with patch("python.cpu.MODEL_PATH", path):
                app = AppTest.from_file(str(Path(__file__).with_name("main.py"))).run()
                self.assertFalse(app.exception)
                self.assertIsInstance(app.session_state["cpu"], QLearningCpu)
                self.assertIn(
                    "対戦CPU　Q学習AI（学習済み）",
                    [item.value for item in app.caption],
                )
                next(
                    button for button in app.button if button.label == "1チップをベット"
                ).click().run()
                self.assertFalse(app.exception)
                hand = app.session_state["match"].round
                self.assertIn(hand.phase, (Phase.FACING_RAISE, Phase.COMPLETE))
                self.assertIsNotNone(hand.cpu_action)

            with patch("python.cpu.MODEL_PATH", path.with_name("missing.npy")):
                app = AppTest.from_file(str(Path(__file__).with_name("main.py"))).run()
                self.assertFalse(app.exception)
                self.assertIn("CPUの初期化に失敗", app.error[0].value)

    @patch("python.cpu.CPU_MODE", "random")
    def test_callbacks_and_reruns(self):
        app = AppTest.from_file(str(Path(__file__).with_name("main.py"))).run()
        self.assertFalse(app.exception)
        self.assertIsInstance(app.session_state["cpu"], RandomCpu)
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
        self.assertEqual(
            {button.label for button in app.button}, {"フォールド", "2チップでコール"}
        )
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
        self.assertEqual(
            match.round.stacks, tuple(chips - 1 for chips in settled_stacks)
        )
        click("フォールド")
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(cpu.calls, 1)
        self.assertEqual(len(match.results), 2)
        click("最初からやり直す")
        self.assertEqual(app.session_state["match"].round.stacks, (19, 19))
        self.assertEqual(app.session_state["match"].results, ())
