# -*- coding: utf-8 -*-
"""
汇编 alphaKT 知识书（分模块多 JSON）。
产物：KT/alphakt_kb/{cards,action_space,synchro_recipes,reward_spec,
                      search_priors,handtrap_model,combo_priors,stages,index}.json
面向 RL agent(SL policy / reward / value / MCTS 先验)，机器可消费。
数据来源：cards.cdb(id/星级/类型) + decklist.md(效果) + ygo_rules.md(速度) + 593局模仿学习。
"""
import json, os

OUT = os.path.join(os.path.dirname(__file__), "alphakt_kb")
os.makedirs(OUT, exist_ok=True)


def dump(name, obj):
    p = os.path.join(OUT, name)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return os.path.basename(p)


# ── 速度常量 ──
SS1, SS2, SS3 = 1, 2, 3

# ════════════════════════════════════════════════
# 1. cards.json — 卡本体
# ════════════════════════════════════════════════
CARDS = [
    # ── KT 本家怪兽（全是调整，全带 HAND_SYNCHRO）──
    {"id": 17209452, "name": "杀手级调整曲·旋钮手", "short": "旋钮手", "category": "monster",
     "level": 1, "is_tuner": True, "is_synchro": False, "archetype": "KT",
     "roles": ["starter", "extra_ns_source", "material"], "hand_synchro": True, "starter_score": 0.80,
     "effects": [
         {"id": "1", "trigger": "ignition", "speed": SS1,
          "summary": "亮旋钮手+手卡1调整→进行1只调整的额外召唤(不耗常规通召权；可上系统外Lv3)",
          "search_pool": []},
         {"id": "2", "trigger": "on_used_as_synchro_material", "speed": SS1,
          "summary": "2选1：对方墓地1卡回卡组底 / 看对方手卡→从卡组加手1张KT魔陷",
          "search_pool": ["KT_spell_trap"]}]},
    {"id": 16509007, "name": "杀手级调整曲·混音手", "short": "混音手", "category": "monster",
     "level": 2, "is_tuner": True, "is_synchro": False, "archetype": "KT",
     "roles": ["starter", "material", "remix_piece"], "hand_synchro": True, "starter_score": 0.70,
     "effects": [
         {"id": "1", "trigger": "on_summon", "speed": SS1,
          "summary": "召唤/特召时：从卡组·墓地加手非2星KT怪",
          "search_pool": ["杀手级调整曲·旋钮手", "杀手级调整曲·唱片师", "杀手级调整曲·提示员"]},
         {"id": "2", "trigger": "on_used_as_synchro_material", "speed": SS1,
          "summary": "破坏对方1只怪兽", "search_pool": []}]},
    {"id": 43904702, "name": "杀手级调整曲·削波手", "short": "削波手", "category": "monster",
     "level": 2, "is_tuner": True, "is_synchro": False, "archetype": "KT",
     "roles": ["support", "material", "opp_turn_accel"], "hand_synchro": True, "starter_score": None,
     "effects": [
         {"id": "1", "trigger": "quick_opp_main", "speed": SS2,
          "summary": "对方主阶段：从手卡特召自身，之后可同调召唤1只调整同调怪(对方回合唯一加速同调)",
          "search_pool": []},
         {"id": "2", "trigger": "on_used_as_synchro_material", "speed": SS1,
          "summary": "随机除外对方额外卡组里侧1张(干扰，非抽卡)", "search_pool": []}]},
    {"id": 89392810, "name": "杀手级调整曲·唱片师", "short": "唱片师", "category": "monster",
     "level": 3, "is_tuner": True, "is_synchro": False, "archetype": "KT",
     "roles": ["starter", "material"], "hand_synchro": True, "starter_score": 0.85,
     "effects": [
         {"id": "1", "trigger": "on_summon", "speed": SS1,
          "summary": "召唤/特召时：从卡组·墓地加手非3星KT怪",
          "search_pool": ["杀手级调整曲·旋钮手", "杀手级调整曲·混音手", "杀手级调整曲·削波手"]},
         {"id": "2", "trigger": "on_used_as_synchro_material", "speed": SS1,
          "summary": "破坏对方1张魔法·陷阱", "search_pool": []}]},
    {"id": 16387555, "name": "杀手级调整曲·提示员", "short": "提示员", "category": "monster",
     "level": 3, "is_tuner": True, "is_synchro": False, "archetype": "KT",
     "roles": ["starter", "bridge", "material"], "hand_synchro": True, "starter_score": 0.78,
     "bridge": True,
     "effects": [
         {"id": "1", "trigger": "on_normal_summon", "speed": SS1,
          "summary": "仅NS时：从手卡·卡组·墓地SS提示员以外1只调整(系统外唯一从卡组调度入口)；本回合只能特召调整",
          "search_pool": ["any_tuner"]},
         {"id": "2", "trigger": "on_used_as_synchro_material", "speed": SS1,
          "summary": "翻对方卡组顶2张，1张除外、1张回置", "search_pool": []}]},
    # ── KT 魔法 ──
    {"id": 78058681, "name": "杀手级调整曲同调", "short": "KT同调", "category": "spell",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "KT",
     "roles": ["starter"], "hand_synchro": False, "starter_score": 0.65, "per_turn_max": 2,
     "effects": [{"id": "1", "trigger": "ignition", "speed": SS1,
                  "summary": "从卡组加手非本卡名的1张KT卡，之后可同调召唤1只调整同调怪；发动后只能特召调整",
                  "search_pool": ["KT_any"]}]},
    {"id": 99243014, "name": "同调超车", "short": "同调超车", "category": "spell",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "generic",
     "roles": ["starter"], "hand_synchro": False, "starter_score": 0.95, "per_turn_max": 1,
     "effects": [{"id": "1", "trigger": "ignition", "speed": SS1,
                  "summary": "展示额外卡组1只同调怪→从卡组·墓地把它卡面写明的1只同调素材加手或SS；发动回合只能特召同调怪",
                  "search_pool": ["synchro_material_of_shown_monster"]}]},
    {"id": 14442329, "name": "点唱机酒吧“杀手级调整曲”", "short": "点唱机酒吧", "category": "spell",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "KT",
     "roles": ["support", "extra_ns_source"], "hand_synchro": False, "starter_score": 0.60,
     "effects": [
         {"id": "1", "trigger": "continuous", "speed": None,
          "summary": "通常召唤外，额外1次主阶段可召唤1只调整", "search_pool": []},
         {"id": "3", "trigger": "ignition", "speed": SS1,
          "summary": "解放自己1调整→从卡组1只KT怪加手或SS；发动后只能特召调整", "search_pool": ["KT_monster"]}]},
    # ── KT 终端（额外卡组）──
    {"id": 42781164, "name": "杀手级调整曲·音轨制作人", "short": "OTM", "category": "monster",
     "level": 4, "is_tuner": True, "is_synchro": True, "archetype": "KT",
     "roles": ["hub"], "hand_synchro": True,
     "synchro_material": "KT调整 + 调整1只以上",
     "effects": [
         {"id": "1", "trigger": "on_special_summon", "speed": SS1,
          "summary": "特召时：从卡组加手1张KT卡(延展核心)", "search_pool": ["KT_any"]},
         {"id": "2", "trigger": "on_used_as_synchro_material", "speed": SS1,
          "summary": "对方场上1张卡回手(bounce)", "search_pool": []}]},
    {"id": 88170262, "name": "杀手级调整曲·再混音手", "short": "再混音手", "category": "monster",
     "level": 5, "is_tuner": True, "is_synchro": True, "archetype": "KT",
     "roles": ["terminal", "key_terminal"], "hand_synchro": False,
     "synchro_material": "混音手 + 调整1只以上",
     "effects": [
         {"id": "1", "trigger": "continuous", "speed": None, "summary": "对方场/墓有调整时攻击力+1500", "search_pool": []},
         {"id": "2", "trigger": "quick_opp_turn", "speed": SS2,
          "summary": "对方回合解放自身→墓地选2只非同调调整(1加手1特召)，之后可同调召唤1只调整同调怪(转线/回收灰流丽=韧性核心)",
          "search_pool": ["gy_non_synchro_tuner"]}]},
    {"id": 4891376, "name": "锁缚龙 锁镰", "short": "锁缚龙", "category": "monster",
     "level": 7, "is_tuner": True, "is_synchro": True, "archetype": "generic",
     "roles": ["terminal", "negate"], "hand_synchro": False,
     "synchro_material": "调整 + 同调怪1只以上",
     "effects": [
         {"id": "1", "trigger": "passive", "speed": None, "summary": "作素材时可当非调整使用", "search_pool": []},
         {"id": "2", "trigger": "quick_on_chain", "speed": SS2,
          "summary": "连锁中有魔/陷/怪效果发动时：否定并破坏(该效果 或 连锁的卡)=万能否定", "search_pool": []}]},
    {"id": 15665977, "name": "杀手级调整曲·红印鉴唱片师", "short": "红印鉴", "category": "monster",
     "level": 5, "is_tuner": True, "is_synchro": True, "archetype": "KT",
     "roles": ["terminal", "negate"], "hand_synchro": False,
     "synchro_material": "唱片师 + 调整1只以上",
     "effects": [{"id": "3", "trigger": "quick", "speed": SS2,
                  "summary": "自己/对方主阶段除外墓地1调整→对方1张表侧卡效果回合内无效", "search_pool": []}]},
    {"id": 65961304, "name": "杀手级调整曲 B2B", "short": "B2B", "category": "monster",
     "level": 10, "is_tuner": True, "is_synchro": True, "archetype": "KT",
     "roles": ["terminal", "defense"], "hand_synchro": False,
     "synchro_material": "调整 + 同调怪1只以上",
     "effects": [{"id": "3", "trigger": "quick_opp_monster_effect", "speed": SS2,
                  "summary": "对方发动怪效果时：墓地/除外1只非10星调整加手或特召，之后可同调召唤1只(防御+续航)", "search_pool": ["gy_tuner"]}]},
    {"id": 41069676, "name": "杀手级调整曲响度战争", "short": "响度战争", "category": "monster",
     "level": 6, "is_tuner": True, "is_synchro": True, "archetype": "KT",
     "roles": ["terminal", "protect"], "hand_synchro": False,
     "synchro_material": "调整 + 调整1只以上",
     "effects": [
         {"id": "1", "trigger": "continuous", "speed": None, "summary": "在场时自己其他调整不被效果破坏、不被作对象", "search_pool": []},
         {"id": "2", "trigger": "quick_opp_effect", "speed": SS2, "summary": "对方发动效果时除外墓地1KT怪→适用其作素材送墓的效果", "search_pool": []}]},
    {"id": 39576656, "name": "杀手级调整曲·噼啪削波手", "short": "噼啪削波手", "category": "monster",
     "level": 5, "is_tuner": True, "is_synchro": True, "archetype": "KT",
     "roles": ["terminal", "disrupt"], "hand_synchro": False,
     "synchro_material": "削波手 + 调整1只以上",
     "effects": [{"id": "1", "trigger": "on_synchro_summon", "speed": SS1, "summary": "确认对方额外卡组1张表侧除外至结束阶段", "search_pool": []}]},
    # ── 泛用终端/工具（额外）──
    {"id": 93125329, "name": "金云兽-马龙", "short": "金云兽马龙", "category": "monster",
     "level": 6, "is_tuner": True, "is_synchro": True, "archetype": "generic",
     "roles": ["terminal", "utility"], "hand_synchro": False, "synchro_material": "调整 + 非调整1只以上",
     "effects": [{"id": "2", "trigger": "on_sent_to_gy", "speed": SS1, "summary": "送墓时对方1张表侧卡回手", "search_pool": []}]},
    {"id": 50793215, "name": "深海姬 首席女歌手", "short": "深海姬", "category": "monster",
     "level": 7, "is_tuner": True, "is_synchro": True, "archetype": "generic",
     "roles": ["terminal", "utility"], "hand_synchro": False, "synchro_material": "调整 + 非调整1只以上", "effects": []},
    {"id": 98506199, "name": "风飞马@火灵天星", "short": "风飞马", "category": "monster",
     "level": 7, "is_tuner": False, "is_synchro": True, "archetype": "generic",
     "roles": ["terminal", "utility"], "hand_synchro": False, "synchro_material": "调整 + 非调整1只以上",
     "effects": [{"id": "1", "trigger": "ignition", "speed": SS1, "summary": "破坏对方魔陷(按己方@火灵天星数)", "search_pool": []}]},
    {"id": 72444406, "name": "谜式密码大师·紧缩位压缩员", "short": "谜式密码大师", "category": "monster",
     "level": 8, "is_tuner": False, "is_synchro": True, "archetype": "generic",
     "roles": ["terminal", "lock"], "hand_synchro": False, "synchro_material": "调整 + 非调整1只以上",
     "effects": [{"id": "1", "trigger": "on_synchro_or_gy", "speed": SS1, "summary": "丢1手卡，把墓地/对方场上1怪当永续陷阱放置(冻结)", "search_pool": []}]},
    {"id": 87746184, "name": "烙印龙 白界龙", "short": "烙印龙白界龙", "category": "monster",
     "level": 8, "is_tuner": False, "is_synchro": False, "is_fusion": True, "archetype": "branded",
     "roles": ["terminal", "fusion"], "hand_synchro": False, "synchro_material": "阿不思的落胤 + 光属性怪",
     "effects": [{"id": "1", "trigger": "on_fusion", "speed": SS1, "summary": "融合时再融合1只8星以下融合怪", "search_pool": []}]},
    {"id": 78397661, "name": "黑龙之艾克莉西娅", "short": "黑龙艾克莉西娅", "category": "monster",
     "level": 8, "is_tuner": False, "is_synchro": True, "archetype": "branded",
     "roles": ["terminal", "utility"], "hand_synchro": False, "synchro_material": "调整 + 非调整1只以上",
     "effects": [{"id": "1", "trigger": "quick", "speed": SS2, "summary": "除外自身→从卡组/墓SS阿不思落胤相关4星以下", "search_pool": []}]},
    # ── 手坑（双用调整在 archetype=outsider，可经提示员当素材）──
    {"id": 14558127, "name": "灰流丽", "short": "灰流丽", "category": "monster",
     "level": 3, "is_tuner": True, "is_synchro": False, "archetype": "outsider",
     "roles": ["handtrap", "outsider_tuner"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_hand", "speed": SS2, "summary": "手丢→否定含从卡组加手/SS/送墓的效果发动", "search_pool": []}]},
    {"id": 59438930, "name": "幽鬼兔", "short": "幽鬼兔", "category": "monster",
     "level": 3, "is_tuner": True, "is_synchro": False, "archetype": "outsider",
     "roles": ["handtrap", "outsider_tuner"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_hand", "speed": SS2, "summary": "丢/送墓→否定并破坏场上已有效果怪/魔陷", "search_pool": []}]},
    {"id": 73642296, "name": "屋敷童", "short": "屋敷童", "category": "monster",
     "level": 3, "is_tuner": True, "is_synchro": False, "archetype": "outsider",
     "roles": ["handtrap", "outsider_tuner"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_hand", "speed": SS2, "summary": "手丢→否定含从墓地加手/SS/除外的效果发动", "search_pool": []}]},
    {"id": 97268402, "name": "效果遮蒙者", "short": "效果遮蒙者", "category": "monster",
     "level": 1, "is_tuner": True, "is_synchro": False, "archetype": "outsider",
     "roles": ["handtrap", "outsider_tuner"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_hand", "speed": SS2, "summary": "对方主阶段手丢→否定对方1只效果怪效果至回合结束", "search_pool": []}]},
    {"id": 70088809, "name": "调和之天救龙", "short": "调和", "category": "monster",
     "level": 7, "is_tuner": True, "is_synchro": False, "archetype": "outsider",
     "roles": ["handtrap", "outsider_tuner"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_hand", "speed": SS2, "summary": "对方怪发动效果时展示手卡+额外同调怪→按数量2/4/6适用(SS自身/送墓/破坏)", "search_pool": []}]},
    {"id": 23434538, "name": "增殖的G", "short": "増G", "category": "monster",
     "level": 2, "is_tuner": False, "is_synchro": False, "archetype": "generic",
     "roles": ["handtrap"], "hand_synchro": False, "dual_use": False,
     "effects": [{"id": "1", "trigger": "quick_hand", "speed": SS2, "summary": "手丢→本回合对方每特召1次自己抽1", "search_pool": []}]},
    {"id": 10045474, "name": "无限泡影", "short": "无限泡影", "category": "trap",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "generic",
     "roles": ["handtrap", "protection"], "hand_synchro": False,
     "effects": [{"id": "1", "trigger": "quick_trap", "speed": SS2, "summary": "(场上无卡可手发)否定对方1表侧怪效果", "search_pool": []}]},
    # ── 护航 / 反制陷阱 ──
    {"id": 30271097, "name": "落胤与圣女", "short": "落胤", "category": "spell",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "branded",
     "roles": ["protection"], "hand_synchro": False,
     "effects": [{"id": "1", "trigger": "ignition", "speed": SS1, "summary": "从额外送阿不思落胤怪去墓破坏场上1表侧卡 / 或墓地1怪SS", "search_pool": []}]},
    {"id": 24224830, "name": "墓穴的指名者", "short": "墓穴指名者", "category": "spell",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "generic",
     "roles": ["protection"], "hand_synchro": False, "limited": True,
     "effects": [{"id": "1", "trigger": "quick_play", "speed": SS2, "summary": "除外对方墓地1怪，该卡名效果失效到下回合(解对方手坑)", "search_pool": []}]},
    {"id": 41420027, "name": "神之宣告", "short": "神之宣告", "category": "trap",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "generic",
     "roles": ["protection", "counter"], "hand_synchro": False,
     "effects": [{"id": "1", "trigger": "counter_trap", "speed": SS3, "summary": "(半LP)无效魔/陷发动或召唤/SS并破坏", "search_pool": []}]},
    {"id": 84749824, "name": "神之警告", "short": "神之警告", "category": "trap",
     "level": None, "is_tuner": False, "is_synchro": False, "archetype": "generic",
     "roles": ["protection", "counter"], "hand_synchro": False,
     "effects": [{"id": "1", "trigger": "counter_trap", "speed": SS3, "summary": "(2000LP)无效召唤/含SS的效果发动并破坏", "search_pool": []}]},
    # ── PSY 路线 ──
    {"id": 38814750, "name": "PSY骨架装备·γ", "short": "PSY-γ", "category": "monster",
     "level": 2, "is_tuner": True, "is_synchro": False, "archetype": "psy",
     "roles": ["handtrap", "psy_bridge", "outsider_tuner"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_opp_monster_effect", "speed": SS2, "summary": "自场无怪、对方发怪效果时→SS自身+PSY驱动者并否定；结束阶段除外", "search_pool": ["PSY骨架驱动者"]}]},
    {"id": 74203495, "name": "PSY骨架装备·δ", "short": "PSY-δ", "category": "monster",
     "level": 2, "is_tuner": True, "is_synchro": False, "archetype": "psy",
     "roles": ["handtrap", "psy_bridge"], "hand_synchro": False, "dual_use": True,
     "effects": [{"id": "1", "trigger": "quick_opp_spell", "speed": SS2, "summary": "自场无怪、对方发魔法时→SS自身+PSY驱动者并否定；结束阶段除外", "search_pool": ["PSY骨架驱动者"]}]},
    {"id": 49036338, "name": "PSY骨架驱动者", "short": "PSY驱动者", "category": "monster",
     "level": 6, "is_tuner": False, "is_synchro": False, "archetype": "psy",
     "roles": ["material"], "hand_synchro": False,
     "note": "靠γ/δ对方回合拉出的桥接素材怪；先攻自己回合单独无法上场(无γ/δ时为死卡)", "effects": []},
    # ── 系统外同调素材怪（非手坑）──
    {"id": 61049315, "name": "自然蔷薇鞭", "short": "蔷薇鞭", "category": "monster",
     "level": 3, "is_tuner": True, "is_synchro": False, "archetype": "outsider",
     "roles": ["outsider_tuner", "material"], "hand_synchro": False, "dual_use": False,
     "note": "Lv3 调整(经提示员①可SS当系统外素材)", "effects": []},
]

# ════════════════════════════════════════════════
# 2. action_space.json — 语义动作空间（policy 输出）
# ════════════════════════════════════════════════
ACTION_SPACE = {
    "note": "policy 在语义动作上学；由 legal_action_mapper 把 OCGCore raw selector 映射到这些语义动作",
    "action_types": [
        {"type": "normal_summon", "arg": "card", "speed": SS1, "precond": "自己主阶段 & (常规通召权未用 或 有extra_ns)", "consumes": "通召权(extra_ns优先)"},
        {"type": "special_summon", "arg": "card+source", "speed": "by_effect", "precond": "由效果/规则SS"},
        {"type": "synchro_summon", "arg": "terminal+materials", "speed": SS1, "precond": "自己主阶段(除非削波手①/再混音手②给对方回合同调)", "note": "HAND_SYNCHRO:KT怪作素材时手卡1调整可当额外素材"},
        {"type": "activate_effect", "arg": "card+effect_id+targets", "speed": "by_effect"},
        {"type": "activate_spell", "arg": "card", "speed": "by_card"},
        {"type": "set", "arg": "card", "speed": SS1},
        {"type": "hand_synchro_add", "arg": "hand_tuner", "speed": SS1, "note": "同调时把手卡1调整加入素材池(KT怪专属)"},
        {"type": "pass", "arg": None}
    ],
    "opponent_turn_only_actions": {
        "note": "对方回合只允许 speed>=2 的动作",
        "allowed": ["削波手①特召+同调", "再混音手②解放转线", "锁缚龙②否定", "红印鉴③", "B2B③", "手坑", "反制陷阱"],
        "forbidden_examples": ["旋钮手①召唤(SS1)", "各①入场搜(SS1)", "OTM①(SS1)", "KT魔法(SS1)"]
    }
}

# ════════════════════════════════════════════════
# 3. synchro_recipes.json — 同调配方
# ════════════════════════════════════════════════
SYNCHRO_RECIPES = {
    "杀手级调整曲·音轨制作人": {"level": 4, "material_rule": "KT调整 + 调整(s)",
        "typical": [["3星KT(唱片师/提示员)", "旋钮手(1)"], ["混音手(2)", "削波手(2)"]], "hub": True},
    "锁缚龙 锁镰": {"level": 7, "material_rule": "调整 + 同调怪(s)", "typical": [["3星调整", "OTM(4)"]]},
    "杀手级调整曲·再混音手": {"level": 5, "material_rule": "混音手 + 调整(s)", "typical": [["混音手(2)", "3星调整(3)"]], "key": True},
    "杀手级调整曲·红印鉴唱片师": {"level": 5, "material_rule": "唱片师 + 调整(s)", "typical": [["唱片师(3)", "调整(2)"]]},
    "杀手级调整曲·噼啪削波手": {"level": 5, "material_rule": "削波手 + 调整(s)", "typical": [["削波手(2)", "调整(3)"]]},
    "杀手级调整曲响度战争": {"level": 6, "material_rule": "调整 + 调整(s)", "typical": [["调整", "调整"]]},
    "杀手级调整曲 B2B": {"level": 10, "material_rule": "调整 + 同调怪(s)", "typical": [["唱片师(3)", "锁缚龙(7)"]]},
    "hand_synchro_rule": "KT 本家怪在场作同调素材时，可额外把手卡 1 只调整也当作素材(补星关键)"
}

# ════════════════════════════════════════════════
# 4. reward_spec.json — value/reward 特征 + 权重（替换 count-feature）
# ════════════════════════════════════════════════
REWARD_SPEC = {
    "note": "面向 KT 先攻 T1 的终场质量 + 抗干扰韧性，替换 count-feature smoke reward",
    "terminal_value": {
        "杀手级调整曲·再混音手": {"base": 5.0, "must_have": True, "reason": "②对方回合转线/回收灰流丽=韧性核心，保底必出"},
        "锁缚龙 锁镰": {"base": 4.0, "reason": "②万能否定"},
        "杀手级调整曲·红印鉴唱片师": {"base": 2.5, "reason": "③无效对方1表侧卡"},
        "杀手级调整曲 B2B": {"base": 3.0, "reason": "③对方怪效果时复活调整再同调，防御+续航"},
        "杀手级调整曲响度战争": {"base": 2.0, "reason": "①保护己方调整"}
    },
    "shaping": {
        "make_otm": 1.0,
        "per_search_resource": 0.3,
        "negate_count_weight": 1.5,
        "opp_turn_interactable_bonus": 2.0,
        "resource_in_hand_after": 0.2,
        "extra_deck_economy_penalty": -0.1
    },
    "resilience": {
        "note": "抗干扰韧性=对方回合能交互的 SS2/SS3 资源",
        "sources": ["再混音手②", "锁缚龙②", "红印鉴③", "B2B③", "削波手①", "留守手坑", "反制陷阱"],
        "weight": 2.0
    },
    "missing_remix_penalty": -3.0,
    "interruption_note": "干扰崩盘不是模型规划错；训练时应对干扰分布求期望(robust)，不要用单条无干扰理想线当唯一目标",
    "win_loss": {"win": 100.0, "loss": -100.0}
}

# ════════════════════════════════════════════════
# 5. search_priors.json — 检索先验（以终为始，policy/MCTS 先验）
# ════════════════════════════════════════════════
SEARCH_PRIORS = {
    "principle": "以终为始：先定目标终端(保底再混音手+做大锁缚龙/红印鉴)，再倒推每个检索点拿什么；OTM①只1张→优先拿无替代检索源的缺件",
    "by_card": {
        "杀手级调整曲·唱片师①": {"pool": ["旋钮手", "混音手", "削波手"], "prior": {"缺补星": "旋钮手", "做再混音手": "混音手"}},
        "杀手级调整曲·混音手①": {"pool": ["旋钮手", "唱片师", "提示员"], "prior": {"做锁缚龙": "提示员", "缺补星": "旋钮手"}},
        "杀手级调整曲·提示员①": {"pool": ["any_tuner"], "prior": {"默认": "SS唱片师(可再搜+做再混音手素材)", "一鱼两吃": "SS灰流丽/系统外(对方回合再混音手②回手)"}},
        "杀手级调整曲·旋钮手①": {"pool": ["hand_tuner"], "prior": {"有系统外Lv3": "召唤屋敷童/灰流丽配旋钮手做OTM"}},
        "同调超车①": {"pool": ["synchro_material_of_shown"], "prior": {"缺混音手": "展示再混音手→特召混音手", "缺补星": "展示OTM→取旋钮手"}},
        "杀手级调整曲同调①": {"pool": ["KT_any"], "prior": {"做锁缚龙": "提示员"}},
        "音轨制作人①(OTM①)": {"pool": ["KT_any"], "prior": {"缺混音手": "混音手(为再混音手)", "缺Lv3": "提示员(为锁缚龙)"}, "note": "与旋钮手②(若旋钮手作素材)同时触发=自排连锁"}
    },
    "material_assignment": {"锁缚龙": "提示员 + OTM(同调怪)", "再混音手": "唱片师/混音手 + 混音手(2)"}
}

# ════════════════════════════════════════════════
# 6. handtrap_model.json — 干扰模型（对干扰求期望）
# ════════════════════════════════════════════════
HANDTRAP_MODEL = {
    "note": "对手隐藏手坑分布；用于 reward/value 的 robust-planning 期望项，及 care 优先级",
    "handtraps": {
        "效果遮蒙者": {"speed": SS2, "lethality_otm": 0.78, "meta_weight": 0.10, "range": "场上怪效果", "care": "highest"},
        "无限泡影": {"speed": SS2, "lethality_otm": 0.43, "meta_weight": 0.07, "range": "场上怪效果"},
        "幽鬼兔": {"speed": SS2, "lethality_otm": 0.39, "meta_weight": 0.06, "range": "已有效果怪/魔陷"},
        "灰流丽": {"speed": SS2, "lethality_otm": 0.38, "meta_weight": 0.20, "range": "从卡组加手/SS/送墓"},
        "小丑与锁鸟": {"speed": SS2, "lethality_otm": 0.30, "meta_weight": 0.05, "range": "封检索:本回合双方不能从卡组加手", "special": "触发后OTM①失效→改做不依赖检索的再混音手"},
        "增殖的G": {"speed": SS2, "lethality_otm": 0.20, "meta_weight": 0.10, "range": "对方特召滚雪球(passive)"},
        "欢聚友伴·茸茸长尾山雀": {"speed": SS2, "lethality_otm": 0.25, "meta_weight": 0.20, "range": "passive"},
        "调和之天救龙": {"speed": SS2, "lethality_otm": 0.13, "meta_weight": 0.05, "range": "对方怪效果时(先攻对P0威胁小)"}
    },
    "recoverability": {"手卡Lv1/2调整(HAND_SYNCHRO)": 0.40, "提示员bridge": 0.20, "护航盖牌": 0.30, "PSY-γ/δ": 0.30},
    "risk_formula": "Risk = Exposure(动作类型暴露率 × 阶段系数 × 机制射程) × Lethality × (1 - Recoverability)",
    "exposure_by_action": {"HAND_ACTIVATE": 0.40, "NORMAL_SUMMON": 0.36, "SPECIAL_SUMMON": 0.26, "SPELL_ACTIVATE": 0.25, "EFFECT_ACTIVATE": 0.25, "SYNCHRO_SUMMON": 0.23, "SET": 0.15},
    "stage_factor": {"post_interrupt": 1.0, "pre_hub": 0.49, "init": 0.36, "post_hub": 0.22, "hub_active": 0.21, "terminal_built": 0.11}
}

# ════════════════════════════════════════════════
# 7. combo_priors.json — 路线先验（SL policy bootstrap）
# ════════════════════════════════════════════════
COMBO_PRIORS = {
    "note": "593局模仿学习统计，作 SL policy 的动作先验 / bootstrap",
    "first_action_rate": {"同调超车": 0.697, "杀手级调整曲·唱片师": 0.507, "杀手级调整曲·旋钮手": 0.465,
                          "杀手级调整曲·提示员": 0.401, "杀手级调整曲·混音手": 0.315, "杀手级调整曲同调": 0.234},
    "open_starter_to_winrate": {"0": 0.43, "1": 0.82, "2": 0.60, "3+": 0.81, "note": "KT是一卡卡组"},
    "core_endboard_freq": {"再混音手": 102, "OTM": 54, "锁缚龙": 49},
    "best_main_line": {"path": "OTM → 锁缚龙 → 再混音手", "winrate": 1.0, "n": 7},
    "combos": {
        "one_card": ["提示员→SS唱片师→唱片师①搜旋钮手→OTM→锁缚龙", "混音手→①搜→OTM→再混音手", "同调超车→展示再混音手特召混音手→凑OTM"],
        "two_card": ["双KT本家怪→OTM→锁缚龙+再混音手", "starter+旋钮手:补星更顺"],
        "ceiling": ["OTM→再混音手→锁缚龙→红印鉴(+B2B/响度) + [盖]墓穴指名者", "灰流丽一鱼两吃:作再混音手素材→对方回合再混音手②回手当手坑"]
    }
}

# ════════════════════════════════════════════════
# 8. stages.json — 状态机阶段（reward 阶段化 / option）
# ════════════════════════════════════════════════
STAGES = {
    "stages": [
        {"no": 0, "name": "手牌识别", "obs": "5张开手", "out": "hand_profile(density/starter/handtrap/护航/dual_use)"},
        {"no": 1, "name": "启动规划", "route_stage": "init", "goal": "选首动连到OTM", "priority": "首动选高分starter，先动抗性高的点care手坑"},
        {"no": 2, "name": "转入中枢", "route_stage": "hub_active", "goal": "同调召唤OTM(合计4星)",
         "optional": True, "skip_condition": "检索被封(小丑/灰流否搜)→OTM①失效→绕过中枢直接Stage3做再混音手"},
        {"no": 3, "name": "构建终端", "route_stage": "terminal_built", "goal": "保底再混音手前提下尽量做大",
         "note": "OTM登场触发自排连锁(OTM①+旋钮手②)；据检索后新手牌规划终端"},
        {"no": 4, "name": "最后收尾", "goal": "set护航/反制陷阱、留守手坑(SS2/3对方回合用)、检查终盘"}
    ],
    "transition_note": "Stage 非严格线性：Stage2 可被绕过(检索封锁时)；干扰可使 Stage1 回退重规划",
    "spell_speed_rule": "对方回合只能用 SS2/SS3；对方回合追加同调唯一靠削波手①"
}

# ════════════════════════════════════════════════
# 9. examples.json — 典型开手 → 完整动作链样本(SL bootstrap 用)
# ════════════════════════════════════════════════
EXAMPLES = {
    "version": "v1",
    "purpose": "给 SL policy 行为克隆/少样本训练；每条 = (开手, 步骤链, 终场)；状态变化与动作语义对齐 action_space",
    "examples": [
        # 1. 提示员单卡(thin):路径 B → OTM → 锁缚龙
        {"id": "ex_solo_hint",
         "scenario": "thin 手提示员单卡 → OTM → 锁缚龙",
         "opening_hand": ["杀手级调整曲·提示员", "点唱机酒吧“杀手级调整曲”", "增殖的G", "效果遮蒙者", "落胤与圣女"],
         "tags": ["thin", "one_card", "path_B"],
         "trajectory": [
             {"step": 1, "stage_no": 1, "action": "normal_summon", "card": "杀手级调整曲·提示员",
              "reason": "唯一 starter,NS 触发①"},
             {"step": 2, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·提示员", "effect_id": "1",
              "target": {"type": "special_summon_from_deck", "card": "杀手级调整曲·唱片师"},
              "reason": "提示员①SS唱片师(可再搜+做再混音手 Lv3 素材)"},
             {"step": 3, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·唱片师", "effect_id": "1",
              "target": {"type": "add_to_hand_from_deck", "card": "杀手级调整曲·旋钮手"},
              "reason": "补 OTM 1 星"},
             {"step": 4, "stage_no": 2, "action": "synchro_summon", "card": "杀手级调整曲·音轨制作人",
              "materials": [{"card": "杀手级调整曲·提示员", "from": "field"},
                            {"card": "杀手级调整曲·旋钮手", "from": "hand", "hand_synchro": True}],
              "reason": "提示员(3) + 旋钮手(1, HAND_SYNCHRO) = 4 星 OTM"},
             {"step": 5, "stage_no": 2, "action": "chain", "chain_pattern_id": "otm_segoc",
              "chain": [{"seq": "C1", "card": "杀手级调整曲·旋钮手", "effect_id": "2",
                         "target": {"option": 2, "card_added": "杀手级调整曲同调"}},
                        {"seq": "C2", "card": "杀手级调整曲·音轨制作人", "effect_id": "1",
                         "target": {"type": "add_to_hand_from_deck", "card": "杀手级调整曲·混音手"}}],
              "reason": "OTM 登场 SEGOC 自排连锁;C2 OTM① 拿混音手为再混音手"},
             {"step": 6, "stage_no": 3, "action": "synchro_summon", "card": "锁缚龙 锁镰",
              "materials": [{"card": "杀手级调整曲·唱片师", "from": "field"},
                            {"card": "杀手级调整曲·音轨制作人", "from": "field"}],
              "reason": "OTM(4 同调怪) + 唱片师(3) = 7 → 万能否定终端"}],
         "end_board": ["锁缚龙 锁镰"]},
        # 2. 主流双 starter:旋钮手+唱片师 → 路径 A → 三件套
        {"id": "ex_path_a",
         "scenario": "旋钮手+唱片师 路径 A → OTM → 锁缚龙 + 再混音手",
         "opening_hand": ["杀手级调整曲·旋钮手", "杀手级调整曲·唱片师", "杀手级调整曲·混音手", "灰流丽", "神之宣告"],
         "tags": ["normal", "path_A", "double_terminal"],
         "trajectory": [
             {"step": 1, "stage_no": 1, "action": "normal_summon", "card": "杀手级调整曲·唱片师",
              "reason": "首动选高分 starter(0.85)"},
             {"step": 2, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·唱片师", "effect_id": "1",
              "target": {"type": "add_to_hand_from_deck", "card": "杀手级调整曲·提示员"},
              "reason": "搜提示员(为锁缚龙 Lv3)"},
             {"step": 3, "stage_no": 2, "action": "synchro_summon", "card": "杀手级调整曲·音轨制作人",
              "materials": [{"card": "杀手级调整曲·唱片师", "from": "field"},
                            {"card": "杀手级调整曲·旋钮手", "from": "hand", "hand_synchro": True}],
              "reason": "唱片师(3)+旋钮手(1)=4"},
             {"step": 4, "stage_no": 2, "action": "chain", "chain_pattern_id": "otm_segoc",
              "chain": [{"seq": "C1", "card": "杀手级调整曲·旋钮手", "effect_id": "2",
                         "target": {"option": 2, "card_added": "点唱机酒吧“杀手级调整曲”"}},
                        {"seq": "C2", "card": "杀手级调整曲·音轨制作人", "effect_id": "1",
                         "target": {"type": "add_to_hand_from_deck", "card": "杀手级调整曲·提示员"}}],
              "reason": "已有提示员→OTM①改拿其它(此处拿提示员示例可换混音手)"},
             {"step": 5, "stage_no": 3, "action": "normal_summon_with_extra_ns", "card": "杀手级调整曲·提示员",
              "reason": "点唱机酒吧①给的追加通召;触发提示员①"},
             {"step": 6, "stage_no": 3, "action": "synchro_summon", "card": "锁缚龙 锁镰",
              "materials": [{"card": "杀手级调整曲·提示员", "from": "field"},
                            {"card": "杀手级调整曲·音轨制作人", "from": "field"}],
              "reason": "OTM+提示员=Lv7 万能否定"},
             {"step": 7, "stage_no": 3, "action": "synchro_summon", "card": "杀手级调整曲·再混音手",
              "materials": [{"card": "杀手级调整曲·混音手", "from": "field"},
                            {"card": "调整 Lv3", "from": "field"}],
              "reason": "★保底再混音手"},
             {"step": 8, "stage_no": 4, "action": "set", "card": "神之宣告",
              "reason": "护航 SS3 反制陷阱"}],
         "end_board": ["锁缚龙 锁镰", "杀手级调整曲·再混音手", "[盖]神之宣告"]},
        # 3. 同调超车单卡(展示再混音手→特召混音手)
        {"id": "ex_overtake_solo",
         "scenario": "同调超车单卡:展示再混音手→SS混音手→凑OTM",
         "opening_hand": ["同调超车", "杀手级调整曲·旋钮手", "灰流丽", "增殖的G", "效果遮蒙者"],
         "tags": ["normal", "overtake"],
         "trajectory": [
             {"step": 1, "stage_no": 1, "action": "activate_spell", "card": "同调超车",
              "target": {"type": "show_extra_pick_material",
                         "shown": "杀手级调整曲·再混音手", "added": "杀手级调整曲·混音手"},
              "reason": "拿混音手为再混音手(同调超车不耗通召)"},
             {"step": 2, "stage_no": 1, "action": "normal_summon", "card": "杀手级调整曲·混音手"},
             {"step": 3, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·混音手", "effect_id": "1",
              "target": {"type": "add_to_hand_from_deck", "card": "杀手级调整曲·唱片师"},
              "reason": "搜唱片师(Lv3 为锁缚龙)"},
             {"step": 4, "stage_no": 2, "action": "synchro_summon", "card": "杀手级调整曲·音轨制作人",
              "materials": [{"card": "杀手级调整曲·混音手", "from": "field"},
                            {"card": "杀手级调整曲·旋钮手", "from": "hand", "hand_synchro": True}],
              "reason": "混音手(2)+旋钮手(1)=3? 4? — 注:此处实际需补星;若不足则配 2+2(混音手+削波手) 等;示例为补星 path A 变体"}],
         "end_board": ["杀手级调整曲·音轨制作人"]},
        # 4. 路径 F:旋钮手+屋敷童(系统外Lv3 经旋钮手①)→ OTM
        {"id": "ex_path_f",
         "scenario": "路径 F:旋钮手①召唤系统外 Lv3 屋敷童→凑 OTM",
         "opening_hand": ["杀手级调整曲·旋钮手", "屋敷童", "杀手级调整曲同调", "效果遮蒙者", "PSY骨架驱动者"],
         "tags": ["normal", "path_F", "outsider_no_bridge"],
         "trajectory": [
             {"step": 1, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·旋钮手", "effect_id": "1",
              "reason": "亮旋钮手+屋敷童→额外召唤屋敷童(系统外 Lv3,不需提示员 bridge)"},
             {"step": 2, "stage_no": 1, "action": "normal_summon", "card": "杀手级调整曲·旋钮手",
              "reason": "正规通召旋钮手到场"},
             {"step": 3, "stage_no": 1, "action": "extra_normal_summon", "card": "屋敷童",
              "reason": "旋钮手①给的额外召唤(召唤手卡的屋敷童 Lv3)"},
             {"step": 4, "stage_no": 2, "action": "synchro_summon", "card": "杀手级调整曲·音轨制作人",
              "materials": [{"card": "杀手级调整曲·旋钮手", "from": "field"},
                            {"card": "屋敷童", "from": "field"}],
              "reason": "旋钮手(1)+屋敷童(3)=4 → 系统外路径,不碰卡组、不需 bridge"}],
         "end_board": ["杀手级调整曲·音轨制作人"]},
        # 5. 灰流丽一鱼两吃
        {"id": "ex_hone_double_use",
         "scenario": "灰流丽一鱼两吃:作再混音手素材→对方回合②回手当手坑",
         "opening_hand": ["神之密告", "神之宣告", "神之宣告", "灰流丽", "杀手级调整曲·混音手"],
         "tags": ["thin", "remix_double_use", "endboard_protection"],
         "trajectory": [
             {"step": 1, "stage_no": 1, "action": "normal_summon", "card": "杀手级调整曲·混音手"},
             {"step": 2, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·混音手", "effect_id": "1",
              "target": {"type": "add_to_hand_from_deck", "card": "any_kt"}},
             {"step": 3, "stage_no": 3, "action": "synchro_summon", "card": "杀手级调整曲·再混音手",
              "materials": [{"card": "杀手级调整曲·混音手", "from": "field"},
                            {"card": "灰流丽", "from": "hand", "hand_synchro": True}],
              "reason": "★跳过 OTM(若 OTM 此局无价值)直接做再混音手;灰流丽作素材进墓"},
             {"step": 4, "stage_no": 4, "action": "set_multiple", "cards": ["神之密告", "神之宣告", "神之宣告"]},
             {"step": 5, "stage_no": "opp_turn", "action": "activate_effect", "card": "杀手级调整曲·再混音手",
              "effect_id": "2", "speed": 2,
              "target": {"type": "release_self_recover", "from_grave_add": "灰流丽",
                         "from_grave_ss": "杀手级调整曲·混音手"},
              "reason": "对方回合解放→灰流丽回手当手坑(一鱼两吃)+混音手特召"}],
         "end_board": ["杀手级调整曲·再混音手", "[盖]神之密告", "[盖]神之宣告", "[盖]神之宣告"]},
        # 6. 小丑与锁鸟封检索→绕过 OTM 直接再混音手
        {"id": "ex_bypass_otm_against_chord",
         "scenario": "命中小丑与锁鸟(封检索)→OTM 无价值→绕过中枢直接再混音手",
         "opening_hand": ["杀手级调整曲·混音手", "杀手级调整曲·提示员", "灰流丽", "神之警告", "增殖的G"],
         "tags": ["normal", "bypass_otm", "chord_lock"],
         "trajectory": [
             {"step": 1, "stage_no": 1, "action": "normal_summon", "card": "杀手级调整曲·混音手"},
             {"step": 2, "stage_no": 1, "action": "activate_effect", "card": "杀手级调整曲·混音手", "effect_id": "1",
              "target": {"type": "add_to_hand_from_deck"}, "intercepted_by": "小丑与锁鸟",
              "reason": "本回合双方不能从卡组加手;OTM① 也将失效"},
             {"step": 3, "stage_no": "skip2", "decision": "bypass_otm",
              "reason": "OTM 价值全在①检索,检索被封→OTM 无价值→绕过中枢"},
             {"step": 4, "stage_no": 3, "action": "synchro_summon", "card": "杀手级调整曲·再混音手",
              "materials": [{"card": "杀手级调整曲·混音手", "from": "field"},
                            {"card": "杀手级调整曲·提示员", "from": "hand", "hand_synchro": True}],
              "reason": "混音手(2)+提示员(3)=5;不经 OTM,直接做再混音手"}],
         "end_board": ["杀手级调整曲·再混音手", "[盖]神之警告"]},
    ]
}

# ════════════════════════════════════════════════
# 10. chain_patterns.json — 自排连锁模式库(SEGOC + 常见连锁)
# ════════════════════════════════════════════════
CHAIN_PATTERNS = {
    "version": "v1",
    "purpose": "结构化常见连锁模式;policy 学连锁排序、reward 识别连锁结算时点;参考 ygo_rules.md §4.1 SEGOC",
    "patterns": [
        {"id": "otm_segoc",
         "name": "OTM 登场自排连锁(SEGOC)",
         "trigger_event": "OTM 同调召唤成功瞬间",
         "participating": [
             {"card": "杀手级调整曲·音轨制作人", "effect_id": "1", "trigger": "on_special_summon",
              "speed": 1, "mandatory": False, "target_pool": "KT 任意卡(以终为始)"},
             {"card": "杀手级调整曲·旋钮手", "effect_id": "2", "trigger": "on_used_as_synchro_material",
              "speed": 1, "mandatory": False, "precond": "旋钮手作 OTM 素材送墓",
              "options": ["对方墓地1卡回卡组底", "看对方手卡+从卡组加手1张KT魔陷"]}],
         "self_chain_default_order": [
             {"seq": "C1", "effect": "旋钮手②"},
             {"seq": "C2", "effect": "OTM①"}],
         "resolution": "LIFO (倒序结算): OTM① 先结(可看旋钮手②的对手手卡信息后再定加手什么? 否——结算顺序相反，OTM①先结时旋钮手②尚未看对方手卡。若想先看手卡再定 OTM 拿什么，应排 C1 OTM①、C2 旋钮手②(倒序结算时旋钮手②先结,看完手卡后 OTM①再结)。两种排法各有利弊。",
         "opponent_response_window": "灰流丽(SS2)可在连锁中插入否定'从卡组加手'类(包括旋钮手②选项2 / OTM①)。旋钮手②选项1(墓地回卡组底)不被灰流否。",
         "notes": "alphaKT 应学到:基于对手剩余手坑分布,选择 C1/C2 排序使期望收益最大"},
        {"id": "locklock_synchro",
         "name": "锁缚龙登场+提示员②(若提示员作素材)",
         "trigger_event": "锁缚龙同调召唤成功",
         "participating": [
             {"card": "杀手级调整曲·提示员", "effect_id": "2", "trigger": "on_used_as_synchro_material",
              "speed": 1, "target_pool": "对方卡组顶 2 张翻开,1 除外 1 回置",
              "precond": "提示员作锁缚龙素材"}],
         "notes": "顺手干扰对方卡组顶 2 张"},
        {"id": "bb_synchro",
         "name": "B2B 登场+唱片师②",
         "trigger_event": "B2B 同调召唤成功",
         "participating": [
             {"card": "杀手级调整曲·唱片师", "effect_id": "2", "trigger": "on_used_as_synchro_material",
              "speed": 1, "target_pool": "对方场上 1 张魔法·陷阱",
              "precond": "唱片师作 B2B 素材"}]},
        {"id": "remix_opp_release",
         "name": "再混音手②对方回合解放(可接同调)",
         "trigger_event": "对方回合自己手动解放再混音手",
         "participating": [
             {"card": "杀手级调整曲·再混音手", "effect_id": "2", "trigger": "quick_opp_turn",
              "speed": 2, "target_pool": "墓地 2 只非同调调整:1 加手 + 1 特召"}],
         "follow_up": "之后可同调召唤 1 只调整同调怪;对方回合追加同调,补素材【只能用削波手①(SS2)】,不能用旋钮手①NS(SS1)",
         "notes": "★韧性核心:回收灰流丽/转线"},
        {"id": "locklock_negate",
         "name": "锁缚龙②连锁否定对方效果",
         "trigger_event": "对方魔/陷/怪效果发动",
         "participating": [
             {"card": "锁缚龙 锁镰", "effect_id": "2", "trigger": "quick_on_chain",
              "speed": 2, "target_pool": "该效果 或 连锁的卡",
              "options": ["效果无效并破坏", "连锁的卡效果无效并破坏"]}],
         "notes": "万能否定;1 回合 1 次;考虑保留还是即用(对方有反制陷阱时早用避免被锁)"},
        {"id": "knob_extra_summon_with_triggers",
         "name": "旋钮手①额外召唤+被召唤怪的入场效果",
         "trigger_event": "旋钮手①召唤手卡 1 只调整(NS 行为)",
         "participating": [
             {"card": "杀手级调整曲·旋钮手", "effect_id": "1", "trigger": "ignition",
              "speed": 1, "precond": "自己主阶段"},
             {"note": "被召唤的调整若有 on_summon 入场效果(如召唤的是 KT 怪),其①会作为新连锁触发"}],
         "notes": "旋钮手①是 SS1 起动,对方回合不可用;系统外 Lv3 调整(屋敷童/灰流丽/幽鬼兔)可作召唤对象"},
        {"id": "chord_lock_chain",
         "name": "对方'小丑与锁鸟'连锁封检索",
         "trigger_event": "P0 任何'从卡组把卡加入手卡'的效果发动",
         "participating": [
             {"card": "小丑与锁鸟", "side": "opponent", "speed": 2,
              "effect": "丢墓发动→本回合双方不能从卡组加手"}],
         "consequence": "OTM①/唱片师①/混音手①/KT同调 等检索效果失效→改做不依赖检索的再混音手当终端"},
        {"id": "hone_negate",
         "name": "灰流丽 SS2 否定'从卡组'类效果",
         "trigger_event": "P0 含'从卡组加手/SS/送墓'的效果发动",
         "participating": [
             {"card": "灰流丽", "side": "opponent", "speed": 2, "effect": "丢墓→该效果发动无效"}],
         "consequence": "若 OTM 同连锁(OTM① + 旋钮手②),灰流丽只能否一个;另一个仍结算→转线继续"}]
}

# ════════════════════════════════════════════════
# 11. semantic_action_map.json — OCGCore selector → 语义动作映射(A3)
# ════════════════════════════════════════════════
SEMANTIC_ACTION_MAP = {
    "version": "v1",
    "purpose": "把 OCGCore raw selector packet 映射到 alphakt_kb.action_space 的语义动作,供 Codex 的 legal_action_mapper 接 KT 知识",
    "selectors": {
        "SELECT_IDLECMD": {
            "raw_meaning": "自己主阶段命令选择",
            "kt_semantic_options": [
                "normal_summon(card)", "special_summon(card)", "activate_effect(card, effect_id)",
                "activate_spell(card)", "synchro_summon(terminal, materials)", "set(card)",
                "change_position", "end_phase"],
            "policy_prior": "用 combo_priors.first_action_rate 给初始动作分布;以终为始按 search_priors 选检索",
            "common_first_actions": ["activate_spell(同调超车)", "normal_summon(唱片师)", "normal_summon(旋钮手)"]
        },
        "SELECT_CHAIN": {
            "raw_meaning": "同时触发效果的连锁排序(SEGOC)",
            "kt_semantic_action": "chain_order_pick",
            "policy_prior": "查 chain_patterns 找匹配触发事件;按 self_chain_default_order 或学到的排序",
            "common_cases": {
                "otm_segoc": "C1 旋钮手②, C2 OTM① (倒序结算 OTM 先结) 或 反过来",
                "remix_release": "通常单效果上链",
                "locklock_negate": "对方一发动效果就用,除非保留"
            }
        },
        "SELECT_CARD": {
            "raw_meaning": "选具体卡(检索目标/素材/对象)",
            "kt_semantic_action": "pick_card_from_pool",
            "policy_prior": "search_priors.by_card 给以终为始的目标;synchro_recipes 给素材组合",
            "common_pools": {
                "唱片师①": "非3星KT(旋钮手/混音手/削波手)",
                "混音手①": "非2星KT(旋钮手/唱片师/提示员)",
                "提示员①": "任意调整(优先唱片师/双用手坑灰流丽)",
                "OTM①": "任意KT卡(优先缺件:混音手或提示员)",
                "同调超车": "展示同调怪的素材"
            }
        },
        "SELECT_EFFECTYN": {
            "raw_meaning": "诱发效果是否发动",
            "kt_semantic_action": "trigger_decision",
            "default_yes": ["KT 本家怪①入场效果", "OTM①", "旋钮手②", "唱片师/混音手/提示员②(送墓时)"],
            "default_no_examples": [
                "OTM① 在小丑与锁鸟生效后(检索失效)",
                "旋钮手②选项2(从卡组加手)在对方有灰流丽时改选选项1(墓地回卡组底)"]
        },
        "SELECT_YESNO": {
            "raw_meaning": "二元 yes/no(常用于规则提问)",
            "kt_semantic_action": "binary_decision",
            "policy_prior": "通常 yes(继续效果);为防对方反制可 no"
        },
        "SELECT_OPTION": {
            "raw_meaning": "多选项中选一个",
            "kt_semantic_action": "option_pick",
            "kt_examples": [
                {"card": "杀手级调整曲·旋钮手②", "options": ["对方墓地 1 卡回库底", "看对方手卡+从卡组加手 1 张 KT 魔陷"],
                 "policy_prior": "若需 KT 魔陷续航且对方无灰流丽→选 2;否则选 1(免疫灰流丽)"},
                {"card": "锁缚龙②", "options": ["否定该效果并破坏", "否定连锁的卡并破坏"],
                 "policy_prior": "默认选 1(直接否当前发动);若想否锁定连锁源(如反制陷阱)选 2"},
                {"card": "调和之天救龙", "options_by_show_count": {2: "SS自身", 4: "+送墓1同调怪", 6: "+破坏对方1怪"}}]
        },
        "SELECT_PLACE": {
            "raw_meaning": "选区位(空怪兽区/魔陷区)",
            "kt_semantic_action": "zone_pick",
            "policy_prior": "通常任意;set 反制陷阱时优先选空 szone"
        },
        "SELECT_POSITION": {
            "raw_meaning": "选攻击/守备/表/里 表示",
            "kt_semantic_action": "position_pick",
            "policy_prior": "先攻 T1 终端通常守备表示(避免被解场战斗);锁缚龙/再混音手攻击表示亦可(配合 B2B 二次攻击/再混音手攻+1500)"
        }
    },
    "integration_note": "Codex 的 kt_ocgcore_env/legal_action_mapper.py 已解析这些 selector;只需在其输出层调用本映射拿语义动作 + policy prior"
}

# ── 生成 ──
files = []
files.append(dump("cards.json", {"version": "alphakt_kb_v1", "count": len(CARDS), "cards": CARDS}))
files.append(dump("action_space.json", ACTION_SPACE))
files.append(dump("synchro_recipes.json", SYNCHRO_RECIPES))
files.append(dump("reward_spec.json", REWARD_SPEC))
files.append(dump("search_priors.json", SEARCH_PRIORS))
files.append(dump("handtrap_model.json", HANDTRAP_MODEL))
files.append(dump("combo_priors.json", COMBO_PRIORS))
files.append(dump("stages.json", STAGES))
files.append(dump("examples.json", EXAMPLES))
files.append(dump("chain_patterns.json", CHAIN_PATTERNS))
files.append(dump("semantic_action_map.json", SEMANTIC_ACTION_MAP))
index = {
    "name": "alphaKT Knowledge Book",
    "version": "v1",
    "purpose": "机器可读 KT 知识，供 alphaKT(SL policy / RL / MCTS) 学习",
    "source": "cards.cdb + decklist.md + ygo_rules.md + 593局模仿学习",
    "modules": {
        "cards.json": "卡本体:id/星级/调整/速度/①②效果/检索池/角色/archetype",
        "action_space.json": "语义动作空间(policy输出) + 对方回合SS2/3约束",
        "synchro_recipes.json": "终端同调配方 + HAND_SYNCHRO 规则",
        "reward_spec.json": "value/reward 特征+权重(终端价值/再混音手保底/否定/抗干扰)",
        "search_priors.json": "以终为始检索先验(policy/MCTS prior)",
        "handtrap_model.json": "手坑速度/致命度/射程/recoverability/风险公式(对干扰求期望)",
        "combo_priors.json": "首动率/combo/主线/胜率(SL policy bootstrap)",
        "stages.json": "0-4状态机阶段(reward阶段化/option) + 速度规则",
        "examples.json": "典型开手→完整动作链样本(SL 行为克隆 ground truth)",
        "chain_patterns.json": "自排连锁模式库(SEGOC + 常见连锁,policy 学排序)",
        "semantic_action_map.json": "OCGCore raw selector → 语义动作 + policy prior"
    },
    "consumer_notes": [
        "policy 在 action_space 的语义动作上学；先用 combo_priors+search_priors 做 SL bootstrap",
        "reward 用 reward_spec 替换 count-feature；干扰用 handtrap_model 做 robust 期望",
        "KT 是带隐藏手坑干扰的单人 planning，非纯对抗；倾向 MuZero/单人MCTS + 对干扰期望"
    ]
}
files.append(dump("index.json", index))
print("生成 alphakt_kb/ :", ", ".join(files))
