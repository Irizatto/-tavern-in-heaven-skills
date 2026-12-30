# AI 出稿：人写故事，你补齐

这一篇写给 AI。人只交来故事，可能是几句话、一大段，也可能是一份写好的稿子。编号、道路、面板、开局这些由你补，最后交给他一个能导入的 `.spworld.json`。

人不用学格式。不要把编号、字段名、JSON 拿去问他。

## 1. 四步

1. **整理成源稿。** 把故事放进 `== 种类 名字` 的各段里，写法见 `源稿写法.md`，样子见 `../templates/填空.txt`。来的已经是源稿，就直接用。
2. **补故事里缺的。** 照第 2 节。
3. **合成。** 能运行 Python 就跑 `python -I -X utf8 ../scripts/easy.py build 稿子.txt`，它报哪一行就改哪一行，改到没有错为止。不能运行，就照第 3 节自己写成品。
4. **交稿。** 照第 4 节。

## 2. 源稿里你能补什么

**他写的，一个字都不改。** 开场白、人物说的话、地点的描写，原样放进对应的段。错别字可以指出来，不要自己改。要补一句，就写在他的话后面，交稿时说明。

**他没写的，分三种：**

| 缺什么 | 怎么办 |
|---|---|
| 剧本名、简介、几点开始、地点一句话的样子、人物眼下想要什么、事件的选项和结果、东西的价钱、状态涨跌多少 | 直接补，照故事里的口气，写短。交稿时列出来 |
| 在哪里开场、开场时谁在旁边、主角是谁 | 故事里看得出来就照着写。看不出来，问一次，几个问题一起问。他说随便，你就定 |
| 谁是凶手、谁在骗人、结局是什么、新的人物和新的地方 | 不替他定。写进交稿时的“你可能想加”里，由他决定。他说“随便你定”，也照这样，除非他点名要你编 |

**放在哪一段：**

- 每回合都要记得的规矩和口气，写进“世界”，两三句，不超过 400 字。别的背景一件事一段“设定”，“又叫”写玩家会说的词。
- 有名字、能说话的写成“人物”。每个人要有“在”“身份”“想要”。只被提到、不出场的，写进“设定”。
- 只有主角还不知道、以后能查出来的事，写成“线索”，并写明谁知道。
- 某个人瞒着的事，写成他的“秘密”，再写一句“人前”。不要写进“世界”，也不要写进开场白。玩家能自己查出来的那一部分，再写一条“线索”。
- 事件里给东西，又写了“可再来”，会一次次给。把给东西和“知道 某条线索”放进同一个选项，再写“还不知道: 那条线索”，就只给一次。
- 故事里正要发生、主角可以插手的事，写成“事件”，两三个选项，每个选项都有结果。
- 主角会一直惦记的数，写成“状态”，一到三个。“涨”“跌”写具体的事，带上数。
- 故事的开头写成“开场”。最后一句要留一件马上能做的事；他没写到，就在交稿时提醒他，不要自己加。

## 3. 不能运行 Python：照这些规则写成品

外形照着 `../templates/青石渡.spworld.json`，另外要读 `手写成品.md` 第 3 节。下面每一条都是工具替人补的。样例和这里写法不同的地方，两种都能用，照这里写。

**编号。** 工具用名字算编号。你用英文小写、数字和下划线，前面带种类：`place_ferry`、`npc_aheng`、`fact_half_ticket`、`event_wind`、`state_cold`、`open_ferry`、`item_lamp`、`coin_wen`。同一样东西处处用同一个编号，主角固定是 `player`。中文名写进 `labels`：主角、地点、人物、东西、钱都要有。改稿时编号不变。`manifest.id` 用英文小写加短横，例如 `luling-station`。没说作者是谁，`creator` 写“佚名”。

**道路。**

- 地点写两处：`places` 和 `package.locations`。
- “甲通往乙”写成来回两条：`edges` 里 `["甲","乙"]` 和 `["乙","甲"]`，`travel_durations` 里各一条，第三项是路程。只有“单向通往”写一条。
- 路程的 1 是 15 分钟，往上取整，最少是 1。没写就是 1。
- 每个地点都要走得到。没接上的，和第一个地点连起来回两条。

**人和东西。**

- 每个人三处：最外层 `actors` 一张卡（`id`、`display_name`、`starting_location`、`records`），`package.actor_refs`（不写主角），`starting_config.actors` 的 `[编号, 地点]`（要写主角）。没写在哪，就放在第一个地点。
- `records`：身份是 `identity`，说话是 `speaking_style`，想要和目标是 `goals`，性格是 `temperament`，处境是 `situation`。每一项都是一段文字。
- 随身的东西写进 `inventories`，钱写进 `balances`。钱的编号还要写进 `currency_ids`。故事里没有钱，也写一种，名字叫“元”。
- 地上的东西写进 `place_inventories`：`["place_ferry", "item_rope", 1]`。地点有主人，写进 `proprietors`：`["place_teahouse", "npc_laowei"]`。能休息的地点，写进 `place_actions`：`{"place": "place_teahouse", "action": "rest"}`。
- 卖的每样东西写一条 `offers`，写法见 `手写成品.md` 第 3 节。卖的人手里要有货，没写几件就给 10 件。`terms.max_sales` 写同样的数；不写 `terms`，只能成交一次。
- 他对主角的感情写进 `relationships`，信任和好感两项，主角对他也写一份。陌生不写；认识是信任 10；友好是信任 30、好感 30；亲近是信任 60、好感 60；戒备是信任 -10、戒心 40；敌视是信任 -40、怨恨 40。

**世界书。** 只写一本，编号 `book`，`knowledge_refs` 里也写上。

- “世界”一条，`{"kind": "always"}`。只有它每回合都进。
- 有描写的地点、有正文的人物、每段设定各一条，正文开头写 `【名字】`。`activation` 写成 `{"kind": "world_info", "rule": {"primary": ["名字", "又叫的词"], "sticky": 2}}`。超过 140 字的，在 `rule` 里加 `"short"`，用它的第一句。
- 没有正文的人物不用写，他的卡已经够了。
- 地点和设定是 `world_public`。人物的正文，还有“只给旁白看”的设定，是 `world_restricted`。

**状态和面板。**

- 一个状态都没有，就补“体力”：0 到 100，开始 80，睡足一夜 +40，吃一顿热饭 +15，熬一整夜 -30，做半天重活 -20。
- 数字状态照样例写。分几档的这样写：`"value_type": {"kind": "enum", "variants": ["平静", "起疑"]}`，`"default_value": {"type": "enum", "value": "平静"}`，不写 `min`、`max`；`changes_when` 写成一句话。有单位，写 `"display"` 里的 `"unit"`。每过一天自己变的，在 `state_schema` 里、`states` 旁边写 `"drifts": [{"state_id": "state_wood", "by": -1}]`。
- 每个状态写三处：`state_schema`（带 `changes_when`）、`generic_state_init`、面板。
- 面板 `observatory` 两页：
  - “眼下”：`protagonist`（主角的前 6 个状态）；世界和别人的状态放一块 `readings`，标题“眼下的局势”；`clock`；`place`；`holdings`。
  - “人和事”：`present`；`relations`（`"with": "known"`）；`clues`；`threads`。

**事件。** 写法见 `手写成品.md` 第 3 节。另外记住：

- `preconditions` 里写条件，几条都要满足。依次是“在”“和谁”“要先知道”“还不知道”“要带着”“几点”：

```json
{"cond": "player_at", "place": {"fixed": "place_ferry"}}
{"cond": "co_located", "a": "player", "b": {"fixed": "npc_aheng"}}
{"cond": "fact_known", "actor": "player", "fact": "fact_half_ticket"}
{"cond": "fact_unknown", "actor": "player", "fact": "fact_half_ticket"}
{"cond": "item_held_by", "item": "item_lamp", "holder": "player"}
{"cond": "time_of_day", "from": "18:00", "to": "24:00"}
```

- 选项没有结果，就写过 15 分钟。
- 选了会知道一条线索：对面的人本来就知道，用 `tell`；不然用 `learn_fact`。这条线索也写进 `reveals`，要有 `title`，`secret` 写 `false`。
- 只来一次的，`once` 写 `true`。能再来的，`once` 写 `false`，旁边写 `cooldown_ticks`，隔多久，1 是 15 分钟。
- 别的结果照这样写，一个结果一个对象：

```json
{"advance_time": {"actor": "player", "ticks": 2}}
{"move": {"actor": "player", "to": {"fixed": "place_ferry"}}}
{"grant_item": {"to": "player", "item": "item_lamp", "quantity": 1}}
{"give_item": {"from": {"fixed": "npc_aheng"}, "to": "player", "item": "item_lamp", "quantity": 1}}
{"transform_item": {"actor": "player", "from_item": "item_oil", "into_item": "item_can"}}
{"change_state": {"of": {"actor": "player"}, "state": "state_cold", "op": "add", "value": 1}}
{"change_state": {"of": "world", "state": "state_water", "op": "sub", "value": 1}}
{"change_feeling": {"from": {"fixed": "npc_aheng"}, "to": "player", "dimension": "trust", "by": 15}}
```

  给东西、交东西、把东西变成别的，要在选项的 `requires` 里写谁手里有它：`{"cond": "item_held_by", "item": "item_lamp", "holder": {"fixed": "npc_aheng"}}`，主角就写 `"holder": "player"`。

**秘密、日程、结局。** 都写在 `starting_config` 里：

```json
"secrets": [{"id": "secret_laowei", "label": "老魏瞒着的事", "content": "秘密本身", "holders": [{"actor_id": "npc_laowei", "public_face": "他在人前的样子"}]}],
"schedules": [{"actor": "npc_laowei", "ticks_per_day": 96, "fallback": "歇着", "windows": [{"start": 32, "end": 72, "activity": "看店", "place": "place_teahouse", "priority": 1}]}],
"autonomy": {"enable_routine": true, "enable_help": true, "enable_steal": false, "currency": "coin_wen"},
"story_outcomes": {"endings": [{"id": "ending_cross", "title": "过了河", "when": [{"cond": "player_at", "place": {"fixed": "place_far_bank"}}], "note": "到了以后这一段写什么场面"}]}
```

日程的 `start`、`end` 从半夜数，1 是 15 分钟：8 点是 32，18 点是 72。过了半夜的拆成两段。写了日程才写 `autonomy`，四项都要写。没排到的钟点，他留在 `starting_config.actors` 里写的地方。

**开局。**

- 每个开场一个 `opening_presets`，第一个写 `"default": true`。
- `starting_config_patch` 里写：`actors`（主角在哪）、`clock_start`（`"16:00"` 这样的文字，没写就是 `"08:00"`）、`opening_greeting`（开场白，样例写在外面一层，也可以）。这个开场不同的东西、钱、状态也写在这里。
- 第一个开场的地点、时间和开场白，在 `starting_config` 和主角的卡里再写一份，开场白写在 `records.greeting`。

**能力声明。** `required_capabilities` 写这十三项：`movement`、`transfer`、`settle_offer`、`tell`、`inspect`、`wait`、`open_container`、`close_container`、`take`、`drop`、`opening-presets`、`opening-state-patches`、`travel-durations`。有事件再加 `storylet`。

写完自己对一遍：用到的编号都在；每条路都有来回；每个地点走得到；卖的人有货；每个状态有 `changes_when`；恰好一个默认开局；整份是完整的 JSON，没有注释，没有省略号。

## 4. 交稿

给他两个文件：成品 `.spworld.json` 和源稿 `.txt`。下次要改，改源稿再合一次。不能给文件，就把成品完整贴出来，让他存成 `剧本名.spworld.json`。

再写几句话，不超过十行，同类的合成一句：

- **这是什么：** 几个地点、几个人、几个开场。
- **我替你写的：** 只列故事内容，例如“热茶定成 2 文”“开场定在下午四点”。编号、道路、面板不用列。
- **你可能想加：** 最多三条。
- **下一步：** 在网站导入，每个开场各进一次。没有导入试过，就照实说没有试过。
