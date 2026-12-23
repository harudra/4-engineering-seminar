"""2人用リミット・テキサスホールデムの進行と役判定。"""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations
from random import Random


@dataclass(frozen=True)
class Card:
    rank: int
    suit: str

    def __str__(self) -> str:
        return f"{'23456789TJQKA'[self.rank - 2]}{self.suit}"


def new_deck() -> list[Card]:
    return [Card(rank, suit) for suit in "SHDC" for rank in range(2, 15)]


HAND_NAMES = (
    "ハイカード",
    "ワンペア",
    "ツーペア",
    "スリーカード",
    "ストレート",
    "フラッシュ",
    "フルハウス",
    "フォーカード",
    "ストレートフラッシュ",
)


def _score_five(cards: tuple[Card, ...]) -> tuple[int, ...]:
    ranks = sorted((card.rank for card in cards), reverse=True)
    flush = len({card.suit for card in cards}) == 1
    straight = 0
    if ranks == [14, 5, 4, 3, 2]:
        straight = 5
    elif len(set(ranks)) == 5 and ranks[0] - ranks[-1] == 4:
        straight = ranks[0]

    groups = sorted(
        ((count, rank) for rank, count in Counter(ranks).items()), reverse=True
    )
    counts, ordered_ranks = zip(*groups)
    if straight and flush:
        return (8, straight)
    if counts == (4, 1):
        return (7, *ordered_ranks)
    if counts == (3, 2):
        return (6, *ordered_ranks)
    if flush:
        return (5, *ranks)
    if straight:
        return (4, straight)
    category = {(3, 1, 1): 3, (2, 2, 1): 2, (2, 1, 1, 1): 1}.get(counts, 0)
    return (category, *ordered_ranks)


def best_hand(cards: list[Card]) -> tuple[int, ...]:
    """役とタイブレークを辞書順で比較できるスコアにする。"""
    if not 5 <= len(cards) <= 7 or len(set(cards)) != len(cards):
        raise ValueError("重複のない5〜7枚のカードが必要です")
    return max(_score_five(group) for group in combinations(cards, 5))


STREETS = ("プリフロップ", "フロップ", "ターン", "リバー")


class HoldemHand:
    """1ハンドを管理する。座席は0と1で、ボタンがSBを兼ねる。"""

    def __init__(
        self,
        dealer: int = 0,
        stacks: tuple[int, int] = (100, 100),
        rng: Random | None = None,
    ):
        if (
            dealer not in (0, 1)
            or len(stacks) != 2
            or any(type(stack) is not int or stack < 1 for stack in stacks)
        ):
            raise ValueError("有効なボタン位置と、正の整数のスタックが2つ必要です")

        self.dealer = dealer
        self.stacks = list(stacks)
        self.board: list[Card] = []
        self.hole: tuple[list[Card], list[Card]] = ([], [])
        self.street = 0
        self.street_bets = [0, 0]
        self.contributions = [0, 0]
        self.winners: tuple[int, ...] = ()
        self.payouts = [0, 0]
        self.scores: dict[int, tuple[int, ...]] = {}
        self.actor: int | None = dealer

        self._deck = new_deck()
        (rng if rng is not None else Random()).shuffle(self._deck)
        for _ in range(2):
            for seat in (1 - dealer, dealer):
                self.hole[seat].append(self._deck.pop())

        self._pay(dealer, min(1, self.stacks[dealer]))
        self._pay(1 - dealer, min(2, self.stacks[1 - dealer]))
        self._pending = {0, 1}
        self._aggressions = 1
        self._advance(dealer)

    @property
    def pot(self) -> int:
        return 0 if self.winners else sum(self.contributions)

    def legal_actions(self) -> dict[str, int]:
        """次の手番で選べる操作と、その操作で追加するチップ数。"""
        if self.actor is None:
            return {}
        seat = self.actor
        due = max(self.street_bets) - self.street_bets[seat]
        actions = (
            {"fold": 0, "call": min(due, self.stacks[seat])} if due else {"check": 0}
        )

        increment = 2 if self.street < 2 else 4
        target = max(self.street_bets) + increment
        cost = target - self.street_bets[seat]
        opponent_cap = self.street_bets[1 - seat] + self.stacks[1 - seat]
        if (
            self._aggressions < 4
            and cost <= self.stacks[seat]
            and target <= opponent_cap
        ):
            actions["raise" if max(self.street_bets) else "bet"] = cost
        return actions

    def act(self, seat: int, action: str) -> None:
        actions = self.legal_actions()
        if seat != self.actor or action not in actions:
            raise ValueError("手番または操作が無効です")

        opponent = 1 - seat
        if action == "fold":
            self._settle((opponent,))
            return

        self._pay(seat, actions[action])
        self._pending.remove(seat)
        if action in ("bet", "raise"):
            self._aggressions += 1
            self._pending = {opponent}

        self._advance(opponent)

    def _pay(self, seat: int, amount: int) -> None:
        self.stacks[seat] -= amount
        self.street_bets[seat] += amount
        self.contributions[seat] += amount

    def _advance(self, preferred: int) -> None:
        # 一方がオールインなら、もう一方に未払いがある場合だけ選択を残す。
        if 0 in self.stacks:
            self._pending = {
                seat
                for seat in self._pending
                if self.stacks[seat] and self.street_bets[seat] < max(self.street_bets)
            }

        if self._pending:
            self.actor = preferred if preferred in self._pending else 1 - preferred
            return

        if self.street == 3:
            for seat in range(2):
                self.scores[seat] = best_hand(self.hole[seat] + self.board)
            top = max(self.scores.values())
            self._settle(
                tuple(seat for seat, score in self.scores.items() if score == top)
            )
            return

        self.street += 1
        self._deck.pop()  # バーンカード
        self.board.extend(self._deck.pop() for _ in range(3 if self.street == 1 else 1))
        self.street_bets = [0, 0]
        self._aggressions = 0
        self._pending = {0, 1}
        self._advance(1 - self.dealer)

    def _settle(self, winners: tuple[int, ...]) -> None:
        matched = min(self.contributions)
        for seat in range(2):
            self.stacks[seat] += self.contributions[seat] - matched
        share = 2 * matched // len(winners)
        for seat in winners:
            self.payouts[seat] = share
            self.stacks[seat] += share
        self.winners = winners
        self.actor = None
        self._pending.clear()
