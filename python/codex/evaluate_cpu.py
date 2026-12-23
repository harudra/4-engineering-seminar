"""同じ未学習配札と相手の行動で、ランダムCPUと学習済みCPUを比較する。"""

import argparse
import json
from collections import Counter
from itertools import count
from pathlib import Path
from random import Random

from python.codex.cpu import POLICY_PATH, LearnedCpu, RandomCpu
from python.codex.opponent import OpponentBot, finish_round
from python.river import START_STACKS, Action, Deal, Phase, RiverRound


def deal_key(deal: Deal) -> tuple[frozenset, frozenset, frozenset]:
    """場札・手札それぞれの並び順を無視して配札を比較する。"""
    return frozenset(deal.board), frozenset(deal.human), frozenset(deal.cpu)


def evaluate(rounds: int, seed: int, policy_path: Path) -> None:
    metadata = json.loads(policy_path.read_text(encoding="utf-8"))["training"]
    if seed == metadata["seed"]:
        raise ValueError("評価には学習と異なるシードを指定してください")

    train_deals = Random(metadata["seed"])
    used_deals = {
        deal_key(Deal.shuffled(train_deals)) for _ in range(metadata["rounds"])
    }
    deals = Random(seed)
    opponent = OpponentBot(Random(seed + 1))
    cpus = RandomCpu(Random(seed + 2)), LearnedCpu(policy_path, Random(seed + 3))
    totals = [0, 0]
    decision_totals = [0, 0]
    action_counts = [Counter(), Counter()]
    decisions = 0
    skipped = 0
    for number in range(1, rounds + 1):
        for attempt in count():
            deal = Deal.shuffled(deals)
            key = deal_key(deal)
            if key not in used_deals:
                used_deals.add(key)
                skipped += attempt
                break

        hands = [RiverRound(number, START_STACKS, deal) for _ in cpus]
        opening, response = opponent.plan(hands[0])
        decisions += opening is not Action.FOLD
        for index, (hand, cpu) in enumerate(zip(hands, cpus)):
            hand.act(opening)
            action = (
                cpu.choose(hand.cpu_decision())
                if hand.phase is Phase.CPU_DECISION
                else None
            )
            result = finish_round(hand, action, response)
            totals[index] += result.cpu_delta
            if action is not None:
                decision_totals[index] += result.cpu_delta
                action_counts[index][action] += 1

    print(f"評価 {rounds:,} ラウンド / CPU判断 {decisions:,} 回 / seed={seed}")
    print(f"重複配札の除外 {skipped:,} 件")
    for index, label in enumerate(("ランダムCPU", "学習済みCPU")):
        per_decision = (
            f"{decision_totals[index] / decisions:+.4f}" if decisions else "—"
        )
        actions = ", ".join(
            f"{action.value}={action_counts[index][action]:,}"
            for action in (Action.FOLD, Action.CALL, Action.RAISE)
        )
        print(
            f"{label}  全ラウンド平均 {totals[index] / rounds:+.4f}"
            f"  CPU判断時平均 {per_decision}  {actions}"
        )
    print(
        f"学習済み − ランダム  全ラウンド平均 {(totals[1] - totals[0]) / rounds:+.4f}"
    )
    if decisions:
        print(
            f"学習済み − ランダム  CPU判断時平均 "
            f"{(decision_totals[1] - decision_totals[0]) / decisions:+.4f}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rounds", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=1729)
    parser.add_argument("--policy", type=Path, default=POLICY_PATH)
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error("--rounds は1以上にしてください")
    try:
        evaluate(args.rounds, args.seed, args.policy)
    except ValueError as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
