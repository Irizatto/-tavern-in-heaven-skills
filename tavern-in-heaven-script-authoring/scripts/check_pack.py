"""查成品 .spworld.json：每条说清在哪、错在哪、怎么改。只读，不改文件。

只查引擎读不进、或读进去就没了的写法。字段名 2026-12-30 核对过。
地图、势力、体积由 check_format.py 查，写了不生效的由 check_engine_rules.py 查，这里不重复。
"""
import difflib
import json
import re

STORYLET = set("id title summary trigger_events preconditions roles location priority cooldown_ticks once exclusive_with expiration "
               "beats choices reveals thread player_facing tags prompt_hint interrupts_wait each every_choice auto openings".split())
CHOICE = set("id label actor kind requires hooks chances advances_to resolves later each every_choice".split())
HOOKS = set("tell move mutate_state mutate_item_state lease_place update_place settle_rumor promise advance_time open_container take "
            "adopt_goal trade give_item grant_item transform_item contest set_want learn_fact learn_skill change_state change_feeling "
            "change_reputation change_hostility change_office play_match".split())
CONDS = set("all any not fact_known fact_unknown relationship_cmp actor_present player_at co_located world_time_between "
            "world_time_modulo time_of_day promise_unresolved promise_settled item_held_by item_at container_holds state_field_cmp "
            "state_field_eq state_rank item_state_cmp place_owned_by place_condition_cmp place_leased_to rumor_settled skill_cmp "
            "want_settled state_cmp money_cmp calendar_date".split())
SHORT_HOOKS = set("set add sub use".split())  # 短写法，引擎读包时自己展开
OPENING = set("id name summary default starting_config_patch actor_overrides knowledge_sources knowledge_refs parts".split())
NEEDS = {"storylets": "storylet", "edge_requirements": "edge-requirements", "travel_durations": "travel-durations"}
WORDS = {"description": "summary", "desc": "summary", "title": "name"}


def rows(v):
    if isinstance(v, dict):
        v = v.get("set")
    return v if isinstance(v, list) else []


def dicts(v):
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def like(word, words):
    got = difflib.get_close_matches(str(word), list(words), 1, 0.5)
    return f"最像的是 {got[0]}。" if got else ""


def fixed(ref):
    """写死的编号；是 player 或角色就返回 None。"""
    if isinstance(ref, str):
        return None if ref == "player" else ref
    return ref.get("fixed") if isinstance(ref, dict) and isinstance(ref.get("fixed"), str) else None


def walk(v):
    """里面所有的对象。"""
    if isinstance(v, dict):
        yield v
        for x in v.values():
            yield from walk(x)
    elif isinstance(v, list):
        for x in v:
            yield from walk(x)


def check(doc):
    """返回 [(在哪, 错在哪, 怎么改)]。"""
    out = []

    def bad(where, what, how):
        out.append((where, what, how))

    package = doc.get("package") if isinstance(doc, dict) else None
    if not isinstance(package, dict) or not isinstance(package.get("starting_config"), dict):
        bad("最外层", "没有 package.starting_config", "最外层要有 format、format_version、package、actors、knowledge_sources、opening_presets，starting_config 写在 package 里")
        return out
    cfg, openings = package["starting_config"], dicts(doc.get("opening_presets"))
    patches = [(o, o.get("starting_config_patch") or {}) for o in openings]
    labels = cfg.get("labels") if isinstance(cfg.get("labels"), dict) else {}
    people = {a.get("id"): a for a in dicts(doc.get("actors"))}
    places = {p for p in cfg.get("places") or [] if isinstance(p, str)}
    everyone = [cfg] + [p for _, p in patches]
    facts = {r[0] for c in everyone for r in rows(c.get("facts")) if isinstance(r, list) and r}
    states = {s.get("id"): s for s in dicts((cfg.get("state_schema") or {}).get("states"))}
    old_states = {s.get("key") for c in everyone for s in dicts(rows(c.get("state_fields")))}  # 开局自己加的也算
    events = json.dumps([c.get("storylets") for c in everyone], ensure_ascii=False)

    def place(where, one):
        if one not in places:
            bad(where, f"地点 {one} 不在 places 里", f"{like(one, places)}改成有的地点，或者把它加进 starting_config.places 和 package.locations")

    def person(where, one):
        if one != "player" and one not in people:
            bad(where, f"人物 {one} 没有人物卡", f"{like(one, people)}改成有的人物，或者在最外层的 actors 里加一张卡：{{\"id\": \"{one}\", \"display_name\": \"名字\", \"starting_location\": \"地点id\", \"records\": {{\"identity\": \"他是谁\"}}}}")

    # 能力声明
    caps = {c if isinstance(c, str) else c.get("id") for c in package.get("required_capabilities") or [] if isinstance(c, (str, dict))}
    need = {NEEDS[k] for k in NEEDS if cfg.get(k)} | ({"opening-presets"} if openings else set()) | ({"opening-state-patches"} if any(p for _, p in patches) else set())
    for cap in sorted(need - caps):
        bad("package.required_capabilities", f"用到了 {cap}，没有声明", f"在这个列表里加上 \"{cap}\"")

    # 人物、地点、路
    if "player" not in people:
        bad("actors", "没有主角的卡", "加一张 id 是 player 的卡，开场白写在它的 records.greeting 里")
    for who, card in people.items():
        if not (card.get("display_name") or card.get("name")):
            bad(f"actors 的 {who}", "没有名字，游戏里会显示编号", f"加上 \"display_name\": \"{labels.get(who, '名字')}\"")
        records = card.get("records")
        if not isinstance(records, dict) or not records.get("identity"):
            bad(f"actors 的 {who}", "没写他是谁", "在 records 里加 \"identity\": \"一句话说清身份\"")
        elif any(not isinstance(v, str) for v in records.values()):
            key = next(k for k, v in records.items() if not isinstance(v, str))
            bad(f"actors 的 {who}", f"records.{key} 不是文字，这一格会被丢掉", "records 里每一项都写成一段文字，不写成列表或对象")
    if not places:
        bad("starting_config.places", "一个地点都没有", "写成 [\"地点id\", …]")
    for p in sorted(places):
        if not labels.get(p):
            bad("starting_config.labels", f"地点 {p} 没有显示名", f"加上 \"{p}\": \"地点的中文名\"")
    roads = [r for key in ("edges", "travel_durations") for r in rows(cfg.get(key)) if isinstance(r, list) and len(r) > 1]
    for one in sorted({x for r in roads for x in r[:2] if isinstance(x, str)} - places):
        place("starting_config.edges / travel_durations", one)
    for r in rows(cfg.get("travel_durations")):
        if isinstance(r, list) and len(r) > 2 and not (isinstance(r[2], int) and r[2] > 0):
            bad("starting_config.travel_durations", f"{r[0]} 到 {r[1]} 的路程是 {r[2]}", "写 1 以上的整数，1 是 15 分钟")
    near = {}
    for r in roads:
        near.setdefault(r[0], set()).add(r[1])
        near.setdefault(r[1], set()).add(r[0])
    for p in sorted(places if len(places) > 1 else ()):
        if p not in near:
            bad("starting_config.edges", f"{labels.get(p, p)} 没有路，去不了", f"加两条：[\"{p}\", \"另一个地点\"] 和 [\"另一个地点\", \"{p}\"]")
    for where, c in [("starting_config", cfg)] + [(f"开局“{o.get('name')}”", p) for o, p in patches]:
        for r in rows(c.get("actors")):
            if isinstance(r, list) and len(r) == 2:
                person(f"{where}.actors", r[0])
                place(f"{where}.actors 的 {r[0]}", r[1])
        clock = c.get("clock_start")
        if clock is not None and not (isinstance(clock, str) and re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", clock.strip())):
            bad(f"{where}.clock_start", f"钟点写成了 {clock!r}，引擎会丢掉它，改从早上 8 点开始", "写成带引号的几点几分，例如 \"18:00\"")

    # 开局
    if openings and not any(o.get("default") for o in openings):
        bad("opening_presets", "没有默认开局", "给其中一个写 \"default\": true")
    for o in openings:
        name = f"开局“{o.get('name') or o.get('id')}”"
        for key in sorted(set(o) - OPENING - {"opening_greeting"}):  # 开场白写在外层，引擎会自己挪进去
            how = f"改成 \"{WORDS[key]}\"" if WORDS.get(key) and WORDS[key] not in o else "删掉它"
            bad(name, f"有引擎不认的键 {key}", f"{how}。能写的是：{'、'.join(sorted(OPENING))}")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", str(o.get("id", ""))):
            bad(name, f"id 是 {o.get('id')!r}", "只用英文字母、数字、下划线和短横，例如 \"night\"")

    # 买卖
    stock = {(r[0], r[1]): r[2] for r in rows(cfg.get("inventories")) if isinstance(r, list) and len(r) == 3}
    for n, offer in enumerate(rows(cfg.get("offers"))):
        where, item = f"starting_config.offers 第 {n + 1} 条", offer.get("item") if isinstance(offer, dict) else None
        lack = [k for k in ("offer_id", "issuer_id", "counterparty_id", "payer_id", "payee_id", "amount", "currency") if not isinstance(offer, dict) or k not in offer]
        if lack or not isinstance(item, dict):
            bad(where, f"少了 {'、'.join(lack + ([] if isinstance(item, dict) else ['item']))}",
                '照这个写：{"offer_id": "offer_oil", "issuer_id": "店主id", "counterparty_id": "player", "payer_id": "player", "payee_id": "店主id", "amount": 5, "currency": "币id", '
                '"item": {"item_id": "物品id", "from_actor_id": "店主id", "to_actor_id": "player", "quantity": 1}}')
            continue
        seller, what, n_ = item.get("from_actor_id"), item.get("item_id"), item.get("quantity") or 1
        if seller != "player" and (stock.get((seller, what)) or 0) < n_ and f'"{what}"' not in events:  # 事件里会给出来的货，开局没有不算错
            bad(where, f"卖家 {seller} 手里没有够数的 {what}，玩家一买就失败", f"在 starting_config.inventories 里加 [\"{seller}\", \"{what}\", 10]")

    # 状态和面板
    for s in states.values():
        kind = s.get("value_type") or {}
        where, begin = f"state_schema 的 {s.get('id')}", (s.get("default_value") or {}).get("type")
        if begin and kind.get("kind") and begin != kind["kind"]:
            bad(where, f"类型是 {kind['kind']}，起始值却写成 {begin}", f"default_value 写成 {{\"type\": \"{kind['kind']}\", \"value\": …}}")
        if not s.get("changes_when"):
            bad(where, "没写什么事让它变，整局都不会动", "加上 \"changes_when\": {\"up\": \"帮了人 +5\", \"down\": \"失约一次 -10\"}，写具体的事和数")
    if not states:
        bad("starting_config.state_schema", "没有定义状态，状态栏是空的", "写一到四个状态，写法照公开说明 4.7 的例子")
    known = set(states) | old_states | {"trust", "affection", "fear", "resentment", "suspicion"}
    for d in walk(cfg.get("observatory") or {}):
        if isinstance(d.get("state"), str) and d["state"] not in known:
            bad("observatory", f"面板要显示状态 {d['state']}，可是没有这个状态", f"{like(d['state'], known)}改成有的状态 id，或者在 state_schema 里加上它")
    if not cfg.get("observatory"):
        bad("starting_config.observatory", "没有写面板，游戏里显示的是通用三栏", "照公开说明 1.2 写，至少一页")

    # 事实和秘密
    for r in rows(cfg.get("knowledge")):
        if isinstance(r, list) and len(r) == 2:
            person("starting_config.knowledge", r[0])
            if r[1] not in facts:
                bad("starting_config.knowledge", f"{r[0]} 知道的事实 {r[1]} 不在 facts 里", f"{like(r[1], facts)}在 facts 里加 [\"{r[1]}\", \"一句话\"]")
    for s in dicts(cfg.get("secrets")):
        for h in dicts(s.get("holders")):
            person(f"secrets 的 {s.get('id')}", h.get("actor_id"))
    for kind in ("truth_reveals", "endings"):
        for t in dicts((cfg.get("story_outcomes") or {}).get(kind)):
            if t.get("fact") and t["fact"] not in facts:
                bad(f"story_outcomes 的 {t.get('id')}", f"事实 {t['fact']} 不在 facts 里", f"{like(t['fact'], facts)}改成有的事实，或者在 facts 里加上它")

    # 奇遇：有一处读不进，这一件就整件没有，游戏里没有任何提示。
    for where, pack in [("", cfg.get("storylets"))] + [(f"开局“{o.get('name')}”的 ", p.get("storylets")) for o, p in patches if p.get("storylets")]:
        if not isinstance(pack, dict):
            continue
        base = pack.get("defaults") or {}
        for s in dicts(pack.get("storylets")):
            storylet(f"{where}奇遇“{s.get('title') or s.get('id')}”", {**base, **s}, base.get("choice") or {}, bad, place, person, facts, states, old_states)

    # 世界书
    for book in dicts(doc.get("knowledge_sources")) + [b for o in openings for b in dicts(o.get("knowledge_sources"))]:
        for e in dicts(book.get("entries")):
            act = e.get("activation")
            if not isinstance(act, dict):
                bad(f"世界书条目 {e.get('id')}", "没写什么时候进", "加上 \"activation\": {\"kind\": \"keyword\", \"keywords\": [\"玩家会说的词\"]}，或者 {\"kind\": \"always\"}")
            elif act.get("kind") == "keyword" and not act.get("keywords"):
                bad(f"世界书条目 {e.get('id')}", "关键词是空的，永远进不来", "在 activation.keywords 里写两三个玩家会说的词")
    seen, once = set(), []
    for one in out:
        if one not in seen:
            seen.add(one)
            once.append(one)
    return once


def storylet(name, s, base, bad, place, person, facts, states, old_states):
    gone = "，这件奇遇会整件消失"
    if not s.get("title"):
        bad(name, "没有 title" + gone, "加上 \"title\": \"奇遇的名字\"")
    for key in sorted(set(s) - STORYLET):
        bad(name, f"有引擎不认的键 {key}{gone}", f"{like(key, STORYLET)}改成它，或者删掉")
    if isinstance(s.get("roles"), list) and any(not isinstance(r, dict) for r in s["roles"]):  # 列表里写清角色名和人的，引擎认
        bad(name, "roles 写成了一串编号" + gone, "没有角色就删掉 roles；有就写成 {\"角色名\": {\"fixed\": \"人物id\"}}")
    for n, r in enumerate(s.get("reveals") or []):
        if not isinstance(r, dict) or not r.get("fact"):
            bad(name, f"reveals 第 {n + 1} 项少了 fact{gone}", "写成 {\"fact\": \"事实id\", \"title\": \"给玩家看的几个字\", \"secret\": false}")
        elif r["fact"] not in facts:
            bad(name, f"reveals 里的事实 {r['fact']} 不在 facts 里", f"{like(r['fact'], facts)}在 facts 里加上它")
    if s.get("once") is False and not s.get("cooldown_ticks") and s.get("choices") and "standing" not in (s.get("tags") or []):
        bad(name, "写了可以重复，冷却却是 0，多半只出现一次", "加上 \"cooldown_ticks\": 96，96 是一天")
    for c in s.get("choices") or []:
        if not isinstance(c, dict):
            continue
        at = f"{name}的选项“{c.get('label') or c.get('id')}”"
        c = {**base, **c}
        for key, sample in (("id", "\"c1\""), ("label", "\"选项的字\"")):  # actor、kind 不写，引擎补成玩家、普通选项
            if key not in c:
                bad(at, f"没写 {key}，这个选项会被丢掉", f"加上 \"{key}\": {sample}")
        for key in sorted(set(c) - CHOICE):
            bad(at, f"有引擎不认的键 {key}，这个选项会被丢掉", f"{like(key, CHOICE)}改成它，或者删掉")
        for hook in c.get("hooks") or []:
            names = set(hook) if isinstance(hook, dict) else set()
            if names & SHORT_HOOKS:
                continue
            if len(names) != 1:
                bad(at, "有一个结果不是只有一个键的对象，这个选项会被丢掉", "一个结果写成 {\"learn_fact\": {…}}，几个结果写成几个对象")
                continue
            kind = next(iter(names - {"of", "min", "max"}), None)
            if kind not in HOOKS:
                bad(at, f"没有 {kind} 这种结果，这个选项会被丢掉", f"{like(kind, HOOKS)}能写的有：{'、'.join(sorted(HOOKS))}")
                continue
            h = hook[kind] if isinstance(hook[kind], dict) else {}
            if kind == "change_state":
                state = h.get("state")
                if state not in states:
                    bad(at, f"change_state 改的状态 {state} 不在 state_schema 里", f"{like(state, states)}改成有的状态")
                if h.get("of") is None or "value" not in h:
                    bad(at, "change_state 少了 of 或 value，这个选项会被丢掉", "写成 {\"change_state\": {\"of\": {\"actor\": \"player\"}, \"state\": \"状态id\", \"op\": \"add\", \"value\": 5}}；世界的状态写 \"of\": \"world\"")
            if kind == "mutate_state" and h.get("key") not in old_states:
                how = f"它在 state_schema 里，改用 {{\"change_state\": {{\"of\": {{\"actor\": \"player\"}}, \"state\": \"{h.get('key')}\", \"op\": \"add\", \"value\": 5}}}}" if h.get("key") in states else "先在 state_fields 里登记它"
                bad(at, f"mutate_state 改的 {h.get('key')} 不在 state_fields 里", how)
            if isinstance(h.get("fact"), str) and h["fact"] not in facts:
                bad(at, f"事实 {h['fact']} 不在 facts 里", f"{like(h['fact'], facts)}在 facts 里加上它")
            for key in ("actor", "speaker", "audience", "who", "from", "to"):
                if (one := fixed(h.get(key))) and not (kind == "move" and key == "to") and kind != "change_office":
                    person(at, one)
            if kind == "move":
                if isinstance(h.get("to"), str):
                    bad(at, "move 的 to 直接写了地点，这个选项会被丢掉", f"改成 \"to\": {{\"fixed\": \"{h['to']}\"}}")
                elif fixed(h.get("to")):
                    place(at, fixed(h["to"]))
    for d in walk([s.get("preconditions"), [c.get("requires") for c in s.get("choices") or [] if isinstance(c, dict)]]):
        cond = d.get("cond")
        if cond is None:
            continue
        if cond not in CONDS:
            bad(name, f"没有 {cond} 这种条件{gone}", f"{like(cond, CONDS)}能写的有：{'、'.join(sorted(CONDS))}")
        if isinstance(d.get("place"), str):
            bad(name, f"{cond} 的 place 直接写了地点{gone}", f"改成 \"place\": {{\"fixed\": \"{d['place']}\"}}")
        elif fixed(d.get("place")):
            place(name, fixed(d["place"]))
        if isinstance(d.get("fact"), str) and d["fact"] not in facts:
            bad(name, f"条件里的事实 {d['fact']} 不在 facts 里，永远不成立", f"{like(d['fact'], facts)}改成有的事实")
