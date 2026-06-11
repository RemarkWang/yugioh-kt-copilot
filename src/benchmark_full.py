# -*- coding: utf-8 -*-
"""KT Copilot 大规模 benchmark：全样本对照模型规划 vs 真实动作流的复现程度。"""
import json, csv, os
from collections import defaultdict, Counter
from kt_copilot import run

CLEAN = '/Users/remark/Downloads/kt_split/annotated_clean_actions.jsonl'
INTR = '/Users/remark/Downloads/kt_split/annotated_interrupted_actions.jsonl'
GAME = os.path.expanduser('~/Downloads/KT对局数据集.csv')
REMIX, LOCK = '杀手级调整曲·再混音手', '锁缚龙 锁镰'
TERM_SET = {'锁缚龙 锁镰', '杀手级调整曲·再混音手', '杀手级调整曲 B2B',
            '杀手级调整曲响度战争', '杀手级调整曲·噼啪削波手', '杀手级调整曲·红印鉴唱片师'}

recs, src = defaultdict(list), {}
for fn, tag in ((CLEAN, 'clean'), (INTR, 'intr')):
    for line in open(fn):
        r = json.loads(line); recs[r['game_id']].append(r); src[r['game_id']] = tag
hands = {}
for row in csv.DictReader(open(GAME, encoding='utf-8-sig')):
    h = [c.strip() for c in row.get('player0_opening_hand', '').split('、') if c.strip()]
    if len(h) == 5 and row['game_id'] in recs:
        hands[row['game_id']] = h

def norm(a):  # 规范化 actor(去多候选)
    return a.split('|')[0].strip()

M = defaultdict(int)          # 通用计数
first_ok = first_tot = 0
otm_ok = 0
remix_hit = remix_tot = 0    # 真实做OTM局中含再混音手
term_prec, term_rec = [], []  # 终端集合 precision/recall（双方都做OTM时）
nterm_err = {'clean': [], 'intr': []}
path_dist = Counter()

N = len(hands)
for gid, hand in hands.items():
    res = run(hand, show=False)
    rs = sorted(recs[gid], key=lambda x: x['action_seq'])
    real_otm = any(r['meaning_label'] == 'SUMMON_HUB' for r in rs)
    real_terms = {norm(r['actor']) for r in rs if r['meaning_label'] == 'SUMMON_TERMINAL'} & TERM_SET
    real_first = next((norm(r['actor']) for r in rs if r['meaning_label'] == 'STARTER_ACTIVATION'), '')
    model_otm = res['bt1']['status'] == 'OK'

    if model_otm == real_otm:
        otm_ok += 1
    if model_otm:
        path_dist[res['bt1']['main_path']['name'][0]] += 1
        if real_first:
            first_tot += 1
            mf = res['bt1']['main_steps'][0]['card']
            if mf in real_first or real_first in mf:
                first_ok += 1
    if real_otm:
        remix_tot += 1
        if REMIX in real_terms:
            remix_hit += 1
    if model_otm and real_otm:
        model_terms = {t[0] for t in res['bt2']['terminals']}
        inter = model_terms & real_terms
        if model_terms:
            term_prec.append(len(inter) / len(model_terms))
        if real_terms:
            term_rec.append(len(inter) / len(real_terms))
        nterm_err[src[gid]].append(abs(res['bt2']['n_terminals'] - len(real_terms)))

def avg(x): return sum(x) / len(x) if x else 0
print('=' * 60)
print(f'KT Copilot 大规模 benchmark  |  样本 {N} 局 '
      f'(clean {sum(1 for g in hands if src[g]=="clean")} / intr {sum(1 for g in hands if src[g]=="intr")})')
print('=' * 60)
print(f'① OTM 可达判定准确率      : {otm_ok}/{N} = {otm_ok/N*100:.1f}%')
print(f'② 首动吻合率              : {first_ok}/{first_tot} = {first_ok/max(1,first_tot)*100:.1f}%')
print(f'③ 再混音手保底(真实命中)  : {remix_hit}/{remix_tot} = {remix_hit/max(1,remix_tot)*100:.1f}%')
print(f'④ 终端集合 precision      : {avg(term_prec)*100:.1f}%  (模型预测的终端中真实也做出的比例)')
print(f'   终端集合 recall        : {avg(term_rec)*100:.1f}%  (真实终端中被模型预测到的比例)')
print(f'⑤ 终端数误差 无干扰局      : {avg(nterm_err["clean"]):.2f}  (n={len(nterm_err["clean"])})')
print(f'   终端数误差 被干扰局      : {avg(nterm_err["intr"]):.2f}  (n={len(nterm_err["intr"])})')
print(f'⑥ 主线路径分布            : ' + ', '.join(f'{k}={v}' for k, v in sorted(path_dist.items())))
