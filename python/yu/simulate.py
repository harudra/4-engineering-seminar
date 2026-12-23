from random import Random

from python.river import CPU, START_STACKS, Deal, Phase, RiverRound
from python.yu.cpu import SeminarCpu
from python.yu.opponent import RuleBasedOpponent


def play_hand(opponent, cpu, rng):
    hand = RiverRound(1, START_STACKS, Deal.shuffled(rng))

    # ルールベースボットは、ゲーム上のプレイヤー側を担当する
    opening_action = opponent.opening_action(
        hand.deal.human,
        hand.deal.board,
        hand.legal_actions(),
    )
    hand.act(opening_action)

    # 相手が初手で降りたハンドでは、CPUに判断機会がない
    if hand.phase is Phase.COMPLETE:
        return None

    decision = hand.cpu_decision()
    chips_before = hand.stacks[CPU]

    action = cpu.choose(decision)
    hand.act(action)

    # CPUがレイズした場合だけ、相手がコールかフォールドを選ぶ
    if hand.phase is Phase.FACING_RAISE:
        response = opponent.facing_raise_action(
            hand.deal.human,
            hand.deal.board,
            pot=hand.pot,
            call_cost=hand.human_bet,
        )
        hand.act(response)

    reward = hand.stacks[CPU] - chips_before
    return decision, action, reward


if __name__ == "__main__":
    rng = Random(42)
    opponent = RuleBasedOpponent()
    cpu = SeminarCpu()

    for number in range(1, 6):
        sample = play_hand(opponent, cpu, rng)
        if sample is None:
            print(f"{number}ハンド目: 相手が初手でフォールド")
            continue

        decision, action, reward = sample
        print(
            f"{number}ハンド目: 相手のベット={decision.human_bet}, "
            f"CPUの行動={action.value}, 報酬={reward:+d}"
        )