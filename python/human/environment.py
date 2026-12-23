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

from python.human.opponent import OpponentBot
from python.poker import best_hand
from python.river import CPU, START_STACKS, Action, Deal, Phase, RiverRound

# 学習側で扱う行動は RiverRound で定義済みの Action をそのまま使う。
ACTIONS = (Action.FOLD, Action.CALL, Action.RAISE)
State = tuple[int, int, int]  # (CPUの役カテゴリ, 相手のベット額, ポット額)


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
