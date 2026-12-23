from itertools import combinations

from python.poker import best_hand, new_deck
from python.river import Action


def estimate_equity(hole, board):
    """自分の手札と共通カードから、ポットの期待獲得割合を求める。"""
    known_cards = set(hole + board)
    remaining_cards = [
        card for card in new_deck() if card not in known_cards
    ]
    my_score = best_hand(board + hole)

    wins = 0
    ties = 0
    total = 0

    for opponent_hole in combinations(remaining_cards, 2):
        opponent_score = best_hand(board + opponent_hole)
        total += 1

        if my_score > opponent_score:
            wins += 1
        elif my_score == opponent_score:
            ties += 1

    return (wins + 0.5 * ties) / total


class RuleBasedOpponent:
    def opening_action(self, hole, board, legal_actions):
        equity = estimate_equity(hole, board)

        if equity >= 0.65 and Action.BET_TWO in legal_actions:
            return Action.BET_TWO
        if equity >= 0.35 and Action.BET_ONE in legal_actions:
            return Action.BET_ONE
        return Action.FOLD

    def facing_raise_action(self, hole, board, pot, call_cost):
        equity = estimate_equity(hole, board)
        call_ev = equity * (pot + call_cost) - call_cost

        return Action.CALL if call_ev > 0 else Action.FOLD