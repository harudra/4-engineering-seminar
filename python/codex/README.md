# Codex版CPU

リポジトリ直下から以下を実行します。Codex版で対戦するには `POKER_CPU=codex uv run streamlit run main.py --server.address 127.0.0.1` を使います。このディレクトリに同梱した `policy.json` が読み込まれます。

```sh
uv run python -m codex.train_cpu --decisions 100 --seed 42 --output /tmp/river-poker-smoke.json
uv run python -m codex.train_cpu --decisions 10000 --seed 42
uv run python -m codex.evaluate_cpu --rounds 10000 --seed 1729
```

学習では双方20チップで毎ラウンドを開始し、役に応じて行動する相手ボットに対してCPUが合法手をランダムに試します。CPUは手札と場札から相手の手札を50組サンプリングし、推定した強さを5段階に区切ります。強さ、相手のベット額、レイズの可否で局面を表し、局面と行動ごとにアンティ込みの平均チップ損益と試行回数を保存します。

評価では学習に使っていない同じ配札で両CPUを対戦させ、相手の初手とレイズへの応答をそろえます。
