"""リバー対戦用のランダムCPU。"""

from random import Random

from python.river import Action, CpuDecision


class RandomCpu:
    def __init__(self, rng: Random | None = None):
        self._rng = rng if rng is not None else Random()

    def choose(self, decision: CpuDecision) -> Action:
        return self._rng.choice(decision.legal_actions)
