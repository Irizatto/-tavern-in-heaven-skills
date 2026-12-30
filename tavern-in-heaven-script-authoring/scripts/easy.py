#!/usr/bin/env python3
"""剧本补全：作者只写世界、人物、开场，剩下的由它补，合成 .spworld.json。

    新写：python -I -X utf8 easy.py new   我的剧本.txt          得到一份填空模板
    合成：python -I -X utf8 easy.py build 我的剧本.txt [成品.spworld.json]
    查错：python -I -X utf8 easy.py check 成品.spworld.json     只查，不改

只用 Python 自带的东西，不联网，不调模型。只写名字，不用编号；编号由名字算出，同一个名字每次一样。
写错的地方一次列完，每条写明第几行、怎么改；有错就不写成品。
"""
import difflib
import hashlib
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_pack  # noqa: E402

TEMPLATE = os.path.join("..", "templates", "填空.txt")
TICK = 15  # 引擎的一刻是 15 分钟，一天 96 刻

KEYS = {
    "剧本": "简介 作者 版本 编号 钱叫什么 一段路多久",
    "世界": "",
    "设定": "又叫 只给旁白看",
    "地点": "原名 又叫 通往 单向通往 地上有 主人 能休息",
    "主角": "身份 处境 目标 带着 钱 知道",
    "人物": "原名 又叫 在 身份 说话 想要 性格 带着 钱 卖 知道 对主角 日程 秘密 人前",
    "线索": "原名 谁知道",
    "事件": "原名 在 和谁 要先知道 还不知道 几点 要带着 可再来",
    "状态": "原名 谁的 范围 开始 单位 选项 涨 跌 什么时候变 每天",
    "开场": "原名 在 几点 简介 带着 钱 知道 人在 状态",
    "结局": "原名 在 要先知道 要带着",
}
KEYS = {k: v.split() for k, v in KEYS.items()}
ONLY_ONE = ("剧本", "世界", "主角")
FEEL = {"信任": "trust", "好感": "affection", "畏惧": "fear", "怨恨": "resentment", "怨怼": "resentment", "戒心": "suspicion"}
FEEL_WORDS = {"陌生": {}, "认识": {"trust": 10}, "友好": {"trust": 30, "affection": 30}, "亲近": {"trust": 60, "affection": 60},
              "戒备": {"trust": -10, "suspicion": 40}, "敌视": {"trust": -40, "resentment": 40}}
BASIC = ("movement transfer settle_offer tell inspect wait open_container close_container take drop "
         "opening-presets opening-state-patches travel-durations").split()


class Part:
    """源稿里的一段。`at[键]` 是这个键在第几行。"""

    def __init__(self, kind, name, line):
        self.kind, self.name, self.line = kind, name, line
        self.keys, self.at, self.text, self.options = {}, {}, [], []
        self.head = True  # 还在写键的那几行

    def body(self):
        return "\n".join(self.text).strip()


class Errors(list):
    def add(self, line, what, how):
        self.append((line, what, how))


# ---------------------------------------------------------------- 读

def read(source, errors):
    parts, now = [], None
    for n, raw in enumerate(source.lstrip("\ufeff").replace("\r\n", "\n").split("\n"), 1):
        row = raw.strip().replace("\u3000", " ")
        if row.startswith("#"):
            continue
        m = re.match(r"[=＝]{2,}\s*(\S+)\s*(.*?)\s*[=＝]*$", row)
        if m:
            kind, name = m.groups()
            if kind not in KEYS:
                errors.add(n, f"没有“{kind}”这种段", f"段头写“== 种类 名字”。{near(kind, KEYS)}种类有：{'、'.join(KEYS)}")
                now = Part(None, name, n)
                continue
            if not name and kind not in ONLY_ONE:
                errors.add(n, f"“{kind}”后面没有名字", f"改成“== {kind} 名字”")
            now = Part(kind, name, n)
            parts.append(now)
            continue
        if now is None:
            if row:
                errors.add(n, f"这一行不属于任何一段：{row[:20]}", "在它上面加一个段头，例如“== 世界”")
            continue
        if now.kind is None:
            continue
        m = re.match(r"([^\s：:]{1,8})\s*[：:]\s*(.*)$", row)
        if m and m.group(1) in KEYS[now.kind]:
            key, value = m.groups()
            if key in now.keys:
                errors.add(n, f"“{key}”写了两次，上一次在第 {now.at[key]} 行", "删掉一行，或者把内容并到一行，中间用顿号")
            elif value:
                now.keys[key], now.at[key] = value, n
            continue
        # 写在开头几行、像是键又不认得的，多半是写错了；空过一行以后就是正文，冒号不管。
        if not row and now.kind != "事件":
            now.head = False
        if m and not now.text and now.head and now.kind not in ("世界", "线索"):
            every = {k for ks in KEYS.values() for k in ks}
            guess = near(m.group(1), KEYS[now.kind])
            if guess or m.group(1) in every or len(m.group(1)) <= 6:
                home = [k for k, ks in KEYS.items() if m.group(1) in ks]
                errors.add(n, f"“{now.kind}”里没有“{m.group(1)}”这一项",
                           (guess or (f"“{m.group(1)}”写在“{'、'.join(home)}”段里。" if home else "如果这句是正文，在它上面空一行。")) + f"这里能写：{'、'.join(KEYS[now.kind])}")
                continue
        if now.kind == "事件" and re.match(r"[-－·•*]\s*\S", row):
            now.options.append((n, row[1:].strip()))
            continue
        if row or now.text:
            now.text.append(row)
    return parts


def near(word, words):
    got = difflib.get_close_matches(word, list(words), 1, 0.5) or [w for w in words if len(word) > 1 and (word in w or w in word)][:1]
    return f"你要写的是不是“{got[0]}”？" if got else ""


def split(text):
    return [p.strip() for p in re.split(r"[、，,；;]", text or "") if p.strip()]


def mint(kind, name):
    return f"{kind}_{hashlib.sha1(name.encode()).hexdigest()[:8]}"


def ticks_of(text):
    """“20分钟”“半小时”“2天” -> 刻；看不懂是 None。"""
    text = text.strip().replace("个", "")
    if text in ("半小时", "半时"):
        return 2
    if text == "半天":
        return 48
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(分钟|分|小时|时|天|日)", text)
    if not m:
        return None
    return max(1, math.ceil(float(m[1]) * {"分": 1, "小": 60, "时": 60, "天": 1440, "日": 1440}[m[2][0]] / TICK))


def clock_of(text):
    """“18:00”“18点半”“晚上9点” -> "HH:MM"；看不懂是 None。"""
    m = re.fullmatch(r"(凌晨|早上|上午|中午|下午|傍晚|晚上|夜里)?\s*(\d{1,2})\s*(?:[:：](\d{2})|[点时](半|\d{1,2}分?)?)", text.strip())
    if not m:
        return None
    h, late = int(m[2]), m[1] in ("下午", "傍晚", "晚上", "夜里")
    if late and 1 <= h < 12 and not (m[1] == "夜里" and h < 6):
        h += 12
    mins = int(m[3]) if m[3] else 30 if m[4] == "半" else int(m[4].rstrip("分")) if m[4] else 0
    return f"{h:02}:{mins:02}" if h <= 24 and mins < 60 and h * 60 + mins <= 1440 else None


def counted(text):
    """“灯油 x3”“灯油 3 罐”“灯油” -> (名字, 几件)。"""
    m = re.fullmatch(r"(.+?)\s*(?:[xX×*＊]\s*(\d+)|\s(\d+)\s*[^\d\s]{0,2})", text)
    return (m[1].strip(), int(m[2] or m[3])) if m else (text, 1)


# ---------------------------------------------------------------- 合

class Build:
    def __init__(self, parts, errors):
        self.errors, self.filled, self.warned = errors, [], []
        self.by = {k: [p for p in parts if p.kind == k] for k in KEYS}
        self.ids, self.labels = {}, {"player": "你"}
        self.cfg, self.entries, self.actors, self.openings = {}, [], [], []
        for kind in ONLY_ONE:
            for p in self.by[kind][1:]:
                errors.add(p.line, f"“{kind}”写了两段，第一段在第 {self.by[kind][0].line} 行", "并成一段")

    def fill(self, text):
        if text not in self.filled:
            self.filled.append(text)

    def warn(self, line, text):
        """合得成，但玩起来多半不是作者要的。"""
        self.warned.append((line, text))

    def name_all(self):
        for kind, short in (("地点", "place"), ("人物", "npc"), ("线索", "fact"), ("事件", "event"), ("状态", "state"), ("开场", "open"), ("结局", "ending"), ("设定", "lore")):
            seen = {}
            for p in self.by[kind]:
                if p.name in seen:
                    self.errors.add(p.line, f"“{kind} {p.name}”写了两段，另一段在第 {seen[p.name]} 行", "换一个名字，或者并成一段")
                    continue
                seen[p.name] = p.line
                p.id = mint(short, p.keys.get("原名") or p.name)
                self.ids[kind, p.name] = p.id
                if kind in ("地点", "人物"):
                    self.labels[p.id] = p.name

    def find(self, kind, name, line):
        """名字 -> 编号。没有就报错，说出最像的。"""
        got = self.ids.get((kind, name))
        if got is None:
            known = [n for k, n in self.ids if k == kind]
            self.errors.add(line, f"没有叫“{name}”的{kind}",
                            near(name, known) + (f"现有的{kind}：{'、'.join(known) or '一个都没有'}。") + f"要新的，就另写一段“== {kind} {name}”")
        return got

    def thing(self, name):
        one = mint("item", name)
        self.labels[one] = name
        return one

    def money(self, text, line):
        m = re.fullmatch(r"(\d+)\s*(\D*)", text.strip())
        if not m:
            self.errors.add(line, f"看不懂这笔钱：{text}", f"写数字，例如“60{self.coin}”")
            return None
        if m[2].strip() not in ("", self.coin):
            self.errors.add(line, f"钱的名字对不上：这里写“{m[2].strip()}”，这本的钱叫“{self.coin}”",
                            f"改成“{m[1]}{self.coin}”，或者在“剧本”段写“钱叫什么: {m[2].strip()}”")
        return int(m[1])

    def table(self, key, row):
        self.cfg.setdefault(key, []).append(row)

    # ---- 各段

    def script(self):
        p = self.by["剧本"][0] if self.by["剧本"] else None
        if p is None or not p.name:
            self.errors.add(p.line if p else 1, "没有写剧本的名字", "在最上面写“== 剧本 你的剧本名”")
            p = p or Part("剧本", "没名字", 1)
        written = [m[1] for q in self.by["主角"] + self.by["人物"] + self.by["开场"] if (m := re.search(r"\d+\s*(\D+)$", q.keys.get("钱", "")))]
        self.coin = p.keys.get("钱叫什么") or (written[0].strip() if written else "元")
        self.coin_id = mint("coin", self.coin)
        self.walk = ticks_of(p.keys.get("一段路多久", "15分钟"))
        if self.walk is None:
            self.errors.add(p.at["一段路多久"], f"看不懂“{p.keys['一段路多久']}”", "写成“10分钟”“1小时”“半天”")
            self.walk = 1
        about = p.keys.get("简介") or p.body().split("\n")[0]
        if not about:
            about = f"《{p.name}》"
            self.fill("简介没写，先用剧本名。书架上显示的就是它，最好自己写一两句")
        return {"id": p.keys.get("编号") or "easy-" + mint("w", p.name)[2:], "name": p.name, "version": p.keys.get("版本", "1.0.0"),
                "creator": p.keys.get("作者", "佚名"), "description": about, "tags": [], "compatibility_version": "1.0.0"}

    def lore(self, eid, text, words, restricted=False):
        entry = {"id": eid, "scope": "world_restricted" if restricted else "world_public", "content": text}
        if words is None:
            entry["activation"] = {"kind": "always"}
        else:
            entry["activation"] = {"kind": "world_info", "rule": {"primary": list(dict.fromkeys(words)), "sticky": 2}}
            if len(text) > 140:  # 预算紧时只进第一句
                first = re.split(r"(?<=[。！？!?])", text.replace("\n", ""))[0]
                entry["activation"]["rule"]["short"] = first if len(first) <= 80 else first[:78] + "……"
        self.entries.append(entry)

    def world(self):
        text = self.by["世界"][0].body() if self.by["世界"] else ""
        if not text:
            self.errors.add(self.by["世界"][0].line if self.by["世界"] else 1, "没有写世界", "写一段“== 世界”，下面用两三句话说清这是什么地方、有什么规矩")
            return
        blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
        keep = []
        for b in blocks:
            if keep and len("\n".join(keep + [b])) > 400:
                break
            keep.append(b)
        self.lore("world", "\n".join(keep), None)
        if len("\n".join(keep)) > 440:
            self.fill("“世界”的第一段超过 440 字，每回合都会带上，会占地方。把细节挪到“== 设定 名字”里")
        for n, b in enumerate(blocks[len(keep):], 1):
            words = [w for w in self.names() if w in b][:8]
            self.lore(f"world_{n}", b, words or None)
            self.fill(f"“世界”太长，第 {len(keep) + n} 段改成提到「{'、'.join(words)}」才进" if words else
                      f"“世界”的第 {len(keep) + n} 段没有提到任何地点或人物，只好每回合都带上。最好改写成一段“== 设定 名字”")

    def names(self):
        return [n for (k, n) in self.ids if k in ("地点", "人物", "设定") and len(n) > 1]

    def places(self):
        spots = [p for p in self.by["地点"] if hasattr(p, "id")]
        if not spots:
            self.errors.add(1, "一个地点都没有", "至少写一段“== 地点 名字”，下面写这里什么样")
            return
        self.cfg["places"] = [p.id for p in spots]
        roads = {}
        for p in spots:
            for key in ("通往", "单向通往"):
                for one in split(p.keys.get(key)):
                    m = re.fullmatch(r"(.+?)\s*[（(](.+?)[)）]", one)
                    name, long = (m[1], ticks_of(m[2])) if m else (one, self.walk)
                    if long is None:
                        self.errors.add(p.at[key], f"看不懂路程“{m[2]}”", f"写成“{name}（30分钟）”")
                        long = 1
                    elif m and (short := re.match(r"(\d+)\s*分", m[2])) and int(short[1]) % TICK:
                        self.warn(p.at[key], f"时间按 15 分钟一格算，“{one}”当成 {long * TICK} 分钟")
                    to = self.find("地点", name, p.at[key])
                    if to and to != p.id:
                        roads[p.id, to] = long
                        if key == "通往":
                            roads.setdefault((to, p.id), long)
            if p.body():
                self.lore(p.id, f"【{p.name}】{p.body()}", [p.name] + split(p.keys.get("又叫")))
            else:
                self.fill(f"地点“{p.name}”没有描写，主持人只能现编。写一两句更好")
            for one in split(p.keys.get("地上有")):
                item, n = counted(one)
                self.table("place_inventories", [p.id, self.thing(item), n])
            if "主人" in p.keys:
                who = self.find("人物", p.keys["主人"], p.at["主人"]) if p.keys["主人"] not in ("主角", "你") else "player"
                self.table("proprietors", [p.id, who])
            if p.keys.get("能休息", "").startswith(("是", "能", "可")):
                self.table("place_actions", {"place": p.id, "action": "rest"})
        # 没接上的一片，接到第一个地点所在的那一片。
        hub, near_ = spots[0], {}
        for a, b in roads:
            near_.setdefault(a, set()).add(b)
            near_.setdefault(b, set()).add(a)

        def reach(start):
            seen, todo = {start}, [start]
            while todo:
                for q in near_.get(todo.pop(), ()):
                    if q not in seen:
                        seen.add(q)
                        todo.append(q)
            return seen
        for p in spots[1:]:
            if p.id not in reach(hub.id):
                roads[hub.id, p.id] = roads[p.id, hub.id] = self.walk
                near_.setdefault(hub.id, set()).add(p.id)
                near_.setdefault(p.id, set()).add(hub.id)
                self.fill(f"“{p.name}”没有路，接到了“{hub.name}”。不对就在它下面写“通往: 地点名”")
        self.cfg["edges"] = [list(r) for r in roads]
        self.cfg["travel_durations"] = [[*r, n] for r, n in roads.items()]
        self.fill("路都补成来回两条，每条带路程")

    def belongings(self, who, p, table="inventories", purse="balances"):
        rows = [[who, self.thing(item), n] for item, n in map(counted, split(p.keys.get("带着")))]
        cash = self.money(p.keys["钱"], p.at["钱"]) if "钱" in p.keys else None
        return rows, [[who, self.coin_id, cash]] if cash is not None else []

    def know(self, who, fact):
        if [who, fact] not in self.cfg.get("knowledge", []):
            self.table("knowledge", [who, fact])

    def knows(self, who, p):
        return [[who, f] for name in split(p.keys.get("知道")) if (f := self.find("线索", name, p.at["知道"]))]

    def card(self, p, who, fields):
        out = {}
        for key, name in fields.items():
            if p.keys.get(name):
                out[key] = p.keys[name]
        return out

    def hero(self):
        p = self.by["主角"][0] if self.by["主角"] else Part("主角", "", 1)
        if not self.by["主角"]:
            self.fill("没有写主角，先写成“一个刚到这里的人”")
        rec = self.card(p, "player", {"identity": "身份", "situation": "处境", "goals": "目标"})
        rec.setdefault("identity", p.body().split("\n")[0] or "一个刚到这里的人。")
        if p.body() and p.body() != rec["identity"]:
            rec.setdefault("situation", p.body())
        self.hero_name = p.name or "你"
        if p.name:
            self.labels["player"] = p.name
        self.hero_card = {"id": "player", "display_name": self.hero_name, "starting_location": "", "records": rec}
        items, cash = self.belongings("player", p)
        for row in items:
            self.table("inventories", row)
        for row in cash:
            self.table("balances", row)
        for row in self.knows("player", p):
            self.know(*row)

    def people(self):
        spots = self.by["地点"]
        if not self.by["人物"]:
            self.fill("一个人物都没有。至少写一个，世界才会动")
        for p in self.by["人物"]:
            if not hasattr(p, "id"):
                continue
            if "在" in p.keys:
                at = self.find("地点", p.keys["在"], p.at["在"])
            else:
                at = spots[0].id if spots else None
                self.fill(f"“{p.name}”没写在哪，先放在“{spots[0].name if spots else '？'}”")
            rec = self.card(p, p.id, {"identity": "身份", "speaking_style": "说话", "goals": "想要", "temperament": "性格"})
            if "identity" not in rec:
                first = re.split(r"(?<=[。！？!?\n])", p.body())[0].strip()
                if not first:
                    self.errors.add(p.line, f"不知道“{p.name}”是谁", "在下面加一行“身份: 杂货铺老板，什么都打听”")
                rec["identity"] = first
            self.actors.append({"id": p.id, "display_name": p.name, "starting_location": at or "", "records": rec})
            self.table("actors", [p.id, at])
            if p.body():
                self.lore(p.id, f"【{p.name}】{p.body()}", [p.name] + split(p.keys.get("又叫")), restricted=True)
            items, cash = self.belongings(p.id, p)
            stock = {row[1]: row for row in items}
            for one in split(p.keys.get("卖")):
                m = re.fullmatch(r"(.+?)\s*(\d+)\s*([^\d\sxX×*]*)\s*(?:[xX×*]\s*(\d+))?", one)
                if not m:
                    self.errors.add(p.at["卖"], f"看不懂“{one}”", f"写成“灯油 5{self.coin}”，要限量就写“灯油 5{self.coin} x10”")
                    continue
                price, item = self.money(m[2] + m[3], p.at["卖"]), self.thing(m[1])
                if m[4] or item not in stock:
                    stock[item] = [p.id, item, int(m[4] or 10)]
                    if not m[4]:
                        self.fill(f"“{p.name}”卖的“{m[1]}”没写有几件，给了 10 件")
                self.table("offers", {"offer_id": f"offer_{p.id[4:]}_{item[5:]}", "issuer_id": p.id, "counterparty_id": "player",
                                      "payer_id": "player", "payee_id": p.id, "amount": price, "currency": self.coin_id,
                                      "item": {"item_id": item, "from_actor_id": p.id, "to_actor_id": "player", "quantity": 1},
                                      "terms": {"max_sales": min(max(stock[item][2], 1), 999)}})  # 不写 terms，引擎只让成交一次
            for row in stock.values():
                self.table("inventories", row)
            for row in cash:
                self.table("balances", row)
            for row in self.knows(p.id, p):
                self.know(*row)
            self.feelings(p)
            self.day(p)
            if "秘密" in p.keys:
                self.table("secrets", {"id": "secret_" + p.id[4:], "label": f"{p.name}瞒着的事", "content": p.keys["秘密"],
                                       "holders": [{"actor_id": p.id, "public_face": p.keys.get("人前", "提到这件事就岔开话。")}]})

    def feelings(self, p):
        feel = {}
        for one in split(p.keys.get("对主角")):
            m = re.fullmatch(r"(\D+?)\s*([+-]?\d+)", one)
            if one in FEEL_WORDS:
                feel.update(FEEL_WORDS[one])
            elif m and m[1] in FEEL and -100 <= int(m[2]) <= 100:
                feel[FEEL[m[1]]] = int(m[2])
            else:
                self.errors.add(p.at["对主角"], f"看不懂“{one}”", f"写一个词（{'、'.join(FEEL_WORDS)}），或者“信任 20、好感 10”，数是 -100 到 100")
        if feel:
            self.table("relationships", {"a": p.id, "b": "player", **feel})
            back = {k: v for k, v in feel.items() if k in ("trust", "affection")}
            self.table("relationships", {"a": "player", "b": p.id, **back})
            self.fill("人物对主角的感情，主角那边也补了一份")

    def day(self, p):
        windows = []
        for one in split(p.keys.get("日程")):
            m = re.fullmatch(r"(\S+?)\s*(?:[-~～—到至]+)\s*(\S+)\s+(\S+)(?:\s+(.+))?", one)
            a, b = (clock_of(m[1]), clock_of(m[2])) if m else (None, None)
            if not (a and b) or a == b:
                self.errors.add(p.at["日程"], f"看不懂“{one}”", "写成“8:00-18:00 杂货铺 看店”，几段用顿号隔开")
                continue
            at = self.find("地点", m[3], p.at["日程"])
            start, end = (int(x[:2]) * 4 + int(x[3:]) // 15 for x in (a, b))
            for from_, to in ((start, end),) if start < end else ((start, 96), (0, end)):  # 过了半夜的拆成两段
                if from_ < to:
                    windows.append({"start": from_, "end": to, "activity": m[4] or "忙自己的事", "place": at, "priority": 1})
        if windows:
            self.table("schedules", {"actor": p.id, "ticks_per_day": 96, "windows": windows, "fallback": "歇着"})
            self.cfg["autonomy"] = {"enable_routine": True, "enable_help": True, "enable_steal": False, "currency": self.coin_id}

    def facts(self):
        for p in self.by["线索"]:
            if not p.body():
                self.errors.add(p.line, f"线索“{p.name}”没有内容", "在下面写一句话：主角知道了什么")
            if hasattr(p, "id"):
                self.table("facts", [p.id, p.body()])
                for name in split(p.keys.get("谁知道")):
                    who = "player" if name in ("主角", "你") else self.find("人物", name, p.at["谁知道"])
                    if who:
                        self.know(who, p.id)

    def states(self):
        mine = [p for p in self.by["状态"] if hasattr(p, "id")]
        if not mine:
            p = Part("状态", "体力", 0)
            p.id = self.ids["状态", "体力"] = mint("state", "体力")
            p.keys = {"开始": "80", "涨": "睡足一夜 +40、吃一顿热饭 +15", "跌": "熬一整夜 -30、做半天重活 -20"}
            mine = [p]
            self.fill("没有写状态，补了一个“体力”。这本最要紧的数（名声、欠账、离截止几天）最好自己写一个")
        rows, self.panel, self.of, self.drifts = [], [], {}, []
        for p in mine:
            whose = p.keys.get("谁的", "主角")
            if whose in ("主角", "你", self.hero_name):
                who, scope, read = "player", "actor", "player"
            elif whose in ("世界", "大家", "这里"):
                who, scope, read = None, "world", "world"
            else:
                who = read = self.find("人物", whose, p.at["谁的"])
                scope = "actor"
            values = split(p.keys.get("选项"))
            row = {"id": p.id, "namespace": "world", "scope_kind": scope, "visibility": "public",
                   "display": {"label": p.name, "mode": {"mode": "exact"}}}
            if values:
                start = p.keys.get("开始", values[0])
                if start not in values:
                    self.errors.add(p.at["开始"], f"“{start}”不在选项里", f"改成其中一个：{'、'.join(values)}")
                row["value_type"] = {"kind": "enum", "variants": values}
                first = {"type": "enum", "value": start}
            else:
                m = re.fullmatch(r"(-?\d+)\s*[-~～—到至]+\s*(-?\d+)", p.keys.get("范围", "0-100"))
                low, high = (int(m[1]), int(m[2])) if m else (0, 100)
                begin = p.keys.get("开始", str(low))
                if not m or low >= high:
                    self.errors.add(p.at["范围"], f"看不懂范围“{p.keys['范围']}”", "写成“0-100”")
                    begin = str(low)
                elif not re.fullmatch(r"-?\d+", begin) or not low <= int(begin) <= high:
                    self.errors.add(p.at["开始"], f"开始的数“{begin}”不在 {low} 到 {high} 之间", "改成范围里的一个整数；要写文字，就用“选项: 平静、起疑、戒备”")
                    begin = str(low)
                first = {"type": "integer", "value": int(begin)}
                row["value_type"] = {"kind": "integer", "min": low, "max": high}
                row["min"], row["max"] = ({"type": "integer", "value": v} for v in (low, high))
                if "单位" in p.keys:
                    row["display"]["unit"] = p.keys["单位"]
            row["default_value"] = first
            when = {k: p.keys[zh] for k, zh in (("up", "涨"), ("down", "跌")) if zh in p.keys}
            when = p.keys.get("什么时候变") or when or p.body() or (f"每过一天 {p.keys['每天']}，自己会变" if "每天" in p.keys else "")
            if not when:
                self.errors.add(p.line, f"“{p.name}”没写什么事让它变，整局都不会动",
                                "加一行“什么时候变: ……”" if values else "加一行“涨: 帮了人 +5”，或者“跌: 失约一次 -10”，写具体的事，带上数")
            if "每天" in p.keys:
                m = re.fullmatch(r"([+\-－])\s*(\d+)", p.keys["每天"])
                if not m or values:
                    self.errors.add(p.at["每天"], f"看不懂“每天: {p.keys['每天']}”", "数字状态才能写，写成“每天: -1”")
                else:
                    self.drifts.append({"state_id": p.id, "by": int(m[2]) * (1 if m[1] == "+" else -1)})
            row["changes_when"] = when
            rows.append(row)
            self.of[p.name] = (p.id, who, scope, values)
            self.table("generic_state_init", {"scope": {"scope": "world"} if who is None else {"scope": "actor", "actor_id": who},
                                              "state_id": p.id, "value": first})
            self.panel.append({"state": p.id, "of": read} | ({"label": f"{whose}·{p.name}"[:16]} if read not in ("player", "world") else {}))
        self.cfg["state_schema"] = {"schema_version": 1, "states": rows, **({"drifts": self.drifts} if self.drifts else {})}

    def observatory(self):
        mine = [r for r in self.panel if r["of"] == "player"]
        rest = [r for r in self.panel if r["of"] != "player"]
        first = [{"type": "protagonist", "show": mine[:6]}]
        if mine[6:]:
            first.append({"type": "readings", "title": "主角", "style": "bars", "items": mine[6:30]})
        if rest:
            first.append({"type": "readings", "title": "眼下的局势", "style": "bars", "items": rest[:24]})
        first += [{"type": "clock"}, {"type": "place"}, {"type": "holdings", "title": "随身的东西"}]
        self.cfg["observatory"] = {"pages": [
            {"id": "now", "title": "眼下", "blocks": first},
            {"id": "people", "title": "人和事", "blocks": [{"type": "present"}, {"type": "relations", "title": "认识的人", "with": "known"},
                                                          {"type": "clues", "title": "知道的事"}, {"type": "threads"}]}]}
        self.fill("状态面板：两页，“眼下”和“人和事”")

    # ---- 事件

    def events(self):
        out, self.gives = [], []
        for p in self.by["事件"]:
            if not hasattr(p, "id"):
                continue
            place = self.find("地点", p.keys["在"], p.at["在"]) if "在" in p.keys else None
            who = [w for name in split(p.keys.get("和谁")) if (w := self.find("人物", name, p.at["和谁"]))]
            if not {"在", "和谁"} & set(p.keys):
                self.errors.add(p.line, f"事件“{p.name}”没写什么时候出现", "加一行“在: 地点名”，或者“和谁: 人物名”")
            when = self.when(p, place, who)
            if "几点" in p.keys:
                ends = [clock_of(x) for x in re.split(r"\s*[-~～—到至]+\s*", p.keys["几点"])]
                if len(ends) != 2 or not all(ends):
                    self.errors.add(p.at["几点"], f"看不懂“{p.keys['几点']}”", "写成“18:00-24:00”")
                else:
                    when.append({"cond": "time_of_day", "from": ends[0], "to": ends[1]})
            again = ticks_of(p.keys["可再来"].replace("每", "").replace("隔", "")) if "可再来" in p.keys else 0
            if again is None:
                self.errors.add(p.at["可再来"], f"看不懂“{p.keys['可再来']}”", "写成“1天”“3天”，意思是隔多久能再遇到")
            row = {"id": p.id, "title": p.name, "summary": p.body(), "player_facing": True, "once": not again, "preconditions": when,
                   "choices": [], "reveals": []}
            if again:
                row["cooldown_ticks"] = again
            if place:
                row["location"] = {"fixed": place}
            if not p.body():
                self.errors.add(p.line, f"事件“{p.name}”没有写发生了什么", "在选项上面写一两句")
            if not p.options:
                self.errors.add(p.line, f"事件“{p.name}”没有选项", "加一行，例如“- 走近看看 => 知道 某条线索”")
            told = []
            for n, (line, text) in enumerate(p.options, 1):
                row["choices"].append(self.option(n, line, text, who, told))
            lost = [c for c in row["choices"] if told and not any(k in h for h in c["hooks"] for k in ("tell", "learn_fact"))]
            if lost and not again:
                self.warn(p.line, f"事件“{p.name}”选过一次就没了。选了“{lost[0]['label']}”，就再也拿不到这里的线索。要能回头，加一行“可再来: 1小时”和“还不知道: 线索名”")
            row["reveals"] = [{"fact": f, "title": p.name, "secret": False} for f in dict.fromkeys(told)]
            out.append(row)
        held = {(r[0], r[1]): r[2] for r in self.cfg.get("inventories", [])}
        for line, name, one, item, n in self.gives:
            if held.get((self.ids["人物", name], one), 0) < n:
                self.errors.add(line, f"“{name}”身上没有够数的“{item}”，给不出来", f"在“人物 {name}”里写“带着: {item} x{n}”")
        if out:
            self.cfg["storylets"] = {"id": "events", "storylets": out, "autonomous_rules": []}

    def when(self, p, place, who=()):
        """事件和结局的条件。"""
        when = [{"cond": "player_at", "place": {"fixed": place}}] if place else []
        when += [{"cond": "co_located", "a": "player", "b": {"fixed": w}} for w in who]
        for key, cond in (("要先知道", "fact_known"), ("还不知道", "fact_unknown")):
            when += [{"cond": cond, "actor": "player", "fact": f} for name in split(p.keys.get(key)) if (f := self.find("线索", name, p.at[key]))]
        for item, n in map(counted, split(p.keys.get("要带着"))):
            when.append({"cond": "item_held_by", "item": self.thing(item), "holder": "player"})
            if n > 1:
                self.warn(p.at["要带着"], f"这里只能查身上有没有“{item}”，查不了够不够 {n} 件")
        return when

    def endings(self):
        out = []
        for p in self.by["结局"]:
            place = self.find("地点", p.keys["在"], p.at["在"]) if "在" in p.keys else None
            when = self.when(p, place)
            if not when:
                self.errors.add(p.line, f"结局“{p.name}”没写什么时候到", "加一行“要先知道: 线索名”，或者“在: 地点名”“要带着: 东西”，几样都写就要都满足")
            if not p.body():
                self.errors.add(p.line, f"结局“{p.name}”没写到了以后写什么", "在下面写一两句，说清这一段该写什么场面。到了以后世界照常继续")
            if hasattr(p, "id"):
                out.append({"id": p.id, "title": p.name, "when": when, "note": p.body()})
        if out:
            self.cfg["story_outcomes"] = {"endings": out}

    def option(self, n, line, text, who, told):
        label, _, results = (x.strip() for x in re.sub(r"\s*(=>|->|→|＝>|——>)\s*", "\0", text, count=1).partition("\0"))
        hooks, needs = [], []
        for one in split(results):
            self.result(one, line, who, hooks, needs, told)
        if not hooks:
            hooks.append({"advance_time": {"actor": "player", "ticks": 1}})
            if not results:
                self.fill("没写结果的选项，补成“过一刻钟”")
        return {"id": f"c{n}", "label": label, "actor": "player", "kind": "explicit", "requires": needs, "hooks": hooks, "resolves": True}

    def result(self, one, line, who, hooks, needs, told):
        """选项的一个结果。"""
        def person(name):
            return {"fixed": w} if (w := self.find("人物", name, line)) else None
        if m := re.fullmatch(r"(?:知道|得知)\s*(.+)", one):
            if f := self.find("线索", m[1], line):
                told.append(f)
                hooks.append({"tell": {"speaker": {"fixed": who[0]}, "audience": "player", "fact": f}} if who and [who[0], f] in self.cfg.get("knowledge", [])
                             else {"learn_fact": {"who": "player", "fact": f}})
        elif m := re.fullmatch(r"(?:去|到)\s*(.+)", one):
            if at := self.find("地点", m[1], line):
                hooks.append({"move": {"actor": "player", "to": {"fixed": at}}})
        elif (m := re.fullmatch(r"过\s*(.+)", one)) and ticks_of(m[1]):
            hooks.append({"advance_time": {"actor": "player", "ticks": ticks_of(m[1])}})
        elif m := re.fullmatch(r"得到\s*(.+)", one):
            item, n = counted(m[1])
            hooks.append({"grant_item": {"to": "player", "item": self.thing(item), "quantity": n}})
        elif (m := re.fullmatch(r"(\S+?)\s*给\s*(?:我|你|主角)?\s*(.+)", one)) and ("人物", m[1]) in self.ids:
            item, n = counted(m[2])
            giver = {"fixed": self.ids["人物", m[1]]}
            needs.append({"cond": "item_held_by", "item": self.thing(item), "holder": giver})
            hooks.append({"give_item": {"from": giver, "to": "player", "item": self.thing(item), "quantity": n}})
            self.gives.append((line, m[1], self.thing(item), item, n))
        elif m := re.fullmatch(r"(\S+)\s*变成\s*(\S+)", one):
            a, b = self.thing(m[1]), self.thing(m[2])
            needs.append({"cond": "item_held_by", "item": a, "holder": "player"})
            hooks.append({"transform_item": {"actor": "player", "from_item": a, "into_item": b}})
        elif m := re.fullmatch(r"(?:失去|用掉|扔掉|消耗)\s*(.+)", one):
            item = counted(m[1])[0]
            self.errors.add(line, f"东西不能凭空没有：{one}", f"写它变成了什么，例如“{item} 变成 空{item}”；或者“交给 某人 {item} x1”")
        elif re.fullmatch(r"(?:花|付|给|收|得到|赚)\s*\d+\s*\D*", one):
            self.errors.add(line, f"事件的结果里不能动钱：{one}", "要收钱卖东西，写在那个人的“卖”里；别的钱的事写进正文，由主持人在玩的时候结算")
        elif m := re.fullmatch(r"(?:交给|给)\s*(\S+)\s+(.+)", one):
            item, n = counted(m[2])
            if to := person(m[1]):
                needs.append({"cond": "item_held_by", "item": self.thing(item), "holder": "player"})
                hooks.append({"give_item": {"from": "player", "to": to, "item": self.thing(item), "quantity": n}})
        elif m := re.fullmatch(r"(.+?)\s*([+\-－=＝])\s*(\S+)", one):
            self.change(one, *m.groups(), line, hooks)
        else:
            self.errors.add(line, f"看不懂结果“{one}”", "能写的有：知道 线索名、得到 灯油 x1、某人给 灯油 x1、交给 某人 灯油 x1、灯油 变成 空油罐、去 地点名、过 30分钟、体力 -10、某人信任 +5。几样用顿号隔开")

    def change(self, one, name, sign, value, line, hooks):
        op = {"+": "add", "-": "sub", "－": "sub"}.get(sign, "set")
        if name in self.of:
            state, who, scope, values = self.of[name]
            whole = re.fullmatch(r"\d+", value)
            if (values and value not in values) or (not values and not whole):
                self.errors.add(line, f"“{name}”改成“{value}”不行", f"写“{name} = {'、'.join(values)}”里的一个" if values else f"写成“{name} +5”或“{name} -5”")
                return
            hooks.append({"change_state": {"of": "world" if scope == "world" else {"actor": "player" if who == "player" else {"fixed": who}},
                                           "state": state, "op": op, "value": value if values else int(value)}})
            return
        for word in FEEL:
            if name.endswith(word) and word != "戒心" and re.fullmatch(r"\d+", value) and op != "set":
                person = name[: -len(word)].strip().rstrip("的")
                if w := self.find("人物", person, line):
                    hooks.append({"change_feeling": {"from": {"fixed": w}, "to": "player", "dimension": FEEL[word], "by": int(value) * (1 if op == "add" else -1)}})
                return
        self.errors.add(line, f"没有叫“{name}”的状态，不知道“{one}”改什么",
                        near(name, self.of) + f"现有的状态：{'、'.join(self.of)}。要新的，就另写一段“== 状态 {name}”；改感情写“某人信任 +5”（信任、好感、畏惧、怨恨）")

    # ---- 开场

    def begin(self):
        opens = [p for p in self.by["开场"] if hasattr(p, "id")]
        spots = self.by["地点"]
        if not opens and spots:
            p = Part("开场", "开始", 1)
            p.id, p.text = mint("open", "开始"), [f"你到了{spots[0].name}。{spots[0].body()}"]
            p.keys["在"] = spots[0].name
            p.at["在"] = 1
            opens = [p]
            self.fill("没有写开场，先用第一个地点的描写凑了一段。开场白是玩家看到的第一段字，一定要自己写")
        for n, p in enumerate(opens):
            if "在" in p.keys:
                at = self.find("地点", p.keys["在"], p.at["在"])
            else:
                at = spots[0].id if spots else ""
                self.fill(f"开场“{p.name}”没写在哪，先放在“{spots[0].name if spots else '？'}”")
            clock = clock_of(p.keys.get("几点", "8:00"))
            clock = "00:00" if clock == "24:00" else clock
            if clock is None:
                self.errors.add(p.at["几点"], f"看不懂“{p.keys['几点']}”", "写成“18:00”，或者“晚上9点”")
            elif "几点" not in p.keys:
                self.fill(f"开场“{p.name}”没写几点，用早上 8 点")
            if not p.body():
                self.errors.add(p.line, f"开场“{p.name}”没有写开场白", "在下面写一段：什么时候、在哪、眼前有什么人、出了什么事。最后留一件马上能做的事")
            patch = {"actors": [["player", at]], "clock_start": clock}
            for one in split(p.keys.get("人在")):
                who = next((name for k, name in self.ids if k == "人物" and one.startswith(name)), None)
                if who is None:
                    self.errors.add(p.at["人在"], f"看不懂“{one}”", "写成“人物名 地点名”，几个人用顿号隔开")
                elif spot := self.find("地点", re.sub(r"^[\s在]+", "", one[len(who):]), p.at["人在"]):
                    patch["actors"].append([self.ids["人物", who], spot])
            items, cash = self.belongings("player", p)
            for key, rows in (("inventories", items), ("balances", cash), ("knowledge", self.knows("player", p))):
                if rows:
                    patch[key] = rows
            for one in split(p.keys.get("状态")):
                m = re.fullmatch(r"(.+?)\s*[=＝ ]\s*(\S+)", one)
                state, holder, scope, values = self.of.get(m[1], (None,) * 4) if m else (None,) * 4
                if not state or (m[2] not in values if values else not re.fullmatch(r"-?\d+", m[2])):
                    self.errors.add(p.at["状态"], f"看不懂“{one}”", f"写成“状态名 数”，或者“状态名 选项”。现有的状态：{'、'.join(self.of)}")
                    continue
                patch.setdefault("generic_state_init", []).append({
                    "scope": {"scope": "world"} if scope == "world" else {"scope": "actor", "actor_id": holder}, "state_id": state,
                    "value": {"type": "enum", "value": m[2]} if values else {"type": "integer", "value": int(m[2])}})
            about = p.keys.get("简介") or re.split(r"(?<=[。！？!?\n])", p.body())[0].strip()[:60]
            self.openings.append({"id": p.id, "name": p.name, "summary": about, "default": n == 0,
                                  "starting_config_patch": {**patch, "opening_greeting": p.body()}})
            if n == 0:
                self.hero_card["starting_location"] = at
                self.hero_card["records"]["greeting"] = p.body()
                self.cfg["clock_start"] = clock
                self.cfg.setdefault("actors", []).insert(0, ["player", at])

    def run(self):
        self.name_all()
        manifest = self.script()
        self.labels[self.coin_id] = self.coin
        self.places()
        self.facts()
        self.hero()
        self.people()
        self.states()
        self.events()
        self.endings()
        self.begin()
        self.world()
        for p in self.by["设定"]:
            if hasattr(p, "id"):
                if not p.body():
                    self.errors.add(p.line, f"设定“{p.name}”没有内容", "在下面写两三句")
                hidden = "只给旁白看" in p.keys and not p.keys["只给旁白看"].startswith(("否", "不"))
                self.lore(p.id, f"【{p.name}】{p.body()}", [p.name] + split(p.keys.get("又叫")), hidden)
                if hidden and "又叫" not in p.keys:
                    self.warn(p.line, f"“{p.name}”只有说到这几个字才拿出来，玩家多半不会这么说。加一行“又叫: ”，写玩家会提到的人名、地名")
        self.observatory()
        cfg = {"labels": self.labels, "currency_ids": [self.coin_id], **self.cfg}
        caps = BASIC + (["storylet"] if "storylets" in cfg else [])
        self.fill(f"能力声明 {len(caps)} 项，全部编号和显示名")
        book = {"id": "book", "name": manifest["name"], "entries": self.entries}
        return {"format": "spworld", "format_version": 1,
                "package": {"manifest": manifest, "locations": cfg.get("places", []), "required_capabilities": caps,
                            "actor_refs": [a["id"] for a in self.actors], "knowledge_refs": ["book"], "starting_config": cfg},
                "actors": [self.hero_card] + self.actors, "knowledge_sources": [book], "opening_presets": self.openings,
                "agent_skills": [], "generation_presets": [], "quick_actions": [], "text_rules": []}


def build(source):
    """返回（成品，错误，补了什么，要留意的）。"""
    errors = Errors()
    parts = read(source, errors)
    work = Build(parts, errors)
    doc = work.run()
    return doc, sorted(set(errors)), work.filled, work.warned


# ---------------------------------------------------------------- 命令

def load(path):
    try:
        return open(path, encoding="utf-8-sig").read()
    except UnicodeDecodeError:
        sys.exit(f"{path} 不是 UTF-8 编码。用记事本打开，“另存为”时编码选 UTF-8。")
    except OSError:
        sys.exit(f"打不开 {path}。看看文件名和所在的文件夹对不对。")


def show(problems):
    """同一种错只说一遍怎么改，下面列出每一处。"""
    same = {}
    for where, what, how in problems:
        same.setdefault((what, how), []).append(where)
    for (what, how), places in same.items():
        if len(places) == 1:
            print(f"{places[0]}：{what}\n    怎么改：{how}")
        else:
            print(f"有 {len(places)} 处：{what}\n    怎么改：{how}\n    在哪：" + "；".join(places))


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) < 2 or argv[0] not in ("new", "build", "check"):
        print(__doc__)
        return 2
    do, path = argv[:2]
    if do == "new":
        if os.path.exists(path):
            print(f"{path} 已经有了，不覆盖。换一个名字。")
            return 2
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(load(os.path.join(os.path.dirname(os.path.abspath(__file__)), TEMPLATE)))
        print(f"写好了 {path}。用记事本打开，把里面的例子换成你的故事，再运行 build。")
        return 0
    if do == "check":
        try:
            doc = json.loads(load(path))
        except ValueError as e:
            print(f"第 {e.lineno} 行：不是完整的 JSON（{e.msg}）\n    怎么改：看这一行和上一行，多半是少了逗号、引号或括号")
            return 1
        problems = check_pack.check(doc)
        show(problems)
        print(f"{len(problems)} 处要改。" if problems else "没有查出问题。最后还要在网站里导入一次，走一步试试。")
        return 1 if problems else 0
    doc, errors, filled, warned = build(load(path))
    if errors:
        show([(f"第 {line} 行", what, how) for line, what, how in errors])
        print(f"{len(errors)} 处要改，没有写成品。")
        return 1
    left = check_pack.check(doc)
    if left:  # 工具自己合错了，不怪作者
        show(left)
        print("上面是工具合错的，不是你写错的。把源稿和这几行发给我们。")
        return 3
    out = argv[2] if len(argv) > 2 else re.sub(r"\.txt$", "", path) + ".spworld.json"
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    c = doc["package"]["starting_config"]
    print(f"合好了：{out}")
    print(f"{len(c['places'])} 个地点，{len(doc['actors']) - 1} 个人物，{len(doc['opening_presets'])} 个开场，"
          f"{len(c.get('storylets', {}).get('storylets', []))} 个事件。"
          f"世界、地点、人物、设定的描写做成了 {len(doc['knowledge_sources'][0]['entries'])} 张卡，说到才拿出来。")
    print("替你补的：")
    for line in filled:
        print("  -", line)
    if warned:
        print("合得成，但请你看一眼：")
        for line, text in warned:
            print(f"  - 第 {line} 行：{text}")
    print("下一步：在网站里导入这个文件。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
