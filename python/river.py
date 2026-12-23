"""Streamlit に依存しないリバー対戦のルールと対戦履歴。"""

import csv
from dataclasses import dataclass
from enum import Enum
from io import StringIO
from random import Random
from typing import TextIO

from python.poker import HAND_NAMES, Card, best_hand, new_deck


class Phase(Enum):
    OPENING = "opening"
    CPU_DECISION = "cpu_decision"
    FACING_RAISE = "facing_raise"
    COMPLETE = "complete"


class Action(str, Enum):
    FOLD = "fold"
    BET_ONE = "bet_1"
    BET_TWO = "bet_2"
    CALL = "call"
    RAISE = "raise"


class Outcome(str, Enum):
    HUMAN = "human_win"
    CPU = "cpu_win"
    TIE = "tie"


BET_AMOUNTS = {Action.BET_ONE: 1, Action.BET_TWO: 2}
ANTE = 1
MIN_START_STACK = ANTE + min(BET_AMOUNTS.values())
START_STACKS = (20, 20)
HUMAN, CPU = 0, 1


@dataclass(frozen=True)
class Deal:
    board: tuple[Card, ...]
    human: tuple[Card, ...]
    cpu: tuple[Card, ...]

    def __post_init__(self) -> None:
        cards = self.board + self.human + self.cpu
        if (
            (len(self.board), len(self.human), len(self.cpu)) != (5, 2, 2)
            or len(set(cards)) != 9
            or any(
                card.rank not in range(2, 15) or card.suit not in ("S", "H", "D", "C")
                for card in cards
            )
        ):
            raise ValueError("有効な共有札5枚と、両者の手札各2枚が必要です")

    @classmethod
    def shuffled(cls, rng: Random) -> "Deal":
        deck = new_deck()
        rng.shuffle(deck)
        return cls(tuple(deck[:5]), tuple(deck[5:7]), tuple(deck[7:9]))


@dataclass(frozen=True)
class CpuDecision:
    hole: tuple[Card, ...]
    board: tuple[Card, ...]
    human_bet: int
    pot: int
    human_chips: int
    cpu_chips: int
    legal_actions: tuple[Action, ...]


@dataclass(frozen=True)
class RoundResult:
    number: int
    board: tuple[Card, ...]
    cpu_cards: tuple[Card, ...]
    cpu_score: tuple[int, ...]
    human_score: tuple[int, ...] | None
    human_bet: int
    cpu_action: Action | None
    human_response: Action | None
    outcome: Outcome
    human_delta: int
    cpu_delta: int
    final_pot: int


class RiverRound:
    # ==========================================================
    # RiverRound クラス概要
    # ==========================================================
    # リバー限定ポーカーの1ラウンドの進行を管理するクラス。
    # プレイヤーの行動、状態遷移、勝敗判定、チップの精算を行う。
    #
    # 【フィールド】
    # number          : ラウンド番号
    # starting_stacks : 両者のゲーム開始時のチップ数
    # deal            : 両者の手札と共有カードの情報
    # _stacks         : 両者の現在の所持チップ数
    # pot             : ポットに蓄積されたチップ数
    # phase           : 現在のゲーム進行状態
    # human_bet       : 人間の最初のベット額
    # cpu_action      : CPUが選択した行動
    # human_response  : CPUのレイズに対する人間の応答
    # result          : ラウンドの勝敗・チップ増減などの結果
    #
    # 【メソッド】
    # __init__()      : ラウンドの初期化とアンティの徴収
    # stacks          : 両者の現在の所持チップ数を取得
    # legal_actions() : 現在選択可能な行動の一覧を取得
    # cpu_decision()   : CPUの行動決定に必要な情報を取得
    # act()           : 行動の実行とゲーム状態の更新
    # _pay()          : プレイヤーのチップをポットに移動
    # _settle()       : 勝敗判定・チップの精算・結果の保存
    #
    # 【ゲームの進行状態（Phase）】
    # OPENING      : 人間が最初の行動を選択する状態
    # CPU_DECISION : CPUが行動を選択する状態
    # FACING_RAISE : 人間がCPUのレイズに応答する状態
    # COMPLETE     : ラウンドが終了した状態
    def __init__(self, number: int, starting_stacks: tuple[int, int], deal: Deal):
        if len(starting_stacks) != 2 or any(
            type(stack) is not int or stack < MIN_START_STACK
            for stack in starting_stacks
        ):
            raise ValueError("ラウンド開始には双方に2チップ以上の整数残高が必要です")
        self.number = number
        self.starting_stacks = starting_stacks
        self.deal = deal
        self._stacks = [stack - ANTE for stack in starting_stacks]
        self.pot = 2 * ANTE
        self.phase = Phase.OPENING
        self.human_bet = 0
        self.cpu_action: Action | None = None
        self.human_response: Action | None = None
        self.result: RoundResult | None = None

    @property
    def stacks(self) -> tuple[int, int]:
        return self._stacks[HUMAN], self._stacks[CPU]

    def legal_actions(self) -> tuple[Action, ...]:
        human, cpu = self.stacks
        if self.phase is Phase.OPENING:
            bets = tuple(
                action
                for action, amount in BET_AMOUNTS.items()
                if min(human, cpu) >= amount
            )
            return (Action.FOLD, *bets)
        if self.phase is Phase.CPU_DECISION:
            if cpu >= 2 * self.human_bet and human >= self.human_bet:
                return Action.FOLD, Action.CALL, Action.RAISE
            return Action.FOLD, Action.CALL
        if self.phase is Phase.FACING_RAISE:
            return Action.FOLD, Action.CALL
        return ()

    def cpu_decision(self) -> CpuDecision:
        if self.phase is not Phase.CPU_DECISION:
            raise ValueError("CPUの手番ではありません")
        return CpuDecision(
            self.deal.cpu,
            self.deal.board,
            self.human_bet,
            self.pot,
            *self.stacks,
            self.legal_actions(),
        )

    def act(self, action: Action) -> None:
        if not isinstance(action, Action) or action not in self.legal_actions():
            raise ValueError("この局面では選べない操作です")
        if self.phase is Phase.OPENING:
            if action is Action.FOLD:
                self._settle(Outcome.CPU)
            else:
                self.human_bet = BET_AMOUNTS[action]
                self._pay(HUMAN, self.human_bet)
                self.phase = Phase.CPU_DECISION
        elif self.phase is Phase.CPU_DECISION:
            self.cpu_action = action
            if action is Action.FOLD:
                self._settle(Outcome.HUMAN)
            elif action is Action.CALL:
                self._pay(CPU, self.human_bet)
                self._settle()
            else:
                self._pay(CPU, 2 * self.human_bet)
                self.phase = Phase.FACING_RAISE
        else:
            self.human_response = action
            if action is Action.FOLD:
                self._settle(Outcome.CPU)
            else:
                self._pay(HUMAN, self.human_bet)
                self._settle()

    def _pay(self, player: int, amount: int) -> None:
        self._stacks[player] -= amount
        self.pot += amount

    def _settle(self, outcome: Outcome | None = None) -> None:
        cpu_score = best_hand([*self.deal.board, *self.deal.cpu])
        human_score = None
        if outcome is None:
            human_score = best_hand([*self.deal.board, *self.deal.human])
            if human_score > cpu_score:
                outcome = Outcome.HUMAN
            elif cpu_score > human_score:
                outcome = Outcome.CPU
            else:
                outcome = Outcome.TIE

        final_pot = self.pot
        if outcome is Outcome.TIE:
            share = final_pot // 2
            self._stacks[HUMAN] += share
            self._stacks[CPU] += share
        else:
            winner = HUMAN if outcome is Outcome.HUMAN else CPU
            self._stacks[winner] += final_pot
        self.pot = 0
        self.phase = Phase.COMPLETE
        self.result = RoundResult(
            self.number,
            self.deal.board,
            self.deal.cpu,
            cpu_score,
            human_score,
            self.human_bet,
            self.cpu_action,
            self.human_response,
            outcome,
            self._stacks[HUMAN] - self.starting_stacks[HUMAN],
            self._stacks[CPU] - self.starting_stacks[CPU],
            final_pot,
        )


class Match:
    def __init__(self, rng: Random | None = None):
        self._rng = rng if rng is not None else Random()
        self._results: list[RoundResult] = []
        self.round = RiverRound(1, START_STACKS, Deal.shuffled(self._rng))

    @property
    def results(self) -> tuple[RoundResult, ...]:
        return tuple(self._results)

    @property
    def can_continue(self) -> bool:
        return (
            self.round.phase is Phase.COMPLETE
            and min(self.round.stacks) >= MIN_START_STACK
        )

    def act(self, action: Action) -> None:
        self.round.act(action)
        if self.round.result is not None:
            self._results.append(self.round.result)

    def next_round(self) -> None:
        if not self.can_continue:
            raise ValueError("次のラウンドを開始できません")
        self.round = RiverRound(
            self.round.number + 1, self.round.stacks, Deal.shuffled(self._rng)
        )

    def write_csv(self, output: TextIO) -> None:
        writer = csv.writer(output)
        writer.writerow(
            (
                "round_number",
                "board",
                "cpu_cards",
                "cpu_hand",
                "human_bet",
                "cpu_action",
                "human_after_raise",
                "outcome",
                "cpu_chip_delta",
            )
        )
        for result in self._results:
            writer.writerow(
                (
                    result.number,
                    " ".join(map(str, result.board)),
                    " ".join(map(str, result.cpu_cards)),
                    HAND_NAMES[result.cpu_score[0]],
                    result.human_bet,
                    result.cpu_action.value if result.cpu_action else "",
                    result.human_response.value if result.human_response else "",
                    result.outcome.value,
                    result.cpu_delta,
                )
            )

    def csv_text(self) -> str:
        output = StringIO(newline="")
        self.write_csv(output)
        return output.getvalue()
