# 情報工学ゼミ リバーポーカー

`main.py` のゲーム画面、`river.py` の対戦ルール、`poker.py` の役判定を共通で使います。

| ディレクトリ | 内容 |
|---|---|
| [codex/](codex/) | Codexが実装した相手ボット、学習・評価コード、学習済み方策 |
| [haruya/](haruya/)、[yu/](yu/)、[yuki/](yuki/)、[eito/](eito/)、[lily/](lily/)、[masaki/](masaki/) | 各メンバーのCPUと学習コード |

## ゲーム起動

リポジトリ直下で、対戦したいCPUのコマンドを実行します。

```sh
# Codexの学習済みCPU
POKER_CPU=codex uv run streamlit run main.py --server.address 127.0.0.1

# ゼミメンバーが実装するCPU
POKER_CPU=haruya uv run streamlit run main.py --server.address 127.0.0.1
POKER_CPU=yu uv run streamlit run main.py --server.address 127.0.0.1
POKER_CPU=yuki uv run streamlit run main.py --server.address 127.0.0.1
POKER_CPU=eito uv run streamlit run main.py --server.address 127.0.0.1
POKER_CPU=lily uv run streamlit run main.py --server.address 127.0.0.1
POKER_CPU=masaki uv run streamlit run main.py --server.address 127.0.0.1

# ランダムCPU
POKER_CPU=random uv run streamlit run main.py --server.address 127.0.0.1
```

[http://127.0.0.1:8501](http://127.0.0.1:8501) を開くと、使用中のCPUが表示されます。CPUを変えるときは、実行中のサーバーを Ctrl+C で停止してから別のコマンドで起動します。`POKER_CPU` を省略するとCodex版を使います。指定したメンバーの `cpu.py` がまだない場合は、案内を表示してランダムCPUで対戦できます。

Codex版の学習・評価方法は [codex/README.md](codex/README.md) を参照してください。

## 自作CPUを接続する

1. 自分のディレクトリに `cpu.py` を作り、引数なしで生成できる `SeminarCpu` クラスを定義します。
2. `choose(self, decision: CpuDecision) -> Action` を実装し、`decision.legal_actions` に含まれる行動を返します。型は共通の `river.py` からインポートできます。
3. リポジトリ直下で自分の名前を指定した起動コマンドを実行します。

`CpuDecision` にはCPUの手札2枚、場札5枚、相手のベット額、ポット、残高、合法手が入ります。学習コードや方策も自分のディレクトリに置けます。方策ファイルを読み込む場合は、`cpu.py` の `__file__` を基準にパスを組み立てられます。

## テスト

```sh
uv run python -m unittest discover -v
```
