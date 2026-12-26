"""演習：NumPyを使ったQ学習エージェント

配置：python/human/agent.py
依存関係：python/ ディレクトリで uv add numpy
確認：プロジェクトルートで uv run --project python python -m python.human.test_agent [課題番号]

課題1〜7の _todo(...) # WRITE ME を自分のコードで置き換える。

Qテーブルの形状：(9, 2, 3)
    第0軸：役カテゴリ (0〜8)
    第1軸：相手ベット額 (1〜2) をインデックス (0〜1) に変換
    第2軸：CPUの行動 (Fold=0, Call=1, Raise=2)
観測状態は (役カテゴリ, ベット額, ポット額)。
固定アンティ・リバー限定のため、行動前のポットは2+ベット額。
ポット額はベット額から決まるので、このQテーブルには独立した軸を作らない。

Q(s,a) <- Q(s,a) + alpha * (target - Q(s,a))
target = reward                             (終端)
target = reward + gamma * max Q(next_s,a')   (非終端)
"""

from pathlib import Path
from typing import Never

import numpy as np

from python.human.environment import ACTIONS, State
from python.river import Action

Q_SHAPE = (9, 2, len(ACTIONS))
ACTION_TO_INDEX = {action: i for i, action in enumerate(ACTIONS)}


def _todo(number: int) -> Never:
    raise NotImplementedError(f"課題{number}の # WRITE ME を実装してください")


class QLearningAgent:
    # ==============================================================
    # QLearningAgent クラス概要
    # ==============================================================
    # 【フィールド】
    # q_table       : 形状(9,2,3)のNumPy配列、状態・行動ごとのQ値
    # alpha         : 学習率
    # gamma         : 割引率
    # epsilon       : ランダム探索の確率
    # epsilon_decay : 探索率の減衰係数
    # epsilon_min   : 探索率の下限
    # rng           : NumPyの乱数生成器
    # 【メソッド】
    # _state_index() : 観測を配列インデックスに変換
    # get_q_values() : 状態に対応するQ値の1次元配列を取得
    # _legal_indices(): 合法手を行動軸のインデックスに変換
    # greedy_action(): Q値が最大の合法手を選択
    # select_action(): ε-greedy法による行動選択
    # update()       : TDターゲットによるQ値の更新
    # decay_epsilon(): 探索率を減衰
    # save()/load()  : Qテーブルを.npy形式で保存・復元
    # ==============================================================

    def __init__(
        self,
        alpha: float = 0.1,
        gamma: float = 0.9,
        epsilon: float = 1.0,
        epsilon_decay: float = 0.995,
        epsilon_min: float = 0.05,
        seed: int | None = None,
    ):
        if not 0 < alpha <= 1 or not 0 <= gamma <= 1:
            raise ValueError("alphaは(0,1]、gammaは[0,1]で指定")
        if not 0 <= epsilon_min <= epsilon <= 1:
            raise ValueError("0 <= epsilon_min <= epsilon <= 1 が必要")
        if not 0 < epsilon_decay <= 1:
            raise ValueError("epsilon_decayは(0,1]で指定")

        self.alpha = alpha
        self.gamma = gamma
        self.epsilon = epsilon
        self.epsilon_decay = epsilon_decay
        self.epsilon_min = epsilon_min
        self.rng = np.random.default_rng(seed)

        # 【課題1】Qテーブルの初期化
        # ヒント：np.zeros()、Q_SHAPE、dtype=float
        self.q_table = np.zeros(
            Q_SHAPE, dtype=float
        )  # WRITE ME: 54個のQ値を0.0で初期化

    @staticmethod
    def _state_index(state: State) -> tuple[int, int]:
        """観測状態をQテーブルの第0・第1軸のインデックスに変換する。"""
        if state is None:
            raise ValueError("終端状態NoneにはQ値がありません")
        hand_rank, bet, pot = state
        if hand_rank not in range(9) or bet not in (1, 2) or pot != 2 + bet:
            raise ValueError(f"想定外の観測状態: {state}")
        # Python/NumPyのインデックスは0始まり。
        return hand_rank, bet - 1  # WRITE ME: (役カテゴリ, ベット額のインデックス)

    def get_q_values(self, state: State) -> np.ndarray:
        """指定状態の3行動のQ値を、形状(3,)の1次元配列として返す。

        ヒント：_state_indexで求めたインデックスを使用する。
        Qテーブルの行への参照（view）を返すので、行を書き換えると
        元のQテーブルにも変更が反映される。
        """
        rank_index, bet_index = self._state_index(state)
        return self.q_table[
            rank_index, bet_index
        ]  # WRITE ME: Qテーブルから該当する行を取得

    @staticmethod
    def _legal_indices(legal_actions: tuple[Action, ...]) -> np.ndarray:
        """CPUの合法手を行動軸のインデックス配列に変換する。"""
        if not legal_actions:
            raise ValueError("選択可能な行動がありません")
        if any(not isinstance(a, Action) or a not in ACTIONS for a in legal_actions):
            raise ValueError("CPUの行動はFold/Call/Raiseのみです")
        # ACTION_TO_INDEXを利用する。np.ndarrayのdtypeは整数型。
        return np.array([ACTION_TO_INDEX[a] for a in legal_actions], dtype=int)

    # ==============================================================
    # 【課題2】貪欲法（Greedy）
    # ==============================================================
    def greedy_action(self, state: State, legal_actions: tuple[Action, ...]) -> Action:
        """合法手の中からQ値が最大の行動を選択する。

        最大値が同じ行動が複数ある場合はランダムに1つ選ぶ。
        ヒント：NumPyの整数配列によるインデックス指定、np.max()、
        真偽値配列による抽出、self.rng.choice()。
        行動軸のインデックスと合法手配列内の位置を混同しないこと。
        """
        legal_indices = self._legal_indices(legal_actions)
        q_values = self.get_q_values(state)
        legal_q = q_values[legal_indices]  # WRITE ME: 合法手のQ値だけ抽出
        max_q = np.max(legal_q)  # WRITE ME: 合法手のQ値の最大値
        candidates = legal_indices[
            q_values[legal_indices] == max_q
        ]  # WRITE ME: 最大値に対応する行動軸のインデックス集合
        index = self.rng.choice(
            candidates
        )  # WRITE ME: 最大値の候補からランダムに1つ選ぶ
        return ACTIONS[int(index)]

    # ==============================================================
    # 【課題3】ε-greedy法
    # ==============================================================
    def select_action(
        self, state: State, legal_actions: tuple[Action, ...], *, training: bool = True
    ) -> Action:
        """training=Trueのとき確率epsilonで探索、それ以外は貪欲に選択。

        評価時(training=False)は必ず貪欲法。
        ヒント：self.rng.random()、self.rng.choice()、greedy_action()。
        NumPyでAction自体ではなく行動インデックスを抽選する。
        """
        legal_indices = self._legal_indices(legal_actions)
        if training and self.rng.random() < self.epsilon:  # WRITE ME: 探索条件
            index = self.rng.choice(
                legal_indices
            )  # WRITE ME: 合法手からランダムな行動インデックス
            return ACTIONS[int(index)]
        return self.greedy_action(state, legal_actions)  # WRITE ME: 貪欲法で行動を取得

    # ==============================================================
    # 【課題4】Q値の更新
    # ==============================================================
    def update(
        self,
        state: State,
        action: Action,
        reward: float,
        next_state: State | None,
        done: bool,
        next_legal_actions: tuple[Action, ...] = (),
    ) -> float:
        """遷移(s,a,r,s',done)を使い、対象のQ値だけ更新して返す。

        終端ではtarget=reward。非終端では合法手の最大Q値を考慮する。
        ヒント：ACTION_TO_INDEX、np.max()、Q学習の更新式。
        """
        (action_index,) = self._legal_indices((action,))
        q_values = self.get_q_values(state)
        old_q = q_values[action_index]  # WRITE ME: 現在のQ(s,a)

        if done:
            target = reward  # WRITE ME: 終端のTDターゲット
        else:
            if next_state is None:
                raise ValueError("非終端遷移には次状態が必要です")
            next_indices = self._legal_indices(next_legal_actions)
            next_values = self.get_q_values(next_state)
            best_next_q = np.max(
                next_values[next_indices]
            )  # WRITE ME: 次状態の合法手の最大Q値
            target = reward + self.gamma * best_next_q  # WRITE ME: 非終端のTDターゲット

        new_q = old_q + self.alpha * (target - old_q)  # WRITE ME: Q学習の更新式
        q_values[action_index] = new_q
        return float(new_q)

    # ==============================================================
    # 【課題5】epsilonの減衰
    # ==============================================================
    def decay_epsilon(self) -> None:
        """epsilonに減衰係数を掛け、epsilon_minを下回らないようにする。"""
        self.epsilon = max(
            self.epsilon * self.epsilon_decay, self.epsilon_min
        )  # WRITE ME: max()で下限を設定

    # ==============================================================
    # 【課題6】Qテーブルの保存（.npy）
    # ==============================================================
    def save(self, path: str | Path) -> None:
        """NumPy配列を.npy形式で保存する。親ディレクトリは自動作成。

        ヒント：np.save(path, array, allow_pickle=False)。
        保存するのはQテーブルのみ。epsilonなどは保存しない。
        """
        path = Path(path)
        if path.suffix != ".npy":
            raise ValueError("保存先の拡張子は.npyにしてください")
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, self.q_table, allow_pickle=False)  # WRITE ME: Qテーブルを保存

    # ==============================================================
    # 【課題7】Qテーブルの読み込み
    # ==============================================================
    def load(self, path: str | Path) -> None:
        """保存した.npyファイルを読み込んでQテーブルを更新する。

        ヒント：np.load(path, allow_pickle=False)。
        Q_SHAPEとの一致・数値型・有限値を確認する。
        既存のalpha/gamma/epsilonなどの設定はそのまま維持する。
        """
        path = Path(path)
        if path.suffix != ".npy":
            raise ValueError("読み込み元の拡張子は.npyにしてください")
        loaded = np.load(
            path, allow_pickle=False
        )  # WRITE ME: ファイルからNumPy配列を読み込む
        if loaded.shape != Q_SHAPE:
            raise ValueError("Qテーブルの形状が一致しません")
        if not np.issubdtype(loaded.dtype, np.floating) and not np.issubdtype(
            loaded.dtype, np.integer
        ):
            raise ValueError("Qテーブルは実数の数値配列である必要があります")
        if not np.all(np.isfinite(loaded)):
            raise ValueError("QテーブルにNaNまたは無限大が含まれています")
        self.q_table = loaded.astype(float)  # WRITE ME: float型に変換して代入
