"""リバー対戦用のランダムCPUと学習済みCPU。"""

from hashlib import sha256
import json
from pathlib import Path
from random import Random

from poker import best_hand, new_deck
from river import Action, CpuDecision


POLICY_PATH = Path(__file__).with_name("policy.json")
EQUITY_SAMPLES = 50
STRENGTH_LEVELS = 5
Context = tuple[int, int, bool]


def decision_context(decision: CpuDecision) -> Context:
    """見えているカードだけで、手の強さとベット条件を離散化する。"""
    hole = sorted(map(str, decision.hole))
    board = sorted(map(str, decision.board))
    seed = sha256(" ".join(hole + board).encode("ascii")).digest()
    rng = Random(seed)
    visible = set(decision.hole + decision.board)
    unseen = [card for card in new_deck() if card not in visible]
    cpu_score = best_hand([*decision.board, *decision.hole])

    # 勝ちを2点、引き分けを1点とし、区切りを整数演算で求める。
    points = 0
    for _ in range(EQUITY_SAMPLES):
        opponent_score = best_hand([*decision.board, *rng.sample(unseen, 2)])
        points += 2 * (cpu_score > opponent_score) + (cpu_score == opponent_score)

    level = min(STRENGTH_LEVELS - 1, points * STRENGTH_LEVELS // (2 * EQUITY_SAMPLES))
    return level, decision.human_bet, Action.RAISE in decision.legal_actions


def context_key(context: Context) -> str:
    level, bet, can_raise = context
    return f"{level}:{bet}:{int(can_raise)}"


class RandomCpu:
    def __init__(self, rng: Random | None = None):
        self._rng = rng if rng is not None else Random()

    def choose(self, decision: CpuDecision) -> Action:
        return self._rng.choice(decision.legal_actions)


class LearnedCpu:
    def __init__(self, policy_path: Path = POLICY_PATH, rng: Random | None = None):
        policy = json.loads(Path(policy_path).read_text(encoding="utf-8"))
        self._contexts = policy["contexts"]
        self._fallback = RandomCpu(rng)

    def choose(self, decision: CpuDecision) -> Action:
        level, bet, can_raise = decision_context(decision)
        values = self._contexts.get(context_key((level, bet, can_raise)), {})
        if not can_raise:
            # 残高が少ない場合も、フォールドとコールの損益条件は同じ。
            raised_context = self._contexts.get(context_key((level, bet, True)), {})
            values = {**raised_context, **values}

        observed = [action for action in decision.legal_actions if action.value in values]
        if not observed:
            return self._fallback.choose(decision)
        return max(observed, key=lambda action: values[action.value]["mean_reward"])
