# 天堂制造 · 剧本创作 Skills

[English](README.md) · **简体中文**

**不只是书写一个故事，而是创造一个能够独自延续的世界。**

本仓库是由 Klinamen 发起的《天堂制造 Tavern in Heaven》官方剧本创作工具库。

我们希望通过开放的 AI Agent Skills、剧本规范、创作模板与开发工具，让每一个人都能够创造属于自己的交互式世界。

你不需要具备编程经验，也不需要理解复杂的引擎架构。只需要提出你的构想，就可以借助兼容的 AI Agent 完成世界设定、人物设计、剧情机制、数值系统以及剧本的构建与校验。

## 你可以创造什么？

- 一个拥有漫长历史与无数可能性的修仙世界。
- 一段充满未知关系与人生选择的都市故事。
- 一个由政治、经济、战争与社会变迁推动的架空文明。
- 一套拥有独立规则、成长机制与资源体系的角色扮演游戏。
- 或者任何尚未被定义的交互式体验。

## Skills

### [tavern-in-heaven-script-authoring](tavern-in-heaven-script-authoring/SKILL.md)

写、扩、升级、审 Tavern in Heaven 剧本（`.spworld.json` 世界包）和它的世界书。

- **先做一本小的：** 填一页中文，工具补齐编号、来回的路、状态面板，合成一个能玩的剧本。写错了会告诉你第几行、怎么改。从 [SKILL.md](tavern-in-heaven-script-authoring/SKILL.md) 第 1 节开始，例子在 [填空.txt](tavern-in-heaven-script-authoring/templates/填空.txt)。
- **真值和世界书分开放：** 地点、人物、关系、状态写进包里；世界书写叙事要知道的东西。
- **世界书写法：** 深度注入、互斥组、概率、sticky/cooldown/delay、双键和条件词、二层递归、限时常驻、短形、抽取宏。
- **游戏状态：** 自定义状态栏、随时间变的状态、组织、物品、NPC 的状态。
- **75 种一流剧本设计：** 分 15 组，最后按题材给配方（`references/一流剧本设计矩阵.md`）。
- **注入、召回与去重：** [怎么量、怎么查、怎么改，每种毛病都带前后数](tavern-in-heaven-script-authoring/references/注入召回与去重.md)。
- **引擎认什么：** [每个字段认什么、默认是什么、写错会怎样，一张清单](tavern-in-heaven-script-authoring/references/引擎认什么.md)，附自查脚本 [check_engine_rules.py](tavern-in-heaven-script-authoring/scripts/check_engine_rules.py)，专找写了不生效、又不报错的地方。
- **地图、势力、选项的格式：** [怎么写对、写错会怎样、怎么自查](tavern-in-heaven-script-authoring/references/地图势力与选项的格式.md)，附自查脚本 [check_format.py](tavern-in-heaven-script-authoring/scripts/check_format.py)。
- **大事和琐事：** [奇遇为什么不出现、大事怎么自己上门、琐事怎么去掉、怎么按日历排大事、怎么不写套话](tavern-in-heaven-script-authoring/references/大事和琐事.md)，附一份可以导入的样例。
- **开局怎么写：** [给主角会改变玩法的东西、头一天三件事找上门、不管也有结果、换东家以后不空屋](tavern-in-heaven-script-authoring/references/开局怎么写.md)。
- **试玩常见问题：** [28 局试玩里真碰到的毛病：奇遇断粮、地点跟不上正文、钱没进账、面板不动，附自己试玩的对照表](tavern-in-heaven-script-authoring/references/试玩常见问题.md)。
- **写模组：** [给已有的剧本加地点、人物和故事，不改剧本](tavern-in-heaven-script-authoring/references/怎么写模组.md)，附样例和自查脚本 [check_mod.py](tavern-in-heaven-script-authoring/scripts/check_mod.py)。
- **跳过几天、几个月、很多年：** [一跳几年在哪停、错过的怎么算、年纪和职位怎么跟着变、自查清单](tavern-in-heaven-script-authoring/references/跳过几天和很多年.md)，附一份十年的样例，可以导入。
- **一个完整范例：** 大型修真剧本《九垓》是怎么搭的，每种设计都带数。
- **省额度：** [哪几块每回合都在花字，状态、人物、常驻条目怎么写短](tavern-in-heaven-script-authoring/references/省额度.md)。
- **剧本体积：** [剧本为什么会写成几十 MB、手机打不开，五种写胖的写法怎么改](tavern-in-heaven-script-authoring/references/剧本体积.md)，自查脚本也会报。
- **运行语义与叙事一致性：** [玄墟 V1.6.1–V1.6.10 十轮维护经验](tavern-in-heaven-script-authoring/references/运行语义与叙事一致性.md)，覆盖事件生命周期、自主调度、真实结算、世界书注入、推演隔离及跨题材轻量回归。

**新手先看这里：** 打开 [SKILL.md](tavern-in-heaven-script-authoring/SKILL.md)，照第 1 到第 4 节做。你填一页中文，[easy.py](tavern-in-heaven-script-authoring/scripts/easy.py) 把它合成能玩的剧本。要先装 Python 3.9 以上。

**用法：** 用 AI 助手写，就把整个文件夹复制到 AI 助手的 skills 目录（Claude Code 是 `~/.claude/skills/`），然后让它帮你写或改剧本。

## 我们的创作理念

世界不应该只是提示词与角色卡的集合。

它应该拥有历史、秩序、关系与因果。人物拥有自己的性格，过去的行为能够产生未来的影响，而故事不必拥有预先写好的结局。

我们相信，AI 不仅能够改变故事的创作方式，也能够改变世界本身的构建方式。

## 开放创作生态

我们欢迎剧本作者、小说创作者、游戏设计师、开发者，以及所有对 AI 交互式世界感兴趣的人参与建设。

你可以贡献新的创作 Skill、改进剧本生成流程、分享创作经验，或探索全新的游戏形式。

## 关于 Klinamen

Klinamen 致力于研发面向持久化交互世界与模拟系统的 AI 原生基础设施。

《天堂制造》是我们对这一技术愿景的首次消费级产品实践。

[klinamen.eu](https://klinamen.eu)

---

**世界始于一种可能。**
