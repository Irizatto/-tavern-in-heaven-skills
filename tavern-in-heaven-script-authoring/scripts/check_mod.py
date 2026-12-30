# -*- coding: utf-8 -*-
"""查一个模组：能不能挂到剧本上，挂上以后哪里不生效。写法见 references/怎么写模组.md。
只读，不改文件。用法：
  python -I scripts/check_mod.py 模组.spworld.json                    只查模组自己
  python -I scripts/check_mod.py 模组.spworld.json 剧本.spworld.json   再试着挂到剧本上查（推荐）
“装不上”有一处，整个模组就挂不上。“不生效”是装得上、但没用。它照引擎的规则另写，不是引擎本身，最后还要真的装一次。"""
import copy
import importlib.util
import json
import os
import re
import sys
from collections import Counter

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location(
    "check_engine_rules", os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_engine_rules.py"))
rules = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rules)

BLOCKS = "actors places edges facts storylets knowledge_sources opening_presets".split()
WHOLE = set("""time_scale stage_ladder limits map_layout remote_tell skill_levels item_grades currency_exchange life_simulator
story_outcomes book competitions pressures business timetable votes cases studies trips follows buzz sway""".split())
OPENING = set("""actors inventories place_inventories balances knowledge state_init generic_state_init relationships
personalities goals skills dead labels opening_greeting clock_start player_location""".split())
PRESET = set("id name summary default starting_config_patch actor_overrides knowledge_sources knowledge_refs".split())
OVERRIDE = set("id display_name starting_location records tags knowledge_refs".split())
# 这些字段里是文字，或只在一件奇遇里用的名字：引擎不给它们加前缀
WORDS = set("""title summary label prompt_hint hint question text note reason content short name display_name description kind
op cond skill level tags trigger_events role role_location choice choice_id beats primary secondary keys opening_greeting
clock_start currency dimension""".split())
SCOPES = set("world_public world_restricted actor_private organization_scoped presentation_only".split())
ACTIVE = set("world_info always keyword safe_regex manual explicit_reference".split())
MAX = 1024 * 1024
GRANTS = "move_grants transfer_grants settle_grants tell_grants".split()


def text(d, key):
    v = d.get(key) if isinstance(d, dict) else None
    return v.strip() if isinstance(v, str) else ""


def rows(d, key):
    v = d.get(key) if isinstance(d, dict) else None
    return v if isinstance(v, list) else []


def named(row, words):
    if isinstance(row, list):
        at = lambda i: row[i].strip() if len(row) > i and isinstance(row[i], str) else ""
        return at(0), at(1)
    return text(row, "id"), text(row, words)


def tales(mod):
    v = mod.get("storylets")
    return v if isinstance(v, list) else rows(v, "storylets")


def number(v):
    parts = v.strip().lstrip("v").split(".")
    return [int(p) for p in parts] if all(re.fullmatch(r"\d+", p) for p in parts) else None


def shape(mod, size):
    """不用剧本就能查的。"""
    bad = []
    if not isinstance(mod, dict):
        return ["文件最外层要是一对花括号。"]
    if not isinstance(mod.get("manifest"), dict):
        bad.append("没有 manifest。" if "package" not in mod else "这是一整本剧本，不是模组：模组没有 package。")
        return bad
    if "package" in mod:
        return ["这是一整本剧本，不是模组：模组没有 package。"]
    if size > MAX:
        bad.append(f"文件有 {-(-size // 1024)} KB，一个世界的模组合起来最多 1024 KB。")
    for k in mod:
        if k in WHOLE:
            bad.append(f"不能写「{k}」：这是整张换的规则表，写了会盖掉剧本的。")
        elif k not in BLOCKS and k not in ("format", "format_version", "manifest"):
            bad.append(f"不认识「{k}」。模组只能加：{'、'.join(BLOCKS)}。")
    for k in BLOCKS:
        if k in mod and not isinstance(mod[k], list) and not (k == "storylets" and isinstance(mod[k], dict)):
            bad.append(f"「{k}」要写成列表，用方括号。")
    if isinstance(mod.get("storylets"), dict):
        for k in mod["storylets"]:
            if k not in ("id", "storylets"):
                bad.append(f"storylets 里不能写「{k}」：模组只能一条一条加奇遇。")
    m = mod["manifest"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}", text(m, "id")):
        bad.append(f"manifest.id「{text(m, 'id')}」不能用：只写字母、数字、- 和 _，最长 24 个。")
    if not text(m, "version"):
        bad.append("manifest.version 没有写，例如 1.0.0。")
    if not text(m.get("extends"), "id"):
        bad.append("manifest.extends.id 没有写：它要挂在哪本剧本上。")
    for kind, ids in own_ids(mod):
        seen = set()
        for n, i in enumerate(ids, 1):
            if not i:
                bad.append(f"第 {n} 个{kind}没有写 id。")
            elif i == "player":
                bad.append(f"{kind}的 id 不能用 player，那是主角。")
            elif i in seen:
                bad.append(f"{kind}「{i}」写了两次。")
            seen.add(i)
    for r in rows(mod, "places"):
        if not named(r, "name")[1]:
            bad.append(f"地点「{named(r, 'name')[0]}」没有写 name。")
    for r in rows(mod, "facts"):
        if not named(r, "text")[1]:
            bad.append(f"事实「{named(r, 'text')[0]}」没有写 text。")
    for r in rows(mod, "actors"):
        i = text(r, "id")
        if not (text(r, "display_name") or text(r, "name")):
            bad.append(f"人物「{i}」没有写 display_name。")
        if not (text(r, "starting_location") or text(r, "location") or text(r, "location_id")):
            bad.append(f"人物「{i}」没有写 starting_location：他一开始在哪。")
        rec = r.get("records", {}) if isinstance(r, dict) else {}
        if not isinstance(rec, dict) or any(not isinstance(v, str) for v in rec.values()):
            bad.append(f"人物「{i}」的 records 里，每一项都要是文字。")
    for n, r in enumerate(rows(mod, "edges"), 1):
        if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, str) for x in r)):
            bad.append(f"第 {n} 条路要写成 [\"地点\", \"地点\"]。")
    for b in rows(mod, "knowledge_sources"):
        bad += book(b)
    for o in rows(mod, "opening_presets"):
        name = text(o, "name") or text(o, "id")
        if not isinstance(o, dict) or not isinstance(o.get("name"), str):
            bad.append(f"开局「{name}」没有写 name。")
            continue
        bad += [f"开局「{name}」里不认识「{k}」。" for k in o if k not in PRESET]
        bad += [f"开局「{name}」不能改「{k}」。" for k in o.get("starting_config_patch") or {} if k not in OPENING]
        for w in rows(o, "actor_overrides"):
            bad += [f"开局「{name}」的 actor_overrides 里不认识「{k}」。" for k in w if k not in OVERRIDE]
    return bad


def book(b):
    name = text(b, "name") or text(b, "id")
    if not isinstance(b, dict) or not text(b, "name") or not isinstance(b.get("entries"), list):
        return [f"世界书「{name}」要写 id、name 和 entries。"]
    bad, seen = [], set()
    for e in b["entries"]:
        i = text(e, "id")
        at = f"世界书「{name}」的条目「{i}」"
        if not i or i in seen:
            bad.append(f"{at}没有 id，或 id 写了两次。")
        seen.add(i)
        if not text(e, "content"):
            bad.append(f"{at}没有 content。")
        if not isinstance(e, dict):
            continue
        if e.get("scope") not in SCOPES:
            bad.append(f"{at}的 scope 没写或不认。模组里必须写，一般写 world_public。")
        a = e.get("activation")
        if not isinstance(a, dict) or a.get("kind") not in ACTIVE:
            bad.append(f"{at}的 activation 没写或不认。模组里必须写全，不会自动补。")
        elif a["kind"] == "world_info" and not isinstance(a.get("rule"), dict):
            bad.append(f"{at}写了 world_info，要有 rule。")
        elif a["kind"] == "keyword" and not (rows(a, "keywords") and all(isinstance(k, str) and k.strip() for k in a["keywords"])):
            bad.append(f"{at}写了 keyword，要有 keywords。")
    return bad


def own_ids(mod):
    return (("地点", [named(r, "name")[0] for r in rows(mod, "places")]),
            ("人物", [text(r, "id") for r in rows(mod, "actors")]),
            ("事实", [named(r, "text")[0] for r in rows(mod, "facts")]),
            ("奇遇", [text(r, "id") for r in tales(mod)]),
            ("世界书", [text(r, "id") for r in rows(mod, "knowledge_sources")]),
            ("开局", [text(r, "id") for r in rows(mod, "opening_presets")]))


def rename(v, ids):
    if isinstance(v, str):
        head, i = ("storylet:", v[9:]) if v.startswith("storylet:") else ("", v)
        return head + ids[i] if i in ids else v
    if isinstance(v, list):
        return [rename(x, ids) for x in v]
    if isinstance(v, dict):
        return {k: x if k == "id" or k in WORDS else rename(x, ids) for k, x in v.items()}
    return v


class There:
    """剧本加上模组以后，有哪些人、地点、事实、状态。"""

    def __init__(self, doc):
        c = doc["package"]["starting_config"]
        parts = [c] + [o.get("starting_config_patch") or {} for o in rows(doc, "opening_presets")]
        every = lambda k: [r for p in parts for r in rules.rows(p.get(k))]
        self.places = {p for p in rows(c, "places") if isinstance(p, str)}
        self.people = {rules.cell(r, 0) for r in rows(c, "actors")} | {"player"}
        self.facts = {rules.cell(r, 0) for r in every("facts")}
        self.fields = {text(f, "key") for f in every("state_fields")}
        self.states = {text(s, "id") for s in rows(c.get("state_schema"), "states")}
        self.books = {text(b, "id") for k in ("knowledge_sources", "opening_books") for b in rows(doc, k)}

    def missing(self, v, key="", out=None):
        out = set() if out is None else out
        if isinstance(v, list):
            for x in v:
                self.missing(x, key, out)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k in WORDS:
                    continue
                if isinstance(x, str) and x:
                    kind = ("人物或地点" if k == "fixed" and x not in self.people | self.places else
                            "人物" if k in ("actor", "who", "speaker") and x not in self.people else
                            "地点" if k == "at_place" and x not in self.places else
                            "事实" if k == "fact" and x not in self.facts else
                            "状态" if (key, k) == ("mutate_state", "key") and x not in self.fields else
                            "状态" if (key, k) == ("change_state", "state") and x not in self.states else None)
                    if kind:
                        out.add(f"{kind}「{x}」")
                self.missing(x, k, out)
        return out


def compose(doc, mod):
    """照引擎的做法把模组并进剧本。返回（并好的剧本，装不上的原因）。"""
    bad = []
    doc = copy.deepcopy(doc)
    pack = doc.get("package") if isinstance(doc.get("package"), dict) else {}
    c, m = pack.get("starting_config"), pack.get("manifest") or {}
    if not isinstance(c, dict) or not isinstance(c.get("places"), list):
        return doc, ["这本剧本是旧格式，没有地点表，挂不了模组。"]
    ext = mod["manifest"].get("extends") or {}
    want, least = text(ext, "id"), text(ext, "min_version")
    if want != text(m, "id"):
        return doc, [f"它是给剧本「{want}」做的，这本是「{text(m, 'id')}」（{text(m, 'name')}）。"]
    have, need = number(text(m, "version")), number(least) if least else None
    if have and need and have < need:
        return doc, [f"它要剧本 {least} 或更新，这本是 {text(m, 'version')}。"]
    prefix = f"mod_{text(mod['manifest'], 'id').replace('_', '-')}_"
    ids = {i: prefix + i for _, group in own_ids(mod) for i in group if i}
    now = lambda i: ids.get(i, i)
    there = There(doc)
    reached = set(there.places)
    labels = {now(named(r, "name")[0]): named(r, "name")[1] for r in rows(mod, "places")}
    there.places |= set(labels)
    people = []
    for r in rows(mod, "actors"):
        start = text(r, "starting_location") or text(r, "location") or text(r, "location_id")
        if now(start) not in there.places:
            bad.append(f"人物「{text(r, 'display_name')}」一开始在「{start}」，剧本和模组里都没有这个地点。")
        people.append({**r, "id": now(text(r, "id")), "starting_location": now(start),
                       "knowledge_refs": [now(b) for b in rows(r, "knowledge_refs")]})
        there.people.add(now(text(r, "id")))
    roads = []
    for n, (a, b) in enumerate(rows(mod, "edges"), 1):
        bad += [f"第 {n} 条路通到「{x}」，剧本和模组里都没有这个地点。" for x in (a, b) if now(x) not in there.places]
        roads += [[now(a), now(b)], [now(b), now(a)]]
    while True:
        more = {b for a, b in roads if a in reached} - reached
        if not more:
            break
        reached |= more
    bad += [f"地点「{name}」没有路通到原来的剧本。请在 edges 里写一条。" for i, name in labels.items() if i not in reached]
    facts, knows = [], []
    for r in rows(mod, "facts"):
        i, words = named(r, "text")
        facts.append([now(i), words])
        there.facts.add(now(i))
        for who in rows(r, "known_by"):
            if now(who) not in there.people:
                bad.append(f"事实「{i}」的 known_by 写了「{who}」，剧本和模组里都没有这个人。")
            knows.append([now(who), now(i)])
    own = lambda r: {**rename(r, ids), "id": now(text(r, "id"))}
    books = [own(b) for b in rows(mod, "knowledge_sources")]
    there.books |= {b["id"] for b in books}
    for p in people:
        bad += [f"人物「{p.get('display_name')}」的 knowledge_refs 写了「{b}」，没有这本世界书。"
                for b in p["knowledge_refs"] if b not in there.books]
    stories = [own(s) for s in tales(mod) if isinstance(s, dict)]
    for s in stories:
        lost = there.missing(s)
        if lost:
            bad.append(f"奇遇「{text(s, 'title') or s['id']}」用到了剧本和模组里都没有的：{'、'.join(sorted(lost))}。")
    presets = []
    for o in rows(mod, "opening_presets"):
        names = (o.get("starting_config_patch") or {}).get("labels")
        o = own(o)
        o["default"] = False
        if isinstance(names, dict):
            o["starting_config_patch"]["labels"] = {now(k): v for k, v in names.items()}
        for w in rows(o, "actor_overrides"):
            w["id"] = now(text(w, "id"))
            if w["id"] not in there.people:
                bad.append(f"开局「{text(o, 'name')}」改了人物「{w['id']}」，剧本和模组里都没有这个人。")
        presets.append(o)
    if bad:
        return doc, bad

    def add(d, key, new):
        if new:
            d[key] = rows(d, key) + new
    add(c, "places", list(labels))
    add(c, "edges", roads)
    add(c, "facts", facts)
    add(c, "knowledge", knows)
    add(c, "actors", [[p["id"], p["starting_location"]] for p in people])
    for g in GRANTS:
        add(c, g, [[p["id"], p["id"]] for p in people])
    c["labels"] = {**(c.get("labels") or {}), **labels, **{p["id"]: p.get("display_name") for p in people}}
    if stories:
        if not isinstance(c.get("storylets"), dict):
            c["storylets"] = {"id": "mods", "storylets": []}
        add(c["storylets"], "storylets", stories)
    add(pack, "locations", list(labels))
    add(pack, "actor_refs", [p["id"] for p in people])
    add(doc, "actors", people)
    add(doc, "knowledge_sources", books)
    add(doc, "opening_presets", presets)
    return doc, []


def unreachable(mod):
    """模组自己的事实：有奇遇要主角知道它，却没有一处给主角。"""
    mine = {named(r, "text")[0] for r in rows(mod, "facts")}
    given = {named(r, "text")[0] for r in rows(mod, "facts") if "player" in rows(r, "known_by")}
    asked = set()

    def walk(v):
        if isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            if v.get("cond") == "fact_known" and v.get("actor", "player") == "player":
                asked.add(v.get("fact"))
            got = v.get("learn_fact")
            if isinstance(got, dict) and got.get("who") == "player":
                given.add(got.get("fact"))
            for x in v.values():
                walk(x)
    walk(tales(mod))
    for s in tales(mod):
        given.update(r.get("fact") for r in rows(s, "reveals") if isinstance(r, dict))
    return sorted((asked & mine) - given)


def check(mod, script=None, size=0):
    """返回（装不上的，不生效的和提醒）。"""
    bad = shape(mod, size)
    if bad:
        return bad, []
    soft = [f"事实「{f}」：有奇遇要主角先知道它，模组里没有一处给主角" for f in unreachable(mod)]
    # 不带剧本时，拿一个空壳当剧本，只看奇遇和世界书自己的写法
    base = script
    if base is None:
        return bad, soft
    made, bad = compose(base, mod)
    if bad:
        return bad, soft
    # 前后各查一遍，多出来的就是模组带来的
    was, new = rules.Check(base).run(), rules.Check(made).run()
    for key, v in new.items():
        for at, n in (Counter(map(str, v)) - Counter(map(str, was.get(key, [])))).items():
            level, section, what = key
            line = f"{what}（清单 {section}）" + (f"：{at}" if at else "")
            # 奇遇里字段写错，引擎不是丢掉它，是整个模组不收
            one = "grant_item 不能凭空给钱" in what or "advances_to" in what  # 这两种只丢那个选项
            if level in ("整本", "整段") or level == "丢项" and section.startswith("5.") and not one:
                bad.append(line)
            else:
                soft.append(f"【{level}】{line}")
    return bad, soft


def selftest():
    inn = {"package": {"manifest": {"id": "inn", "name": "客栈", "version": "1.2.0"}, "starting_config": {
        "places": ["hall"], "actors": [["player", "hall"], ["lin", "hall"]], "edges": [], "facts": [["old", "旧事"]],
        "labels": {"hall": "大堂"}, "storylets": {"id": "own", "storylets": []}}},
        "actors": [{"id": "lin", "display_name": "林掌柜", "starting_location": "hall", "records": {"tier": "core"}}]}

    def garden():
        return {"manifest": {"id": "garden", "name": "后园", "version": "1.0.0", "extends": {"id": "inn", "min_version": "1.2.0"}},
                "places": [{"id": "yard", "name": "后园"}], "edges": [["yard", "hall"]],
                "actors": [{"id": "su", "display_name": "苏娘子", "starting_location": "yard"}],
                "facts": [{"id": "well", "text": "井里有东西。", "known_by": ["su", "lin"]}],
                "storylets": [{"id": "tea", "title": "井边", "player_facing": True, "roles": {"su": {"fixed": "su"}},
                               "choices": [{"id": "look", "label": "看一眼", "resolves": True,
                                            "hooks": [{"learn_fact": {"who": "player", "fact": "well"}}]}]}]}
    assert check(garden(), inn)[0] == [], check(garden(), inn)
    made, _ = compose(inn, garden())
    c = made["package"]["starting_config"]
    assert c["places"] == ["hall", "mod_garden_yard"]
    assert c["edges"] == [["mod_garden_yard", "hall"], ["hall", "mod_garden_yard"]]
    assert c["knowledge"] == [["mod_garden_su", "mod_garden_well"], ["lin", "mod_garden_well"]]
    assert c["storylets"]["storylets"][0]["roles"] == {"su": {"fixed": "mod_garden_su"}}
    assert inn["package"]["starting_config"]["places"] == ["hall"]

    def wrong(change, says):
        m = garden()
        change(m)
        found = "\n".join(check(m, inn)[0])
        assert says in found, (says, found)
    wrong(lambda m: m.update(time_scale={}), "不能写「time_scale」")
    wrong(lambda m: m.update(offers=[]), "不认识「offers」")
    wrong(lambda m: m["manifest"].update(id="后园"), "不能用")
    wrong(lambda m: m["manifest"]["extends"].update(id="other"), "这本是「inn」")
    wrong(lambda m: m["manifest"]["extends"].update(min_version="2.0"), "或更新")
    wrong(lambda m: m.update(edges=[]), "没有路通到原来的剧本")
    wrong(lambda m: m["actors"][0].update(starting_location="roof"), "「roof」")
    wrong(lambda m: m["storylets"][0]["roles"].update(a={"fixed": "gone"}), "「gone」")
    wrong(lambda m: m["storylets"][0].update(note="多写"), "note")
    wrong(lambda m: m.update(storylets={"storylets": [], "autonomous_rules": []}), "autonomous_rules")
    wrong(lambda m: m.update(opening_presets=[{"id": "o", "name": "夜", "starting_config_patch": {"facts": {}}}]), "不能改「facts」")
    wrong(lambda m: m.update(knowledge_sources=[{"id": "b", "name": "书", "entries": [{"id": "e", "content": "字"}]}]), "scope")
    print("自查通过")


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if argv == ["--selftest"]:
        return selftest()
    if not 1 <= len(argv) <= 2:
        print(__doc__)
        return 2
    read = []
    for path in argv:
        with open(path, encoding="utf-8-sig") as f:
            try:
                read.append(json.load(f))
            except ValueError as e:
                print(f"{path} 不是有效的 JSON，请检查括号和逗号：{e}")
                return 1
    bad, soft = check(*read, size=os.path.getsize(argv[0])) if len(read) == 1 else check(read[0], read[1], os.path.getsize(argv[0]))
    print(f"装不上 {len(bad)} 处，不生效和提醒 {len(soft)} 处")
    for head, lines in (("装不上", bad), ("不生效和提醒", soft)):
        if lines:
            print(f"\n【{head}】")
        for line in lines:
            print("- " + line)
    if len(read) == 1:
        print("\n没有给剧本，只查了模组自己。地点、人物的编号对不对，奇遇的写法对不对，要带上剧本再查一次。")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
