# KT RAG Rule Search Validation v0.1

## 产物

- 检索脚本：`/Users/remark/Documents/游戏王/KT/RAG/rule_search_route_cases.py`
- 主数据：`/Users/remark/Documents/游戏王/KT/RAG/first_own_turn_route_cases.jsonl`
- 默认输出：`/Users/remark/Documents/游戏王/KT/RAG/rule_search_results.jsonl`
- 默认摘要：`/Users/remark/Documents/游戏王/KT/RAG/rule_search_results.md`

## 检索口径

当前版本不使用 embedding，只做可解释规则检索。

主要输入：

- `turn_order`：先攻 / 后攻
- `hand`：第一次自己回合已知手牌卡名
- `spent`：第一次自己回合前已交/消耗的手牌
- `estimated_hand_count`：估计手牌数，后攻通常为已知卡名数 + 未知普通抽牌位
- `route_signature` / `route_family`：软匹配路线
- `filter_route_signature` / `filter_route_family`：硬过滤路线
- `result`：硬过滤胜负
- `prefer_result`：软偏好胜负
- `min_route_score`：过滤掉无终端或低路线分案例

排序分数由以下部分组成：

- 手牌多重集合 Jaccard
- 查询手牌被候选手牌覆盖的比例
- 已交手坑/消耗手牌交集
- 对手在我方首回合互动交集
- 路线签名或路线族匹配
- 估计手牌数接近度
- 胜负偏好 bonus
- 终端强度 bonus
- 质量标记 penalty

## 样例 1：后攻已交遮，寻找相似局面

命令输出：

- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_back_sample.md`
- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_back_sample.jsonl`

查询：

```json
{
  "turn_order": "后攻",
  "hand": ["杀手级调整曲·提示员", "杀手级调整曲·提示员", "杀手级调整曲·混音手", "杀手级调整曲同调"],
  "spent": ["效果遮蒙者"],
  "estimated_hand_count": 5
}
```

结果观察：

- Top1 精确命中 `00b9d3f980b4623a-2`
- 手牌、已交手坑、估计手牌数完全一致
- 该历史局首动为 `T2主要阶段1 move_to_field 杀手级调整曲·提示员`
- 结果为 KT负，路线为 `X_无额外召唤`

结论：适合回答“最像的历史局面发生了什么”。

## 样例 2：先攻同调超车标准起手

命令输出：

- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_first_sample.md`
- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_first_sample.jsonl`

查询手牌：

```json
["杀手级调整曲·旋钮手", "杀手级调整曲同调", "杀手级调整曲·唱片师", "杀手级调整曲·削波手", "同调超车"]
```

结果观察：

- Top1 是完全同手牌案例，首动 `同调超车`
- 该局因为对手在我方首回合用了 `增殖的G`，最终只到 `音轨制作人`
- 这说明默认检索会优先“最像”，不会自动避开被 G 降速的样本

结论：如果目标是“同手牌最像历史”，默认检索合适；如果目标是“找更理想展开”，应加 `min_route_score` 或路线过滤。

## 样例 3：先攻同手牌，只找较强路线

命令输出：

- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_first_strong_sample.md`
- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_first_strong_sample.jsonl`

使用 `min_route_score=2` 后：

- Top1/Top2 转为 `音轨制作人→再混音手`
- 能排除只做到 OTM 或无额外的案例

结论：给 Copilot 做“推荐路线”时，建议默认加一个最低路线质量阈值；给“复盘相似案例”时不加。

## 样例 4：后攻限定胜局与路线

命令输出：

- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_back_win_route_sample.md`
- `/Users/remark/Documents/游戏王/KT/RAG/rule_search_back_win_route_sample.jsonl`

硬过滤：

- `result=KT胜`
- `filter_route_signature=音轨制作人→再混音手`

结果观察：

- 可以找到后攻胜局中走到 `音轨制作人→再混音手` 的相似案例
- 但手牌和已交手坑未必完全一致，说明该过滤适合找“可参考成功路线”，不适合当作严格同手牌推荐

## 当前建议

Copilot 查询可以分两层：

1. 复盘层：只用先后手、手牌、已交手坑、估计手牌数，找最像案例。
2. 推荐层：再加 `prefer_result=KT胜`、`min_route_score>=2`，必要时加路线族过滤。

下一步可以把这个脚本包成本地 API，例如：

- `POST /api/rag/route-search`
- 输入当前 live hand-state
- 返回 top cases、分数拆解、首动建议、路线摘要
