import sys
from random import Random

from environment import PokerEnv

from poker import ACTIONS, START_STACKS, Action, Card, Deal, Phase, RiverRound


class _FixedOpponent:
    """テスト専用：確率ではなく指定した行動を返す。"""

    def __init__(self, opening=Action.BET_ONE, response=Action.CALL):
        self.opening = opening
        self.response = response

    def decide_action(self, hand, legal_actions):
        assert self.opening in legal_actions
        return self.opening

    def respond_to_action(self, hand):
        assert self.response in hand.legal_actions()
        return self.response


def _fixed_deal() -> Deal:
    # CPUはAのワンペア、相手はハイカード（CPU勝利）。
    return Deal(
        board=(Card(2, "S"), Card(5, "H"), Card(7, "D"), Card(9, "C"), Card(11, "S")),
        human=(Card(3, "H"), Card(4, "D")),
        cpu=(Card(14, "S"), Card(14, "H")),
    )


def _test(number: int) -> None:
    deal = _fixed_deal()
    env = PokerEnv(_FixedOpponent(), seed=42)
    if number == 1:
        hand = env._new_hand()
        assert hand.phase is Phase.OPENING
        assert hand.stacks == (19, 19) and hand.pot == 2
        assert len(set(hand.deal.board + hand.deal.human + hand.deal.cpu)) == 9
        assert env._new_hand(deal).deal == deal
    elif number in (2, 3, 4):
        # resetに依存せず課題を個別確認できるよう、テスト内で局面を準備。
        env.hand = RiverRound(1, START_STACKS, deal)
        env.hand.act(Action.BET_ONE)
        if number == 2:
            assert env.get_state() == (1, 1, 3)
            env.hand.act(Action.CALL)
            assert env.get_state() is None
        elif number == 3:
            assert set(env.legal_actions()) == set(ACTIONS)
            env.hand = RiverRound(1, (2, 2), deal)
            env.hand.act(Action.BET_ONE)
            assert set(env.legal_actions()) == {Action.FOLD, Action.CALL}
            env.hand.act(Action.FOLD)
            assert env.legal_actions() == ()
        else:
            assert env.get_reward() == 0
            env.hand.act(Action.CALL)
            assert env.get_reward() == 2
            env.hand = RiverRound(1, START_STACKS, deal)
            env.hand.act(Action.BET_ONE)
            env.hand.act(Action.FOLD)
            assert env.get_reward() == -1
    elif number == 5:
        state, info = env.reset(deal)
        assert state == (1, 1, 3) and not info["done"] and info["reward"] == 0
        env.opponent = _FixedOpponent(Action.FOLD)
        state, info = env.reset(deal)
        assert state is None and info["done"] and info["reward"] == 1
        env.opponent = _FixedOpponent(Action.BET_TWO)
        state, info = env.reset(deal)
        assert state == (1, 2, 4) and not info["done"]
    elif number in (6, 7):
        # 同じ固定配札で全行動を確認。相手のレイズ応答の両分岐も確認する。
        cases = (
            (Action.FOLD, Action.CALL, -1),
            (Action.CALL, Action.CALL, 2),
            (Action.RAISE, Action.FOLD, 2),
            (Action.RAISE, Action.CALL, 3),
        )
        for action, response, expected in cases:
            env.opponent = _FixedOpponent(Action.BET_ONE, response)
            env.reset(deal)
            if number == 6:
                # 課題7未実装でも、状態遷移そのものをテスト可能。
                try:
                    env.step(action)
                except NotImplementedError as exc:
                    if "課題7" not in str(exc):
                        raise
                assert env.hand.phase is Phase.COMPLETE
                assert env.get_reward() == expected
            else:
                next_state, reward, done, info = env.step(action)
                assert next_state is None and done is True
                assert reward == expected and info["reward"] == expected
                assert info["legal_actions"] == ()
            assert sum(env.hand.stacks) + env.hand.pot == sum(START_STACKS)
        if number == 7:
            tie_deal = Deal(
                board=tuple(Card(rank, "S") for rank in (10, 11, 12, 13, 14)),
                human=(Card(2, "H"), Card(3, "D")),
                cpu=(Card(4, "H"), Card(5, "D")),
            )
            env.reset(tie_deal)
            assert env.step(Action.CALL)[1] == 0
    else:
        raise ValueError("課題番号は1〜7を指定してください")
    print(f"課題{number}: OK")


def _smoke_test() -> None:
    """全課題完了後、実際のOpponentBotを使って100ハンドを試す。"""
    env = PokerEnv(seed=42)
    rng = Random(42)
    for _ in range(100):
        state, info = env.reset()
        if state is None:
            assert info["done"] and info["reward"] == 1
        else:
            action = rng.choice(env.legal_actions())
            next_state, reward, done, info = env.step(action)
            assert next_state is None and done and isinstance(reward, int)
        assert sum(env.hand.stacks) + env.hand.pot == sum(START_STACKS)
    print("実際のOpponentBotとのランダム対戦100回: OK")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        _test(int(sys.argv[1]))
    else:
        for i in range(1, 8):
            _test(i)
        _smoke_test()
