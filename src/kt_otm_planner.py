# -*- coding: utf-8 -*-
"""
KT Copilot — Stage 1→2 规划器：从开手规划到「做出 OTM」。

四段流水线（与设计文档对应）：
  Stage 0  recognize()      手牌识别 → hand_profile
  风险评估  assess_risk()    思考这手牌该提前 care 哪些手坑
  决策树    decision_tree()  枚举做 OTM 的可达路径 + 命中手坑后的 backup
  行为树    behavior_tree()  目标=做出 OTM；Selector 选低风险主线，被打断 fallback

数据/效果依据：decklist.md、risk_evaluator_design.md、stage1_startup_planning_design.md。
本模型范围只到「做出 OTM」，不含 Stage 3 终端。
"""
from collections import Counter

# ────────────────────────────────────────────────
# 静态知识库（卡效果见 decklist.md）
# ────────────────────────────────────────────────
# starter: 卡 -> (tier, starter_score)  来自 593 局模仿学习首动率
STARTERS = {
    '同调超车': ('S', 0.95), '杀手级调整曲·唱片师': ('A', 0.85),
    '杀手级调整曲·旋钮手': ('A', 0.80), '杀手级调整曲·提示员': ('A', 0.78),
    '杀手级调整曲·混音手': ('B', 0.70), '杀手级调整曲同调': ('B', 0.65),
    '杀手级调整曲播放列表': ('B', 0.60),
}
SUPPORTS = {'点唱机酒吧“杀手级调整曲”': 'extra_ns', '杀手级调整曲·削波手': 'material_banish'}
# 手坑（dual=是否可经提示员当系统外素材）
HANDTRAPS = {
    '效果遮蒙者': 1, '调和之天救龙': 1, '灰流丽': 1, '幽鬼兔': 1, '屋敷童': 1,
    '增殖的G': 0, '无限泡影': 0, '小丑与锁鸟': 0,
    '欢聚友伴·茸茸长尾山雀': 0, '欢聚友伴·抖抖海月水母': 0, 'PSY骨架装备·γ': 1,
}
PROTECTIONS = {'神之宣告', '神之警告', '神之密告', '神之通告', '墓穴的指名者',
               '抹杀之指名者', '禁止令', '次元障壁', '落胤与圣女'}
# KT 怪星级
LEVELS = {'杀手级调整曲·旋钮手': 1, '杀手级调整曲·混音手': 2, '杀手级调整曲·削波手': 2,
          '杀手级调整曲·唱片师': 3, '杀手级调整曲·提示员': 3,
          '灰流丽': 3, '幽鬼兔': 3, '屋敷童': 3, '效果遮蒙者': 1}
KT_MONS = {'杀手级调整曲·旋钮手', '杀手级调整曲·混音手', '杀手级调整曲·削波手',
           '杀手级调整曲·唱片师', '杀手级调整曲·提示员'}
KT_SPELLS = {'同调超车', '杀手级调整曲同调', '点唱机酒吧“杀手级调整曲”', '杀手级调整曲播放列表'}
NEEDS_NS = KT_MONS                       # 占用通常召唤权的怪
EXTRA_NS = {'点唱机酒吧“杀手级调整曲”', '杀手级调整曲·旋钮手'}
BRIDGE = '杀手级调整曲·提示员'            # 系统外调整唯一接入
DUAL = {'效果遮蒙者', '调和之天救龙', '灰流丽', '幽鬼兔', '屋敷童', 'PSY骨架装备·γ'}
LV1_LV2_TUNERS = {'杀手级调整曲·旋钮手', '杀手级调整曲·混音手', '杀手级调整曲·削波手', '效果遮蒙者'}

# 风险因子（risk_evaluator_design.md §2）
BASE_EXPOSURE = {'HAND_ACTIVATE': 0.40, 'NORMAL_SUMMON': 0.36, 'SPECIAL_SUMMON': 0.26,
                 'SPELL_ACTIVATE': 0.25, 'EFFECT_ACTIVATE': 0.25, 'SYNCHRO_SUMMON': 0.23, 'SET': 0.15}
STAGE_FACTOR = {'post_interrupt': 1.0, 'pre_hub': 0.49, 'init': 0.36,
                'post_hub': 0.22, 'hub_active': 0.21, 'terminal_built': 0.11}
# 手坑启动层致命度（1 − 命中后过 OTM 率）+ meta 出现权重
LETHALITY_OTM = {'效果遮蒙者': 0.78, '无限泡影': 0.43, '幽鬼兔': 0.39, '灰流丽': 0.38,
                 '金云兽-马龙': 0.28, '调和之天救龙': 0.13, '增殖的G': 0.20}
META_WEIGHT = {'欢聚友伴·茸茸长尾山雀': 0.20, '欢聚友伴·抖抖海月水母': 0.14, '灰流丽': 0.20,
               '增殖的G': 0.10, '效果遮蒙者': 0.10, '无限泡影': 0.07, '幽鬼兔': 0.06,
               '屋敷童': 0.05, '调和之天救龙': 0.05}


# ────────────────────────────────────────────────
# Stage 0：手牌识别
# ────────────────────────────────────────────────
def recognize(hand):
    cc = Counter(hand)
    has_extra_ns = any(c in EXTRA_NS for c in hand)
    has_bridge = BRIDGE in hand
    starters, supports, bricks = [], [], []
    handtraps, protections, generics = [], [], []
    ns_seen = Counter()
    for c in hand:
        if c in STARTERS:
            if c in NEEDS_NS:
                ns_seen[c] += 1
                if ns_seen[c] >= 2 and not has_extra_ns:
                    bricks.append({'card': c, 'reason': 'duplicate_ns_conflict'}); continue
            t, s = STARTERS[c]
            starters.append({'card': c, 'tier': t, 'score': s})
        elif c in SUPPORTS:
            supports.append({'card': c, 'role': SUPPORTS[c]})
        elif c in HANDTRAPS:
            handtraps.append({'card': c, 'dual_use': bool(HANDTRAPS[c])})
        elif c in PROTECTIONS:
            protections.append(c)
        else:
            generics.append(c)
    if not starters and supports:                       # 孤立 support = brick
        bricks += [{'card': s['card'], 'reason': 'isolated_material'} for s in supports]
        supports = []
    starters.sort(key=lambda x: -x['score'])            # 按首动率排序，起手优先最高分 starter
    sc = len(starters)
    density = 'rich' if sc >= 3 else 'normal' if sc == 2 else 'thin' if sc == 1 else 'starterless'
    return {
        'raw_hand': hand, 'starters': starters, 'supports': supports, 'bricks': bricks,
        'handtraps': handtraps, 'protections': protections, 'generics': generics,
        'has_extra_ns': has_extra_ns, 'has_bridge': has_bridge,
        'dual_use': sorted({c for c in hand if c in DUAL}),
        'starter_density': density, 'starter_count': sc,
    }


# ────────────────────────────────────────────────
# 决策树：枚举做 OTM 的可达路径 + backup
# ────────────────────────────────────────────────
def _tuners_in_hand(hand):
    """手里现成的调整（KT + 系统外），返回 [(卡, 星级)]。"""
    return [(c, LEVELS[c]) for c in hand if c in LEVELS]


def decision_tree(hp):
    """返回可达路径列表，每条 = {name, materials, uses_deck, needs_bridge, backup}。"""
    hand = hp['raw_hand']
    paths = []
    tuners = _tuners_in_hand(hand)
    has_knob = '杀手级调整曲·旋钮手' in hand
    lv3_kt = [c for c, l in tuners if l == 3 and c in KT_MONS]
    lv2_kt = [c for c, l in tuners if l == 2 and c in KT_MONS]
    lv1_lv2_hand = [c for c in hand if c in LV1_LV2_TUNERS]

    # 路径 A：3星KT + 旋钮手(1)  —— 主流
    if lv3_kt and has_knob:
        paths.append({'name': 'A.3星KT+旋钮手', 'materials': [lv3_kt[0], '杀手级调整曲·旋钮手'],
                      'uses_deck': False, 'needs_bridge': False,
                      'backup': 'HAND_SYNCHRO 已是手卡素材，天然抗灰流丽'})
    # 路径 B：starter 入场①搜/SS 补第二只（依赖卡组）
    searchers = [s['card'] for s in hp['starters']
                 if s['card'] in ('杀手级调整曲·唱片师', '杀手级调整曲·混音手',
                                   '杀手级调整曲·提示员', '杀手级调整曲同调', '同调超车')]
    if searchers:
        paths.append({'name': f'B.{searchers[0]}搜素材', 'materials': [searchers[0], '(卡组补)'],
                      'uses_deck': True, 'needs_bridge': False,
                      'backup': '吃灰流丽→改用手卡 Lv1/2 调整 HAND_SYNCHRO（见路径 E）'})
    # 路径 C：2星 + 2星
    if len(lv2_kt) >= 1 and len([c for c in lv1_lv2_hand if LEVELS.get(c) == 2]) >= 2:
        paths.append({'name': 'C.2星+2星', 'materials': lv2_kt[:1] + ['(另一2星调整)'],
                      'uses_deck': False, 'needs_bridge': False, 'backup': '同为手卡素材，抗坑'})
    # 路径 E：HAND_SYNCHRO 过坑线（3星KT + 1星手卡调整 = 4 星；不碰卡组，免疫灰流丽）
    lv1_hand = [c for c in hand if LEVELS.get(c) == 1]
    if lv3_kt and lv1_hand:
        paths.append({'name': 'E.HAND_SYNCHRO过坑', 'materials': [lv3_kt[0], lv1_hand[0]],
                      'uses_deck': False, 'needs_bridge': False,
                      'backup': '本身即 backup：不碰卡组，免疫灰流丽'})
    # 路径 D：提示员 bridge 拉系统外调整 + 1星
    if hp['has_bridge'] and has_knob:
        paths.append({'name': 'D.提示员bridge', 'materials': ['杀手级调整曲·提示员', '(SS系统外/旋钮手)'],
                      'uses_deck': True, 'needs_bridge': True,
                      'backup': '提示员①可改从手卡/墓地 SS，绕开卡组灰流丽'})
    # 路径 F：旋钮手① 额外召唤手卡【系统外】Lv3 调整(屋敷童/灰流丽/幽鬼兔) → 1+3=4
    #   旋钮手①是额外通常召唤，能上系统外调整，不需提示员 bridge、不碰卡组
    lv3_outsider = [c for c in hand if LEVELS.get(c) == 3 and c not in KT_MONS]
    if has_knob and lv3_outsider:
        paths.append({'name': 'F.旋钮手①召唤系统外', 'materials': ['杀手级调整曲·旋钮手', lv3_outsider[0]],
                      'uses_deck': False, 'needs_bridge': False,
                      'backup': '旋钮手①额外召唤手卡系统外3星，不碰卡组、不需 bridge'})
    return paths


# ────────────────────────────────────────────────
# 风险评估：提前 care 什么手坑
# ────────────────────────────────────────────────
def _recoverability(hp):
    r = 0.0; reasons = []
    if any(c in LV1_LV2_TUNERS for c in hp['raw_hand']):
        r += 0.40; reasons.append('手卡 Lv1/2 调整(HAND_SYNCHRO 过坑)')
    if hp['has_bridge']:
        r += 0.20; reasons.append('提示员可改 SS 来源')
    if hp['protections']:
        r += 0.30; reasons.append('护航盖牌(' + '/'.join(hp['protections']) + ')')
    if any(c in ('PSY骨架装备·γ', 'PSY骨架装备·δ') for c in hp['raw_hand']):
        r += 0.30; reasons.append('PSY 否定')
    return min(1.0, r), reasons


def assess_risk(hp, paths):
    """基于将要执行的动作机制，输出该 care 的手坑（期望风险排序）。"""
    uses_deck = any(p['uses_deck'] for p in paths) or True   # 入场效果几乎必从卡组搜
    care = []
    # 机制射程 → 候选威胁
    threats = set()
    if uses_deck:
        threats |= {'灰流丽'}                       # 从卡组加手/SS/送墓
    threats |= {'效果遮蒙者', '无限泡影'}            # 场上怪效果必发
    threats |= {'增殖的G', '欢聚友伴·茸茸长尾山雀'}  # 特召滚雪球
    recover, rec_reasons = _recoverability(hp)
    for t in threats:
        leth = LETHALITY_OTM.get(t, 0.25)
        meta = META_WEIGHT.get(t, 0.05)
        # 暴露的期望致命度（未计可恢复）；再乘 (1-recover) 得净风险
        net = leth * (1 - recover)
        care.append({'handtrap': t, 'lethality': leth, 'meta': meta,
                     'net_risk': round(net, 3)})
    care.sort(key=lambda x: -(x['lethality'] * x['meta']))
    return {'care_list': care, 'recoverability': round(recover, 2), 'recover_from': rec_reasons}


def step_risk(action_type, stage, in_deck_range, threat='灰流丽', recover=0.0):
    mech = 0.6 if in_deck_range else 0.2
    exposure = BASE_EXPOSURE.get(action_type, 0.25) * STAGE_FACTOR.get(stage, 0.3) * mech
    leth = LETHALITY_OTM.get(threat, 0.25)
    return round(exposure * leth * (1 - recover), 3)


def tier(risk):
    return '🟢低' if risk < 0.08 else ('🟡中' if risk < 0.20 else '🔴高')


# ────────────────────────────────────────────────
# 行为树：执行到做出 OTM（Selector 选低风险主线 + fallback）
# ────────────────────────────────────────────────
def behavior_tree(hp, paths, risk):
    if hp['starter_density'] == 'starterless':
        return {'status': 'FAIL', 'reason': 'starterless：无 engine 启动点，无法做 OTM'}
    if not paths:
        return {'status': 'FAIL', 'reason': '无可达 OTM 路径'}
    recover, _ = _recoverability(hp)
    # 效率优先排序：A主流 > C(2+2) > B搜索 > D桥接 > E过坑线（牺牲手坑当素材，仅作 backup）。
    # 过坑线 E 只在主线被手坑打断后才切，不当默认主线。
    PRIORITY = {'A': 0, 'C': 1, 'F': 2, 'B': 3, 'D': 4, 'E': 9}
    ordered = sorted(paths, key=lambda p: PRIORITY.get(p['name'][0], 5))
    main = ordered[0]
    fallbacks = ordered[1:]
    # 主线步骤（到 OTM）
    steps = []
    starter = hp['starters'][0]['card'] if hp['starters'] else main['materials'][0]
    steps.append({'act': 'NORMAL_SUMMON' if starter in NEEDS_NS else 'SPELL_ACTIVATE',
                  'card': starter, 'stage': 'init',
                  'risk': step_risk('NORMAL_SUMMON' if starter in NEEDS_NS else 'SPELL_ACTIVATE',
                                    'init', True, recover=recover)})
    if main['uses_deck']:
        steps.append({'act': 'EFFECT_ACTIVATE', 'card': starter + '①搜/SS', 'stage': 'pre_hub',
                      'risk': step_risk('EFFECT_ACTIVATE', 'pre_hub', True, recover=recover)})
    steps.append({'act': 'SYNCHRO_SUMMON', 'card': '音轨制作人 OTM', 'stage': 'pre_hub',
                  'materials': main['materials'],
                  'risk': step_risk('SYNCHRO_SUMMON', 'pre_hub', False, recover=recover)})
    steps.append({'act': 'EFFECT_ACTIVATE', 'card': 'OTM① 从卡组加手 1 张 KT 卡', 'stage': 'hub_active',
                  'risk': step_risk('EFFECT_ACTIVATE', 'hub_active', True, recover=recover)})
    path_risk = max(s['risk'] for s in steps)
    return {'status': 'OK', 'goal': '做出 OTM', 'main_path': main, 'main_steps': steps,
            'path_risk': path_risk, 'path_tier': tier(path_risk),
            'fallbacks': fallbacks}


# ────────────────────────────────────────────────
# 咒文速度（Spell Speed）— 决定能否在对方回合发动（详见 ygo_rules.md）
#   SS1: 起动/诱发效果、召唤、魔法 → 仅自己主阶段
#   SS2: 诱发即时、陷阱、手坑 → 任意时机（含对方回合）
#   SS3: 反制陷阱
# ────────────────────────────────────────────────
EFFECT_SPEED = {
    # SS1（仅自己回合）
    '杀手级调整曲·旋钮手①召唤': 1, '杀手级调整曲·唱片师①搜': 1, '杀手级调整曲·混音手①搜': 1,
    '杀手级调整曲·提示员①SS': 1, 'OTM①检索': 1, '同调超车': 1, '杀手级调整曲同调': 1,
    '点唱机酒吧③': 1, 'NS': 1, '同调召唤': 1,
    # SS2（可对方回合）
    '杀手级调整曲·削波手①': 2, '杀手级调整曲·再混音手②': 2, '锁缚龙②': 2, '红印鉴③': 2,
    '灰流丽': 2, '增殖的G': 2, '效果遮蒙者': 2, '屋敷童': 2, '幽鬼兔': 2, '调和之天救龙': 2,
    '无限泡影': 2, '墓穴的指名者': 2, 'PSY骨架装备·γ': 2, 'PSY骨架装备·δ': 2,
    # SS3（反制陷阱）
    '神之宣告': 3, '神之警告': 3, '神之密告': 3, '神之通告': 3,
}
# 对方回合唯一能"加速同调"的入口（SS2 特召+同调）
OPPONENT_TURN_SYNCHRO_ENABLER = '杀手级调整曲·削波手'


def can_activate_opponent_turn(effect_key):
    """该效果/卡能否在对方回合发动 = 速度 >= 2。"""
    return EFFECT_SPEED.get(effect_key, 1) >= 2


def opponent_turn_options(hp, board_terminals):
    """列出对方回合本方可用的牌/效果（仅 SS2/SS3）。board_terminals=已建终端列表。"""
    opts = []
    for t in board_terminals:
        if t == '锁缚龙 锁镰':
            opts.append('锁缚龙②(连锁否定破坏, SS2)')
        if t == '杀手级调整曲·再混音手':
            opts.append('再混音手②(解放→回收灰流丽+可同调, SS2)')
        if t == '杀手级调整曲·红印鉴唱片师':
            opts.append('红印鉴③(除外墓地调整→无效对方表侧卡, SS2)')
    for c in hp['raw_hand']:
        if EFFECT_SPEED.get(c, 1) >= 2:
            opts.append(f'{c}(SS{EFFECT_SPEED[c]})')
    # 对方回合追加同调的唯一素材入口
    if OPPONENT_TURN_SYNCHRO_ENABLER in hp['raw_hand']:
        opts.append('削波手①(对方主阶段特召+同调, SS2)=对方回合唯一加速同调')
    return opts


# ────────────────────────────────────────────────
# Stage 2→3：中枢 → 制作终端
#   目标：保证终端含【再混音手】(②对方回合转线/回收灰流丽=韧性核心) 的前提下，尽量做大。
#   特点：进入中枢后交互少(暴露率 hub_active 21%/terminal 11%)，不公式化，需见招拆招。
# ────────────────────────────────────────────────
# 终端优先级（再混音手为 MUST，其余按"做大"价值排序；素材见 decklist 同调线）
TERMINALS = [
    ('杀手级调整曲·再混音手', 'MUST', '混音手(2)+调整(3)→Lv5；②对方回合解放→墓地2调整(1加手1特召)+再同调=转线/回收灰流丽'),
    ('锁缚龙 锁镰',          'big',  '调整(3)+OTM(4 同调怪)→Lv7；②连锁中万能否定并破坏'),
    ('杀手级调整曲·红印鉴唱片师', 'big', '唱片师(3)+调整→Lv5；③除外墓地调整→无效对方1表侧卡'),
    ('杀手级调整曲 B2B',     'big',  '调整+同调怪→Lv10；③对方发怪效果时墓地/除外调整复活并再同调'),
    ('杀手级调整曲响度战争',  'big',  '调整+调整→Lv6；①己方其他调整不被破坏/不被作对象'),
]


SEARCHER_STARTERS = {'杀手级调整曲·唱片师', '杀手级调整曲·混音手', '杀手级调整曲·提示员',
                     '杀手级调整曲同调', '同调超车'}


def _resource_depth(hp):
    """中枢后可用素材深度（决定能做几个终端）。
    KT 靠搜索滚雪球：每个搜索型 starter 都能持续补素材，权重高于单纯铺场。"""
    d = hp['starter_count']
    d += sum(1 for s in hp['starters'] if s['card'] in SEARCHER_STARTERS)  # 搜索滚雪球
    if hp['has_extra_ns']:
        d += 1                       # 点唱机/旋钮手 额外通召（已含 supports 的点唱机，不重复计）
    if hp['has_bridge']:
        d += 1                       # 提示员 拉系统外调整
    return d


# 终端 → 关键专属素材 + 该从哪个检索点拿（以终为始）
TERMINAL_KEY_PIECE = {
    '杀手级调整曲·再混音手': ('混音手', 'OTM①加手混音手 / 同调超车展示再混音手→SS混音手'),
    '锁缚龙 锁镰':          ('Lv3调整(提示员/唱片师)', 'OTM①加手提示员 → 配 OTM(同调怪) 做 Lv7'),
    '杀手级调整曲·红印鉴唱片师': ('唱片师 + 调整', 'OTM①/点唱机③ 加手唱片师'),
    '杀手级调整曲 B2B':     ('同调怪 + 调整', '用已成的锁缚龙(同调怪) + 1 调整'),
    '杀手级调整曲响度战争':   ('两只调整', '铺两只调整即可'),
}


def plan_searches(hp, bt2):
    """Stage2→3 第一步：据【目标终端】反推每个检索点(OTM①/旋钮手②/点唱机③)该拿什么。
    以终为始——先定要做的终端，再倒推缺的素材去检索。"""
    hand = set(hp['raw_hand'])
    out = []
    for t, _, _ in bt2['terminals']:
        if t not in TERMINAL_KEY_PIECE:
            continue
        piece, how = TERMINAL_KEY_PIECE[t]
        core = piece.split('(')[0].split(' ')[0]          # 提取核心件名做"在手"粗判
        in_hand = any(core in c for c in hand)
        out.append({'terminal': t, 'key_piece': piece, 'how': how,
                    'in_hand': in_hand})
    # OTM① 首要目标：缺件中【无其他检索源替代】的优先（OTM① 只能拿 1 张，要拿最难补的）。
    # 替代源 = 同调超车(可SS素材)/点唱机③(可拉KT怪)，若在手则相应缺件可由它补。
    missing = [o for o in out if not o['in_hand']]
    alt_in_hand = {'同调超车', '点唱机酒吧“杀手级调整曲”'} & set(hand)
    has_alt = lambda o: bool(alt_in_hand) and ('同调超车' in o['how'] or '点唱机' in o['how'])
    no_alt = [o for o in missing if not has_alt(o)]
    primary = (no_alt or missing or [None])[0]
    return {'needs': out, 'otm1_primary': primary}


def build_terminals(hp):
    """行为树：目标=终端场面。必做再混音手，再按资源深度尽量做大。"""
    depth = _resource_depth(hp)
    n = 4 if depth >= 6 else 3 if depth >= 4 else 2 if depth >= 2 else 1
    chosen = TERMINALS[:n]            # [0]=再混音手 恒在内 → 保证含再混音手
    # 见招拆招：中枢后不公式化，按对方场况临场决定"做大"取舍（非固定规则）
    play_by_ear = [
        ('检索被封锁(小丑与锁鸟生效/关键搜索被灰流丽否定)',
         'OTM① 等"从卡组加手"失效→OTM 本回合无价值；改做【不依赖检索的再混音手】当终端，别强行做 OTM'),
        ('对方场上有怪/盖牌', '优先 锁缚龙 压制——做出后用②万能否定其先动；再补再混音手'),
        ('预判对方手坑', '保底再混音手(对方回合②转线) + 锁缚龙(否定)；OTM② 可 bounce 对方关键卡'),
        ('展开顺畅·无威胁', '贪心叠满至素材耗尽（再混音手→锁缚龙→红印鉴→B2B/响度战争）'),
        ('终端链被打断', 'OTM② bounce / 锁缚龙② 否定 见招拆招；优先保住再混音手落地'),
        ('需在对方回合追加同调', '补素材【只能用削波手①】(对方主阶段特召+同调)；旋钮手①NS 是慢速、对方回合不可用'),
    ]
    return {'depth': depth, 'n_terminals': n, 'terminals': chosen, 'play_by_ear': play_by_ear}


def assess_risk_hub(hp):
    """中枢后风险：暴露率低，但仍 care 否定场上终端怪效果的手坑。"""
    recover, reasons = _recoverability(hp)
    # 中枢后主要威胁：効果遮蒙者(否定场上怪效果)、无限泡影(否定怪)；阶段系数已大幅下降
    care = []
    for t in ('效果遮蒙者', '无限泡影', '灰流丽'):
        leth = LETHALITY_OTM.get(t, 0.25)
        # 中枢后阶段系数取 hub_active 0.21
        exposure = 0.25 * STAGE_FACTOR['hub_active'] * 0.6
        net = round(exposure * leth * (1 - recover), 3)
        care.append({'handtrap': t, 'net_risk': net, 'tier': tier(net)})
    return {'care': care, 'note': '中枢后暴露率低(hub_active 21%/terminal 11%)，'
            '主防効果遮蒙者否定终端怪效果；应对=锁缚龙②否定 / 响度战争①保护调整'}


# ────────────────────────────────────────────────
# Stage 4：最后收尾（set 护航/反制陷阱、留手坑反制、检查终盘）
# ────────────────────────────────────────────────
SETTABLE = {'神之宣告', '神之警告', '神之密告', '神之通告', '墓穴的指名者',
            '抹杀之指名者', '禁止令', '无限泡影', '次元障壁', '落胤与圣女'}
NEGATE_TERMINALS = {'锁缚龙 锁镰': '连锁万能否定并破坏',
                    '杀手级调整曲·红印鉴唱片师': '无效对方 1 表侧卡',
                    '杀手级调整曲 B2B': '对方怪效果时复活调整再同调'}


def stage4_closing(hp, bt2):
    to_set = [c for c in hp['protections'] if c in SETTABLE]
    # 留守手坑（对方回合反制）；双用手坑可能已作素材，标注"若未消耗"
    kept = []
    for h in hp['handtraps']:
        note = '（若未作素材则留守）' if h['dual_use'] else ''
        kept.append(h['card'] + note)
    terms = [t[0] for t in bt2['terminals']]
    has_remix = '杀手级调整曲·再混音手' in terms
    negates = [(t, NEGATE_TERMINALS[t]) for t in terms if t in NEGATE_TERMINALS]
    opp_opts = opponent_turn_options(hp, terms)
    checks = {
        '再混音手在场(对方回合转线/回收)': '✓' if has_remix else '✗ 未保底，韧性不足',
        '否定/干扰终端数': len(negates),
        '盖牌保护数': len(to_set),
        '留守手坑数': len(kept),
    }
    return {'to_set': to_set, 'kept_handtraps': kept, 'negates': negates,
            'checks': checks, 'opponent_turn_options': opp_opts}


# ────────────────────────────────────────────────
# 实时状态驱动：next_action(state) —— 据当前完整状态判断处于状态机哪一步，给出"下一个动作"
#   输入 state: {hand, field(我方场上怪), grave, extra(额外卡组剩余)}
#   输出: 单个下一动作(出哪张/同调哪只/发动哪个效果) + stage + 缘由
# ────────────────────────────────────────────────
KT_HUB_NAME = '杀手级调整曲·音轨制作人'
KT_TERMINALS_SET = {'锁缚龙 锁镰', '杀手级调整曲·再混音手', '杀手级调整曲 B2B',
                    '杀手级调整曲响度战争', '杀手级调整曲·噼啪削波手', '杀手级调整曲·红印鉴唱片师'}


def _tuners(names):
    return [(c, LEVELS[c]) for c in names if c in LEVELS]


def _next_target(card, hand, field, grave):
    """检索/特召类动作的【具体目标】（以终为始：看当前缺什么终端素材）。
    返回 (目标动作描述, 目标卡名)；无检索效果返回 (None, None)。"""
    field_kt = [c for c in field if c in KT_MONS]
    has_3star_kt = any(LEVELS.get(c) == 3 for c in field if c in KT_MONS)
    has_mix = '杀手级调整曲·混音手' in (hand + field + grave)
    # 缺件判断：要做 OTM 缺 Lv1 补星；做再混音手缺混音手；做锁缚龙缺提示员/Lv3
    if card == '同调超车':
        # 展示额外卡组同调怪 → 特召其卡面写明的素材
        if not has_mix:
            return ('展示「再混音手」→ 特召 混音手（凑再混音手素材）', '杀手级调整曲·混音手')
        return ('展示「OTM」→ 加手/特召 旋钮手（补 OTM 1 星）', '杀手级调整曲·旋钮手')
    if card == '杀手级调整曲同调':
        return ('从卡组加手 提示员（做锁缚龙的 Lv3 调整）', '杀手级调整曲·提示员')
    if card == '杀手级调整曲·唱片师':       # ①搜非3星KT：旋钮手/混音手/削波手
        if has_3star_kt:
            return ('入场① 搜 旋钮手（补 OTM 1 星）', '杀手级调整曲·旋钮手')
        return ('入场① 搜 混音手（为再混音手）', '杀手级调整曲·混音手')
    if card == '杀手级调整曲·混音手':       # ①搜非2星KT：旋钮手/唱片师/提示员
        return ('入场① 搜 提示员（系统外 bridge / 做锁缚龙）', '杀手级调整曲·提示员')
    if card == '杀手级调整曲·提示员':       # ①SS任意调整
        return ('入场① 从卡组 SS 唱片师（可再搜、做再混音手 Lv3 素材）', '杀手级调整曲·唱片师')
    if card == '杀手级调整曲·旋钮手':       # ①额外召唤手卡1只调整
        lv3_hand = [c for c in hand if LEVELS.get(c) == 3]
        if lv3_hand:
            return (f'① 额外召唤手卡 {lv3_hand[0]}（系统外 Lv3，配旋钮手做 OTM）', lv3_hand[0])
        return ('① 额外召唤手卡 1 只调整（凑 OTM 素材）', None)
    if card == KT_HUB_NAME:                 # OTM①
        if not has_mix:
            return ('① 从卡组加手 混音手（为再混音手）', '杀手级调整曲·混音手')
        return ('① 从卡组加手 提示员（为锁缚龙）', '杀手级调整曲·提示员')
    return (None, None)


def _terminal_plan(field, hand, grave, terms_on):
    """OTM 在场后，据可用资源列出目标终端规划（保底再混音手 + 可做大项）。"""
    plan = []
    if '杀手级调整曲·再混音手' not in terms_on:
        plan.append('★再混音手(混音手+调整) — 保底韧性，②对方回合回收灰流丽')
    if '锁缚龙 锁镰' not in terms_on:
        plan.append('锁缚龙(OTM/同调怪+3星调整) — 万能否定')
    plan.append('提示员① SS 灰流丽/系统外 — 当素材，对方回合再混音手②回手当手坑(一鱼两吃)')
    plan.append('B2B / 红印鉴 / 响度战争 — 资源充足时叠大')
    return plan


def _short(c):
    return c.replace('杀手级调整曲·', '').replace('杀手级调整曲', 'KT')


def next_action(state):
    hand = state.get('hand', [])
    field = state.get('field', [])
    grave = state.get('grave', [])
    field_kt = [c for c in field if c in KT_MONS]
    otm_on = KT_HUB_NAME in field
    terms_on = [c for c in field if c in KT_TERMINALS_SET]
    hp = recognize(hand)

    # Stage 0：手牌思考（密度 / starter / 该 care 的手坑）——开局/场上空时呈现
    care = []
    if not field:
        rk = assess_risk(hp, decision_tree(hp))
        care = [f"{_short(c['handtrap'])}{tier(c['net_risk'])}" for c in rk['care_list'][:2]]
    hand_read = {
        'density': hp['starter_density'],
        'starters': [f"{_short(s['card'])}({s['tier']})" for s in hp['starters']],
        'care': care,
    }

    def A(stage_no, stage, action, card=None, materials=None, search=None, why='', plan=None, chain=None):
        return {'stage_no': stage_no, 'stage': stage, 'action': action, 'card': card,
                'materials': materials or [], 'search': search, 'why': why,
                'hand_read': hand_read, 'terminal_plan': plan or [], 'chain': chain or []}

    # ── Stage 3：OTM 在场 → 做终端（据新手牌规划：保底再混音手 → 锁缚龙 → 做大）──
    if otm_on:
        lv3_field = [c for c, l in _tuners(field) if l == 3 and c != KT_HUB_NAME]
        lv3_hand = [c for c, l in _tuners(hand) if l == 3]
        mix_avail = '杀手级调整曲·混音手' in (field + hand + grave)
        plan = _terminal_plan(field, hand, grave, terms_on)
        if '杀手级调整曲·再混音手' not in terms_on and mix_avail and (lv3_field or lv3_hand):
            return A(3, '构建终端', '同调召唤', '杀手级调整曲·再混音手',
                     ['杀手级调整曲·混音手(2)', '3星调整(3)'], plan=plan,
                     why='★保底再混音手：②对方回合解放→回收灰流丽/转线（韧性核心）')
        if '锁缚龙 锁镰' not in terms_on and lv3_field:
            return A(3, '构建终端', '同调召唤', '锁缚龙 锁镰',
                     [KT_HUB_NAME + '(4 同调怪)', lv3_field[0] + '(3)'], plan=plan,
                     why='万能否定终端：②连锁中否定并破坏')
        return A(4, '最后收尾', '盖放/留守', plan=plan,
                 why='终端已立：set 护航 + 留手坑(SS2/3)对方回合用')

    # ── 有终端在场、无在场 OTM → Stage 4 收尾 ──
    if terms_on and not otm_on:
        has_remix = '杀手级调整曲·再混音手' in terms_on
        return A(4, '最后收尾', '盖放/留守',
                 why=f'终端已立（{"、".join(_short(t) for t in terms_on)}）：set 护航 + 留手坑(SS2/3)对方回合用'
                     + ('' if has_remix else '；注意未保底再混音手，韧性偏低'))

    # ── 有 KT 怪在场、无 OTM → 凑 4 星做 OTM（OTM 同调时双检索）──
    if field_kt and not otm_on:
        f3 = [c for c, l in _tuners(field) if l >= 3]
        f2 = [c for c, l in _tuners(field) if l == 2]
        h1 = [c for c, l in _tuners(hand) if l == 1]
        h2 = [c for c, l in _tuners(hand) if l == 2]
        otm_tgt = _next_target(KT_HUB_NAME, hand, field, grave)[0]
        # OTM 登场瞬间的【自排连锁】(SEGOC)：OTM① + (若旋钮手作素材)旋钮手②，同时触发、倒序结算
        def otm_chain(uses_knob):
            ch = []
            if uses_knob:
                ch.append({'seq': 'C1', 'card': '旋钮手②', 'trigger': '作同调素材送墓',
                           'target': '看对方手卡 → 加手 1 张 KT 魔陷 / 或 对方墓地 1 卡回卡组底'})
            ch.append({'seq': f'C{len(ch)+1}', 'card': 'OTM①', 'trigger': '特召登场',
                       'target': (otm_tgt or '').lstrip('① ')})
            return ch
        if f3 and h1:
            uses_knob = '旋钮手' in h1[0]
            return A(2, '转入中枢', '同调召唤', KT_HUB_NAME,
                     [f3[0] + '(3)', h1[0] + '(1,HAND_SYNCHRO)'],
                     search='OTM ' + otm_tgt, chain=otm_chain(uses_knob),
                     why='合计 4 星做出 OTM；登场瞬间自排连锁，旋钮手②与 OTM① 各找各的')
        if f2 and h2:
            return A(2, '转入中枢', '同调召唤', KT_HUB_NAME,
                     [f2[0] + '(2)', h2[0] + '(2,HAND_SYNCHRO)'],
                     search='OTM ' + otm_tgt, chain=otm_chain(False), why='2+2 凑 4 星做 OTM')
        eff_card = field_kt[0]
        tgt = _next_target(eff_card, hand, field, grave)[0]
        return A(1, '启动规划', '发动效果', eff_card + '①', search=tgt,
                 why='先发动入场效果补齐 OTM 素材（凑合计 4 星）')

    # ── 场上空 → Stage 1 启动 ──
    if not field:
        if hp['starters']:
            best = hp['starters'][0]
            atype = '发动魔法' if best['card'] in KT_SPELLS else '通常召唤'
            tgt = _next_target(best['card'], hand, field, grave)[0]
            return A(1, '启动规划', atype, best['card'], search=tgt,
                     why=f'最高分启动点(首动率 {best["score"]})；先动抗性高的点 care 手坑 → 目标连到 OTM')
        return A(0, '手牌规划', '等待', why='手牌无 KT 启动点；考虑护航/手坑留守')
        return A('启动规划', '等待', why='手牌无 KT 启动点')

    return A(0, '—', '等待', why='当前状态无明确下一步，可参考完整规划')


# ────────────────────────────────────────────────
# 主入口
# ────────────────────────────────────────────────
def plan(hand):
    hp = recognize(hand)
    paths = decision_tree(hp)
    risk = assess_risk(hp, paths)
    bt = behavior_tree(hp, paths, risk)
    return hp, paths, risk, bt


def pretty(hand):
    hp, paths, risk, bt = plan(hand)
    print('=' * 64)
    print('开手:', ' / '.join(hand))
    print(f'[Stage0] density={hp["starter_density"]}  starters='
          + ','.join(f'{s["card"].replace("杀手级调整曲·","")}({s["tier"]})' for s in hp['starters'])
          + f'  bridge={hp["has_bridge"]} extra_ns={hp["has_extra_ns"]}')
    print(f'[风险评估] 可恢复性={risk["recoverability"]} ({", ".join(risk["recover_from"]) or "无过坑保险"})')
    print('  提前 care 手坑(按威胁排序):')
    for c in risk['care_list'][:4]:
        print(f'    - {c["handtrap"]}: 致命度{c["lethality"]} 净风险{c["net_risk"]} {tier(c["net_risk"])}')
    print(f'[决策树] 可达 OTM 路径 {len(paths)} 条:')
    for p in paths:
        print(f'    · {p["name"]}  素材={p["materials"]}  碰卡组={p["uses_deck"]}  backup: {p["backup"]}')
    print('[行为树] 目标=做出 OTM')
    if bt['status'] != 'OK':
        print('   ✗', bt['reason']); return
    print(f'   主线={bt["main_path"]["name"]}  路径风险={bt["path_risk"]} {bt["path_tier"]}')
    for i, s in enumerate(bt['main_steps'], 1):
        extra = f' 素材={s.get("materials")}' if s.get('materials') else ''
        print(f'     {i}. [{s["act"]}] {s["card"]} @{s["stage"]}  risk={s["risk"]} {tier(s["risk"])}{extra}')
    if bt['fallbacks']:
        print('   fallback 顺序:', ' → '.join(p['name'] for p in bt['fallbacks']))
    if bt['status'] != 'OK':
        return
    # ── Stage 2→3：中枢 → 终端 ──
    bt2 = build_terminals(hp)
    risk2 = assess_risk_hub(hp)
    print('[Stage2→3] 中枢 → 制作终端（见招拆招）')
    print(f'   素材深度={bt2["depth"]} → 预期终端数≈{bt2["n_terminals"]}')
    print('   行为树目标(必含再混音手，尽量做大):')
    for c, kind, eff in bt2['terminals']:
        tag = '★必做' if kind == 'MUST' else '＋做大'
        print(f'     [{tag}] {c.replace("杀手级调整曲·","").replace("杀手级调整曲","KT")} — {eff}')
    print('   决策树·见招拆招:')
    for cond, act in bt2['play_by_ear']:
        print(f'     · 若[{cond}] → {act}')
    print(f'   中枢后风险: ' + '，'.join(f'{c["handtrap"]}{c["tier"]}' for c in risk2['care']))
    print(f'     {risk2["note"]}')


if __name__ == '__main__':
    # 示例手牌
    tests = [
        ['杀手级调整曲·提示员', '点唱机酒吧“杀手级调整曲”', '增殖的G', '效果遮蒙者', '落胤与圣女'],
        ['屋敷童', '杀手级调整曲·混音手', '杀手级调整曲·旋钮手', '神之警告', '杀手级调整曲·唱片师'],
        ['灰流丽', '增殖的G', '无限泡影', '落胤与圣女', '强欲而贪欲之壶'],   # starterless
    ]
    for h in tests:
        pretty(h)
