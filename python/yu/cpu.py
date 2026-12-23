from itertools import combinations

from python.poker import best_hand, new_deck
from python.river import Action, CpuDecision


class SeminarCpu:
    def choose(self, decision: CpuDecision) -> Action:
        # 1. 相手の手札候補を作り、CPUの役と比較する
        board = decision.board
        known_cards = set(decision.hole + board)
        remaining_cards = [
            card for card in new_deck() if card not in known_cards
        ]
        cpu_score = best_hand(board + decision.hole)

        wins = 0
        ties = 0
        total = 0

        for opponent_hole in combinations(remaining_cards, 2):
            opponent_score = best_hand(board + opponent_hole)
            total += 1

            if cpu_score > opponent_score:
                wins += 1
            elif cpu_score == opponent_score:
                ties += 1

        equity = (wins + 0.5 * ties) / total

        # 2. 今この時点からのチップ増減を、行動ごとに計算する
        pot = decision.pot
        bet = decision.human_bet

        # 最初は「相手は半分の確率でレイズにコールする」と仮定
        opponent_call_probability = 0.5

        call_ev = equity * (pot + bet) - bet
        raise_ev_if_called = equity * (pot + 3 * bet) - 2 * bet
        raise_ev = (
            (1 - opponent_call_probability) * pot
            + opponent_call_probability * raise_ev_if_called
        )

        expected_values = {
            Action.FOLD: 0.0,
            Action.CALL: call_ev,
            Action.RAISE: raise_ev,
        }

        # 3. チップ不足などで選べない行動を除き、期待値最大の手を返す
        return max(decision.legal_actions, key=expected_values.__getitem__)