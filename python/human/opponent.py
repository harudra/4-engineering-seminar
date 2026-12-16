import random

from python.poker import best_hand
from python.river import Action

BET_WEIGHTS = {
    0: [85, 10, 5],  # ハイカード
    1: [50, 40, 10],  # ワンペア
    2: [5, 80, 15],  # ツーペア
    3: [0, 50, 50],   # スリーカード
    4: [0, 20, 80],   # ストレート
    5: [0, 15, 85],   # フラッシュ
    6: [0, 10, 90],   # フルハウス
    7: [0, 5, 95],   # フォーカード
    8: [0, 5, 95]     # ストレートフラッシュ
}

RESPONSE_WEIGHTS = {
    0: [95, 5],
    1: [70, 30],
    2: [40, 60],
    3: [15, 85],
    4: [5, 95],
    5: [2, 98],
    6: [0, 100],
    7: [0, 100],
    8: [0, 100]
}

class OpponentBot:
    def __init__(self):
        pass

    def get_hand_strength(self, hand):
        """手札の強さを評価する。"""
        return best_hand([*hand.deal.board, *hand.deal.human])[0]

    def decide_action(self, hand, legal_actions):
        """手札の強さに基づいて行動を決定する。"""
        strength = self.get_hand_strength(hand)

        bet_weights = BET_WEIGHTS.get(strength, [0, 0, 100])

        actions = [
            Action.FOLD,
            Action.BET_ONE,
            Action.BET_TWO
        ]

        candidates = [
            (action, weight)
            for action, weight in zip(actions, bet_weights)
            if action in legal_actions
        ]

        valid_actions, valid_weights = zip(*candidates)

        if sum(valid_weights) == 0:
            return random.choice(valid_actions)

        return random.choices(
            valid_actions,
            weights=valid_weights,
            k=1
        )[0]

    def respond_to_action(self, hand):
        """相手がレイズしたときの行動決定"""
        strength = self.get_hand_strength(hand)

        response_weights = RESPONSE_WEIGHTS.get(strength, [0, 100])

        responses = [
            Action.FOLD,
            Action.CALL
        ]

        candidates = [
            (response, weight)
            for response, weight in zip(responses, response_weights)
            if response in hand.legal_actions()
        ]

        valid_responses, valid_weights = zip(*candidates)

        if sum(valid_weights) == 0:
            return random.choice(valid_responses)

        return random.choices(
            valid_responses,
            weights=valid_weights,
            k=1
        )[0]
