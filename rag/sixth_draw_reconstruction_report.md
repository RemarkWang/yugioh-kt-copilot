# KT RAG Sixth Draw Reconstructor v0.2

## 输入
- v0.1 整局 case: `/Users/remark/Documents/游戏王/KT/RAG/whole_game_cases.jsonl`
- 动作流 CSV: `/Users/remark/Documents/游戏王/KT/数据/csv处理后/KT数据集/KT动作流 1977.csv`

## 输出
- 第 6 抽重建明细: `/Users/remark/Documents/游戏王/KT/RAG/sixth_draw_reconstruction.jsonl`
- v0.2 整局 case: `/Users/remark/Documents/游戏王/KT/RAG/whole_game_cases_v0_2.jsonl`
- v0.2 embedding 文本块: `/Users/remark/Documents/游戏王/KT/RAG/whole_game_embedding_chunks_v0_2.jsonl`

## 方法
- 如果后手抽卡阶段存在可见 `draw` 事件，直接作为第 6 抽，置信度 exact。
- 否则只扫描后手第一次自己回合内的动作流，维护 `初手5张 + 对方回合已知效果抓牌` 的手牌池。
- 遇到从手牌公开使用的牌：如果能由已知手牌池解释就扣除；如果不能解释，就作为隐藏第 6 抽候选。
- 候选出现前若有未知手牌移动或自己回合可见加手，则降低置信度或标记 unresolved。

## 规模
- 后攻 case: 939
- resolved: 553
- unresolved: 386

## 置信度分布
- unresolved: 386
- high: 313
- low: 208
- exact: 22
- medium: 10

## 方法分布
- no_unique_hidden_sixth_draw_candidate: 386
- inferred_first_unknown_hand_origin_card: 313
- inferred_after_visible_hand_addition: 208
- exact_visible_draw_phase_event: 22
- inferred_with_blank_hand_movement_ambiguity: 10

## v0.2 后手检索用初始手牌数量
- 6 张: 523 局
- 5 张: 382 局
- 7 张: 34 局

## 常见重建第 6 抽
- 杀手级调整曲·提示员: 86
- 杀手级调整曲·唱片师: 73
- 杀手级调整曲·旋钮手: 71
- 杀手级调整曲·混音手: 51
- 同调超车: 45
- 杀手级调整曲同调: 37
- 点唱机酒吧“杀手级调整曲”: 22
- 调和之天救龙: 15
- 落胤与圣女: 15
- 屋敷童: 13
- 灰流丽: 12
- 幽鬼兔: 11
- 欢聚友伴·抖抖海月水母: 10
- 欢聚友伴·茸茸长尾山雀: 10
- 无限泡影: 10
- 增殖的G: 8
- PSY骨架装备·γ: 6
- PSY骨架装备·δ: 6
- 效果遮蒙者: 5
- 鹰身女妖的羽毛扫: 5
- 深渊之兽 玛格巨龙: 4
- 金满而谦虚之壶: 4
- 颉颃胜负: 4
- 大风暴: 4
- 强欲而贪欲之壶: 3
- 杀手级调整曲·削波手: 3
- #101305061: 3
- 三战之才: 2
- 三战之号: 2
- 闪电风暴: 2

## 剩余质量标记
- no_extra_deck_path_on_first_own_turn: 709
- unknown_card_names_present: 611
- second_player_visible_6th_draw_missing_or_hidden: 386
- sixth_draw_unresolved: 386
- no_kt_engine_path_on_first_own_turn: 278
- very_short_or_incomplete_event_log: 19

## 使用建议
- Copilot 检索时可以把 exact/high 的第 6 抽直接纳入手牌过滤。
- medium/low 的第 6 抽适合进入 embedding 文本，但排序时降低权重。
- unresolved 的后手局仍可用于路线/手坑案例，但不要用作严格开手匹配样本。
