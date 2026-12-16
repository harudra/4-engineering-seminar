"""ランダム探索のチップ損益からCPUの方策を学習する。"""

import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random

from python.codex.cpu import POLICY_PATH, RandomCpu, context_key, decision_context
from python.codex.opponent import OpponentBot, finish_round
from python.river import Action, Deal, RiverRound, START_STACKS


def train(decisions: int, seed: int, output: Path) -> int:
    if decisions < 1:
        raise ValueError("判断数は1以上にしてください")

    deals = Random(seed)
    opponent = OpponentBot(Random(seed + 1))
    cpu = RandomCpu(Random(seed + 2))
    counts = Counter()
    rewards = Counter()
    rounds = 0
    collected = 0
    while collected < decisions:
        rounds += 1
        hand = RiverRound(rounds, START_STACKS, Deal.shuffled(deals))
        opening, response = opponent.plan(hand)
        hand.act(opening)
        if opening is Action.FOLD:
            continue

        decision = hand.cpu_decision()
        action = cpu.choose(decision)
        result = finish_round(hand, action, response)
        key = context_key(decision_context(decision)), action.value
        counts[key] += 1
        rewards[key] += result.cpu_delta
        collected += 1

    contexts = {}
    for (context, action), count in sorted(counts.items()):
        contexts.setdefault(context, {})[action] = {
            "mean_reward": rewards[context, action] / count,
            "count": count,
        }
    policy = {
        "training": {"seed": seed, "rounds": rounds, "decisions": decisions},
        "contexts": contexts,
    }
    output.write_text(json.dumps(policy, indent=2) + "\n", encoding="utf-8")
    return rounds


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--decisions", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=POLICY_PATH)
    args = parser.parse_args()
    if args.decisions < 1:
        parser.error("--decisions は1以上にしてください")
    rounds = train(args.decisions, args.seed, args.output)
    print(f"CPU判断 {args.decisions:,} 回 / 全 {rounds:,} ラウンド / seed={args.seed}")
    print(f"保存先 {args.output}")


if __name__ == "__main__":
    main()
