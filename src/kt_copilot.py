# -*- coding: utf-8 -*-
"""
KT Copilot — 完整流程主脚本（5 步状态机 0-1-2-3-4）。

    Stage 0  手牌识别        recognize()
    Stage 1  启动规划→OTM    decision_tree() + assess_risk() + behavior_tree()
    Stage 2  转入中枢        behavior_tree() 终点 = 做出 OTM
    Stage 3  构建终端        build_terminals()（必含再混音手，尽量做大）+ assess_risk_hub()
    Stage 4  最后收尾        stage4_closing()（set 护航、留手坑、检查终盘）

每段内部用 决策树(check 可达/见招拆招) + 行为树(目标导向) + 风险评估 + 检索知识书(decklist.md)。
用法：
    python3 kt_copilot.py                      # 跑内置示例
    python3 kt_copilot.py 卡1 卡2 卡3 卡4 卡5   # 跑指定开手
    from kt_copilot import run; run([...])     # 作为库调用
"""
import sys
from kt_otm_planner import (
    recognize, decision_tree, assess_risk, behavior_tree,
    build_terminals, assess_risk_hub, stage4_closing, plan_searches, tier,
)

_S = lambda c: c.replace('杀手级调整曲·', '').replace('杀手级调整曲', 'KT')


def run(hand, show=True):
    # ===== Stage 0：手牌识别 =====
    hp = recognize(hand)
    # ===== Stage 1→2：启动规划 → 做出 OTM =====
    paths = decision_tree(hp)
    risk1 = assess_risk(hp, paths)
    bt1 = behavior_tree(hp, paths, risk1)
    # ===== Stage 3：构建终端（仅当 OTM 可达）=====
    bt2 = risk2 = s4 = None
    if bt1['status'] == 'OK':
        bt2 = build_terminals(hp)
        risk2 = assess_risk_hub(hp)
        # ===== Stage 4：收尾 =====
        s4 = stage4_closing(hp, bt2)
    result = {'hand_profile': hp, 'paths': paths, 'risk1': risk1, 'bt1': bt1,
              'bt2': bt2, 'risk2': risk2, 'closing': s4}
    if show:
        _print(hand, result)
    return result


def _print(hand, r):
    hp, paths, risk1, bt1, bt2, risk2, s4 = (
        r['hand_profile'], r['paths'], r['risk1'], r['bt1'], r['bt2'], r['risk2'], r['closing'])
    line = '═' * 70
    print(line)
    print('KT Copilot 完整流程  |  开手:', ' / '.join(_S(c) for c in hand))
    print(line)

    # ── Stage 0 ──
    print('\n【Stage 0｜手牌识别】')
    print(f'  密度={hp["starter_density"]}  starter='
          + ', '.join(f'{_S(s["card"])}({s["tier"]})' for s in hp['starters']) or '无')
    if hp['bricks']:
        print('  brick=' + ', '.join(f'{_S(b["card"])}<{b["reason"]}>' for b in hp['bricks']))
    print(f'  手坑={[_S(h["card"]) for h in hp["handtraps"]]}  护航={[_S(c) for c in hp["protections"]]}')
    print(f'  flags: bridge={hp["has_bridge"]} extra_ns={hp["has_extra_ns"]} '
          f'dual_use={[_S(c) for c in hp["dual_use"]]}')

    # ── Stage 1→2 ──
    print('\n【Stage 1→2｜启动规划 → 转入中枢(做出 OTM)】')
    print(f'  风险评估·可恢复性={risk1["recoverability"]} ({"、".join(risk1["recover_from"]) or "无过坑保险"})')
    print('  提前 care 手坑:', '，'.join(
        f'{_S(c["handtrap"])}{tier(c["net_risk"])}' for c in risk1['care_list'][:4]))
    print(f'  决策树·可达 OTM 路径({len(paths)}):')
    for p in paths:
        print(f'     · {p["name"]}  素材={[_S(x) for x in p["materials"]]}  碰卡组={p["uses_deck"]}')
    if bt1['status'] != 'OK':
        print('  行为树: ✗', bt1['reason'])
        print('\n' + line); return
    print(f'  行为树·主线={bt1["main_path"]["name"]}  路径风险={bt1["path_risk"]} {bt1["path_tier"]}')
    for i, s in enumerate(bt1['main_steps'], 1):
        mat = f' 素材={[_S(x) for x in s.get("materials", [])]}' if s.get('materials') else ''
        print(f'     {i}. [{s["act"]}] {_S(s["card"])} @{s["stage"]} ({tier(s["risk"])}){mat}')
    if bt1['fallbacks']:
        print('     fallback:', ' → '.join(p['name'] for p in bt1['fallbacks']),
              '（被打断时切换；见 backup）')

    # ── Stage 3 ──
    print('\n【Stage 3｜构建终端（见招拆招·必含再混音手·尽量做大）】')
    print(f'  素材深度={bt2["depth"]} → 预期终端≈{bt2["n_terminals"]}')
    # Stage2→3 第一步：以终为始的检索决策
    sr = plan_searches(hp, bt2)
    print('  ◆ 第一步·以终为始检索(OTM①/旋钮手②/点唱机③ 拿什么 = 由终端目标反推):')
    for o in sr['needs']:
        mark = '已在手' if o['in_hand'] else '需检索'
        print(f'     做[{_S(o["terminal"])}] 需[{o["key_piece"]}]（{mark}）→ {o["how"]}')
    if sr['otm1_primary']:
        p = sr['otm1_primary']
        print(f'     ∴ OTM① 首要检索 →【{p["key_piece"]}】(为 {_S(p["terminal"])})')
    for c, kind, eff in bt2['terminals']:
        print(f'     [{"★必做" if kind == "MUST" else "＋做大"}] {_S(c)} — {eff}')
    print('  决策树·见招拆招:')
    for cond, act in bt2['play_by_ear']:
        print(f'     · 若[{cond}] → {act}')
    print('  中枢后风险:', '，'.join(f'{_S(c["handtrap"])}{c["tier"]}' for c in risk2['care']))

    # ── Stage 4 ──
    print('\n【Stage 4｜最后收尾】')
    print(f'  set 护航/反制陷阱: {[_S(c) for c in s4["to_set"]] or "无"}')
    print(f'  留守手坑(对方回合反制): {[_S(c) for c in s4["kept_handtraps"]] or "无"}')
    if s4['negates']:
        print('  否定/干扰终端:', '，'.join(f'{_S(t)}({e})' for t, e in s4['negates']))
    print('  ── 终盘检查 ──')
    for k, v in s4['checks'].items():
        print(f'     {k}: {v}')
    print('  对方回合可用(仅 SS2/SS3):', '，'.join(_S(o) for o in s4['opponent_turn_options']) or '无')
    print('\n' + line)


def build_json(hand):
    """把规划结果序列化为前端友好的 JSON：next_play(下张出什么) + disruption(阻抗怎么交)。"""
    from kt_otm_planner import plan_searches
    hp, paths, risk1, bt1, bt2, risk2, s4 = (lambda r: (
        r['hand_profile'], r['paths'], r['risk1'], r['bt1'], r['bt2'], r['risk2'], r['closing']
    ))(run(hand, show=False))

    out = {
        'hand': hand,
        'stage0': {
            'density': hp['starter_density'],
            'starters': [{'card': s['card'], 'tier': s['tier'], 'score': s['score']} for s in hp['starters']],
            'handtraps': [h['card'] for h in hp['handtraps']],
            'protections': hp['protections'],
            'flags': {'bridge': hp['has_bridge'], 'extra_ns': hp['has_extra_ns'],
                      'dual_use': hp['dual_use']},
        },
    }
    if bt1['status'] != 'OK':
        out['feasible'] = False
        out['reason'] = bt1['reason']
        out['next_play'] = {'steps': [], 'note': bt1['reason']}
        out['disruption'] = {'recoverability': risk1['recoverability'],
                             'care': [{'handtrap': c['handtrap'], 'tier': tier(c['net_risk'])}
                                      for c in risk1['care_list'][:4]]}
        return out

    out['feasible'] = True
    sr = plan_searches(hp, bt2)
    # 下张出什么：行为树主线逐步 + 终端 + 检索决策
    out['next_play'] = {
        'main_path': bt1['main_path']['name'],
        'path_tier': bt1['path_tier'],
        'steps': [{'act': s['act'], 'card': s['card'], 'stage': s['stage'], 'tier': tier(s['risk'])}
                  for s in bt1['main_steps']],
        'fallbacks': [p['name'] for p in bt1['fallbacks']],
        'terminals': [{'card': c, 'must': kind == 'MUST', 'effect': eff} for c, kind, eff in bt2['terminals']],
        'searches': [{'terminal': o['terminal'], 'piece': o['key_piece'], 'in_hand': o['in_hand']}
                     for o in sr['needs']],
        'otm1_primary': (sr['otm1_primary'] or {}).get('key_piece'),
    }
    # 阻抗怎么交：风险 care + 见招拆招 + 对方回合 SS2/SS3
    out['disruption'] = {
        'recoverability': risk1['recoverability'],
        'recover_from': risk1['recover_from'],
        'care': [{'handtrap': c['handtrap'], 'tier': tier(c['net_risk']), 'net_risk': c['net_risk']}
                 for c in risk1['care_list'][:4]],
        'play_by_ear': [{'cond': cond, 'act': act} for cond, act in bt2['play_by_ear']],
        'opponent_turn_options': s4['opponent_turn_options'],
        'closing': {'to_set': s4['to_set'], 'kept_handtraps': s4['kept_handtraps'],
                    'checks': s4['checks']},
    }
    return out


# 内置示例
EXAMPLES = [
    ['调和之天救龙', '杀手级调整曲同调', '杀手级调整曲·唱片师', '杀手级调整曲·混音手', '杀手级调整曲·唱片师'],
    ['杀手级调整曲·提示员', '点唱机酒吧“杀手级调整曲”', '增殖的G', '效果遮蒙者', '落胤与圣女'],
    ['灰流丽', '增殖的G', '无限泡影', '落胤与圣女', '强欲而贪欲之壶'],   # starterless
]

if __name__ == '__main__':
    import json as _json
    args = sys.argv[1:]
    if args and args[0] == '--json':
        print(_json.dumps(build_json(args[1:]), ensure_ascii=False))
    elif args and args[0] == '--next':
        # 实时状态驱动：--next '<state json>'，输出下一个动作
        from kt_otm_planner import next_action
        state = _json.loads(args[1]) if len(args) > 1 else {}
        print(_json.dumps(next_action(state), ensure_ascii=False))
    elif args:
        run(args)
    else:
        for h in EXAMPLES:
            run(h)
