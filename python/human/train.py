"""
演習：ポーカーAIのQ学習を実行する。
"""

import csv
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from python.human.agent import QLearningAgent
from python.human.environment import PokerEnv


@dataclass
class TrainingResult:
    rewards: np.ndarray
    decisions: np.ndarray
    epsilons: np.ndarray


# ==============================================================
# 【課題1〜3】1エピソードの学習
# ==============================================================
def run_episode(env: PokerEnv, agent: QLearningAgent) -> tuple[float, bool]:
    """
    1ハンドを実行する。

    Returns:
        float: CPUのチップ損益
        bool: CPUが行動したかどうか
    """

    # 【課題1】初期状態を取得
    state, info = env.reset()  # WRITE ME: envの初期化

    if info["done"]:
        # 相手が最初にFoldした場合はQ値を更新しない
        return info["reward"], False  # WRITE ME: 初手Fold時の報酬

    if state is None:
        raise RuntimeError("CPUの意思決定状態がありません")

    # 【課題2】行動選択と状態遷移
    action = agent.select_action(
        state, info["legal_actions"]
    )  # WRITE ME: ε-greedy法による行動選択

    next_state, reward, done, next_info = env.step(action)  # WRITE ME: 行動の実行

    # リバー限定のためCPUの行動後は必ず終了する
    if not done or next_state is not None:
        raise RuntimeError("リバー限定モデルではCPUの行動後に終了する必要があります")

    # 【課題3】Q値の更新
    # ヒント：agent.update()を利用する
    agent.update(
        state, action, reward, next_state, done, next_info["legal_actions"]
    )  # WRITE ME: 今回の経験をQテーブルに反映

    return float(reward), True


# ==============================================================
# 【課題4】エピソードを繰り返して学習
# ==============================================================
def train(
    env: PokerEnv,
    agent: QLearningAgent,
    episodes: int,
    log_every: int = 1000,
) -> TrainingResult:
    """
    指定された回数の自動対戦によって強化学習を行う。

    Args:
        env: ポーカーの学習環境
        agent: Q学習エージェント
        episodes: 学習するエピソード数
        log_every: 途中経過を表示する間隔

    Returns:
        TrainingResult: 各ハンドの学習履歴
    """

    if episodes <= 0 or log_every < 0:
        raise ValueError("episodesは正の整数、log_everyは0以上にしてください")

    # 学習履歴の初期化
    rewards = np.zeros(episodes, dtype=float)
    decisions = np.zeros(episodes, dtype=bool)
    epsilons = np.zeros(episodes, dtype=float)

    for i in range(episodes):
        reward, acted = run_episode(env, agent)  # WRITE ME: 1エピソードの学習

        rewards[i] = reward  # WRITE ME: 報酬の記録
        decisions[i] = acted  # WRITE ME: CPUの行動有無

        # CPUが実際に行動した場合のみ探索率を減衰
        if acted:
            agent.decay_epsilon()  # WRITE ME: εの減衰

        epsilons[i] = agent.epsilon

        # 学習の途中経過を表示する
        if log_every and ((i + 1) % log_every == 0 or i + 1 == episodes):
            start = (i // log_every) * log_every

            summary = summarize(
                rewards[start : i + 1],
                decisions[start : i + 1],
            )

            print(
                f"episode {i + 1:>7}/{episodes} | "
                f"区間平均報酬 {summary['mean_reward']:+.4f} | "
                f"epsilon {agent.epsilon:.4f}"
            )

    return TrainingResult(rewards, decisions, epsilons)


# ==============================================================
# 【課題5】学習結果の集計
# ==============================================================
def summarize(rewards: np.ndarray, decisions: np.ndarray) -> dict:
    """
    学習履歴から平均報酬、合計報酬、
    CPUの行動回数などを計算する。
    """

    if rewards.ndim != 1 or rewards.size == 0 or rewards.shape != decisions.shape:
        raise ValueError("同じ長さの空でない1次元配列が必要です")

    mean_reward = np.mean(rewards)  # WRITE ME: 平均報酬
    total_reward = np.sum(rewards)  # WRITE ME: 合計報酬
    decision_count = np.sum(decisions)  # WRITE ME: CPUの行動回数

    if decision_count:
        # bool型配列を使ってCPUが行動したハンドを抽出する
        decision_mean = np.mean(rewards[decisions])  # WRITE ME: CPU行動時の平均報酬
    else:
        decision_mean = None

    return {
        "episodes": int(rewards.size),
        "mean_reward": float(mean_reward),
        "total_reward": float(total_reward),
        "decision_count": int(decision_count),
        "decision_mean_reward": (
            float(decision_mean) if decision_mean is not None else None
        ),
    }


# ==============================================================
# 【課題6】学習結果の保存
# ==============================================================
def save_results(
    agent: QLearningAgent,
    result: TrainingResult,
    output_dir: str | Path,
) -> None:
    """
    学習済みQテーブルと学習履歴を保存する。

    q_table.npy: 学習済みQテーブル
    history.csv: 各エピソードの学習履歴
    """

    output_dir = Path(output_dir)

    # 保存先ディレクトリの作成
    output_dir.mkdir(parents=True, exist_ok=True)

    # ヒント：agent.save()を利用する
    agent.save(output_dir / "q_table.npy")  # WRITE ME: q_table.npyの保存

    # ヒント：np.cumsum()は累積和を計算する
    cumulative = np.cumsum(result.rewards)  # WRITE ME: 累積報酬の計算

    with (output_dir / "history.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)

        writer.writerow(["episode", "reward", "acted", "epsilon", "cumulative_reward"])

        for i in range(result.rewards.size):
            writer.writerow(
                [
                    i + 1,
                    float(result.rewards[i]),
                    int(result.decisions[i]),
                    float(result.epsilons[i]),
                    float(cumulative[i]),
                ]
            )


# ==============================================================
# メイン処理
# ==============================================================
# ハイパーパラメータ
EPISODES = 100000
ALPHA = 0.1
GAMMA = 0.9
EPSILON = 1.0
EPSILON_DECAY = 0.9999
EPSILON_MIN = 0.05

# 学習設定
SEED = 42
LOG_EVERY = 1000
OUTPUT_DIR = Path("python/human/models")


def main() -> None:

    # 相手ボット用の乱数シードを設定
    random.seed(SEED)

    # MDP環境の生成
    env = PokerEnv(seed=SEED)

    # Q学習エージェントの生成
    agent = QLearningAgent(
        alpha=ALPHA,
        gamma=GAMMA,
        epsilon=EPSILON,
        epsilon_decay=EPSILON_DECAY,
        epsilon_min=EPSILON_MIN,
        seed=SEED,
    )

    # 強化学習の実行
    result = train(env, agent, EPISODES, LOG_EVERY)

    # 学習結果の集計
    summary = summarize(result.rewards, result.decisions)

    # 学習済みモデルと学習履歴の保存
    save_results(agent, result, OUTPUT_DIR)

    # 学習結果の表示
    print("\n--- 学習終了 ---")
    print(f"全ハンド数: {summary['episodes']}")
    print(f"CPU行動回数: {summary['decision_count']}")
    print(f"平均報酬: {summary['mean_reward']:+.4f} チップ/ハンド")
    print(f"累積報酬: {summary['total_reward']:+.0f} チップ")
    print(f"保存先: {OUTPUT_DIR}")
    print("注意：これは学習中の成績であり、未知の対戦での性能評価ではありません。")


if __name__ == "__main__":
    main()
