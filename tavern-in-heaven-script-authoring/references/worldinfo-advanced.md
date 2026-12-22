# 世界书高级字段：写法和例子

下面的例子取自九垓 2.67。

## 条目的形状

```json
{
  "id": "wb_xxx",
  "scope": "……（照抄同包里其他条目的写法）",
  "content": "……",
  "activation": {
    "kind": "world_info",
    "rule": {
      "primary": ["全名", "简称", "称号", "地名"],
      "secondary": [],
      "selective": false,
      "selective_logic": 0,
      "constant": false,
      "probability": 100,
      "use_probability": false,
      "sticky": 0,
      "cooldown": 0,
      "delay": 0,
      "exclude_recursion": true,
      "prevent_recursion": true,
      "delay_until_recursion": false
    }
  }
}
```

可选字段：`placement`、`group`、`group_weight`、`group_override`、`bundle`、`constant_until_message`、`scan_depth`。

## 例一：深度注入 + 双键 + sticky（人物亲近的语气锚）

```json
"rule": {
  "primary": ["女修", "师姐", "仙子"],
  "secondary": ["贴近", "低语", "熟识", "好感"],
  "selective": true, "selective_logic": 0,
  "sticky": 3,
  "placement": { "position": 4, "depth": 1, "role": 0, "order": 930 }
}
```

- 主关键词和次关键词要同时命中才进来，不会一提到"女修"就占预算。
- 进来后连续保留 3 轮，场景不会断。
- `position: 4, depth: 1`：放在离最近一条消息最近的位置。

## 例二：互斥组 + 概率 + 冷却（随机街头奇遇）

```json
"rule": {
  "primary": ["逛", "街", "出城", "夜路", "坊市", "赶路"],
  "probability": 35, "use_probability": true,
  "sticky": 3, "cooldown": 6,
  "placement": { "position": 4, "depth": 2, "role": 0, "order": 680 },
  "group": ["jg267_prob_encounter"], "group_weight": 100
}
```

- 同组 4 条，每条先各自过 35% 的概率，通过的再在组里抽 1 条。
- 进来后保留 3 轮，退出后冷却 6 轮，避免连续刷同一种奇遇。
- 试玩时要看实际触发频率和体感是否一致。

## 例三：二层递归（主卡短，聊深了再展开）

- 主卡：百余字，`prevent_recursion: false`，正文里写出细节卡的关键词。
- 细节卡：`delay_until_recursion: true`。玩家这句话不会直接触发它，只有主卡进来之后、由主卡的文字触发。
- 细节卡如果不想再继续往下级联，就设 `prevent_recursion: true`。

## 例四：开局限时常驻

```json
"rule": { "primary": ["开局"], "constant": true, "constant_until_message": 8 }
```

写 8，第 1 到第 7 回合常驻，之后改成按关键词触发。这类条目不进 L1 固定前缀（引擎只把没有 `constant_until_message`、也没有 `position: 4` 的常驻条目放进 L1）。

## 例五：抽取宏

- `{{pick::甲::乙::丙}}`：同一存档内抽一次就固定，重开一局会换。适合开局风向。
- `{{random::甲::乙}}`：每回合重抽。适合天气、路人。
- 永久常驻条目进 L1 时，放进去的是已经展开的文字。所以永久常驻条目里用 pick 没问题；用 random 会让 L1 每回合都变，缓存失效，不要这样写。

## 默认值的陷阱

- 旧包里几乎所有条目都是 `prevent_recursion: true, exclude_recursion: true`，等于整本书都关掉了递归，二层展开从不发生。
- `order` 只在同一档内排先后。"玩家这句话直接命中"那一档永远排在常驻规则前面。
