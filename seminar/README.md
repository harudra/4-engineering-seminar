# ゼミ自作CPU

このディレクトリで、ゼミメンバーがCPUや学習コードを実装します。リポジトリ直下のゲーム画面と対戦ルールを使います。

## ゲームとの接続

1. このディレクトリに `cpu.py` を作り、引数なしで生成できる `SeminarCpu` クラスを定義します。
2. `SeminarCpu` に `choose(self, decision: CpuDecision) -> Action` を実装します。型は共通の `river.py` からインポートできます。返り値は必ず `decision.legal_actions` に含まれる `Action` にします。
3. リポジトリ直下で `POKER_CPU=seminar uv run streamlit run main.py --server.address 127.0.0.1` を実行します。実装前はランダムCPUで対戦できます。

`CpuDecision` にはCPUの手札2枚、場札5枚、相手のベット額、ポット、残高、合法手が入ります。学習や方策のファイル構成はゼミ内で決められます。方策をファイルから読む場合は、`seminar/cpu.py` を基準にパスを指定すると起動場所に依存しません。
