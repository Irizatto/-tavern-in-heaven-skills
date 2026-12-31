# -tavern-in-heaven-skills
Official AI agent skills and scenario creation toolkit for Tavern in Heaven. Build characters, worlds, game mechanics, and persistent interactive stories.

# Tavern in Heaven — Creator Skills

**Don't just write a story. Create a world that can continue without you.**

**English** · [简体中文](README.zh-CN.md)

Official scenario creation skills for **Tavern in Heaven**, developed by Klinamen.

Tavern in Heaven is an AI-powered interactive world platform where stories emerge from player decisions, persistent memory, characters, world states, and evolving game mechanics.

This repository aims to make world creation accessible to everyone through reusable AI agent skills, scenario specifications, creation templates, and development tools.

## What can you create?

- Persistent interactive worlds
- Characters with distinct personalities and relationships
- Role-playing and life simulation scenarios
- Cultivation, fantasy, and science fiction worlds
- Economic, political, and social simulations
- Custom progression systems and game mechanics
- Dynamic worldbooks and interconnected lore

## Create with AI

You don't need to be a programmer to build a world.

Use the official Creator Skills with your preferred compatible AI agent to design, develop, validate, and refine scenarios for Tavern in Heaven.

Describe the world you imagine. Let AI assist with its construction. Enter the world and see what happens.

## Skills

### [tavern-in-heaven-script-authoring](tavern-in-heaven-script-authoring/SKILL.md)

Write, expand, upgrade and review a Tavern in Heaven scenario (a `.spworld.json` world package) and its worldbook.

- **Start small:** fill in one plain-text page and the tool adds ids, two-way roads and the status panel, then builds a playable scenario. Mistakes are reported by line, with how to fix them. Start at section 1 of [SKILL.md](tavern-in-heaven-script-authoring/SKILL.md); the example is [填空.txt](tavern-in-heaven-script-authoring/templates/填空.txt) (in Chinese).
- **Truth and lore kept apart:** places, people, relations and states go in the package; the worldbook carries what the narrator should know.
- **Worldbook craft:** depth injection, mutually exclusive groups, probability, sticky/cooldown/delay, secondary keys, recursion, timed constants, short forms, draw macros.
- **Game state:** custom state bars, time-based states, organisations, items, NPC states.
- **75 proven designs** in 15 groups, with recipes by genre (`references/一流剧本设计矩阵.md`).
- **Injection, recall and dedupe:** [what to measure, how to diagnose, how to fix, with before/after numbers](tavern-in-heaven-script-authoring/references/注入召回与去重.md) (Chinese reference).
- **What the engine reads:** [every field, its default, and what happens when it is wrong](tavern-in-heaven-script-authoring/references/引擎认什么.md) (Chinese reference), with a checker, [check_engine_rules.py](tavern-in-heaven-script-authoring/scripts/check_engine_rules.py), that looks for things which are written but silently do nothing.
- **Map, faction and choice formats:** [how to write them, what breaks, how to check](tavern-in-heaven-script-authoring/references/地图势力与选项的格式.md) (Chinese reference), with a checker script, [check_format.py](tavern-in-heaven-script-authoring/scripts/check_format.py).
- **Big events and chores:** [why written events never show up, how to make big ones come to the player, how to cut chores, how to schedule by calendar, how to avoid stock phrases](tavern-in-heaven-script-authoring/references/大事和琐事.md), with a sample you can import.
- **Openings:** [give each opening something that changes how it plays, one big event that comes to the player, consequences when ignored, no empty rooms after changing sides](tavern-in-heaven-script-authoring/references/开局怎么写.md) (in Chinese).
- **Common playtest problems:** [what only shows up in play, from 28 sessions: a main line that gets stuck, places that lag behind the prose, promised money that never arrives, panels that never move, with a scorecard for your own playtest](tavern-in-heaven-script-authoring/references/试玩常见问题.md) (Chinese reference).
- **Writing a mod:** [add places, people and stories to an existing scenario without changing it](tavern-in-heaven-script-authoring/references/怎么写模组.md), with a sample and a checker, [check_mod.py](tavern-in-heaven-script-authoring/scripts/check_mod.py).
- **Skipping days, months and many years:** [where a long skip stops, what counts as gone by, ages, ranks and posts that move with the years, a checklist](tavern-in-heaven-script-authoring/references/跳过几天和很多年.md), with a ten-year sample you can import.
- **Spending less per turn:** [which parts are sent every turn, and how to keep states, people and always-on entries short](tavern-in-heaven-script-authoring/references/省额度.md).
- **A worked example:** how the large cultivation scenario 九垓 is built, with numbers.
- **Pack size:** [why a script grows to tens of MB and crashes phones on import, and five ways to write it smaller](tavern-in-heaven-script-authoring/references/剧本体积.md) (Chinese reference). The format checker reports the same patterns.
- **Runtime and narrative consistency:** [lessons from ten maintenance releases](tavern-in-heaven-script-authoring/references/运行语义与叙事一致性.md), including repeatable events, autonomous scheduling, actual settlement, knowledge injection, simulation isolation, and lightweight regression checks (Chinese reference).

**New here? Start with this:** open [SKILL.md](tavern-in-heaven-script-authoring/SKILL.md) and follow sections 1 to 4. You fill in one page, and [easy.py](tavern-in-heaven-script-authoring/scripts/easy.py) builds it into a playable scenario. You need Python 3.9 or later.

**How to use:** to write with an AI agent, copy the folder into your agent's skills directory (for Claude Code: `~/.claude/skills/`). Then ask your agent to write or improve a scenario. The skill is written in Chinese; agents can use it in any language.

## Our philosophy

A world is more than a collection of characters and prompts.

It has history, rules, consequences, relationships, and possibilities. Its inhabitants should feel alive, its past should matter, and its future should remain unwritten.

We believe AI should not merely generate stories. It should make new forms of interactive worlds possible.

## Community

We welcome scenario creators, writers, game designers, developers, and anyone interested in experimenting with AI-native interactive experiences.

Contribute new skills, improve existing creation workflows, share examples, or help us discover new possibilities for AI-driven worlds.

## About Klinamen

Klinamen develops AI-native infrastructure for persistent interactive worlds and simulation systems.

Tavern in Heaven is our first consumer application exploring these possibilities.

[klinamen.eu](https://klinamen.eu)

---

**Every world begins with a possibility.**
