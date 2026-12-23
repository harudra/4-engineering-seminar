"""Streamlit のリバー対戦画面。"""

from collections import Counter
from importlib import import_module
from os import environ

import streamlit as st
from python.codex.cpu import POLICY_PATH, LearnedCpu
from python.cpu import RandomCpu
from python.poker import HAND_NAMES, Card
from python.river import Action, Match, Outcome, Phase

ACTION_NAMES = {
    Action.FOLD: "フォールド",
    Action.CALL: "コール",
    Action.RAISE: "レイズ",
    Action.BET_ONE: "1チップをベット",
    Action.BET_TWO: "2チップをベット",
}
OUTCOME_NAMES = {
    Outcome.HUMAN: "あなたの勝ち",
    Outcome.CPU: "CPUの勝ち",
    Outcome.TIE: "引き分け",
}
SUITS = {
    "S": ("♠", "スペード"),
    "H": ("♥", "ハート"),
    "D": ("♦", "ダイヤ"),
    "C": ("♣", "クラブ"),
}


CODEX_CPU = "Codex（学習済み）"
RANDOM_CPU = "ランダムCPU"
MEMBERS = ("haruya", "yu", "yuki", "eito", "lily", "masaki")
CPU_LABELS = {"codex": CODEX_CPU, "random": RANDOM_CPU}
CPU_LABELS.update({name: f"{name}（ゼミ自作CPU）" for name in MEMBERS})


def restart() -> None:
    st.session_state.match = Match()
    mode = st.session_state.cpu_mode
    st.session_state.cpu_notice = ""
    st.session_state.cpu_label = CPU_LABELS[mode]
    if mode == "codex":
        try:
            st.session_state.cpu = LearnedCpu(POLICY_PATH)
            return
        except FileNotFoundError:
            st.session_state.cpu_notice = (
                "Codexの方策ファイルがないため、ランダムCPUで対戦します。"
            )
    elif mode in MEMBERS:
        module_name = f"{mode}.cpu"
        try:
            seminar_module = import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name not in {mode, module_name}:
                raise
            st.session_state.cpu_notice = (
                f"{mode}/cpu.py が未実装のため、現在はランダムCPUです。"
            )
        else:
            st.session_state.cpu = seminar_module.SeminarCpu()
            return
    st.session_state.cpu = RandomCpu()
    st.session_state.cpu_label = RANDOM_CPU


def play(action: Action) -> None:
    match = st.session_state.match
    match.act(action)
    if match.round.phase is Phase.CPU_DECISION:
        match.act(st.session_state.cpu.choose(match.round.cpu_decision()))


def cards_html(cards: tuple[Card, ...] | None) -> str:
    if cards is None:
        tiles = (
            '<span class="poker-card face-down" role="img" aria-label="伏せ札">◆</span>'
            * 2
        )
    else:
        tiles = ""
        for card in cards:
            rank = str(card)[:-1].replace("T", "10")
            suit, name = SUITS[card.suit]
            color = " red" if card.suit in ("H", "D") else ""
            tiles += (
                f'<span class="poker-card{color}" role="img" aria-label="{name}の{rank}">'
                f"<b>{rank}</b><span>{suit}</span></span>"
            )
    return f'<div class="poker-cards">{tiles}</div>'


def show_stats(match: Match) -> None:
    counts = Counter(result.outcome for result in match.results)
    total = len(match.results)
    st.subheader("対戦成績")
    your_record, cpu_record, ties = st.columns(3)
    for column, label, outcome in (
        (your_record, "あなた", Outcome.HUMAN),
        (cpu_record, "CPU", Outcome.CPU),
    ):
        wins = counts[outcome]
        rate = f"{wins / total:.1%}" if total else "—"
        column.metric(
            label, f"{wins} 勝", help="勝率の分母は引き分けを含む全終了ラウンドです。"
        )
        column.caption(f"勝率 {rate}")
    ties.metric("引き分け", f"{counts[Outcome.TIE]} 回")
    if total:
        st.download_button(
            "対戦ログ（CSV）をダウンロード",
            match.csv_text().encode("utf-8-sig"),
            "poker_rounds.csv",
            "text/csv",
            on_click="ignore",
        )


def main() -> None:
    st.set_page_config(page_title="リバーポーカー", page_icon="♠")
    st.html("""
    <style>
    .poker-cards { display: flex; flex-wrap: wrap; gap: .45rem; }
    .poker-card {
        display: inline-flex; flex-direction: column; align-items: center;
        justify-content: center; width: clamp(2.5rem, 10vw, 3.5rem); aspect-ratio: 2 / 3;
        font: 1.18rem/1.15 system-ui, sans-serif; border-radius: .45rem;
        border: 1px solid #c8c3b7; background: #fffaf0; color: #172624;
        box-shadow: 0 2px 6px #0002;
    }
    .poker-card.red { color: #ac2540; }
    .poker-card.face-down {
        background: repeating-linear-gradient(45deg, #174438 0 4px, #205b4a 4px 8px);
        color: #f2d8a6; border-color: #688f77;
    }
    </style>
    """)
    st.title("リバーポーカー")
    if "match" not in st.session_state:
        mode = environ.get("POKER_CPU", "codex")
        if mode not in CPU_LABELS:
            choices = "、".join(CPU_LABELS)
            st.error(f"POKER_CPU には {choices} のいずれかを指定してください。")
            return
        st.session_state.cpu_mode = mode
        restart()
    st.caption(f"対戦CPU　{st.session_state.cpu_label}")
    if st.session_state.cpu_notice:
        st.info(st.session_state.cpu_notice)

    match = st.session_state.match
    hand = match.round
    result = hand.result

    st.caption(f"ラウンド {hand.number} · アンティ 1チップ")
    with st.container(border=True):
        player_stack, pot, cpu_stack = st.columns(3)
        player_stack.metric("あなたのチップ", hand.stacks[0])
        pot.metric(
            "精算したポット" if result else "ポット",
            result.final_pot if result else hand.pot,
        )
        cpu_stack.metric("CPUのチップ", hand.stacks[1])
        st.markdown("**共有カード**")
        st.html(cards_html(hand.deal.board))
        player, cpu = st.columns(2)
        with player:
            st.markdown("**あなたの手札**")
            st.html(cards_html(hand.deal.human))
            if result and result.human_score is not None:
                st.caption(HAND_NAMES[result.human_score[0]])
        with cpu:
            st.markdown("**CPUの手札**")
            st.html(cards_html(hand.deal.cpu if result else None))
            if result and result.human_score is not None:
                st.caption(HAND_NAMES[result.cpu_score[0]])

    if result:
        st.subheader(OUTCOME_NAMES[result.outcome])
        if result.cpu_action:
            response = f"CPUは{ACTION_NAMES[result.cpu_action]}しました。"
            if result.human_response:
                response += f" あなたは{ACTION_NAMES[result.human_response]}しました。"
            st.write(response)
        else:
            st.write("あなたは最初の手番でフォールドしました。")
        st.write(
            f"チップ損益　あなた {result.human_delta:+d} ／ CPU {result.cpu_delta:+d}"
        )
        if match.can_continue:
            st.button("次のラウンド", on_click=match.next_round, type="primary")
        else:
            st.info(
                "アンティと最低ベットを払えないプレイヤーがいるため、対戦終了です。"
            )
        st.button("最初からやり直す", on_click=restart)
    else:
        st.subheader("あなたの手番")
        facing_raise = hand.phase is Phase.FACING_RAISE
        if facing_raise:
            st.warning(
                f"CPUがレイズしました。コールには追加で{hand.human_bet}チップ必要です。"
            )
        actions = hand.legal_actions()
        for column, action in zip(st.columns(len(actions)), actions):
            label = (
                f"{hand.human_bet}チップでコール"
                if action is Action.CALL
                else ACTION_NAMES[action]
            )
            column.button(
                label,
                key=f"{hand.number}-{hand.phase.value}-{action.value}",
                on_click=play,
                args=(action,),
            )

    show_stats(match)


if __name__ == "__main__":
    main()
