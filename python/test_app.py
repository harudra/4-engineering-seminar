import csv
import sys
import unittest
from io import StringIO
from os import environ
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from types import ModuleType
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
except ModuleNotFoundError as error:
    if error.name != "streamlit":
        raise
    AppTest = None

from python.codex.cpu import LearnedCpu
from python.codex.train_cpu import train
from python.cpu import RandomCpu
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
    @patch.dict(environ, {"POKER_CPU": "codex"})
    def test_loads_policy_and_plays_a_legal_action(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            train(100, 42, path)
            with patch("codex.cpu.POLICY_PATH", path):
                app = AppTest.from_file(str(Path(__file__).with_name("main.py"))).run()
                self.assertFalse(app.exception)
                self.assertIsInstance(app.session_state["cpu"], LearnedCpu)
                self.assertFalse(app.selectbox)
                self.assertIn(
                    "対戦CPU　Codex（学習済み）", [item.value for item in app.caption]
                )
                next(
                    button for button in app.button if button.label == "1チップをベット"
                ).click().run()
                self.assertFalse(app.exception)
                hand = app.session_state["match"].round
                self.assertIn(hand.phase, (Phase.FACING_RAISE, Phase.COMPLETE))
                self.assertIsNotNone(hand.cpu_action)

            with patch("codex.cpu.POLICY_PATH", path.with_name("missing.json")):
                app = AppTest.from_file(str(Path(__file__).with_name("main.py"))).run()
                self.assertFalse(app.exception)
                self.assertIsInstance(app.session_state["cpu"], RandomCpu)
                self.assertIn("ランダムCPU", app.info[0].value)

    def test_starts_with_each_member_cpu(self):
        class MemberTestCpu:
            def choose(self, decision):
                return Action.CALL

        app_path = str(Path(__file__).with_name("main.py"))
        for member in ("haruya", "yu", "yuki", "eito", "lily", "masaki"):
            module_name = f"{member}.cpu"
            fake_module = ModuleType(module_name)
            fake_module.SeminarCpu = MemberTestCpu
            with (
                self.subTest(member=member),
                patch.dict(environ, {"POKER_CPU": member}),
            ):
                with patch.dict(sys.modules, {module_name: None}):
                    app = AppTest.from_file(app_path).run()
                    self.assertFalse(app.exception)
                    self.assertIsInstance(app.session_state["cpu"], RandomCpu)
                    self.assertIn(f"{member}/cpu.py", app.info[0].value)

                with patch.dict(sys.modules, {module_name: fake_module}):
                    app = AppTest.from_file(app_path).run()
                    self.assertFalse(app.exception)
                    self.assertIsInstance(app.session_state["cpu"], MemberTestCpu)
                    self.assertIn(
                        f"対戦CPU　{member}（ゼミ自作CPU）",
                        [item.value for item in app.caption],
                    )
                    next(
                        button
                        for button in app.button
                        if button.label == "1チップをベット"
                    ).click().run()
                    self.assertFalse(app.exception)
                    self.assertEqual(
                        app.session_state["match"].round.result.cpu_action, Action.CALL
                    )

    @patch.dict(environ, {"POKER_CPU": "random"})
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
