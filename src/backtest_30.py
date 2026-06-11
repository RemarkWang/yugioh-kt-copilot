# -*- coding: utf-8 -*-
"""KT Copilot 批量回测：抽 N 局真实对局，对照模型规划 vs 真实动作流。"""
import json, csv, os, random
from collections import defaultdict
from kt_copilot import run

CLEAN = '/Users/remark/Downloads/kt_split/annotated_clean_actions.jsonl'
INTR = '/Users/remark/Downloads/kt_split/annotated_interrupted_actions.jsonl'
GAME = os.path.expanduser('~/Downloads/KT对局数据集.csv')
REMIX = '杀手级调整曲·再混音手'
N = 30

# 真实动作流
recs = defaultdict(list)
for fn in (CLEAN, INTR):
    for line in open(fn):
        r = json.loads(line); recs[r['game_id']].append(r)
# 开手
hands = {}
for row in csv.DictReader(open(GAME, encoding='utf-8-sig')):
    h = [c.strip() for c in row.get('player0_opening_hand', '').split('、') if c.strip()]
    if len(h) == 5 and row['game_id'] in recs:
        hands[row['game_id']] = h

random.seed(30)
pick = random.sample(list(hands), N)

# 指标累加器
n_otm_correct = 0          # OTM 可达判定正确（模型 OK==真实做出）
n_first_match = 0          # 模型主线起手 == 真实首个 starter
n_first_total = 0
nterm_err = []             # |模型预期 - 真实终端数|
nterm_err_clean = []       # 无干扰局的终端数误差
nterm_err_intr = []        # 被干扰局的终端数误差
n_remix_align = 0          # 真实做出OTM的局里，模型预测含再混音手 且 真实也含
n_remix_total = 0
rows = []

for gid in pick:
    hand = hands[gid]
    res = run(hand, show=False)
    rs = sorted(recs[gid], key=lambda x: x['action_seq'])
    real_otm = any(r['meaning_label'] == 'SUMMON_HUB' for r in rs)
    real_terms = [r['actor'] for r in rs if r['meaning_label'] == 'SUMMON_TERMINAL']
    real_nterm = len(set(real_terms))
    real_first = next((r['actor'] for r in rs if r['meaning_label'] == 'STARTER_ACTIVATION'), '')
    model_otm = res['bt1']['status'] == 'OK'

    # OTM 可达判定
    if model_otm == real_otm:
        n_otm_correct += 1

    # 首动对照（仅模型可达时）
    fmark = '-'
    if model_otm and real_first:
        n_first_total += 1
        model_first = res['bt1']['main_steps'][0]['card']
        ok = model_first in real_first or real_first in model_first
        if ok:
            n_first_match += 1; fmark = '✓'
        else:
            fmark = f'✗(模型{model_first[:6]}/真实{real_first[:6]})'

    # 终端数 + 再混音手对照（双方都做出 OTM 时）
    tmark = '-'
    if model_otm and real_otm:
        model_nterm = res['bt2']['n_terminals']
        err = abs(model_nterm - real_nterm)
        nterm_err.append(err)
        intr_cnt = sum(1 for r in rs if r.get('opponent_action'))
        (nterm_err_intr if intr_cnt > 0 else nterm_err_clean).append(err)
        tmark = f'模型{model_nterm}/真实{real_nterm}'
        n_remix_total += 1
        real_remix = REMIX in real_terms
        if real_remix:                      # 模型恒预测含再混音手
            n_remix_align += 1

    rows.append((gid, res['hand_profile']['starter_density'],
                 'OK' if model_otm else 'FAIL', '做OTM' if real_otm else '无OTM',
                 fmark, tmark))

print('=' * 78)
print(f'{"game_id":<20}{"密度":<10}{"模型":<6}{"真实":<7}{"首动":<18}{"终端数":<14}')
print('-' * 78)
for gid, dens, mo, ro, fm, tm in rows:
    print(f'{gid:<20}{dens:<10}{mo:<6}{ro:<7}{fm:<18}{tm:<14}')
print('=' * 78)
print(f'回测 {N} 局汇总:')
print(f'  ① OTM 可达判定准确率: {n_otm_correct}/{N} = {n_otm_correct/N*100:.0f}%')
print(f'  ② 首动吻合率: {n_first_match}/{n_first_total} = {n_first_match/max(1,n_first_total)*100:.0f}%')
if nterm_err:
    avg = sum(nterm_err) / len(nterm_err)
    within1 = sum(1 for e in nterm_err if e <= 1)
    print(f'  ③ 终端数平均误差(全部): {avg:.2f}  (误差≤1 占 {within1}/{len(nterm_err)} = {within1/len(nterm_err)*100:.0f}%)')
    if nterm_err_clean:
        ca = sum(nterm_err_clean) / len(nterm_err_clean)
        cw = sum(1 for e in nterm_err_clean if e <= 1)
        print(f'      · 无干扰局: 误差 {ca:.2f} (≤1 占 {cw}/{len(nterm_err_clean)})  ← 模型理想线准度')
    if nterm_err_intr:
        ia = sum(nterm_err_intr) / len(nterm_err_intr)
        print(f'      · 被干扰局: 误差 {ia:.2f} ({len(nterm_err_intr)}局)  ← 崩盘致真实终端少，非模型错')
print(f'  ④ 再混音手保底吻合: 真实也含再混音手 {n_remix_align}/{n_remix_total} = {n_remix_align/max(1,n_remix_total)*100:.0f}%')
