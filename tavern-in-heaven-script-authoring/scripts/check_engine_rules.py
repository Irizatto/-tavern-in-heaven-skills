# -*- coding: utf-8 -*-
"""照 references/引擎认什么.md 查一个剧本包：哪里写了但引擎不认，哪里悄悄不生效。
只读，不改剧本。用法：python -I scripts/check_engine_rules.py 剧本.spworld.json [--all] [--json]
四级：整本=装不进去；整段=这一整段没了；丢项=这一项没了；悄悄=没有提示，就是不生效。
规则 2026-12-30 照引擎核对过；“旧版”指那以前的版本。没有的检查，不等于没有问题，最后还要真的导入一次。"""
import json
import re
import sys
from collections import Counter, defaultdict

LEVELS = ("整本", "整段", "丢项", "悄悄", "提醒")
S = lambda text: set(text.split())
PLACE_NAMES = ("排名", "名次", "位次", "顺位", "順位", "순위", "ranking")

CONFIG = S("""places actors edges player_location labels containers container_inventories place_inventories inventories
balances offers facts knowledge fact_kinds proprietors place_states travel_durations edge_requirements move_grants
transfer_grants settle_grants tell_grants goal_grants state_grants relationships personalities goals commitments factions
relations offices dead visitors skills skill_levels companion_roles state_schema generic_state_init generic_relation_init
state_fields state_init stage_ladder observatory storylets story_outcomes secrets mechanics place_actions life_simulator
time_scale clock_start autonomy schedules limits currency_ids currency_exchange item_grades finite_stock
container_capacities book competitions pressures business timetable votes cases studies trips follows remote_tell
map_layout author_note roads states""")
SCHEMA = S("""schema_version states relations capabilities resources effects items groups affordance_bindings thresholds
migrations drifts""")
STATE = S("""id namespace value_type scope_kind default_value min max clamp_policy visibility mutability persistence tags
display formula version changes_when""")
SCOPES = {"world": None, "actor": "actor_id", "location": "location_id", "faction": "faction_id", "object": "object_id",
          "region": "region_id", "custom_entity": "entity_id", "scene": "scene_id", "timeline": "timeline_id",
          "relation": None}
VISIBLE = S("public owner_only actor_known observable estimated hidden dev_only")
MODES = S("exact bar band text icon hidden")
DISPLAY = S("label unit mode order display_delta presentation_threshold")
FIELD = S("key display_name kind unit category visible editable changes_when")
PINNED = S("cultivation vitals vital attributes attribute stats stat health personal_power 修为 境界 生命 体力 属性 能力 艺人能力")
STORYLET = S("""id title summary trigger_events preconditions roles location priority cooldown_ticks once exclusive_with
expiration beats choices reveals thread player_facing tags prompt_hint interrupts_wait""")
SHORT_STORYLET = S("each every_choice auto openings")
CHOICE = S("id label actor kind requires hooks chances advances_to resolves later")
SHORT_CHOICE = S("each every_choice")
TAGS = S("size:big size:small standing waits kind:adventure kind:event played:no")
HOOKS = {k: (S(m), S(o)) for k, m, o in (
    ("tell", "speaker audience fact", ""), ("move", "actor to", ""),
    ("mutate_state", "actor key value", "op min max"), ("mutate_item_state", "item key value", "op min max"),
    ("lease_place", "place", "tenant for_ticks"),
    ("update_place", "place", "by condition_delta owner ownerless"), ("settle_rumor", "fact confirmed", ""),
    ("promise", "promisor promisee obligation due_in_ticks", ""), ("advance_time", "actor", "ticks until"),
    ("open_container", "actor container", ""), ("take", "actor item", "from_container"),
    ("adopt_goal", "subject currency amount priority", ""), ("give_item", "from to item", "quantity"),
    ("trade", "price currency", "buyer seller item quantity"), ("grant_item", "to item", "quantity why"),
    ("transform_item", "actor from_item into_item", "quantity into_quantity"), ("contest", "a b by wins", "luck"),
    ("set_want", "subject goal", "target place thing for_ticks aim"), ("learn_fact", "who fact", "from"),
    ("learn_skill", "who skill level", "note"), ("change_state", "of state value", "op min max"),
    ("change_feeling", "from to dimension by", "min max"), ("change_reputation", "faction toward by", "min max"),
    ("change_hostility", "faction toward by", "min max"), ("change_office", "office", "to from"),
    ("play_match", "competition", "score places round round_from"))}
SHORT_HOOK = S("set add sub use")
CONDS = {k: (S(m), S(o)) for k, m, o in (
    ("all", "of", ""), ("any", "of", ""), ("not", "of", ""), ("fact_known", "fact", "actor"),
    ("fact_unknown", "fact", "actor"), ("relationship_cmp", "subject object dimension op value", ""),
    ("actor_present", "actor place", ""), ("player_at", "place", ""), ("co_located", "a b", ""),
    ("world_time_between", "from_tick to_tick", ""), ("world_time_modulo", "period_ticks from_tick to_tick", ""),
    ("time_of_day", "from to", ""), ("promise_unresolved", "promisor promisee", ""),
    ("promise_settled", "promisor promisee kept", "obligation"), ("item_held_by", "item holder", ""),
    ("item_at", "item place", ""), ("container_holds", "container item", ""),
    ("state_field_cmp", "actor key op value", ""), ("state_field_eq", "actor key value", ""),
    ("state_rank", "actor key at_most", ""), ("item_state_cmp", "item key op value", ""),
    ("place_owned_by", "place", "owner"), ("place_condition_cmp", "place op value", ""),
    ("place_leased_to", "place", "tenant"), ("rumor_settled", "fact", "confirmed"),
    ("skill_cmp", "who skill op", "level other other_skill"), ("want_settled", "actor how", "goal target source"),
    ("state_cmp", "state op value", "of"), ("money_cmp", "currency op value", "actor"),
    ("calendar_date", "from", "to"))}
OPS = S("lt lte gt gte eq ne")
FEELINGS = S("trust affection fear resentment suspicion")
UNSAFE = S("""advance_time set_want learn_skill change_office play_match trade mutate_item_state lease_place update_place
settle_rumor""")
TIES = S("""ally 结盟 盟 同盟 enemy 敌对 敌 宣战 under 隶属 划归 臣属 rides 骑乘 骑 drives 驾驶 开车 keeps 饲养 养 follows 跟随 随行 同行 护送
押送 跟着 spouse 夫妻 成亲 结婚 婚配 mentor 师徒 拜师 收徒 sworn 结义 结拜 义结金兰 parent 亲子 收养 认亲 认义父 认义母 认干亲 亲生 生父 生母
父子 母子 父女 母女""")
FACTION = S("""members leader reputation hostility display_name stance officers policies resources resource_capacities
officer_transfer_limits incidents""")
TIME = S("""kind max_wait digest choices clock_hours calendar gatherings milestones over_time interrupt_when fate_when
who_lists lots action_minutes""")
GATHER = S("label place every_days day days start end who grant signup signup_requires when countdown heard interrupts_wait")
APPS = S("messages news calendar wallet notes skills tasks echo frame")
PHONE = S("device form apps label directory without holder_requires")
RULE = S("""primary secondary selective selective_logic constant probability use_probability sticky cooldown delay
scan_depth exclude_recursion prevent_recursion delay_until_recursion case_sensitive placement group group_weight
group_override group_scoring group_hints short bundle source_token_budget constant_until_message wake rank""")
ENTRY = S("id content activation scope ownership entity note")
SECRET = S("id fact_id label content tier holders reveal tells entries")
PATCH = S("""actors inventories container_inventories place_inventories balances knowledge state_init generic_state_init
generic_relation_init facts relationships personalities goals commitments fact_kinds state_fields dead skills clock_start
author_note player_location storylets life_simulator companion_roles clock_date gatherings opening_greeting labels limits
states""")
BLOCKS = {k: S(v) | S("type title when") for k, v in dict(
    protagonist="show", readings="items group of style", table="rows sort", chart="items days", person="who show",
    relations="with relation", holdings="show", skills="", clues="", threads="", place="", present="", actions="",
    life="", clock="", pulse="").items()}
INTERNAL = re.compile(r"^(_|debug_|internal_|tmp_|open_matter_)|(_id|_ids|_ref|_key|_seq)$")
INT = lambda v: isinstance(v, int) and not isinstance(v, bool)


def rows(v):
    if isinstance(v, dict) and ("set" in v or "remove" in v):
        v = v.get("set")
    return v if isinstance(v, list) else []


def dicts(v):
    return [x for x in rows(v) if isinstance(x, dict)]


def cell(row, at):
    return row[at] if isinstance(row, list) and len(row) > at else None


def ref(who, roles=None):
    """写死的人物或地点 id；认不准的返回 None。"""
    if isinstance(who, str):
        return who
    if isinstance(who, dict):
        if "fixed" in who:
            return who["fixed"]
        role = (roles or {}).get(who.get("role") or who.get("role_location"))
        return "player" if role == "player" else ref(role) if isinstance(role, dict) and "fixed" in role else None
    return None


def plain(v):
    return v.get("value") if isinstance(v, dict) and "type" in v else v


class Check:
    def __init__(self, doc):
        self.doc, self.found = doc, defaultdict(list)
        pack = doc.get("package") or {}
        self.cfg = c = pack.get("starting_config") if isinstance(pack.get("starting_config"), dict) else {}
        self.patches = [(o.get("name") or o.get("id") or "?", o.get("starting_config_patch") or {})
                        for o in dicts(doc.get("opening_presets"))]
        every = lambda key: rows(c.get(key)) + [r for _, p in self.patches for r in rows(p.get(key))]
        self.every = every
        self.places = {p for p in rows(c.get("places")) if isinstance(p, str)}
        self.cards = {a.get("id"): a for a in dicts(doc.get("actors"))}
        self.people = {cell(r, 0) for r in every("actors")} | {"player"}
        self.people |= {i for i, a in self.cards.items() if a.get("starting_location") in self.places}
        moved = [m for o in dicts(doc.get("opening_presets")) for m in dicts(o.get("actor_overrides"))]
        self.people |= {m.get("id") for m in moved if m.get("starting_location")}
        self.facts = {cell(r, 0) for r in every("facts")}
        self.factions = {cell(r, 0) for r in rows(c.get("factions"))}
        self.fields = {f.get("key"): f for f in dicts(every("state_fields"))}
        self.schema = c.get("state_schema") if isinstance(c.get("state_schema"), dict) else {}
        self.states = {s.get("id"): s for s in dicts(self.schema.get("states"))}
        for r in dicts(self.schema.get("resources")):
            one = r.get("state_definition") or {}
            self.states[one.get("id")] = one
        for r in dicts(self.schema.get("capabilities")):
            self.states[r.get("id")] = dict(r, scope_kind="actor")
        self.dims = {d.get("id"): d for r in dicts(self.schema.get("relations")) for d in dicts(r.get("dimensions"))}
        self.coins = {cell(r, 1) for r in every("balances")} | set(map(str, rows(c.get("currency_ids"))))
        self.walk_coins(c.get("offers"))
        self.labels = dict(c.get("labels") or {})
        for _, p in self.patches:
            self.labels.update({k: v for k, v in (p.get("labels") or {}).items() if v})
        self.levels = rows(c.get("skill_levels")) or "入门 初级 中级 熟练 精通".split()

    def walk_coins(self, v):
        if isinstance(v, dict):
            if isinstance(v.get("currency"), str):
                self.coins.add(v["currency"])
            for x in v.values():
                self.walk_coins(x)
        elif isinstance(v, list):
            for x in v:
                self.walk_coins(x)

    def say(self, level, section, what, where=""):
        if "{" in str(where) and section.startswith("5"):  # each 的格子还没填，认不准
            return
        self.found[(level, section, what)].append(str(where))

    def extra(self, level, section, name, got, known, where):
        for key in (k for k in got if k not in known):
            self.say(level, section, f"{name}有引擎不认的字段“{key}”", where)

    # 0
    def top(self):
        c = self.cfg
        if not isinstance(c.get("places"), list):
            self.say("悄悄", "0", "starting_config.places 不是列表：状态、物品、钱、关系、势力都不装")
        for key in c:
            if key.lower() in ("script", "executable", "wasm", "eval", "exec"):
                self.say("整本", "0", f"starting_config 不许有“{key}”")
            elif key not in CONFIG:
                self.say("悄悄", "13.3", f"starting_config.{key} 没有地方读它")

    # 1
    def value(self, kind, spec, v):
        """v 不合这个状态时，说为什么。"""
        t = v.get("type") if isinstance(v, dict) else None
        if t is None:
            return "要写成 {\"type\",\"value\"}"
        x = v.get("value")
        if kind in ("integer", "fixed_point"):
            if t not in ("integer", "fixed_point"):
                return f"类型是 {t}，状态是 {kind}"
            try:
                n = float(x)
            except (TypeError, ValueError):
                return "不是数"
            low, high = spec.get("min"), spec.get("max")
            if (low is not None and n < float(low)) or (high is not None and n > float(high)):
                return f"{x} 不在 {low}–{high}"
        elif kind == "enum":
            if t not in ("enum", "string") or x not in (spec.get("variants") or []):
                return f"“{x}”不在选项里"
        elif kind == "string":
            if t not in ("string", "enum"):
                return f"类型是 {t}，状态是文字"
            if spec.get("max_len") is not None and len(str(x)) > spec["max_len"]:
                return f"比 max_len {spec['max_len']} 长"
        elif kind == "boolean" and t != "boolean":
            return f"类型是 {t}，状态是是否"
        return None

    def generic(self):
        sch = self.schema
        self.extra("悄悄", "1.1", "state_schema ", sch, SCHEMA, "")
        ids = [s.get("id") for s in dicts(sch.get("states"))]
        ids += [(r.get("state_definition") or {}).get("id") for r in dicts(sch.get("resources"))]
        ids += [r.get("id") for r in dicts(sch.get("capabilities"))]
        for i, n in Counter(ids).items():
            if n > 1:
                self.say("丢项", "1.1", "状态 id 重复：只留第一条（旧版引擎整套状态都不装）", i)
        labels = Counter()
        seeds = dicts(self.every("generic_state_init"))
        seeded = defaultdict(set)
        for s in seeds:
            sc = s.get("scope") if isinstance(s.get("scope"), dict) else {}
            seeded[s.get("state_id")].add(sc.get(SCOPES.get(sc.get("scope")) or "", "world"))
        for row in (dicts(self.cfg.get("states")) + [r for _, p in self.patches for r in dicts(p.get("states"))]):
            for key in row.get("set") or {}:
                seeded[key].add("short")
        # 同名状态在 state_fields 里也有时，引擎用 state_fields 那个；那边有能用的起始值，就不算没有
        fielded = {r.get("key") for r in dicts(self.every("state_init"))
                   if r.get("key") in self.fields and r.get("actor_id") in self.people
                   and not self.fits(r["key"], r.get("value"))}
        for s in dicts(sch.get("states")):
            i = s.get("id")
            if not i:
                self.say("丢项", "1.2", "状态没有 id")
                continue
            self.extra("悄悄", "1.2", "状态", s, STATE, i)
            scope = s.get("scope_kind")
            if scope is None:
                self.say("提醒", "1.2", "没有写 scope_kind，当成世界的状态", i)
            elif scope == "relation":
                self.say("悄悄", "1.3", "scope_kind 写 relation，永远写不进去", i)
            elif scope not in SCOPES:
                self.say("丢项", "1.3", f"scope_kind“{scope}”不认", i)
            vis = s.get("visibility", "public")
            if vis not in VISIBLE:
                self.say("丢项", "1.5", f"visibility“{vis}”不认，当成 hidden，玩家看不到（旧版引擎会变成公开）", i)
                vis = "hidden"
            vt = s.get("value_type") if isinstance(s.get("value_type"), dict) else {"kind": "integer"}
            for k in ("min", "max"):
                if k in s and s[k] is not None and not isinstance(s[k], dict):
                    self.say("丢项", "1.2", f"外层 {k} 写了光数字，要写 {{\"type\",\"value\"}}", i)
            low, high = plain(s.get("min")), plain(s.get("max"))
            if isinstance(low, (int, float)) and isinstance(high, (int, float)) and low > high:
                self.say("整段", "1.1", "min 比 max 大：整套状态都不装", i)
            if s.get("default_value") is not None and self.value(vt.get("kind"), {**vt, "min": None, "max": None}, s["default_value"]):
                self.say("提醒", "1.2", "default_value 类型不对，用零值", i)
            d = s.get("display") if isinstance(s.get("display"), dict) else {}
            self.extra("悄悄", "1.6", "display ", d, DISPLAY, i)
            mode = d.get("mode")
            if mode is not None and (not isinstance(mode, dict) or mode.get("mode") not in MODES):
                self.say("丢项", "1.6", "display.mode 要写成 {\"mode\":\"bar\"} 这样", i)
            name = str(d.get("label") or i)
            labels[name] += 1
            w = s.get("changes_when")
            good = isinstance(w, str) and w.strip() or isinstance(w, dict) and any(isinstance(w.get(k), str) and w[k].strip() for k in ("up", "down"))
            if w is not None and not good:
                self.say("悄悄", "1.7", "changes_when 只认一句话，或 up、down", i)
            elif w is None and not s.get("formula") and s.get("mutability") != "immutable" and not INTERNAL.search(i):
                self.say("悄悄", "1.7", "没有 changes_when，主持人不知道什么时候改它", i)
            if vis not in ("hidden", "dev_only") and not s.get("formula") and i not in seeded and i not in fielded:
                self.say("悄悄", "1.1", "没有起始值：开局面板上没有它", i)
            if INTERNAL.search(i) and vis not in ("hidden", "dev_only"):
                self.say("悄悄", "1.5", "id 像内部编号，默认面板和“其他状态”不画", i)
        for name, n in labels.items():
            if n > 1:
                self.say("提醒", "1.6", "几个状态同名，主持人按名字改会认错", name)
        for key in ("groups", "thresholds", "drifts"):
            for r in dicts(sch.get(key)):
                for i in r.get("members") or [r.get("state_id")]:
                    if i not in self.states:
                        if key == "groups":
                            self.say("丢项", "1.1", "分组里没有定义的状态：从分组去掉（旧版引擎整套状态都不装）", f"{r.get('id')}：{i}")
                        else:
                            self.say("整段", "1.1", f"{key} 用到没定义的状态：整套状态都不装", i)
                if key == "thresholds" and r.get("signals"):
                    self.say("悄悄", "1.8", "thresholds.signals 暂不支持", r.get("threshold_id"))
                if key == "drifts" and r.get("state_id") in self.states:
                    if self.states[r["state_id"]].get("scope_kind") not in ("world", None) and r["state_id"] not in seeded:
                        self.say("悄悄", "1.8", "drifts 的状态谁都没有起始值，不会动", r["state_id"])
        for r in dicts(sch.get("resources")):
            if any(r.get(k) is not None for k in ("regeneration", "consumption", "capacity", "pressure_below")):
                self.say("悄悄", "1.8", "resources 的回复、消耗、上限没有人执行", (r.get("state_definition") or {}).get("id"))
        if sch.get("affordance_bindings"):
            self.say("悄悄", "1.8", "affordance_bindings 暂不支持", len(sch["affordance_bindings"]))
        for r in dicts(sch.get("relations")):
            for d in dicts(r.get("dimensions")):
                if d.get("decay"):
                    self.say("悄悄", "1.8", "关系维度的 decay 暂不支持", d.get("id"))
        if seeds and not self.states:
            self.say("丢项", "1.4", "写了 generic_state_init，没有 state_schema", len(seeds))
            return
        held = {"actor": self.people, "location": self.places, "faction": self.factions}
        for s in seeds:
            i, sc = s.get("state_id"), s.get("scope") if isinstance(s.get("scope"), dict) else {}
            d = self.states.get(i)
            if not d:
                self.say("丢项", "1.4", "起始值的状态没有定义", i)
                continue
            kind = sc.get("scope")
            if kind != (d.get("scope_kind") or "world"):
                self.say("丢项", "1.4", "起始值的 scope 和 scope_kind 不一样", i)
                continue
            who = sc.get(SCOPES.get(kind) or "")
            if kind in held and who not in held[kind]:
                self.say("悄悄", "1.4", "起始值写给了不存在的人、地点或组织", f"{who}.{i}")
            vt = d.get("value_type") if isinstance(d.get("value_type"), dict) else {"kind": "integer"}
            why = self.value(vt.get("kind"), vt, s.get("value"))
            if why:
                self.say("丢项", "1.4", "状态起始值不对：去掉这一条（旧版引擎整本装不进）", f"{who or 'world'}.{i}：{why}")

    # 2
    def scenario(self):
        for f in dicts(self.every("state_fields")):
            k = f.get("key")
            if not k:
                self.say("丢项", "2.1", "情景字段没有 key")
                continue
            if len(k) > 64:
                self.say("整本", "2.1", "字段 key 超过 64 字", k)
            self.extra("丢项", "2.1", "情景字段", f, FIELD, k)
            w = f.get("changes_when")
            if w is not None and not (isinstance(w, str) and w.strip() or isinstance(w, dict) and any(
                    isinstance(w.get(u), str) and w[u].strip() for u in ("up", "down"))):
                self.say("悄悄", "2.4", "changes_when 只认一句话，或 up、down", k)
            kind = f.get("kind") if isinstance(f.get("kind"), dict) else {}
            if kind.get("kind") not in ("gauge", "enum", "flag", "tag", "note"):
                self.say("丢项", "2.1", "字段的 kind 不认", k)
            if not f.get("display_name") or len(str(f.get("display_name"))) > 64:
                self.say("丢项", "2.1", "display_name 没写，或超过 64 字", k)
        self.check_init(rows(self.cfg.get("state_init")), "")
        for name, p in self.patches:
            self.check_init(rows(p.get("state_init")), f"开局“{name}”")

    def fits(self, key, v):
        kind = (self.fields.get(key) or {}).get("kind") or {}
        t = kind.get("kind")
        if not isinstance(v, dict) or len(v) != 1:
            return "丢项", "要写成 {\"gauge\":5} 这样"
        (name, x), = v.items()
        if name not in ("gauge", "enum", "flag", "tag", "note"):
            return "丢项", "要写成 {\"gauge\":5} 这样"
        if name != t:
            return "丢项", f"写的是 {name}，字段是 {t}（旧版引擎整本装不进）"
        if t == "gauge" and INT(x) and not kind.get("min", x) <= x <= kind.get("max", x):
            return "丢项", f"{x} 不在 {kind.get('min')}–{kind.get('max')}（旧版引擎整本装不进）"
        if t == "enum" and x not in (kind.get("values") or []):
            return "悄悄", f"“{x}”不在 values 里"
        return None

    def check_init(self, init, where):
        for r in (x for x in init if isinstance(x, dict)):
            who, key = r.get("actor_id"), r.get("key")
            if key not in self.fields or who not in self.people:
                self.say("丢项", "2.2", "state_init 的人物或字段不存在", f"{where}{who}.{key}")
                continue
            bad = self.fits(key, r.get("value"))
            if bad:
                self.say(bad[0], "2.2", "state_init 的值不对", f"{where}{who}.{key}：{bad[1]}")

    # 3
    def panel(self):
        o = self.cfg.get("observatory")
        if o is None:
            return
        if not isinstance(o, dict):
            self.say("整段", "3.2", "observatory 不是对象")
            return
        self.extra("悄悄", "3.2", "observatory ", o, S("pages open words"), "")
        self.opened = set(map(str, rows(o.get("open"))))
        for k in self.opened - set(self.fields):
            self.say("悄悄", "3.2", "open 里不是情景字段", k)
        for k, v in (o.get("words") or {}).items():
            if not isinstance(v, str):
                self.say("悄悄", "3.2", "words 的值不是文字", k)
        if len(rows(o.get("pages"))) > 16:
            self.say("丢项", "3.2", "面板超过 16 页", len(o["pages"]))
        for p in dicts(o.get("pages")):
            at = str(p.get("title") or p.get("id"))
            self.when(p.get("when"), at)
            for b in dicts(p.get("blocks")):
                t = b.get("type")
                here = f"{at}/{b.get('title') or t}"
                if t not in BLOCKS:
                    self.say("丢项", "3.3", f"没有“{t}”这种块", here)
                    continue
                self.extra("丢项", "3.3", f"{t} 块", b, BLOCKS[t], here)
                self.when(b.get("when"), here)
                of = b.get("of") if t == "readings" else b.get("who") if t == "person" else None
                if t == "person" and (b.get("who") == "player" or b.get("who") not in self.people):
                    self.say("丢项", "3.3", "person 块的 who 不是人物，或写了 player", here)
                if t == "threads" and not self.cfg.get("storylets"):
                    self.say("丢项", "3.3", "没有奇遇，threads 块去掉", here)
                read = dicts(b.get("show")) if t in ("protagonist", "person") else dicts(b.get("items"))
                for r in dicts(b.get("rows")):
                    self.when(r.get("when"), here)
                    read += dicts(r.get("items"))
                bars = t == "readings" and b.get("style") == "bars"
                ok = [self.reading(x, of, here, bars=bars) for x in read]
                if bars and ok and not any(ok):
                    self.say("悄悄", "1.6", "style 写了 bars，没有一个读数画得出条（要整数、上下限都有、不是名次）", here)

    def reading(self, b, of, where, cond=False, bars=False):
        """这个读数能不能画条。"""
        if b.get("sum"):
            if not b.get("label"):
                self.say("丢项", "3.4", "sum 没有写 label", where)
            return False
        s, who = b.get("state"), b.get("of") or of or "player"
        at = f"{where}：{s}"
        if b.get("towards"):
            if s not in self.dims:
                self.say("丢项", "3.4", "写了 towards，没有这个关系维度", at)
                return False
            return self.barred(b, self.dims[s], s, bars, at)
        if who not in ("player", "world", "here") and who not in self.people and who not in self.places:
            self.say("丢项", "3.4", "of 不是人物或地点（组织、物品不行）", f"{at} of {who}")
            return False
        if s in self.fields:
            f = self.fields[s]
            if s not in self.opened and (who != "player" or f.get("visible") is False):
                self.say("丢项", "3.4", "别人的、或 visible:false 的情景字段，没有写进 open", at)
            return (f.get("kind") or {}).get("kind") == "gauge"
        d = self.states.get(s)
        if not d:
            self.say("丢项", "3.4", "面板读的状态没有定义", at)
            return False
        kind = d.get("scope_kind") or "world"
        want = "world" if who == "world" else "location" if who == "here" or who in self.places else "actor"
        if kind != want:
            self.say("丢项", "3.4", f"状态归 {kind}，of 写成了 {who}", at)
        vis, mode = d.get("visibility", "public"), ((d.get("display") or {}).get("mode") or {})
        vis = vis if vis in VISIBLE else "hidden"
        if vis == "dev_only" or (vis in ("hidden", "owner_only", "actor_known") and who != "player"):
            self.say("丢项", "3.4", "这个状态玩家看不到", at)
        elif cond and vis == "hidden":
            self.say("丢项", "3.5", "隐藏的状态不能当显示条件", at)
        elif vis == "hidden":
            self.say("提醒", "1.5", "hidden 的状态写进面板，会画出来", at)
        if isinstance(mode, dict) and mode.get("mode") == "hidden":
            self.say("丢项", "3.4", "display.mode 是 hidden，不能写进面板", at)
        return self.barred(b, d, s, bars, at)

    def barred(self, b, d, s, bars, at):
        show = d.get("display") if isinstance(d.get("display"), dict) else {}
        mode = show.get("mode")
        mode = mode.get("mode", "exact") if isinstance(mode, dict) else "exact"
        if mode == "bar":
            return True
        vt = d.get("value_type") if isinstance(d.get("value_type"), dict) else {"kind": "integer"}
        low = plain(d.get("min")) if d.get("min") is not None else vt.get("min")
        high = plain(d.get("max")) if d.get("max") is not None else vt.get("max")
        if not bars or mode != "exact" or vt.get("kind") != "integer" or not (INT(low) and INT(high)) or low >= high:
            return False
        name = re.split("[（(]", str(b.get("label") or show.get("label") or s))[0].strip().lower()
        place = name.endswith(PLACE_NAMES) or low >= 1 and str(show.get("unit") or "").strip() in ("名", "位", "위", "등", "th")
        if not place:
            self.say("提醒", "1.6", "只靠 style: bars 画条，旧版引擎只有数字。要新旧都有，状态写 mode bar", at)
        return not place

    def when(self, w, where):
        if not isinstance(w, dict):
            return
        self.extra("丢项", "3.5", "when ", w, S("state of equals in at_least"), where)
        if sum(k in w for k in ("equals", "in", "at_least")) > 1:
            self.say("丢项", "3.5", "when 的 equals、in、at_least 只能写一个", where)
        self.reading(w, None, where, cond=True)

    # 4
    def cast(self):
        c = self.cfg
        core = 0
        for i, a in self.cards.items():
            if i not in self.people:
                self.say("悄悄", "4.1", "有人物卡，但哪个开局都没有放进世界", i)
            r = a.get("records") if isinstance(a.get("records"), dict) else {}
            for k, v in r.items():
                if not isinstance(v, str):
                    self.say("丢项", "4.2", f"records.{k} 不是文字", i)
            t = str(r.get("tier") or "").strip()
            core += t in ("core", "核心")
            if t and t not in ("core", "核心", "highlight", "亮点", "major", "functional", "功能"):
                self.say("悄悄", "4.3", "tier 写了引擎不认的字，当成最低一档", f"{i}={t}")
            if t == "核心":
                self.say("悄悄", "4.3", "tier 写“核心”，第一次见面不算奇遇，要写 core", i)
            if not t and any(str(x).lower() in ("核心", "core", "主角团", "主要人物") for x in rows(a.get("tags"))):
                self.say("悄悄", "4.3", "“核心”只写在 tags 里，没有写 records.tier", i)
        if len(self.cards) > 1 and not core:
            self.say("悄悄", "4.3", "没有一个人写了 tier: core", f"{len(self.cards)} 张卡")
        for r in dicts(self.every("relationships")):
            for k in ("a", "b"):
                if r.get(k) not in self.people:
                    self.say("整本", "4.4", "relationships 里的人不在世界里", r.get(k))
            self.extra("丢项", "4.4", "relationships ", r, FEELINGS | {"a", "b"}, f"{r.get('a')}→{r.get('b')}")
        for r in rows(c.get("relations")):
            kind, a, b = cell(r, 0), cell(r, 1), cell(r, 2)
            if kind not in TIES:
                self.say("悄悄", "4.5", f"纽带种类“{kind}”不认，这一行跳过", r)
            elif a not in self.people or b not in self.people or a == b:
                self.say("悄悄", "4.5", "纽带有一头不是人物，这一行跳过", r)
        for r in dicts(self.every("personalities")):
            if r.get("actor") not in self.people:
                self.say("整本", "4.6", "personalities 里的人不在世界里", r.get("actor"))
        for r in dicts(self.every("goals")):
            if r.get("subject") not in self.people:
                self.say("整本", "4.7", "goals 里的人不在世界里", r.get("subject"))
            if not isinstance(r.get("spec"), dict) or r["spec"].get("kind") not in ("obtain_currency", "recover_property"):
                self.say("丢项", "4.7", "goals.spec 只认挣钱、讨回东西两种", r.get("goal_id"))
        f = c.get("factions")
        if f is not None and not isinstance(f, list):
            self.say("整段", "4.9", "factions 要写成一对一对的列表")
        for r in rows(f):
            i, o = cell(r, 0), cell(r, 1)
            if not isinstance(o, dict) or not isinstance(o.get("members"), list):
                self.say("丢项", "4.9", "组织没有 members，或不是一对", i)
                continue
            self.extra("悄悄", "4.9", "组织", o, FACTION, i)
            gone = [m for m in o["members"] + ([o["leader"]] if o.get("leader") else []) if m not in self.people]
            if gone:
                self.say("整本", "4.9", "组织的成员或首领不在世界里", f"{i}：{'、'.join(map(str, gone[:3]))}")
            if not o.get("display_name"):
                self.say("悄悄", "4.9", "组织没有 display_name，露出 id", i)
            for k, v in (o.get("resources") or {}).items():
                if not INT(v) or v < 0:
                    self.say("丢项", "4.9", "组织的 resources 不是正整数", f"{i}.{k}")
            for k, v in (o.get("policies") or {}).items():
                if not isinstance(v, str):
                    self.say("丢项", "4.9", "policies 的值不是文字", f"{i}.{k}")
                elif k == "seat" and v not in self.places:
                    self.say("悄悄", "4.9", "驻地 seat 不是地点", f"{i}：{v}")
                elif k == "treasury" and v not in set(o["members"]) | {o.get("leader")}:
                    self.say("悄悄", "4.9", "司库 treasury 不是本组织的人", f"{i}：{v}")
                elif k not in ("seat", "treasury", "holds") and not k.startswith("leadership_delegate:"):
                    self.say("悄悄", "4.9", f"policies.{k} 引擎不读", i)
        for r in dicts(c.get("offices")):
            if not r.get("office") or r.get("holder") not in self.people:
                self.say("悄悄", "4.10", "职位没有 office，或 holder 不在世界里", r.get("office"))
        for r in self.every("dead"):
            if not isinstance(r, dict) or r.get("actor") not in self.people:
                self.say("悄悄", "4.10", "dead 要写 {\"actor\":\"id\"}，而且人在世界里", r)
        coin = (c.get("autonomy") or {}).get("currency") if isinstance(c.get("autonomy"), dict) else None
        if self.coins and coin and coin not in self.coins:
            self.say("悄悄", "4.10", "autonomy.currency 不是剧本里的钱，后台的人不会去挣", coin)

    # 5
    def cond(self, k, where, roles, level="丢项"):
        if not isinstance(k, dict):
            self.say(level, "5.7", "条件不是对象", where)
            return
        name = k.get("cond")
        if name is None:
            for one in (rows(k.get("any")) + rows(k.get("all")) + ([k["not"]] if isinstance(k.get("not"), dict) else [])):
                self.cond(one, where, roles, level)
            return
        if name not in CONDS:
            self.say(level, "5.7", f"没有“{name}”这种条件", where)
            return
        must, may = CONDS[name]
        for f in must - set(k):
            self.say(level, "5.7", f"条件 {name} 缺 {f}", where)
        self.extra(level, "5.7", f"条件 {name} ", k, must | may | {"cond"}, where)
        if "op" in must and k.get("op") not in OPS:
            self.say(level, "5.7", f"op“{k.get('op')}”不认，要写 gte 这样", where)
        if name in ("all", "any"):
            for one in rows(k.get("of")):
                self.cond(one, where, roles, level)
            if name == "any" and k.get("of") == []:
                self.say("悄悄", "5.7", "any 是空的，永远不成立", where)
        elif name == "not":
            self.cond(k.get("of"), where, roles, level)
        elif name in ("state_field_cmp", "state_field_eq", "state_rank"):
            f = self.fields.get(k.get("key"))
            if not f:
                hint = "（它在 state_schema 里，要用 state_cmp）" if k.get("key") in self.states else ""
                self.say("悄悄", "5.7", f"{name} 读的不是情景字段，永远不成立{hint}", f"{where}：{k.get('key')}")
            else:
                kind = f.get("kind") or {}
                if name != "state_field_eq" and kind.get("kind") != "gauge":
                    self.say("悄悄", "5.7", f"{name} 只能比数值字段，永远不成立", f"{where}：{k.get('key')}")
                if name == "state_field_eq" and self.fits(k["key"], k.get("value")):
                    self.say("悄悄", "5.7", "state_field_eq 的值这个字段不会有，永远不成立",
                             f"{where}：{k.get('key')}：{self.fits(k['key'], k.get('value'))[1]}")
        elif name == "state_cmp":
            d = self.states.get(k.get("state"))
            if not d:
                hint = "（它在 state_fields 里，要用 state_field_cmp）" if k.get("state") in self.fields else ""
                if k.get("state") not in self.dims:
                    self.say("悄悄", "5.7", f"state_cmp 读的状态没有定义，永远不成立{hint}", f"{where}：{k.get('state')}")
            else:
                self.of(k.get("of", {"actor": "player"}), d, k.get("state"), where, "条件永远不成立", "5.7")
        elif name in ("fact_known", "fact_unknown"):
            if k.get("fact") not in self.facts:
                self.say("悄悄", "5.7", f"{name} 问的事实不在 facts 里", f"{where}：{k.get('fact')}")
            elif name == "fact_known":
                self.asked.add(k["fact"])
        elif name == "relationship_cmp" and k.get("dimension") not in FEELINGS:
            self.say(level, "5.7", f"没有“{k.get('dimension')}”这个感情轴", where)
        elif name == "calendar_date" and not isinstance((self.cfg.get("time_scale") or {}).get("calendar"), dict):
            self.say("悄悄", "5.7", "剧本没有日历，calendar_date 永远不成立", where)
        elif name == "skill_cmp" and k.get("level") and k["level"] not in self.levels:
            self.say("悄悄", "5.7", "skill_cmp 的等级不在 skill_levels 里", f"{where}：{k['level']}")
        elif name == "world_time_modulo":
            p, a, b = (k.get(x) for x in ("period_ticks", "from_tick", "to_tick"))
            if all(map(INT, (p, a, b))) and not (p > 0 and a < b <= p):
                self.say(level, "5.7", "world_time_modulo 的窗口写反了", where)
        elif name == "money_cmp" and k.get("currency") not in self.coins:
            self.say("悄悄", "5.7", "money_cmp 的货币剧本里没有", f"{where}：{k.get('currency')}")
        for f in ("place",):
            p = ref(k.get(f), roles) if f in k else None
            if isinstance(k.get(f), str):
                self.say(level, "5.6", "地点要写成 {\"fixed\":\"id\"}", where)
            elif p is not None and isinstance(k[f], dict) and "fixed" in k[f] and p not in self.places:
                self.say("悄悄", "5.7", "条件里的地点不存在，永远不成立", f"{where}：{p}")
        for f in ("actor", "subject", "object", "a", "b", "holder", "who"):
            p = ref(k.get(f), roles)
            if p and p not in self.people:
                self.say("悄悄", "5.7", "条件里的人物不存在", f"{where}：{p}")

    def of(self, of, d, state, where, end, section):
        kind = d.get("scope_kind") or "world"
        got = of if isinstance(of, str) else next(iter(of), None) if isinstance(of, dict) else None
        want = {"location": "place", "custom_entity": "custom"}.get(kind, kind)
        if got != want:
            self.say("悄悄", section, f"状态归 {kind}，of 写的是 {got}：{end}", f"{where}：{state}")

    def hook(self, h, where, roles):
        if not isinstance(h, dict) or not h:
            self.say("丢项", "5.6", "结果不是对象", where)
            return None
        name = next(iter(h))
        if SHORT_HOOK & set(h):  # 短写法，读包时展开
            return None
        if name not in HOOKS or len(h) > 1:
            self.say("丢项", "5.6", f"没有“{'、'.join(h)}”这种结果（一个大括号只放一个）", where)
            return None
        v = h[name]
        if not isinstance(v, dict):
            self.say("丢项", "5.6", f"结果 {name} 要写成对象", where)
            return name
        must, may = HOOKS[name]
        for f in must - set(v):
            self.say("丢项", "5.6", f"结果 {name} 缺 {f}", where)
        self.extra("丢项", "5.6", f"结果 {name} ", v, must | may, where)
        whole = "整个选项都不生效"
        if name == "mutate_state":
            key = v.get("key")
            if key not in self.fields:
                hint = "（它在 state_schema 里，要用 change_state）" if key in self.states else ""
                self.say("悄悄", "5.6", f"mutate_state 改的不是情景字段：{whole}{hint}", f"{where}：{key}")
            else:
                bad = self.fits(key, v.get("value"))
                if v.get("op") in ("add", "sub"):
                    bad = None if isinstance(v.get("value"), dict) and "gauge" in v["value"] and self.fields[key].get("kind", {}).get("kind") == "gauge" else ("", "加减只能用数值字段")
                if bad:
                    self.say("悄悄", "5.6", f"mutate_state 的值不对：{whole}", f"{where}：{key}：{bad[1]}")
        elif name == "change_state":
            d = self.states.get(v.get("state"))
            if d:
                self.of(v.get("of"), d, v.get("state"), where, "这一条跳过", "5.6")
                vt = d.get("value_type") or {}
                if vt.get("kind") == "enum" and v.get("op", "set") == "set" and v.get("value") not in (vt.get("variants") or []):
                    self.say("悄悄", "5.6", "change_state 的字不在选项里，这一条跳过", f"{where}：{v.get('state')}={v.get('value')}")
            elif v.get("state") not in self.dims:
                hint = "（它在 state_fields 里，要用 mutate_state）" if v.get("state") in self.fields else ""
                self.say("悄悄", "5.6", f"change_state 的状态没有定义，这一条跳过{hint}", f"{where}：{v.get('state')}")
        elif name == "change_feeling" and v.get("dimension") not in FEELINGS:
            self.say("丢项", "5.6", f"没有“{v.get('dimension')}”这个感情轴，这一条去掉", where)
        elif name in ("change_reputation", "change_hostility"):
            for f in [v.get("faction")] + ([v.get("toward")] if name.endswith("hostility") else []):
                if f not in self.factions:
                    self.say("悄悄", "5.6", f"{name} 的组织不存在，这一条跳过", f"{where}：{f}")
        elif name == "grant_item" and v.get("item") in self.coins:
            self.say("丢项", "5.6", "grant_item 不能凭空给钱", f"{where}：{v.get('item')}")
        elif name == "learn_skill" and v.get("level") not in self.levels:
            self.say("悄悄", "5.6", f"learn_skill 的等级不在 skill_levels 里：{whole}", f"{where}：{v.get('level')}")
        elif name == "trade" and v.get("currency") not in self.coins:
            self.say("悄悄", "5.6", "trade 的货币剧本里没有，点不了", f"{where}：{v.get('currency')}")
        if name in ("tell", "learn_fact"):
            if v.get("fact") not in self.facts:
                self.say("悄悄", "5.6", f"{name} 的事实不在 facts 里：{whole}", f"{where}：{v.get('fact')}")
            self.given.add(v.get("fact"))
        if name == "move":
            p = v.get("to")
            if isinstance(p, str):
                self.say("丢项", "5.6", "地点要写成 {\"fixed\":\"id\"}", where)
            elif isinstance(p, dict) and "fixed" in p and p["fixed"] not in self.places:
                self.say("悄悄", "5.6", f"move 的地点不存在：{whole}", f"{where}：{p['fixed']}")
        if name == "open_container" and v.get("container") not in self.boxes:
            self.say("悄悄", "5.6", f"open_container 的箱子不在 containers 里：{whole}", f"{where}：{v.get('container')}")
        for f in ("actor", "who", "speaker", "audience", "from", "to", "promisor", "promisee", "subject", "a", "b", "buyer", "seller"):
            if f == "to" and name == "move":
                continue
            p = ref(v.get(f), roles)
            if p and p not in self.people:
                self.say("悄悄", "5.6", f"结果 {name} 里的人物不存在", f"{where}：{p}")
        return name

    def story(self, pack, base):
        if isinstance(pack, list):
            pack = {"storylets": pack}
        if not isinstance(pack, dict):
            return
        rules = {(r.get("def_id"), r.get("choice_id")) for r in dicts(pack.get("autonomous_rules"))}
        ruled = {i for i, _ in rules}
        defaults = pack.get("defaults") if isinstance(pack.get("defaults"), dict) else {}
        own = (self.cfg.get("limits") or {}).get("own_rules") not in (None, 0, False, "0", "off", "关")
        ids, seen = Counter(), {}
        table = []
        for s in dicts(pack.get("storylets")) + dicts(pack.get("with")):  # {"each", "storylets"} 是一组短写法
            table += dicts(s["storylets"]) if isinstance(s.get("storylets"), list) else [s]
        for s in table:
            i = str(s.get("id"))
            ids[i] += 1
            s = {**{k: v for k, v in defaults.items() if k != "choice"}, **s}
            seen[i] = s
            for f in ("id", "title"):
                if not s.get(f):
                    self.say("丢项", "5.2", f"奇遇缺 {f}", i)
            self.extra("丢项", "5.2", "奇遇", s, STORYLET | SHORT_STORYLET, i)
            roles = s.get("roles") if isinstance(s.get("roles"), dict) else {}
            if isinstance(s.get("location"), str):
                self.say("丢项", "5.2", "location 要写成 {\"fixed\":\"id\"}", i)
            elif isinstance(s.get("location"), dict) and "fixed" in s["location"] and s["location"]["fixed"] not in self.places:
                self.say("悄悄", "5.2", "奇遇的地点不存在，永远不出现", f"{i}：{s['location']['fixed']}")
            if s.get("expiration") is not None and not isinstance(s["expiration"], dict):
                self.say("丢项", "5.2", "expiration 要写成 {\"after_tick\":数}", i)
            for t in rows(s.get("tags")):
                if t not in TAGS and not str(t).startswith("played:no:"):
                    self.say("提醒", "5.3", "标签没有作用", t)
            if not s.get("player_facing") and i not in ruled and not s.get("auto"):
                self.say("悄悄", "5.1", "既没有 player_facing，也没有自己跑的规则：没人看得到", i)
            for k in rows(s.get("preconditions")):
                self.cond(k, i, roles)
            for r in dicts(s.get("reveals")):
                self.extra("丢项", "5.5", "reveals ", r, S("fact title secret"), i)
                if r.get("fact") not in self.facts:
                    self.say("悄悄", "5.5", "reveals 的事实不在 facts 里", f"{i}：{r.get('fact')}")
                elif not r.get("secret"):
                    self.given.add(r["fact"])
            choices = dicts(s.get("choices"))
            if s.get("player_facing") and choices and not any(
                    {**(defaults.get("choice") or {}), **k}.get("resolves") or k.get("advances_to") is not None for k in choices):
                self.say("悄悄", "5.6", "没有一个选项写 resolves: true，办了也不算完", i)
            for k in choices:
                k = {**(defaults.get("choice") or {}), **k}
                at = f"{i}/{k.get('id')}"
                for f in ("id", "label"):
                    if not k.get(f):
                        self.say("丢项", "5.6", f"选项缺 {f}", at)
                self.extra("丢项", "5.6", "选项", k, CHOICE | SHORT_CHOICE, at)
                if k.get("advances_to") is not None and s.get("beats") and k["advances_to"] >= len(s["beats"]):
                    self.say("丢项", "5.6", "advances_to 超出 beats", at)
                for r in rows(k.get("requires")):
                    self.cond(r, at, roles)
                names = [self.hook(h, at, roles) for h in rows(k.get("hooks"))]
                for w in dicts(k.get("chances")):
                    self.extra("丢项", "5.6", "chances ", w, S("label weight by hooks"), at)
                    for h in rows(w.get("hooks")):
                        self.hook(h, at, roles)
                if s.get("player_facing") and k.get("later") is None and k.get("resolves") and re.search("暂不|先不|改日|改天|以后|回头|不急|再说|下次|稍后", str(k.get("label"))) and names == ["advance_time"]:
                    self.say("提醒", "5.6", "标签像“先放一放”，以后还会再来。真拒绝要写 later: false", at)
                if (s.get("id"), k.get("id")) in rules:
                    self.rule(s, k, names, roles, own, at)
        for i, n in ids.items():
            if n > 1 and "{" not in i:
                self.say("丢项", "5.2", "奇遇 id 重复，后面的去掉", i)
        for i, ch in rules:
            if i not in seen and i not in base:
                self.say("丢项", "5.8", "自己跑的规则指向不存在的奇遇", i)
            elif i in seen and ch not in {k.get("id") for k in dicts(seen[i].get("choices"))}:
                self.say("丢项", "5.8", "自己跑的规则指向不存在的选项", f"{i}/{ch}")
        for i, s in seen.items():
            for o in rows(s.get("exclusive_with")):
                if o not in seen and o not in base:
                    self.say("悄悄", "5.2", "exclusive_with 指向不存在的奇遇", f"{i}→{o}")
        return seen

    def rule(self, s, k, names, roles, own, at):
        bad = ("奇遇是 player_facing" if s.get("player_facing") else "选项没有 resolves: true" if not k.get("resolves")
               else "带 chances" if k.get("chances") else "没有结果" if not k.get("hooks") else None)
        bad = bad or next((f"结果 {n} 不能自己跑" for n in names if n in UNSAFE), None)
        if bad:
            self.say("丢项", "5.8", f"自己跑的规则不收：{bad}", at)
            return
        if own:
            return
        mine = lambda who: ref(who, roles) == "player" or who == "player"
        beats = s.get("beats")
        h = rows(k.get("hooks"))
        first = next(iter(h[0].items())) if len(h) == 1 and isinstance(h[0], dict) and h[0] else (None, {})
        v = first[1] if isinstance(first[1], dict) else {}
        player = (first[0] == "mutate_state" and mine(v.get("actor"))) or (first[0] == "learn_fact" and mine(v.get("who"))) \
            or (first[0] == "change_state" and isinstance(v.get("of"), dict) and mine(v["of"].get("actor")))
        waits = (len(h) != 1 or not (s.get("once") or (s.get("cooldown_ticks") or 0) > 0) or mine(k.get("actor", "player"))
                 or player or (beats and not (len(beats) == 1 and beats[0].get("kind") == "npc_hook")))
        if waits:
            self.say("悄悄", "5.8", "这条规则要在 limits 里写 own_rules: 1 才跑", at)

    # 6 7
    def ends(self):
        o = self.cfg.get("story_outcomes")
        if isinstance(o, dict):
            self.extra("丢项", "6", "story_outcomes ", o, S("endings truth_reveals"), "")
            total = 0
            for key in ("endings", "truth_reveals"):
                for r in dicts(o.get(key)):
                    total += 1
                    self.extra("丢项", "6", "结局", r, S("id title when judge note fact"), r.get("id"))
                    for f in ("id", "title", "when") + (("fact",) if key == "truth_reveals" else ()):
                        if not r.get(f):
                            self.say("丢项", "6", f"{key} 缺 {f}", r.get("id"))
                    if key == "endings" and r.get("fact"):
                        self.say("丢项", "6", "endings 不能写 fact", r.get("id"))
                    if r.get("fact") and r["fact"] not in self.facts:
                        self.say("悄悄", "6", "真相的 fact 不在 facts 里", f"{r.get('id')}：{r['fact']}")
                    if '"role"' in json.dumps(r.get("when")):
                        self.say("丢项", "6", "结局的条件不能用 role", r.get("id"))
                    for k in rows(r.get("when")):
                        self.cond(k, f"结局 {r.get('id')}", {})
            if total > 256:
                self.say("丢项", "6", "结局和真相超过 256 条", total)
        secrets = self.cfg.get("secrets")
        cards = {e.get("id") for b in self.books() for e in dicts(b.get("entries"))}
        knows = defaultdict(set)
        for r in self.every("knowledge"):
            knows[cell(r, 1)].add(cell(r, 0))
        for r in dicts(secrets):
            i = r.get("id")
            self.extra("悄悄", "7", "秘密", r, SECRET, i)
            for f in ("id", "label", "content"):
                if not str(r.get(f) or "").strip():
                    self.say("丢项", "7", f"秘密缺 {f}", i)
            h = r.get("holders")
            if not h:
                self.say("悄悄", "7", "秘密没有写 holders，引擎不知道谁握着", i)
            for one in h or []:
                who = one.get("actor_id") if isinstance(one, dict) else None
                if who is None:
                    self.say("丢项", "7", "holders 要写 {\"actor_id\":\"id\"}", i)
                elif who not in self.people:
                    self.say("悄悄", "7", "holders 里的人不在世界里", f"{i}：{who}")
                elif r.get("fact_id") and who not in knows[r["fact_id"]]:
                    self.say("悄悄", "7", "握着秘密的人，knowledge 里没有写他知道", f"{i}：{who}")
            if r.get("fact_id") and r["fact_id"] not in self.facts:
                self.say("悄悄", "7", "秘密的 fact_id 不在 facts 里", f"{i}：{r['fact_id']}")
            if r.get("tier", "secret") not in ("secret", "top_secret"):
                self.say("丢项", "7", "秘密的 tier 只认 secret、top_secret", i)
            for e in rows(r.get("entries")):
                if str(e).split(":")[-1] not in cards:
                    self.say("丢项", "7", "秘密的 entries 不是世界书条目", f"{i}：{e}")
            when = (r.get("reveal") or {}).get("when") if isinstance(r.get("reveal"), dict) else None
            if when is not None:
                if isinstance(when, list):
                    self.say("丢项", "7", "reveal.when 是一个条件，不是列表", i)
                else:
                    self.cond(when, f"秘密 {i}", {})

    # 8 9 10
    def rest(self):
        c = self.cfg
        p = c.get("remote_tell")
        if p is not None and p is not True and not isinstance(p, dict):
            self.say("悄悄", "8", "remote_tell 要写 true 或对象，等于没有手机", p)
        if isinstance(p, dict):
            self.extra("悄悄", "8", "remote_tell ", p, PHONE, "")
            for a in rows(p.get("apps")):
                if a not in APPS:
                    self.say("悄悄", "8", "手机没有这个应用", a)
            if p.get("form") not in (None, "phone", "jade_slip", "letter"):
                self.say("悄悄", "8", "remote_tell.form 不认，当成手机", p["form"])
            for i in rows(p.get("directory")) + rows(p.get("without")):
                if i not in self.people:
                    self.say("悄悄", "8", "手机名单里的人不在世界里", i)
            need = p.get("holder_requires")
            if isinstance(need, dict) and (need.get("state") not in self.fields or not any(k in need for k in ("min", "max", "not"))):
                self.say("悄悄", "8", "holder_requires 不起作用（state 要是情景字段，还要 min、max 或 not）", need.get("state"))
        t = c.get("time_scale")
        if isinstance(t, dict):
            self.extra("悄悄", "9", "time_scale ", t, TIME, "")
            cal = t.get("calendar")
            if cal is not None and not self.calendar(cal):
                self.say("悄悄", "9.1", "日历写坏了，整个日历都没有")
            self.gather(rows(t.get("gatherings")), "")
            for r in dicts(t.get("milestones")):
                if not INT(r.get("at_day")):
                    self.say("悄悄", "9", "milestones 没有 at_day，去掉", r.get("label"))
            for r in dicts(t.get("over_time")):
                if "item" in r or "from_item" in r:
                    if r.get("item") in self.coins:
                        self.say("丢项", "9", "over_time 不能补钱", r.get("item"))
                    continue
                parts = dicts(r.get("changes")) or [{"key": k} for k in rows(r.get("key"))] or [r]
                for one in parts:
                    self.timed(one.get("key"), "over_time")
                    if not any({**r, **one}.get(k) for k in ("per_day", "per_month", "per_year")):
                        self.say("悄悄", "9", "over_time 没有写速度", one.get("key"))
            for key in ("interrupt_when", "fate_when"):
                for r in dicts(t.get(key)):
                    if r.get("op") not in ("<=", ">=", "<", ">", "=="):
                        self.say("悄悄", "9", f"{key} 的 op 要写符号，这条没用", f"{r.get('key')} {r.get('op')}")
                    self.timed(r.get("key"), key)
        for name, patch in self.patches:
            self.gather(rows(patch.get("gatherings")), f"开局“{name}”")
        lad = c.get("stage_ladder")
        if isinstance(lad, dict):
            f = self.fields.get(lad.get("field"))
            g = self.fields.get(lad.get("tierField") or lad.get("tier_field"))
            if not f or (f.get("kind") or {}).get("kind") != "enum":
                self.say("悄悄", "10.1", "stage_ladder.field 不是情景字段里的选项", lad.get("field"))
            else:
                for s in dicts(lad.get("stages")):
                    if s.get("name") not in f["kind"].get("values", []):
                        self.say("悄悄", "10.1", "阶名和字段的选项对不上", s.get("name"))
            if not g or (g.get("kind") or {}).get("kind") != "gauge":
                self.say("悄悄", "10.1", "stage_ladder.tierField 不是情景字段里的数值", lad.get("tierField") or lad.get("tier_field"))
        for r in dicts(self.every("skills")):
            if r.get("actor") not in self.people or r.get("level") not in self.levels or not r.get("name"):
                self.say("丢项", "10.2", "skills 的人物、名字或等级不对", f"{r.get('actor')} {r.get('name')} {r.get('level')}")
        for k, v in (c.get("limits") or {}).items() if isinstance(c.get("limits"), dict) else ():
            if isinstance(v, float) and v != int(v):
                self.say("悄悄", "10.3", "limits 的数要是整数", f"{k}={v}")

    def timed(self, key, name):
        if key not in self.fields:
            hint = "（它在 state_schema 里，要用 drifts）" if key in self.states else ""
            self.say("悄悄", "9.3", f"{name} 的 key 不是情景字段{hint}", key)

    def calendar(self, cal):
        if not isinstance(cal, dict):
            return False
        names, days = cal.get("months"), cal.get("month_days", 30)
        n = len(names) if isinstance(names, list) else len(days) if isinstance(days, list) else 12
        days = days if isinstance(days, list) else [days] * n
        if len(days) != n or not all(INT(d) and d > 0 for d in days):
            return False
        ok = lambda d: isinstance(d, dict) and INT(d.get("month", 1)) and 1 <= d.get("month", 1) <= n \
            and INT(d.get("day", 1)) and 1 <= d.get("day", 1) <= days[d.get("month", 1) - 1]
        return all(ok(d) for d in [cal.get("start") or {}] + dicts(cal.get("festivals")))

    def gather(self, table, where):
        lists = set((self.cfg.get("time_scale") or {}).get("who_lists") or {}) if isinstance(self.cfg.get("time_scale"), dict) else set()
        for r in (x for x in table if isinstance(x, dict)):
            at = where + str(r.get("label") or r.get("place"))
            self.extra("悄悄", "9.2", "聚会", r, GATHER, at)
            bad = [k for k in ("start", "end", "every_days", "day", "days") if r.get(k) is not None and not (INT(r[k]) and r[k] >= 0)]
            if bad:
                self.say("悄悄", "9.2", f"聚会的 {'、'.join(bad)} 不是整数，这场不办", at)
            elif min(r.get("start") or 0, 96) >= min(r["end"] if r.get("end") is not None else 96, 96):
                self.say("悄悄", "9.2", "聚会的 start 不小于 end，这场不办", at)
            if r.get("place") not in self.places:
                self.say("悄悄", "9.2", "聚会的地点不存在", at)
            if "every_days" not in r:
                self.say("提醒", "9.2", "没有写 every_days，天天办", at)
            who = r.get("who", "*")
            for i in who if isinstance(who, list) else [who]:
                if i != "*" and i not in self.people and i not in self.factions and i not in lists:
                    self.say("悄悄", "9.2", "聚会请的人或组织不存在", f"{at}：{i}")
            if isinstance(r.get("grant"), dict) and r["grant"].get("item") in self.coins:
                self.say("丢项", "9.2", "聚会不能凭空给钱", at)
            for k in r["when"] if isinstance(r.get("when"), list) else [r["when"]] if r.get("when") else []:
                self.cond(k, f"聚会 {at}", {}, "提醒")

    # 11
    def goods(self):
        c, stock = self.cfg, defaultdict(int)
        self.boxes = {cell(r, 0) for r in self.every("containers")}
        items = set()
        for key, who, what in (("inventories", self.people, "人物"), ("balances", self.people, "人物"),
                               ("place_inventories", self.places, "地点"), ("container_inventories", self.boxes, "箱子")):
            for r in self.every(key):
                if not isinstance(r, list) or len(r) < 2:
                    self.say("丢项", "11", f"{key} 的行要写成 [\"甲\",\"乙\",数]", r)
                    continue
                n = cell(r, 2)
                if r[0] not in who:
                    level = {"place_inventories": "整本", "container_inventories": "悄悄"}.get(key, "丢项")
                    self.say(level, "11", f"{key} 的{what}不存在", r[0])
                if n is not None and not (INT(n) and n >= 0):
                    self.say("丢项", "11", f"{key} 的数量不是正整数", r)
                items.add(r[1])
                if key == "inventories":
                    stock[(r[0], r[1])] += n if INT(n) else 0
        for r in rows(c.get("containers")):
            if cell(r, 1) not in self.places:
                self.say("丢项", "11", "箱子放在不存在的地点", r)
        for r in dicts(self.every("fact_kinds")):
            if r.get("fact") not in self.facts:
                self.say("整本", "11", "fact_kinds 的事实不存在", r.get("fact"))
        for r in dicts(c.get("place_states")):
            if r.get("place") not in self.places:
                self.say("整本", "11", "place_states 的地点不存在", r.get("place"))
        for r in rows(c.get("proprietors")):
            if cell(r, 0) not in self.places or cell(r, 1) not in self.people:
                self.say("整本", "11", "proprietors 的地点或人物不存在", r)
        for i in self.every("facts"):
            if not (isinstance(i, list) and len(i) >= 2 and isinstance(i[1], str)):
                self.say("丢项", "11", "facts 要写成 [\"编号\",\"内容\"]", i)
        for r in self.every("knowledge"):
            if cell(r, 0) not in self.people or cell(r, 1) not in self.facts:
                self.say("丢项", "11", "knowledge 的人或事实不存在", r)
        for r in dicts(c.get("offers")):
            i, g = r.get("offer_id"), r.get("item") or {}
            for k in ("issuer_id", "counterparty_id", "payer_id", "payee_id"):
                if r.get(k) not in self.people:
                    self.say("丢项", "11.1", f"交易的 {k} 不存在", f"{i}：{r.get(k)}")
            if not INT(r.get("amount")) or r["amount"] <= 0:
                self.say("丢项", "11.1", "交易的 amount 要大于 0", i)
            if g:
                items.add(g.get("item_id"))
                who = g.get("from_actor_id")
                if who != "player" and stock[(who, g.get("item_id"))] < (g.get("quantity") or 1):
                    self.say("悄悄", "11.1", "卖的人手里没有这么多货", f"{i}：{who} {g.get('item_id')}")
            if not r.get("terms"):
                self.say("提醒", "11.1", "交易没有写 terms，只能成交一次", i)
        ways = {(cell(r, 0), cell(r, 1)) for r in rows(c.get("edges"))}
        for a, b in ways:
            if a not in self.places or b not in self.places:
                self.say("丢项", "11.2", "路有一头不存在", f"{a}→{b}")
        if ways and not c.get("roads"):
            for a, b in ways:
                if (b, a) not in ways:
                    self.say("提醒", "11.2", "路只有去，没有回", f"{a}→{b}")
        for r in rows(c.get("travel_durations")):
            if (cell(r, 0), cell(r, 1)) not in ways and not c.get("roads"):
                self.say("丢项", "11.2", "路程没有对应的路", r)
        for i in sorted(x for x in items | self.coins if isinstance(x, str) and x not in self.labels and x.isascii()):
            self.say("悄悄", "11", "东西或钱没有名字，玩家看到 id", i)
        m = c.get("map_layout")
        if isinstance(m, dict):
            bad = [k for k in (m.get("positions") or {}) if k not in self.places]
            if m.get("schematic") is not True or bad or not m.get("extent"):
                self.say("悄悄", "11.2", "示意地图有一处不对，整张不要（细查用 check_format.py）", "、".join(bad[:3]))

    # 12
    def books(self):
        d = self.doc
        return dicts(d.get("knowledge_sources")) + dicts(d.get("opening_books")) + \
            [b for o in dicts(d.get("opening_presets")) for b in dicts(o.get("knowledge_sources"))]

    def lore(self):
        for b in self.books():
            for e in dicts(b.get("entries")):
                i, a = e.get("id"), e.get("activation")
                if not str(e.get("content") or e.get("text") or "").strip():
                    self.say("丢项", "12.1", "条目没有内容", i)
                flat = any(e.get(k) for k in ("keywords", "keys", "key"))
                self.extra("悄悄", "12.1", "条目", {k: 1 for k in e if k not in ("keywords", "keys", "key", "text")}, ENTRY, i)
                if e.get("scope") == "actor_private" and (e.get("ownership") or {}).get("kind") != "actor" \
                        or e.get("scope") == "organization_scoped" and (e.get("ownership") or {}).get("kind") != "organization":
                    self.say("悄悄", "12.1", "私有条目没有写 ownership，谁都看不到", i)
                if e.get("scope") == "presentation_only":
                    self.say("悄悄", "12.1", "scope 是 presentation_only，主持人看不到", i)
                if a is None:
                    self.say("提醒", "12.1", "没有 activation：" + ("按关键词" if flat else "变成常驻"), i)
                    continue
                if not isinstance(a, dict):
                    self.say("丢项", "12.1", "activation 不是对象", i)
                    continue
                if a.get("kind") in ("manual", "explicit_reference"):
                    self.say("悄悄", "12.1", "这种触发方式平时不会进", i)
                if a.get("kind") != "world_info":
                    continue
                r = {**(b.get("defaults") or {}), **(a.get("rule") or {})}
                self.extra("悄悄", "12.2", "rule ", r, RULE, i)
                if r.get("constant"):
                    continue
                if not r.get("primary"):
                    self.say("悄悄", "12.2", "没有主词又不常驻，永远不会自己进", i)
                if r.get("secondary") and not r.get("selective"):
                    self.say("悄悄", "12.2", "写了副词，没有 selective: true，副词不起作用", i)
                if r.get("selective") and (r.get("selective_logic") or 0) > 3:
                    self.say("悄悄", "12.2", "selective_logic 大于 3，永远不进", i)
                if r.get("use_probability") and not r.get("probability"):
                    self.say("悄悄", "12.2", "开了概率，没有写 probability，永远不进", i)
                if r.get("delay_until_recursion") and r.get("exclude_recursion"):
                    self.say("悄悄", "12.2", "只能被带进来，又不许被带进来，永远不进", i)

    # 13
    def openings(self):
        for name, p in self.patches:
            for key in p:
                if key not in PATCH:
                    self.say("丢项", "13.1", f"开局补丁不能改 {key}", name)

    def run(self):
        self.opened, self.asked, self.given = set(), set(), {cell(r, 1) for r in self.every("knowledge")}
        self.top(), self.generic(), self.scenario(), self.panel(), self.cast(), self.goods()
        base = self.story(self.cfg.get("storylets"), {}) or {}
        for name, p in self.patches:
            if p.get("storylets"):
                self.story(p["storylets"], base)
        self.ends(), self.rest(), self.lore(), self.openings()
        o = self.cfg.get("story_outcomes")
        self.given |= {r.get("fact") for r in dicts((o or {}).get("truth_reveals"))} if isinstance(o, dict) else set()
        for f in sorted(self.asked - self.given, key=str):
            self.say("提醒", "5.5", "有条件要知道这条事实，剧本里没有东西给它（只能靠主持人讲出来）", f)
        return self.found


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    files = [a for a in argv if not a.startswith("--")]
    if not files:
        print(__doc__)
        return 2
    worst = 0
    for path in files:
        with open(path, encoding="utf-8-sig") as f:
            found = Check(json.load(f)).run()
        if "--json" in argv:
            print(json.dumps([[*k, len(v), v] for k, v in found.items()], ensure_ascii=False))
            continue
        total = Counter()
        for (level, _, _), v in found.items():
            total[level] += len(v)
        print(f"\n# {path}\n" + "，".join(f"{x} {total[x]} 处" for x in LEVELS))
        for level in LEVELS:
            part = sorted((k for k in found if k[0] == level), key=lambda k: -len(found[k]))
            if part:
                print(f"\n【{level}】")
            for k in part:
                v = list(dict.fromkeys(x for x in found[k] if x))
                shown = v if "--all" in argv else v[:3]
                more = f" 等 {len(v)} 个" if len(v) > len(shown) else ""
                print(f"- {k[2]}（清单 {k[1]}）× {len(found[k])}" + (f"：{'；'.join(shown)}{more}" if shown else ""))
        worst = max(worst, 1 if total["整本"] or total["整段"] else 0)
    return worst


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
