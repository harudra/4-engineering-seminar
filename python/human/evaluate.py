
"""演習：学習済みAIとランダムAIを同じ対戦条件で比較する。"""

import random
from collections.abc import Callable
from pathlib import Path
from typing import Never

import numpy as np

from python.human.agent import QLearningAgent
from python.human.environment import PokerEnv, State
from python.river import Action, Deal

EPISODES = 10_000
SEED = 2027  # 学習時の42とは異なる乱数シード
MODEL_PATH = Path("python/human/models/q_table.npy")
OUTPUT_PATH = Path("python/human/models/evaluation.csv")

Policy = Callable[[State, tuple[Action, ...]], Action]


def _todo(number: int) -> Never:
    raise NotImplementedError(f"課題{number}の # WRITE ME を実装してください")


# 【課題1】ランダムAI
def random_action(
    legal_actions: tuple[Action, ...],
    rng: np.random.Generator
) -> Action:
    """合法手の中から等確率で1つ選ぶ。"""
    if not legal_actions:
        raise ValueError("選択可能な行動がありません")

    # ヒント：rng.integers()で行動のインデックスを抽選する。
    index = rng.integers(0, len(legal_actions))  # WRITE ME

    return legal_actions[int(index)]


# 【課題2】1ハンドの評価
def play_episode(
    env: PokerEnv,
    deal: Deal,
    policy: Policy,
    opponent_seed: int
) -> tuple[float, bool]:
    """
    指定配札で対戦し、
    (報酬, CPUが行動したか)を返す。
    学習は行わない。
    """

    # OpponentBotが使用する乱数の条件をそろえる。
    random.seed(opponent_seed)

    state, info = env.reset(deal)  # WRITE ME: 指定されたdealでreset

    if info["done"]:
        return float(info["reward"]), False

    if state is None:
        raise RuntimeError("CPUの意思決定状態がありません")

    action = policy(state, info["legal_actions"])  # WRITE ME: policyで行動選択

    next_state, reward, done, info = env.step(action)  # WRITE ME: 行動を実行

    if not done or next_state is not None:
        raise RuntimeError(
            "リバー限定ではCPUの行動後に終了する"
        )

    return float(reward), True


# 【課題3】学習済みAIとランダムAIを比較
def evaluate(
    agent: QLearningAgent,
    episodes: int,
    seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    同一配札・相手の乱数で比較し、
    両AIの報酬とCPUの行動有無を返す。
    """

    if episodes <= 0:
        raise ValueError("episodesは正の整数にしてください")

    deal_rng = random.Random(seed)
    opponent_rng = random.Random(seed + 1)
    baseline_rng = np.random.default_rng(seed + 2)

    env = PokerEnv()

    # 両AIの報酬を記録する配列
    learned_rewards = np.zeros(episodes, dtype=float)
    random_rewards = np.zeros(episodes, dtype=float)
    acted = np.zeros(episodes, dtype=bool)

    def learned_policy(state, legal_actions):
        # ヒント：training=Falseならε探索を行わない。
        return agent.select_action(state, legal_actions, training=False)  # WRITE ME: 学習済みAIの行動選択

    def random_policy(state, legal_actions):
        return random_action(legal_actions, baseline_rng)

    original_random_state = random.getstate()

    try:
        for i in range(episodes):

            # 両AIで共通の配札を生成
            deal = Deal.shuffled(deal_rng)

            # 相手ボットに共通の乱数シードを設定
            opponent_seed = opponent_rng.getrandbits(64)

            learned_rewards[i], learned_acted = play_episode(env, deal, learned_policy, opponent_seed)

            random_rewards[i], random_acted = play_episode(env, deal, random_policy, opponent_seed)

            if learned_acted != random_acted:
                raise RuntimeError(
                    "相手の先行行動が一致していません"
                )

            acted[i] = learned_acted

    finally:
        random.setstate(original_random_state)

    return learned_rewards, random_rewards, acted


# 【課題4】評価指標の計算
def summarize(
    rewards: np.ndarray,
    acted: np.ndarray
) -> dict:
    """
    全ハンドの平均・累積報酬、勝率、
    CPUが行動した場合の平均報酬を計算する。
    """

    if (
        rewards.ndim != 1
        or rewards.size == 0
        or rewards.shape != acted.shape
    ):
        raise ValueError(
            "同じ長さの空でない1次元配列が必要です"
        )

    mean_reward = np.mean(rewards)  # WRITE ME: 平均報酬

    total_reward = np.sum(rewards)  # WRITE ME: 累積報酬

    win_rate = np.mean(rewards > 0)  # WRITE ME: 報酬が正のハンドの割合

    decision_mean = np.mean(rewards[acted]) if np.any(acted) else None  # WRITE ME: CPU行動時の平均報酬

    return {
        "mean_reward": float(mean_reward),
        "total_reward": float(total_reward),
        "win_rate": float(win_rate),
        "decision_mean": (
            None
            if decision_mean is None
            else float(decision_mean)
        ),
    }


# メイン処理
def main() -> None:

    agent = QLearningAgent(seed=SEED + 3)

    # 【課題5】モデルの読み込み
    agent.load(MODEL_PATH)  # WRITE ME: MODEL_PATHからQテーブルを読み込む

    before = agent.q_table.copy()

    # 評価の実行
    learned, baseline, acted = evaluate(
        agent,
        EPISODES,
        SEED
    )

    # 評価中にQテーブルが変更されていないことを確認
    np.testing.assert_array_equal(
        agent.q_table,
        before
    )

    # 両AIの評価結果を表示
    for name, rewards in (
        ("学習済みAI", learned),
        ("ランダムAI", baseline)
    ):

        result = summarize(rewards, acted)

        print(f"\n--- {name} ---")
        print(f"平均報酬: {result['mean_reward']:+.4f} チップ/ハンド")
        print(f"累積報酬: {result['total_reward']:+.0f} チップ")
        print(f"勝率: {result['win_rate']:.2%}")

        value = result["decision_mean"]
        if value is not None:
            print(f"CPU行動時の平均報酬: {value:+.4f}")

    # 同一配札の報酬差を計算
    diff = learned - baseline

    improvement = np.mean(learned - baseline)  # WRITE ME: 平均報酬の改善量

    print(f"\nCPU行動回数: {np.count_nonzero(acted)}/{EPISODES}")
    print(f"平均報酬の改善量: {improvement:+.4f} チップ/ハンド")

    # 評価結果の保存
    OUTPUT_PATH.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    np.savetxt(
        OUTPUT_PATH,
        np.column_stack((
            np.arange(1, EPISODES + 1),
            learned,
            baseline,
            acted,
            diff
        )),
        delimiter=",",
        header="episode,learned_reward,random_reward,acted,difference",
        comments="",
        fmt=["%d", "%.6f", "%.6f", "%d", "%.6f"],
    )


if __name__ == "__main__":
    main()
