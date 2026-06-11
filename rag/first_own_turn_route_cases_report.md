# KT RAG First Own Turn Route Cases v0.4

## 输入
- v0.3 整局 case: `/Users/remark/Documents/游戏王/KT/RAG/whole_game_cases_v0_3.jsonl`
- 1977 动作流: `/Users/remark/Documents/游戏王/KT/数据/csv处理后/KT数据集/KT动作流 1977.csv`
- kt_split: `/Users/remark/Documents/游戏王/KT/数据/结构化/kt_split`

## 参考文档
- `/Users/remark/Documents/游戏王/KT/文档/卡组与规则/KT知识书.md`
- `/Users/remark/Documents/游戏王/KT/文档/卡组与规则/KT_Copilot.md`
- `/Users/remark/Documents/游戏王/KT/文档/卡组与规则/decklist.md`
- `/Users/remark/Documents/游戏王/KT/数据/结构化/kt_split/kt_guide.md`

## 输出
- 路线 case: `/Users/remark/Documents/游戏王/KT/RAG/first_own_turn_route_cases.jsonl`
- 路线 embedding 文本块: `/Users/remark/Documents/游戏王/KT/RAG/first_own_turn_route_embedding_chunks.jsonl`

## 规模
- 生成 route case: 1977
- kt_split semantic annotation 覆盖: 593 (29.99%)
- kt_split combo_record 覆盖: 158 (7.99%)
- kt_split interruption_case 覆盖: 435 (22.00%)

## 路线目标分布
- NO_EXTRA_ROUTE: 709
- HUB_ONLY_ROUTE: 371
- STANDARD_PARTIAL_ROUTE: 329
- PARTIAL_TERMINAL_ROUTE: 232
- FULL_INTERACTION_ROUTE: 160
- LOCK_ROUTE: 133
- HIGH_SYNCHRO_ROUTE: 42
- OTHER_EXTRA_ROUTE: 1

## 路线族分布
- no_extra: 709
- hub_only: 371
- hub_remix: 329
- terminal_without_hub: 144
- hub_lock: 133
- hub_lock_remix: 94
- hub_other_terminal: 88
- hub_remix_lock: 66
- hub_b2b: 33
- b2b_without_hub: 9
- other_extra_route: 1

## 常见路线签名
- X_无额外召唤: 709，胜率 27.22%
- 音轨制作人: 371，胜率 61.73%
- 音轨制作人→再混音手: 329，胜率 72.64%
- 音轨制作人→锁缚龙: 133，胜率 63.16%
- 音轨制作人→锁缚龙→再混音手: 94，胜率 82.98%
- 音轨制作人→再混音手→锁缚龙: 66，胜率 78.79%
- 杀手级调整曲·再混音手: 50，胜率 48.00%
- 音轨制作人→B2B: 33，胜率 81.82%
- 音轨制作人→杀手级调整曲响度战争: 30，胜率 36.67%
- 杀手级调整曲·红印鉴唱片师: 30，胜率 40.00%
- 音轨制作人→杀手级调整曲·红印鉴唱片师: 22，胜率 63.64%
- 维萨斯-阿密哩多罗: 21，胜率 57.14%
- 音轨制作人→维萨斯-阿密哩多罗: 17，胜率 76.47%
- 杀手级调整曲响度战争: 13，胜率 30.77%
- 维萨斯-阿密哩多罗→杀手级调整曲·再混音手: 10，胜率 70.00%
- B2B: 9，胜率 66.67%
- 音轨制作人→杀手级调整曲·红印鉴唱片师→杀手级调整曲响度战争: 7，胜率 42.86%
- 音轨制作人→杀手级调整曲响度战争→杀手级调整曲·红印鉴唱片师: 5，胜率 20.00%
- 杀手级调整曲·噼啪削波手: 4，胜率 50.00%
- 杀手级调整曲·红印鉴唱片师→杀手级调整曲·再混音手: 3，胜率 33.33%
- 锁缚龙 锁镰: 2，胜率 50.00%
- 杀手级调整曲·再混音手→杀手级调整曲响度战争: 2，胜率 100.00%
- 维萨斯-阿密哩多罗→杀手级调整曲·红印鉴唱片师: 2，胜率 50.00%
- 杀手级调整曲响度战争→杀手级调整曲·再混音手: 2，胜率 50.00%
- 音轨制作人→杀手级调整曲响度战争→维萨斯-阿密哩多罗: 1，胜率 100.00%
- 音轨制作人→维萨斯-阿密哩多罗→杀手级调整曲·红印鉴唱片师: 1，胜率 100.00%
- 杀手级调整曲·噼啪削波手→杀手级调整曲·再混音手: 1，胜率 100.00%
- 音轨制作人→维萨斯-阿密哩多罗→杀手级调整曲响度战争: 1，胜率 100.00%
- 杀手级调整曲·噼啪削波手→杀手级调整曲·再混音手→维萨斯-阿密哩多罗: 1，胜率 100.00%
- 维萨斯-阿密哩多罗→杀手级调整曲响度战争: 1，胜率 0.00%

## 常见启动牌/首动
- 同调超车: 468
- 杀手级调整曲·旋钮手: 355
- 杀手级调整曲·唱片师: 303
- 杀手级调整曲·提示员: 297
- 杀手级调整曲·混音手: 210
- 杀手级调整曲同调: 209
- 点唱机酒吧“杀手级调整曲”: 59
- 无识别: 50
- 杀手级调整曲·削波手: 26

## 常见终端
- 杀手级调整曲·再混音手: 560
- 锁缚龙 锁镰: 296
- 杀手级调整曲·红印鉴唱片师: 150
- 维萨斯-阿密哩多罗: 128
- 杀手级调整曲响度战争: 115
- 杀手级调整曲 B2B: 101
- 杀手级调整曲·噼啪削波手: 22
- 金云兽-马龙: 1

## 后攻第一次自己回合估计手牌数
- 4 张: 322
- 5 张: 301
- 6 张: 139
- 3 张: 137
- 2 张: 37
- 1 张: 3

## 常见质量标记
- no_kt_split_combo_record: 1819
- no_kt_split_semantic_annotation: 1384
- no_extra_deck_path_on_first_own_turn: 709
- unknown_card_names_present: 611
- no_route_summary_prior: 391
- no_kt_engine_path_on_first_own_turn: 278
- no_first_own_turn_actions: 215
- pre_turn_unaccounted_hand_spend: 81
- starter_not_identified: 50
- very_short_or_incomplete_event_log: 19
- empty_known_first_own_turn_hand_state: 3

## 字段口径
- `hand_state`: 来自 v0.3，表示第一次自己回合首动前的已知手牌状态，不硬猜第6抽。
- `route.first_public_action`: 第一次自己回合的第一个公开动作。
- `route.starter_card`: 从动作序列/已知手牌/engine path 中识别的启动牌。
- `route.engine_action_path`: KT 本家动作路径。
- `route.extra_deck_path`: 第一次自己回合的额外怪兽路线。
- `route.route_signature`: 按知识书的 OTM/锁缚龙/再混音手/B2B 结构归类。
- `kt_split_enrichment.semantic_annotation`: 旧标注器的语义标签和 route_stage，用于后续 Copilot 解释。

## 下一步
- 可以先用 `first_own_turn_route_embedding_chunks.jsonl` 做规则过滤检索：先后手、手牌交集、route_signature、胜负。
- 再接 embedding，把整局 v0.3 与路线 v0.4 分成两个 collection 或用 `chunk_type` 区分。
