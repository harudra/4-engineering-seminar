"""演習：リバー限定ポーカーの強化学習環境（MDP）

目的：状態 S・行動 A・状態遷移 P・報酬 R を実装する。
      ゲームルールは既存の RiverRound、対戦相手は OpponentBot を利用する。

進め方：課題1〜7の # WRITE ME を埋める（_todo(...) を自分のコードで置換）。
        末尾のテストで段階的に動作確認する。テストは変更しないこと。

配置：python/human/environment.py（opponent.py と同じディレクトリ）
実行：プロジェクトルート（python/ の親）で
    python -m python.human.environment 1   # 課題1の確認
    python -m python.human.environment     # 全課題の確認

学習上の簡略化：1エピソード = 1ハンド、双方20チップから開始。
CPUの観測可能な情報のみを状態とする（厳密には部分観測の問題）。
チップはゲーム内の仮想的な数値であり、実際の金銭は使わない。
"""

from random import Random
import sys
from typing import Never

from python.poker import Card, best_hand
from python.river import Action, CPU, Deal, Phase, RiverRound, START_STACKS
from python.human.opponent import OpponentBot

# 学習側で扱う行動は RiverRound で定義済みの Action をそのまま使う。
ACTIONS = (Action.FOLD, Action.CALL, Action.RAISE)
State = tuple[int, int, int]  # (CPUの役カテゴリ, 相手のベット額, ポット額)


def _todo(number: int) -> Never:
    raise NotImplementedError(f"課題{number}の # WRITE ME を実装してください")


class PokerEnv:
    def __init__(self, opponent=None, seed: int | None = None):
        self.opponent = opponent if opponent is not None else OpponentBot()
        self.rng = Random(seed)  # 配札用乱数（相手ボットの乱数とは別）
        self.hand: RiverRound | None = None

    def _require_hand(self) -> RiverRound:
        if self.hand is None:
            raise RuntimeError("先に reset() を実行してください")
        return self.hand

    # ==============================================================
    # 【課題1】初期状態 s0 の生成
    # ==============================================================
    def _new_hand(self, deal: Deal | None = None) -> RiverRound:
        """新しいラウンドを作成し、返す。

        deal: テスト用に指定された配札。None の場合はランダムに配る。
        :return: RiverRound（まだ相手が行動していない状態）
        ヒント：Deal.shuffled(rng)、RiverRound(number, starting_stacks, deal)
        アンティは RiverRound のコンストラクタで自動徴収される。
        """
        if deal is None:
            deal = Deal.shuffled(self.rng)  # WRITE ME: 配札の生成
        hand = RiverRound(
            1, START_STACKS, deal
        )  # WRITE ME: ラウンド番号1、START_STACKS を使う
        return hand

    # ==============================================================
    # 【課題2】状態 S の定義
    # ==============================================================
    def get_state(self) -> State | None:
        """CPUの観測をタプルで返す。終端状態なら None。

        :return: (役カテゴリ 0〜8, 相手ベット額, ポット額) または None
        ヒント：best_hand(カードのリスト) の戻り値の先頭が役カテゴリ。
        hand.deal.board と hand.deal.cpu を使う。相手の手札は禁止。
        """
        hand = self._require_hand()
        if hand.phase is Phase.COMPLETE:
            return None
        if hand.phase is not Phase.CPU_DECISION:
            raise RuntimeError("CPUの手番ではありません")

        cpu_rank = best_hand([*hand.deal.board, *hand.deal.cpu])[
            0
        ]  # WRITE ME: CPUの役カテゴリを求める
        state = (cpu_rank, hand.human_bet, hand.pot)  # WRITE ME: 3要素のタプルを作る
        return state

    # ==============================================================
    # 【課題3】行動空間 A(s) の定義
    # ==============================================================
    def legal_actions(self) -> tuple[Action, ...]:
        """CPUが現在選択できる行動を返す。終了時は空タプル。

        ヒント：RiverRound.legal_actions() はフェーズごとの合法手を返す。
        固定の ACTIONS をそのまま返すと、残高不足のレイズも許してしまう。
        """
        hand = self._require_hand()
        if hand.phase is not Phase.CPU_DECISION:
            return ()
        return hand.legal_actions()  # WRITE ME: 現在の合法手を取得

    # ==============================================================
    # 【課題4】報酬 R の定義
    # ==============================================================
    def get_reward(self) -> int:
        """終了時のCPUのチップ増減（開始時からの差）を報酬とする。

        未終了なら 0。アンティを含むラウンド全体の損益にする。
        ヒント：hand.stacks と hand.starting_stacks の CPU 番目を比較。
        例：開始20、終了23なら +3。
        """
        hand = self._require_hand()
        if hand.phase is not Phase.COMPLETE:
            return 0
        return hand.stacks[CPU] - hand.starting_stacks[CPU]  # WRITE ME: 報酬を計算

    # ==============================================================
    # 【課題5】reset：エピソードの開始（相手の先行行動）
    # ==============================================================
    def reset(self, deal: Deal | None = None) -> tuple[State | None, dict]:
        """配札、相手の行動、初期状態の取得を行う。

        :return: (state, info)
        info['done']: 相手が最初から Fold した場合は True。
        info['reward']: 初手FoldならCPUが獲得した報酬、それ以外は0。
        ヒント：OpponentBot.decide_action(hand, legal_actions) と
                 RiverRound.act(action) を組み合わせる。
        """
        self.hand = self._new_hand(deal)
        hand = self.hand

        opening_action = self.opponent.decide_action(
            hand, hand.legal_actions()
        )  # WRITE ME: 相手の先行行動を取得
        hand.act(opening_action)  # WRITE ME: 先行行動をゲームに反映

        return self.get_state(), self._info()

    # ==============================================================
    # 【課題6】状態遷移 P：step(action)
    # ==============================================================
    def step(self, action: Action) -> tuple[State | None, int, bool, dict]:
        """CPUの行動を実行し、必要なら相手のレイズ応答も処理する。

        :param action: CPUの選択した Action.FOLD / CALL / RAISE
        :return: (next_state, reward, done, info)
        Fold/Call は直ちに終了。Raise は相手が Fold/Call して終了する。
        ヒント：Phase.FACING_RAISE、OpponentBot.respond_to_action(hand)。
        """
        hand = self._require_hand()
        if hand.phase is not Phase.CPU_DECISION:
            raise RuntimeError("終了済み、またはCPUの手番ではありません")
        if not isinstance(action, Action) or action not in self.legal_actions():
            raise ValueError("CPUが選択できない行動です")

        hand.act(action)  # WRITE ME: CPUの行動をゲームに反映

        if hand.phase is Phase.FACING_RAISE:
            response = self.opponent.respond_to_action(
                hand
            )  # WRITE ME: 相手からレイズへの応答を取得
            hand.act(response)  # WRITE ME: 相手の応答をゲームに反映

        # このリバー限定モデルではCPUは1ハンドにつき1回だけ行動する。
        if hand.phase is not Phase.COMPLETE:
            raise RuntimeError("step後にゲームが終了していません")

        # 【課題7】学習エージェントへ遷移結果を返す
        next_state = self.get_state()  # WRITE ME: 遷移後の状態（終端なら None）
        reward = self.get_reward()  # WRITE ME: CPUの報酬
        done = hand.phase is Phase.COMPLETE  # WRITE ME: ゲーム終了フラグ（bool）
        return next_state, reward, done, self._info()

    def _info(self) -> dict:
        """学習・評価用の補助情報。相手の手札は返さない。"""
        hand = self._require_hand()
        return {
            "done": hand.phase is Phase.COMPLETE,
            "reward": self.get_reward(),
            "legal_actions": self.legal_actions(),
            "outcome": hand.result.outcome.value if hand.result else None,
        }


# ==============================================================
# 動作確認（ここから下は編集不要）
# ==============================================================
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
