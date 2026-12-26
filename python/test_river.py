import csv
import unittest
from dataclasses import fields
from io import StringIO
from random import Random

from python.cpu import RandomCpu
from python.poker import best_hand, new_deck
from python.river import Action, CpuDecision, Deal, Match, Outcome, Phase, RiverRound


def cards(*codes):
    deck = {str(card): card for card in new_deck()}
    return tuple(deck[code] for code in codes)


HUMAN_WINS = Deal(
    cards("2S", "4H", "8D", "JC", "KS"),
    cards("AH", "AD"),
    cards("QC", "QS"),
)
BOARD_TIE = Deal(
    cards("TS", "JS", "QS", "KS", "AS"),
    cards("2H", "3D"),
    cards("AC", "AD"),
)


class RiverTests(unittest.TestCase):
    def test_settlement_branches(self):
        cases = (
            (HUMAN_WINS, (Action.FOLD,), Outcome.CPU, (19, 21), 2),
            (HUMAN_WINS, (Action.BET_TWO, Action.FOLD), Outcome.HUMAN, (21, 19), 4),
            (HUMAN_WINS, (Action.BET_TWO, Action.CALL), Outcome.HUMAN, (23, 17), 6),
            (
                HUMAN_WINS,
                (Action.BET_ONE, Action.RAISE, Action.CALL),
                Outcome.HUMAN,
                (23, 17),
                6,
            ),
            (
                HUMAN_WINS,
                (Action.BET_TWO, Action.RAISE, Action.FOLD),
                Outcome.CPU,
                (17, 23),
                8,
            ),
            (
                BOARD_TIE,
                (Action.BET_TWO, Action.RAISE, Action.CALL),
                Outcome.TIE,
                (20, 20),
                10,
            ),
            (
                Deal(HUMAN_WINS.board, HUMAN_WINS.cpu, HUMAN_WINS.human),
                (Action.BET_ONE, Action.CALL),
                Outcome.CPU,
                (18, 22),
                4,
            ),
        )
        for deal, actions, outcome, stacks, pot in cases:
            with self.subTest(actions=actions, outcome=outcome):
                hand = RiverRound(1, (20, 20), deal)
                self.assertEqual(hand.stacks, (19, 19))
                self.assertEqual(hand.pot, 2)
                for action in actions:
                    hand.act(action)
                    self.assertEqual(sum(hand.stacks) + hand.pot, 40)
                self.assertEqual(hand.phase, Phase.COMPLETE)
                self.assertEqual(hand.result.outcome, outcome)
                self.assertEqual(hand.result.final_pot, pot)
                self.assertEqual(hand.stacks, stacks)
                self.assertEqual(hand.result.cpu_delta, stacks[1] - 20)
                self.assertEqual(hand.result.human_delta, stacks[0] - 20)
                self.assertEqual(hand.pot, 0)
                with self.assertRaises(ValueError):
                    hand.act(Action.FOLD)

    def test_legal_actions_at_stack_boundaries(self):
        for stacks in ((2, 20), (20, 2)):
            hand = RiverRound(1, stacks, HUMAN_WINS)
            self.assertEqual(hand.legal_actions(), (Action.FOLD, Action.BET_ONE))
            with self.assertRaises(ValueError):
                hand.act(Action.BET_TWO)
            hand.act(Action.BET_ONE)
            self.assertEqual(hand.legal_actions(), (Action.FOLD, Action.CALL))
            with self.assertRaises(ValueError):
                hand.act(Action.RAISE)

        for stacks in ((4, 20), (20, 4), (5, 5)):
            hand = RiverRound(1, stacks, HUMAN_WINS)
            hand.act(Action.BET_TWO)
            self.assertEqual(Action.RAISE in hand.legal_actions(), stacks == (5, 5))
            if stacks == (5, 5):
                hand.act(Action.RAISE)
                self.assertEqual(hand.stacks, (2, 0))
                self.assertEqual(hand.pot, 8)
                self.assertEqual(hand.legal_actions(), (Action.FOLD, Action.CALL))
                hand.act(Action.CALL)
                self.assertEqual(hand.stacks, (10, 0))

    def test_match_stacks_carry_over_and_dealing_stops_at_one_chip(self):
        match = Match(Random(42))
        for number in range(1, 20):
            self.assertEqual(match.round.number, number)
            self.assertEqual(sum(match.round.stacks) + match.round.pot, 40)
            match.act(Action.FOLD)
            self.assertEqual(match.round.stacks, (20 - number, 20 + number))
            if number < 19:
                self.assertTrue(match.can_continue)
                match.next_round()
        self.assertFalse(match.can_continue)
        with self.assertRaises(ValueError):
            match.next_round()

    def test_role_comparison(self):
        wheel = best_hand(list(cards("AS", "2C", "3D", "4H", "5S", "9C", "TD")))
        self.assertEqual(wheel, (4, 5))
        board = cards("AS", "AC", "9D", "8H", "2S")
        self.assertGreater(
            best_hand(list(board + cards("KS", "3D"))),
            best_hand(list(board + cards("QS", "3C"))),
        )

    def test_cpu_observation_and_seed(self):
        self.assertEqual(Deal.shuffled(Random(42)), Deal.shuffled(Random(42)))
        hand = RiverRound(1, (20, 20), HUMAN_WINS)
        hand.act(Action.BET_ONE)
        decision = hand.cpu_decision()
        self.assertEqual(
            {field.name for field in fields(CpuDecision)},
            {
                "hole",
                "board",
                "human_bet",
                "pot",
                "human_chips",
                "cpu_chips",
                "legal_actions",
            },
        )
        self.assertEqual(
            (decision.hole, decision.board), (HUMAN_WINS.cpu, HUMAN_WINS.board)
        )
        self.assertEqual(
            (
                decision.human_bet,
                decision.pot,
                decision.human_chips,
                decision.cpu_chips,
            ),
            (1, 3, 18, 19),
        )
        first, second = RandomCpu(Random(7)), RandomCpu(Random(7))
        choices = [first.choose(decision) for _ in range(40)]
        self.assertEqual(choices, [second.choose(decision) for _ in range(40)])
        self.assertEqual(set(choices), set(decision.legal_actions))

    def test_csv_records_each_completed_round_once(self):
        match = Match(Random(42))
        match.act(Action.FOLD)
        with self.assertRaises(ValueError):
            match.act(Action.FOLD)
        match.next_round()
        match.act(Action.BET_TWO)
        match.act(Action.RAISE)
        interim = match.csv_text()
        self.assertEqual(len(list(csv.DictReader(StringIO(interim)))), 1)
        match.act(Action.FOLD)
        self.assertEqual(match.csv_text(), match.csv_text())
        output = StringIO()
        match.write_csv(output)
        rows = list(csv.DictReader(StringIO(output.getvalue())))
        self.assertEqual([row["round_number"] for row in rows], ["1", "2"])
        self.assertEqual(
            (
                rows[0]["human_bet"],
                rows[0]["cpu_action"],
                rows[0]["human_after_raise"],
                rows[0]["cpu_chip_delta"],
            ),
            ("0", "", "", "1"),
        )
        self.assertEqual(
            (
                rows[1]["human_bet"],
                rows[1]["cpu_action"],
                rows[1]["human_after_raise"],
                rows[1]["outcome"],
                rows[1]["cpu_chip_delta"],
            ),
            ("2", "raise", "fold", "cpu_win", "3"),
        )
        for row in rows:
            self.assertEqual(len(row["board"].split()), 5)
            self.assertEqual(len(row["cpu_cards"].split()), 2)
            self.assertTrue(row["cpu_hand"])


if __name__ == "__main__":
    unittest.main()
