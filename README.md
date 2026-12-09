# 情報工学ゼミ リバーポーカー

`main.py` のゲーム画面、`river.py` の対戦ルール、`poker.py` の役判定を共通で使います。

| ディレクトリ | 内容 |
|---|---|
| [codex/](codex/) | Codexが実装した相手ボット、学習・評価コード、学習済み方策 |
| [seminar/](seminar/) | ゼミメンバーがCPUと学習コードを自作する場所 |

## ゲーム起動

リポジトリ直下で、対戦したいCPUのコマンドを実行します。

```sh
# Codexの学習済みCPU
POKER_CPU=codex uv run streamlit run main.py --server.address 127.0.0.1

# ゼミメンバーが実装するCPU
POKER_CPU=seminar uv run streamlit run main.py --server.address 127.0.0.1

# ランダムCPU
POKER_CPU=random uv run streamlit run main.py --server.address 127.0.0.1
```

[http://127.0.0.1:8501](http://127.0.0.1:8501) を開くと、使用中のCPUが表示されます。CPUを変えるときは、実行中のサーバーを Ctrl+C で停止してから別のコマンドで起動します。`POKER_CPU` を省略するとCodex版を使います。ゼミ自作CPUの実装前は、`seminar` を指定すると案内を表示してランダムCPUで対戦できます。

ゼミ自作CPUの接続方法は [seminar/README.md](seminar/README.md)、Codex版の学習・評価方法は [codex/README.md](codex/README.md) を参照してください。

## テスト

```sh
uv run python -m unittest discover -v
```
