import json
import unittest
from dataclasses import replace
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from python.codex.cpu import LearnedCpu, RandomCpu, context_key, decision_context
from python.codex.opponent import OpponentBot
from python.codex.train_cpu import train
from python.river import Action, Deal, RiverRound


class CpuTests(unittest.TestCase):
    def test_training_counts_and_reload(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            rounds = train(100, 42, path)
            policy = json.loads(path.read_text(encoding="utf-8"))
            entries = [
                estimate
                for actions in policy["contexts"].values()
                for estimate in actions.values()
            ]
            self.assertEqual(sum(estimate["count"] for estimate in entries), 100)
            self.assertGreater(rounds, 100)
            self.assertEqual(
                policy["training"], {"seed": 42, "rounds": rounds, "decisions": 100}
            )
            self.assertIsInstance(LearnedCpu(path), LearnedCpu)

    def test_context_and_legal_action_selection(self):
        deal = Deal.shuffled(Random(5))
        hand = RiverRound(1, (20, 20), deal)
        hand.act(Action.BET_TWO)
        decision = hand.cpu_decision()
        context = decision_context(decision)
        self.assertEqual(
            context,
            decision_context(
                replace(
                    decision,
                    hole=decision.hole[::-1],
                    board=decision.board[::-1],
                )
            ),
        )

        short_hand = RiverRound(1, (20, 4), deal)
        short_hand.act(Action.BET_TWO)
        short_decision = short_hand.cpu_decision()
        self.assertEqual(decision_context(short_decision), (*context[:2], False))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            path.write_text(
                json.dumps(
                    {
                        "contexts": {
                            context_key(context): {
                                "fold": {"mean_reward": -1, "count": 10},
                                "call": {"mean_reward": 1, "count": 10},
                                "raise": {"mean_reward": 2, "count": 10},
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            cpu = LearnedCpu(path, Random(7))
            self.assertEqual(cpu.choose(decision), Action.RAISE)
            self.assertEqual(cpu.choose(short_decision), Action.CALL)
            missing = replace(short_decision, human_bet=1)
            self.assertEqual(cpu.choose(missing), RandomCpu(Random(7)).choose(missing))

    def test_opponent_uses_legal_openings_reproducibly(self):
        hand = RiverRound(1, (2, 20), Deal.shuffled(Random(5)))
        first, second = OpponentBot(Random(8)), OpponentBot(Random(8))
        for _ in range(30):
            opening, response = first.plan(hand)
            self.assertEqual((opening, response), second.plan(hand))
            self.assertIn(opening, hand.legal_actions())
            self.assertIn(response, (Action.CALL, Action.FOLD))
