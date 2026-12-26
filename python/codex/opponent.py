"""学習・評価で人間の席を担当するボット。"""

from random import Random

from python.poker import best_hand
from python.river import Action, Phase, RiverRound, RoundResult


class OpponentBot:
    OPENING_WEIGHTS = {
        Action.FOLD: (70, 20, 5),
        Action.BET_ONE: (25, 65, 25),
        Action.BET_TWO: (5, 15, 70),
    }
    CALL_PROBABILITIES = (0.10, 0.45, 0.90)

    def __init__(self, rng: Random | None = None):
        self._rng = rng if rng is not None else Random()

    def plan(self, hand: RiverRound) -> tuple[Action, Action]:
        """初手と、レイズされた場合の応答を配札ごとに抽選する。"""
        category = min(best_hand([*hand.deal.board, *hand.deal.human])[0], 2)
        actions = hand.legal_actions()
        weights = [self.OPENING_WEIGHTS[action][category] for action in actions]
        opening = self._rng.choices(actions, weights=weights)[0]
        response = (
            Action.CALL
            if self._rng.random() < self.CALL_PROBABILITIES[category]
            else Action.FOLD
        )
        return opening, response


def finish_round(
    hand: RiverRound,
    cpu_action: Action | None,
    response: Action,
) -> RoundResult:
    """人間の初手が済んだラウンドを精算まで進める。"""
    if cpu_action is not None:
        hand.act(cpu_action)
    if hand.phase is Phase.FACING_RAISE:
        hand.act(response)
    assert hand.result is not None
    return hand.result
