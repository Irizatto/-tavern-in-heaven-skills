"""剧本格式自查：地图、势力、选项，加上奇遇的体积。只读文件，不联网，不改文件。只用 Python 标准库。

用法：
  python -I check_format.py 剧本.spworld.json
  python -I check_format.py --selftest        （用自造的小例子自测）

“问题”要改。“提示”要人看一眼，不一定错。
退出码：0 没有问题；1 有问题；2 文件读不了。
规则的说明见 references/地图势力与选项的格式.md；体积见 references/剧本体积.md。
"""
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_pack  # noqa: E402

NOTE_MAX = 600  # 2026-12-20 晚的版本起是 600 字，更早的版本是 200 字
TEXT_MAX = 64
# 体积：参考值，不是引擎的上限
TABLE_MB = 8
PIECES_MAX = 600_000
STORYLET_KB = 50
CHOICES_MAX = 40
LONG_CONDITION = 500
COPIES = 10
SHARED_BYTES = 20_000
ICONS = set("city ward site sect market mountain water cave ferry forest pass palace inn shrine building".split())
LISTS = ("factions", "state_fields", "facts", "knowledge", "actors", "places", "edges")


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def rows(v):
    """开局补丁里的表：数组，或 {"set": [...], "remove": [...]}。"""
    if isinstance(v, dict):
        v = v.get("set")
    return v if isinstance(v, list) else []


def firsts(v):
    return {r[0] for r in rows(v) if isinstance(r, list) and r and isinstance(r[0], str)}


def check_map(m, places):
    """示意地图。有一处不合规则，引擎就不收整张图。"""
    bad = []

    def shape(obj, must, may, where):
        if not isinstance(obj, dict):
            bad.append(f"{where}：要写成对象，现在是{'列表' if isinstance(obj, list) else '别的类型'}")
            return False
        extra, lack = sorted(set(obj) - set(must) - set(may)), sorted(set(must) - set(obj))
        if extra:
            bad.append(f"{where}：多了引擎不认的键 {'、'.join(extra)}")
        if lack:
            bad.append(f"{where}：少了 {'、'.join(lack)}")
        return not extra and not lack

    def items(key, cap):
        v = m.get(key, [])
        if not isinstance(v, list):
            bad.append(f"{key}：要写成列表")
            return []
        if len(v) > cap:
            bad.append(f"{key}：{len(v)} 项，最多 {cap} 项")
        return v

    if not shape(m, ("schematic", "extent", "positions"), ("note", "domains", "roads", "features"), "map_layout"):
        return bad
    if len(json.dumps(m, ensure_ascii=False, separators=(",", ":")).encode()) > 512 * 1024:
        bad.append("整张图超过 512 KB")
    if m["schematic"] is not True:
        bad.append("schematic：必须是 true")
    note = m.get("note")
    if note is not None and not isinstance(note, str):
        bad.append("note：要写成文字")
    elif note and len(note) > NOTE_MAX:
        bad.append(f"note：{len(note)} 字，最多 {NOTE_MAX} 字")
    if not shape(m["extent"], ("w", "h"), (), "extent"):
        return bad
    w, h = m["extent"]["w"], m["extent"]["h"]
    if not (is_num(w) and is_num(h) and 1 <= w <= 10000 and 1 <= h <= 10000):
        bad.append("extent：w、h 要在 1 到 10000 之间")
        return bad

    def inside(x, y):
        return is_num(x) and is_num(y) and 0 <= x <= w and 0 <= y <= h

    domains = set()
    for d in items("domains", 64):
        if not shape(d, ("id", "name", "x", "y"), (), "domains 的一项"):
            continue
        did, name = d["id"], d["name"]
        if not isinstance(did, str) or not isinstance(name, str) or not did or len(did) > TEXT_MAX or len(name) > TEXT_MAX:
            bad.append(f"区域 {did}：id 不能空，id 和名字都不超过 {TEXT_MAX} 字")
            continue
        if did in domains:
            bad.append(f"区域 {did}：重复")
        domains.add(did)
        if not inside(d["x"], d["y"]):
            bad.append(f"区域 {did}：坐标在范围外")
    pos = m["positions"]
    if not isinstance(pos, dict):
        bad.append("positions：要写成 {地点id: {…}}，不能写成列表")
        pos = {}
    if len(pos) > 2000:
        bad.append(f"positions：{len(pos)} 个，最多 2000 个")
    for pid, p in pos.items():
        if not shape(p, ("x", "y", "kind"), ("domain", "city", "icon"), f"地点 {pid}"):
            continue
        if pid not in places:
            bad.append(f"地点 {pid}：不在 places 里")
        if not inside(p["x"], p["y"]):
            bad.append(f"地点 {pid}：坐标在范围外")
        if p.get("domain") is not None and p["domain"] not in domains:
            bad.append(f"地点 {pid}：区域 {p['domain']} 不在 domains 里")
        if p.get("icon") is not None and p["icon"] not in ICONS:
            bad.append(f"地点 {pid}：图标 {p['icon']} 不认")
        kind, city = p["kind"], p.get("city")
        if kind not in ("city", "ward", "site"):
            bad.append(f"地点 {pid}：kind 只能是 city、ward、site，现在是 {kind}")
        elif kind != "ward" and city is not None:
            bad.append(f"地点 {pid}：kind 是 {kind}，不能写 city")
        elif kind == "ward":
            home = pos.get(city) if isinstance(city, str) else None
            if not isinstance(home, dict) or home.get("kind") != "city":
                bad.append(f"地点 {pid}：城区要写 city，指向一个 kind 是 city 的地点")
    for r in items("roads", 4000):
        if shape(r, ("from", "to", "kind"), (), "roads 的一项"):
            if r["from"] not in places or r["to"] not in places:
                bad.append(f"道路 {r['from']} 到 {r['to']}：有一头不在 places 里")
            if r["kind"] not in ("road", "path", "water", "sky"):
                bad.append(f"道路 {r['from']} 到 {r['to']}：kind 只能是 road、path、water、sky，现在是 {r['kind']}")
    for f in items("features", 32):
        if shape(f, ("kind", "name", "points"), (), "features 的一项"):
            pts = f["points"] if isinstance(f["points"], list) else []
            if f["kind"] not in ("river", "axis"):
                bad.append(f"线条 {f['name']}：kind 只能是 river、axis")
            if not isinstance(f["name"], str) or len(f["name"]) > TEXT_MAX:
                bad.append(f"线条 {f['name']}：名字要是文字，不超过 {TEXT_MAX} 字")
            if not 2 <= len(pts) <= 64:
                bad.append(f"线条 {f['name']}：要有 2 到 64 个点")
            if any(not (isinstance(q, list) and len(q) == 2 and inside(*q)) for q in pts):
                bad.append(f"线条 {f['name']}：有的点写得不对，或在范围外")
    return bad


def check_factions(v):
    """势力。整段写成对象，整段丢掉；一行写错，丢掉这一行。"""
    if not isinstance(v, list):
        return ["factions：要写成列表 [[\"势力id\", {…}], …]，写成对象整段不收"]
    bad = []
    for i, row in enumerate(v):
        if not (isinstance(row, list) and len(row) == 2 and isinstance(row[0], str) and isinstance(row[1], dict)):
            bad.append(f"factions 第 {i + 1} 行：要写成 [\"势力id\", {{…}}]")
            continue
        fid, body = row
        if not isinstance(body.get("members"), list):
            bad.append(f"势力 {fid}：少了 members，要写成人物 id 的列表")
        for key in ("reputation", "hostility"):
            table = body.get(key) or {}
            if not isinstance(table, dict) or any(not is_int(n) or not -100 <= n <= 100 for n in table.values()):
                bad.append(f"势力 {fid}：{key} 要写成 {{id: 数}}，数是 -100 到 100 的整数")
        policies = body.get("policies") or {}
        if not isinstance(policies, dict) or any(not isinstance(x, str) for x in policies.values()):
            bad.append(f"势力 {fid}：policies 的值都要写成文字")
    return bad


def fixed_id(ref):
    """人物或地点的写法里写死的 id；写的是角色就返回 None。"""
    if isinstance(ref, str):
        return ref
    if isinstance(ref, dict) and isinstance(ref.get("fixed"), str):
        return ref["fixed"]
    return None


def walk_conditions(c):
    if isinstance(c, dict):
        if "cond" in c:
            yield c
        for v in c.values():
            yield from walk_conditions(v)
    elif isinstance(c, list):
        for v in c:
            yield from walk_conditions(v)


class World:
    """选项能引用的东西：底稿加各开局补丁。"""

    def __init__(self, doc):
        cfg = doc["package"]["starting_config"]
        patches = [p.get("starting_config_patch") or {} for p in doc.get("opening_presets") or [] if isinstance(p, dict)]
        parts = [cfg] + patches
        self.cfg, self.patches = cfg, patches
        self.places = {p for p in cfg.get("places") or [] if isinstance(p, str)}
        self.actors = {"player"}.union(*(firsts(p.get("actors")) for p in parts))
        self.facts = set().union(*(firsts(p.get("facts")) for p in parts))
        self.knows = {(r[0], r[1]) for p in parts for r in rows(p.get("knowledge"))
                      if isinstance(r, list) and len(r) > 1 and isinstance(r[0], str) and isinstance(r[1], str)}
        self.known = {fact for _, fact in self.knows}
        self.edges = {(e[0], e[1]) for e in cfg.get("edges") or [] if isinstance(e, list) and len(e) > 1}
        self.fields = {f["key"]: f for f in rows(cfg.get("state_fields")) if isinstance(f, dict) and isinstance(f.get("key"), str)}


def value_problem(field, value, op):
    """状态的值和字段的种类对不对。返回一句话，或 None。"""
    kind = field.get("kind") or {}
    want = kind.get("kind")
    if not (isinstance(value, dict) and len(value) == 1):
        return "value 要写成 {\"gauge\": 数}、{\"enum\": \"值\"}、{\"flag\": true}、{\"note\": \"文字\"} 这一类"
    have, v = next(iter(value.items()))
    if have != want:
        return f"字段是 {want}，值写成了 {have}"
    if op in ("add", "sub") and want != "gauge":
        return f"{op} 只能用在数值（gauge）上"
    if want == "gauge":
        if not is_int(v):
            return "数值要写整数"
        low, high = kind.get("min"), kind.get("max")
        if op == "set" and is_num(low) and is_num(high) and not low <= v <= high:
            return f"设成 {v}，超出 {low} 到 {high}"
    if want == "enum" and v not in (kind.get("values") or []):
        return f"「{v}」不在这个字段的 values 里"
    return None


def check_hook(world, hook, here):
    """一个结果。只报会让整个选项失败、又能离线看出来的写法。"""
    if not (isinstance(hook, dict) and len(hook) == 1):
        return ["结果要写成只有一个键的对象"]
    kind, h = next(iter(hook.items()))
    if not isinstance(h, dict):
        return []
    bad = []
    for key in ("actor", "speaker", "audience", "from", "to", "giver", "receiver", "issuer", "recipient"):
        ref = h.get(key)
        if kind == "move" and key == "to":
            continue
        who = fixed_id(ref)
        if who is not None and kind in ("tell", "move", "mutate_state", "give_item", "learn_fact") and who not in world.actors:
            bad.append(f"{kind}：人物 {who} 不在 actors 里")
    if kind == "mutate_state":
        field = world.fields.get(h.get("key"))
        if field is None:
            bad.append(f"mutate_state：状态 {h.get('key')} 没在 state_fields 里登记")
        else:
            why = value_problem(field, h.get("value"), h.get("op") or "set")
            if why:
                bad.append(f"mutate_state {h['key']}：{why}")
    if kind in ("tell", "learn_fact") and isinstance(h.get("fact"), str) and h["fact"] not in world.facts:
        bad.append(f"{kind}：事实 {h['fact']} 不在 facts 里")
    if kind == "move":
        if isinstance(h.get("to"), str):
            bad.append("move：to 要写成 {\"fixed\": \"地点id\"}")
        else:
            to, who = fixed_id(h.get("to")), fixed_id(h.get("actor"))
            if to is not None and to not in world.places:
                bad.append(f"move：地点 {to} 不在 places 里")
    return bad


def spends(hook):
    """这个结果要谁手里的什么东西：(人, 物)；不要就是 None。"""
    if isinstance(hook, dict):
        g, t = hook.get("give_item"), hook.get("transform_item")
        if isinstance(g, dict) and fixed_id(g.get("from")):
            return fixed_id(g["from"]), g.get("item")
        if isinstance(t, dict) and fixed_id(t.get("actor")):
            return fixed_id(t["actor"]), t.get("from_item")
    return None


def gains(hook):
    """这个结果让谁手里多了什么。"""
    out = set()
    for name, who, item in (("give_item", "to", "item"), ("grant_item", "to", "item"),
                            ("take", "actor", "item"), ("transform_item", "actor", "into_item")):
        h = hook.get(name) if isinstance(hook, dict) else None
        if isinstance(h, dict) and fixed_id(h.get(who)):
            out.add((fixed_id(h[who]), h.get(item)))
    return out


def size(v):
    return len(json.dumps(v, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def pieces(v):
    """拆开后有多少块：每个对象、列表、值各算一块。"""
    inner = v.values() if isinstance(v, dict) else v if isinstance(v, list) else ()
    return 1 + sum(map(pieces, inner))


def check_size(pack, hints, where):
    """奇遇写得太大的几种写法。拆开以后占的内存大约是文件的十倍。"""
    defs = [s for s in pack.get("storylets") or [] if isinstance(s, dict)] if isinstance(pack, dict) else []
    total, copies, first = 0, collections.Counter(), {}
    for s in defs:
        sid, bytes_ = f"{where}{s.get('id')}", size(s)
        total += bytes_
        choices = [c for c in s.get("choices") or [] if isinstance(c, dict)]
        if bytes_ > STORYLET_KB * 1000 or len(choices) > CHOICES_MAX:
            hints["一件奇遇太大，或选项太多"].append(f"{sid}：{bytes_ // 1000} KB，{len(choices)} 个选项")
        lists = [s.get("preconditions")] + [c.get("requires") for c in choices]
        texts = [[json.dumps(q, ensure_ascii=False, sort_keys=True, separators=(",", ":")) for q in one] if isinstance(one, list) else [] for one in lists]
        for text in (t for one in texts for t in one if len(t) > LONG_CONDITION):
            copies[text] += 1
            first.setdefault(text, sid)
        if len(choices) > 1:
            shared = sum(len(t.encode("utf-8")) for t in set(texts[1]).intersection(*texts[2:])) * (len(choices) - 1)
            if shared > SHARED_BYTES:
                hints["每个选项都写了同一条要求，可以挪到 preconditions"].append(f"{sid}：多写了 {shared // 1000} KB")
    for text, n in sorted(copies.items(), key=lambda kv: -len(kv[0]) * kv[1]):
        if n >= COPIES:
            hints["同一条长条件抄了很多遍，可以记成一个状态"].append(f"{len(text)} 字，{n} 遍，第一处在 {first[text]}")
    if total > TABLE_MB * 1_000_000:
        hints["奇遇表太大，手机可能打不开"].append(f"{where}{total / 1e6:.1f} MB，{len(defs)} 件")


def check_storylets(world, pack, problems, hints, where):
    if not isinstance(pack, dict) or not isinstance(pack.get("storylets"), list):
        problems["选项写法"].append(f"{where}storylets：要写成 {{\"id\": …, \"storylets\": [...], \"autonomous_rules\": []}}")
        return
    defs = [s for s in pack["storylets"] if isinstance(s, dict)]
    given, told = set(), set()  # 奇遇里给出的事实；哪个人会从奇遇里得知哪条事实
    for s in defs:
        given.update(r.get("fact") for r in s.get("reveals") or [] if isinstance(r, dict))
        for c in s.get("choices") or []:
            for hook in c.get("hooks") or []:
                for h in hook.values() if isinstance(hook, dict) else []:
                    if isinstance(h, dict) and isinstance(h.get("fact"), str):
                        given.add(h["fact"])
                        told.update((fixed_id(v), h["fact"]) for k, v in h.items() if k != "speaker" and fixed_id(v))
    for s in defs:
        sid = f"{where}{s.get('id')}"
        here = fixed_id(s.get("location"))
        choices = [c for c in s.get("choices") or [] if isinstance(c, dict)]
        if here is not None and here not in world.places:
            problems["条件永远不成立"].append(f"{sid}：location {here} 不在 places 里")
        if not s.get("player_facing") and any(c.get("actor") == "player" for c in choices):
            hints["有玩家选项，但没写 player_facing: true"].append(sid)
        if s.get("once") is False and not s.get("cooldown_ticks") and choices and "standing" not in (s.get("tags") or []):
            hints["写了 once: false，但冷却是 0，多半只会出现一次"].append(sid)
        modulo = False
        for c in walk_conditions([s.get("preconditions"), [x.get("requires") for x in choices]]):
            name, key = c["cond"], c.get("key")
            if name in ("state_field_cmp", "state_field_eq"):
                field = world.fields.get(key)
                if field is None:
                    problems["条件永远不成立"].append(f"{sid}：条件里的状态 {key} 没在 state_fields 里登记")
                elif name == "state_field_eq" and value_problem(field, c.get("value"), "set"):
                    problems["条件永远不成立"].append(f"{sid}：条件 {key}：{value_problem(field, c.get('value'), 'set')}")
            if name == "fact_known" and isinstance(c.get("fact"), str):
                if c["fact"] not in world.facts:
                    problems["条件永远不成立"].append(f"{sid}：条件里的事实 {c['fact']} 不在 facts 里")
                elif c["fact"] not in world.known and c["fact"] not in given:
                    hints["条件要的事实，开局没人知道，也没有奇遇给出"].append(f"{sid}：{c['fact']}")
            if name == "world_time_modulo":
                modulo = True
        if modulo:
            hints["用了 world_time_modulo：从开局那一刻数起，不是钟点；要按钟点就用 time_of_day"].append(sid)
        if choices and all(any(isinstance(h, dict) and "give_item" in h and spends(h) and spends(h)[0] == "player" for h in c.get("hooks") or []) for c in choices):
            hints["每个选项都要玩家付出东西，没有不付的"].append(sid)
        for c in choices:
            cid = f"{sid} 的选项 {c.get('id')}"
            hooks = c.get("hooks") or []
            if not hooks:
                problems["选项没有结果"].append(cid)
                continue
            first = next(iter(hooks[0]), "") if isinstance(hooks[0], dict) else ""
            if first in ("set_want", "learn_skill"):
                hints["学技能或打算排在第一个结果，旧版会拒绝整个选项"].append(f"{cid}：{first}")
            held = [q for q in walk_conditions([s.get("preconditions"), c.get("requires")]) if q["cond"] == "item_held_by"]
            gained, opened = set(), set()
            for hook in hooks:
                for why in check_hook(world, hook, here):
                    problems["选项的结果会被拒绝"].append(f"{cid}：{why}")
                tell = hook.get("tell") if isinstance(hook, dict) else None
                if isinstance(tell, dict) and tell.get("fact") in world.facts:
                    pair = (fixed_id(tell.get("speaker")), tell["fact"])
                    if pair[0] and pair not in world.knows and pair not in told:
                        hints["说话的人开局不知道这条事实，也没有奇遇告诉他"].append(f"{cid}：{pair[0]} 说 {pair[1]}")
                spender = spends(hook)
                if spender and spender not in {(fixed_id(q.get("holder")), q.get("item")) for q in held} | gained:
                    hints["给东西或变换东西，没写谁手里有（item_held_by）"].append(f"{cid}：{spender[0]} 的 {spender[1]}")
                gained |= gains(hook)
                box, take = (hook.get("open_container"), hook.get("take")) if isinstance(hook, dict) else (None, None)
                if isinstance(box, dict):
                    opened.add(box.get("container"))
                if isinstance(take, dict) and take.get("from_container") and take["from_container"] not in opened:
                    hints["从容器里拿东西，没有先打开（open_container）"].append(f"{cid}：{take['from_container']}")
                move = hook.get("move") if isinstance(hook, dict) else None
                if isinstance(move, dict) and here and (fixed_id(move.get("actor")), fixed_id(move.get("to"))) == ("player", here):
                    hints["玩家已经在那里，又走去那里，旧版会拒绝整个选项"].append(cid)
                if move:
                    here = None  # 走开以后，后面的结果不再按原来的地点核


def check_whole(doc):
    """查整本：格式，加上引擎读不进的写法。"""
    problems, hints = check(doc)
    problems, hints = collections.defaultdict(list, problems), collections.defaultdict(list, hints)
    for where, what, how in check_pack.check(doc):
        if "冷却却是 0" not in what:  # check 已经提示过
            problems["引擎读不进，或者读进去就没了"].append(f"{where}：{what}。怎么改：{how}")
    check_money(doc["package"]["starting_config"], World(doc).patches, hints)
    return dict(problems), dict(hints)


def check(doc):
    problems, hints = collections.defaultdict(list), collections.defaultdict(list)
    cfg = doc["package"]["starting_config"]
    for key in LISTS:
        if key != "factions" and cfg.get(key) is not None and not isinstance(cfg[key], list):
            problems["表的写法"].append(f"{key}：要写成列表")
    world = World(doc)
    whole = pieces(doc)
    if whole > PIECES_MAX:
        hints["整本拆开的块太多，占内存"].append(f"{whole / 10000:.0f} 万块，参考 {PIECES_MAX // 10000} 万以内")
    if cfg.get("map_layout") is not None:
        problems["地图（有一处就丢整张图）"] += check_map(cfg["map_layout"], world.places)
    if cfg.get("factions") is not None:
        problems["势力"] += check_factions(cfg["factions"])
    if cfg.get("storylets") is not None:
        check_storylets(world, cfg["storylets"], problems, hints, "")
        check_size(cfg["storylets"], hints, "")
    for i, patch in enumerate(world.patches):
        if patch.get("storylets") is not None:
            check_storylets(world, patch["storylets"], problems, hints, f"开局 {i + 1}：")
            check_size(patch["storylets"], hints, f"开局 {i + 1}：")
    return {k: v for k, v in problems.items() if v}, dict(hints)


def check_money(cfg, patches, hints):
    """玩家开局买不起的东西。贵的东西本来就要攒钱，所以只提示。"""
    held = collections.Counter()
    for c in [cfg, *patches]:
        for row in rows(c.get("balances")):
            if isinstance(row, list) and len(row) > 2 and row[0] == "player" and is_num(row[2]):
                held[row[1]] = max(held[row[1]], row[2])
    for offer in rows(cfg.get("offers")):
        if isinstance(offer, dict) and offer.get("payer_id") == "player" and is_num(offer.get("amount")):
            if offer["amount"] > held[offer.get("currency")]:
                hints["玩家开局的钱不够买"].append(f"{offer.get('offer_id')}：要 {offer['amount']} {offer.get('currency')}，玩家最多有 {held[offer.get('currency')]}")


def show(title, table):
    print(f"{title}：{sum(map(len, table.values()))} 处")
    for name, lines in table.items():
        print(f"  {name}：{len(lines)} 处")
        for line in lines[:10]:
            print(f"    {line}")
        if len(lines) > 10:
            print(f"    另有 {len(lines) - 10} 处")


def sample():
    """自造的小渡口：全部写对。"""
    choice = {"id": "help", "label": "帮忙系船", "actor": "player", "requires": [], "resolves": True, "hooks": [
        {"mutate_state": {"actor": "player", "key": "ferry.favor", "op": "add", "value": {"gauge": 2}, "max": 40}},
        {"tell": {"speaker": {"fixed": "boatman"}, "audience": "player", "fact": "late_boat"}}]}
    leave = {"id": "leave", "label": "先不插手", "actor": "player", "requires": [], "resolves": True,
             "hooks": [{"advance_time": {"actor": "player", "ticks": 1}}]}
    return {"package": {"starting_config": {
        "places": ["town", "dock", "pass"], "edges": [["town", "dock"], ["dock", "town"]],
        "actors": [["player", "dock"], ["boatman", "dock"]],
        "facts": [["late_boat", "夜里还有一班船。"]], "knowledge": [["boatman", "late_boat"]],
        "state_fields": [
            {"key": "ferry.favor", "display_name": "船家人情", "kind": {"kind": "gauge", "min": 0, "max": 100}},
            {"key": "ferry.stage", "display_name": "进度", "kind": {"kind": "enum", "values": ["未开始", "已帮忙"]}, "editable": False}],
        "factions": [["boatmen", {"members": ["boatman"], "leader": "boatman", "hostility": {}, "policies": {"seat": "dock"}}]],
        "map_layout": {"schematic": True, "note": "示意位置，不按比例。", "extent": {"w": 1000, "h": 800},
                       "domains": [{"id": "river", "name": "河湾", "x": 500, "y": 400}],
                       "positions": {"town": {"x": 480, "y": 380, "domain": "river", "kind": "city"},
                                     "dock": {"x": 520, "y": 420, "domain": "river", "kind": "ward", "city": "town"},
                                     "pass": {"x": 100, "y": 90, "kind": "site"}},
                       "roads": [{"from": "town", "to": "dock", "kind": "path"}],
                       "features": [{"kind": "river", "name": "青水", "points": [[0, 500], [1000, 450]]}]},
        "storylets": {"id": "demo", "autonomous_rules": [], "storylets": [
            {"id": "rope", "title": "系船", "player_facing": True, "once": True, "location": {"fixed": "dock"},
             "preconditions": [{"cond": "player_at", "place": {"fixed": "dock"}}], "choices": [choice, leave]}]}}}}


def selftest():
    import copy
    good = sample()
    assert check(good) == ({}, {}), check(good)

    def broken(group, change, hint=False):
        doc = copy.deepcopy(good)
        cfg = doc["package"]["starting_config"]
        change(cfg)
        found = check(doc)[1 if hint else 0]
        assert any(group in name for name in found), (group, found)

    def in_map(change):
        broken("地图", lambda c: change(c["map_layout"]))

    def in_hook(key, value):
        def change(c):
            c["storylets"]["storylets"][0]["choices"][0]["hooks"][0]["mutate_state"][key] = value
        broken("会被拒绝", change)

    def in_story(group, key, value, hint=False):
        broken(group, lambda c: c["storylets"]["storylets"][0].update({key: value}), hint)

    in_map(lambda m: m.update(extent=[1000, 800]))
    in_map(lambda m: m.update(positions=[[k, v] for k, v in m["positions"].items()]))
    in_map(lambda m: m["roads"][0].update(kind="land"))
    in_map(lambda m: m["positions"]["dock"].pop("city"))
    in_map(lambda m: m["positions"]["dock"].update(city="pass"))
    in_map(lambda m: m["positions"]["pass"].update(city="town"))
    in_map(lambda m: m["positions"]["pass"].update(x=1001))
    in_map(lambda m: m["positions"]["pass"].update(label="山口"))
    in_map(lambda m: m.update(note="字" * (NOTE_MAX + 1)))
    in_map(lambda m: m["features"][0].update(points=[[0, 500], [1200, 450]]))
    ok = copy.deepcopy(good)
    ok["package"]["starting_config"]["map_layout"]["note"] = "字" * NOTE_MAX
    assert check(ok) == ({}, {})
    broken("势力", lambda c: c.update(factions={"boatmen": {"members": []}}))
    broken("势力", lambda c: c["factions"][0][1].pop("members"))
    in_hook("key", "ferry.unknown")
    in_hook("value", {"enum": "已帮忙"})
    in_hook("actor", {"fixed": "nobody"})
    broken("会被拒绝", lambda c: c["storylets"]["storylets"][0]["choices"][0]["hooks"].insert(
        0, {"mutate_state": {"actor": "player", "key": "ferry.favor", "value": {"gauge": 101}}}))
    broken("会被拒绝", lambda c: c["storylets"]["storylets"][0]["choices"][0]["hooks"].insert(
        0, {"mutate_state": {"actor": "player", "key": "ferry.stage", "value": {"enum": "完成"}}}))
    broken("走去那里", lambda c: c["storylets"]["storylets"][0]["choices"][1].update(
        hooks=[{"move": {"actor": "player", "to": {"fixed": "dock"}}}]), hint=True)
    give = {"give_item": {"from": "player", "to": {"fixed": "boatman"}, "item": "hemp", "quantity": 3}}

    def all_pay(c):
        for choice in c["storylets"]["storylets"][0]["choices"]:
            choice["hooks"].append(give)
    broken("没写谁手里有", all_pay, hint=True)
    broken("每个选项都要玩家付出东西", all_pay, hint=True)
    paid = copy.deepcopy(good)
    pay = paid["package"]["starting_config"]["storylets"]["storylets"][0]["choices"][0]
    pay["hooks"].append(give)
    pay["requires"].append({"cond": "item_held_by", "item": "hemp", "holder": "player"})
    assert check(paid) == ({}, {})
    take = {"take": {"actor": "player", "item": "lamp", "from_container": "dock_chest"}}
    broken("没有先打开", lambda c: c["storylets"]["storylets"][0]["choices"][0]["hooks"].append(take), hint=True)
    unlocked = copy.deepcopy(good)
    unlocked["package"]["starting_config"]["storylets"]["storylets"][0]["choices"][0]["hooks"] += [
        {"open_container": {"actor": "player", "container": "dock_chest"}}, take]
    assert check(unlocked) == ({}, {})
    broken("没有结果", lambda c: c["storylets"]["storylets"][0]["choices"][1].update(hooks=[]))
    in_story("永远不成立", "preconditions", [{"cond": "fact_known", "actor": "player", "fact": "no_such"}])
    in_story("永远不成立", "preconditions", [{"cond": "state_field_eq", "actor": "player", "key": "ferry.stage", "value": {"enum": "完成"}}])
    in_story("player_facing", "player_facing", False, hint=True)
    in_story("冷却", "once", False, hint=True)
    broken("排在第一个结果", lambda c: c["storylets"]["storylets"][0]["choices"][0]["hooks"].insert(
        0, {"learn_skill": {"who": "player", "skill": "打绳结", "level": "入门"}}), hint=True)
    broken("说话的人", lambda c: c.update(knowledge=[]), hint=True)
    long = {"cond": "any", "of": [{"cond": "state_field_cmp", "actor": "player", "key": "ferry.favor", "op": "gte", "value": n} for n in range(30)]}

    def many(c):
        one = c["storylets"]["storylets"][0]["choices"][1]
        c["storylets"]["storylets"][0]["choices"] = [dict(one, id=f"leave{n}", requires=[long]) for n in range(CHOICES_MAX + 1)]
    for group in ("一件奇遇太大", "挪到 preconditions", "抄了很多遍"):
        broken(group, many, hint=True)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "templates", "青石渡.spworld.json"), encoding="utf-8") as f:
        text = f.read()
    assert check_whole(json.loads(text)) == ({}, {})
    for cut in ("kind", "title", "label", "extra", "roles", "clock"):  # kind、title 引擎会补，不报；别的必须报“问题”
        doc = json.loads(text)
        cfg = doc["package"]["starting_config"]
        one = cfg["storylets"]["storylets"][0]
        if cut == "kind":
            del one["choices"][0]["kind"]
        elif cut == "title":
            del one["reveals"][0]["title"]
        elif cut == "label":
            del one["choices"][0]["label"]
        elif cut == "extra":
            one["note"] = "引擎不认的字段"
        elif cut == "roles":
            one["roles"] = ["aheng"]
        else:
            cfg["clock_start"] = 21
        assert bool(check_whole(doc)[0]) == (cut not in ("kind", "title")), cut
    print("自测通过")
    return 0


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if argv == ["--selftest"]:
        return selftest()
    if len(argv) != 1:
        print(__doc__)
        return 2
    try:
        with open(argv[0], encoding="utf-8-sig") as f:
            doc = json.load(f)
        doc["package"]["starting_config"]["places"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f"读不了：{type(e).__name__} {e}")
        return 2
    problems, hints = check_whole(doc)
    show("问题", problems)
    show("提示", hints)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
