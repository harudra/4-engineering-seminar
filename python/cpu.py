"""リバー対戦用のCPU。モデルの指定はこのファイルで行う。"""

from pathlib import Path
from random import Random

from python.human.agent import QLearningAgent
from python.poker import best_hand
from python.river import Action, CpuDecision

# 使用するCPUを指定する ("q_learning" または "random")。
CPU_MODE = "q_learning"

# 学習済みQテーブルの保存先。実行ディレクトリには依存しない。
MODEL_PATH = Path(__file__).resolve().parent / "human" / "models" / "q_table.npy"


class RandomCpu:
    label = "ランダムCPU"

    def __init__(self, rng: Random | None = None):
        self._rng = rng if rng is not None else Random()

    def choose(self, decision: CpuDecision) -> Action:
        return self._rng.choice(decision.legal_actions)


class QLearningCpu:
    label = "Q学習AI（学習済み）"

    def __init__(self, model_path: Path | None = None):
        self.agent = QLearningAgent()
        self.agent.load(MODEL_PATH if model_path is None else model_path)

    def choose(self, decision: CpuDecision) -> Action:
        # CPUが観測できるカードだけを使用する。
        hand_rank = best_hand([*decision.board, *decision.hole])[0]
        state = (hand_rank, decision.human_bet, decision.pot)

        # 評価モードのため探索も学習も行わない。
        return self.agent.select_action(
            state, decision.legal_actions, training=False
        )


def create_cpu() -> RandomCpu | QLearningCpu:
    """CPU_MODEに従い、新しい対戦相手を作る。"""
    if CPU_MODE == "q_learning":
        return QLearningCpu()
    if CPU_MODE == "random":
        return RandomCpu()
    raise ValueError(f"未対応のCPU_MODE: {CPU_MODE}")
