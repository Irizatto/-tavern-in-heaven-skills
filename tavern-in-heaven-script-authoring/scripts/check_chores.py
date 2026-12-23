# -*- coding: utf-8 -*-
"""查手续：列出把“办手续”当奇遇的，和写着查验、盘问的世界书条目、人物卡、路。
python -X utf8 check_chores.py 剧本.spworld.json [更多剧本…] [--全] [--分] [--json 出.json]
奇遇分三档：
  主体  标题就是手续，或者简介和选项大半在办手续。→ 删掉，或整件换成有人、有冲突、有后果的事
  夹带  别的事里带着一两句手续。→ 把那一句改掉，或改成直接发生
  放行  有打斗、逃跑、救人、死伤这类真冲突，手续只是场景。→ 只看一眼，多半不用动（--全 才列）
--分：再把每件粗分成“真奇遇／只是事件／拿不准”。只是事件的，模型自己就能写，不必占一件奇遇。
它只看字，会误报，也会漏。动手前读一遍原文。"""
import json,sys,re,collections
FORM='登记|登册|编册|造册|入册|名册|花名册|报名|报到|签到|注册|备案|立案|存档|归档|建档|档案|履历|资格|资质|许可|准许证|执照|证件|证明|凭证|凭据|回执|收据|文书|公文|表格|申请|审核|审批|批准|批文|核验|核对|核实|复核|检定|查验|验证|验明|验收|领牌|腰牌|令牌|身份牌|铭牌|路引|通行证|通行令|出入证|工牌|学籍|户籍|印章|盖章|签字|签名|签收|手续|备忘|台账|编号|录入|填写|填表|盘点|清点|交接单|委托书|合同|契约书|意向书'
INVITE='邀约|邀请函|请柬|请帖|受邀|应邀|发出邀请|接受邀请|是否应邀|入会|入职|聘书|招募|应征'
ASK='盘问|盘查|查问|问你是谁|问你的来历|问来历|报上名来|报上来历|表明身份|出示|验身份|查身份|身份证|查证件|搜身|哪里人氏|从哪里来|有何贵干|所为何事|问明|问清来'
REAL='杀|刀|剑|血|火|炸|追|逃|救|死|伤|打|拳|枪|撞|塌|沉|哭|抢|偷|骗|绑|劫|毒|疯|吼|决斗|对战|开战|埋伏|背叛|失踪|不见了|怪|鬼|坠|淹|冻|崩'
F,I,A,R=[re.compile(x) for x in(FORM,INVITE,ASK,REAL)]
def hits(*t):
    s='\n'.join(x for x in t if x);return [m for r in(F,I,A) for m in r.findall(s)]
def judge(e):
    ti=e.get('title') or '';su=e.get('summary') or '';la=[c.get('label') or '' for c in e.get('choices') or []]
    ht,hs=hits(ti),hits(su);hl=[bool(hits(x)) for x in la];n=len(ht)*3+min(len(hs),3)+sum(hl)
    if not(ht or hs or any(hl)):return None
    real=len(R.findall(ti+su+''.join(la)))
    main=bool(ht) and real<4 or len(hs)>=2 and any(hl) and real<4 or la and sum(hl)*2>len(la) and hs and real<4
    return ('主体' if main else '放行' if real>=4 else '夹带',n,sorted(set(ht+hs+[m for x in la for m in hits(x)])))
def flat(L):
    for e in L or []:
        yield e
        if isinstance(e,dict) and 'storylets' in e:yield from flat(e['storylets'])
def check(p):
    d=json.load(open(p,encoding='utf-8-sig'));S=d['package']['starting_config'];out={'包':p.replace('\\','/').split('/')[-1],'奇遇':[],'世界书':[],'人物卡':[],'路和地点':[],'总则':[]}
    Q=[S.get('storylets') or {}]+[(o.get('starting_config_patch') or {}).get('storylets') or {} for o in d.get('opening_presets') or []];seen=set();tot=0
    for q in Q:
        for e in flat(q.get('storylets')):
            if not isinstance(e,dict) or not e.get('player_facing') or e.get('id') in seen:continue
            seen.add(e['id']);tot+=1;j=judge(e)
            if j:out['奇遇'].append([j[0],e['id'],e.get('title'),(e.get('summary') or '')[:90],[c.get('label') for c in e.get('choices') or []],j[2]])
    out['给玩家的奇遇']=tot
    def book(B,w):
        for x in B or []:
            for e in x.get('entries') or []:
                c=(e.get('content') or '')+'\n'+str(((e.get('activation') or {}).get('rule') or {}).get('short') or e.get('short') or '');a=A.findall(c);f=F.findall(c);v=re.findall('进出[^。]{0,12}(?:要|须|需|凭)[^。]{0,20}|(?:凭|持|带着|出示)[^。，]{0,6}(?:证|牌|引|令|函|帖|文书|凭证|印信)[^。，]{0,6}(?:进|入|出|通行|放行)[^。]{0,10}|没有[^。，]{1,8}(?:证|牌|引|令|函)[^。]{0,14}(?:不|别|拦)[^。]{0,8}',c);ac=e.get('activation') or {};al=ac.get('kind')=='always' or (ac.get('rule') or {}).get('constant')
                if a or v or len(f)>=4:out['总则' if al and (a or v) else '世界书'].append([w+e.get('id',''),'查问' if a else '凭证进出' if v else '手续多',(v or [])[:3]+sorted(set(a)),c[:120].replace('\n',' ')])
    book(d.get('knowledge_sources'),'');[book(o.get('knowledge_sources'),o['id']+'/') for o in d.get('opening_presets') or []]
    for x in d.get('actors') or []:
        c=' '.join(str(v) for v in (x.get('records') or {}).values());a=A.findall(c)
        if a and x.get('id')!='player':out['人物卡'].append([x['id'],sorted(set(a)),next((s for s in re.split('[。！？\n]',c) if A.search(s)),'')[:90]])
    L=S.get('labels') or {}
    for r in S.get('edge_requirements') or []:
        s=json.dumps(r,ensure_ascii=False);h=F.findall(s)+[L.get(m,'') for m in re.findall(r'"([\w.]+)"',s) if F.search(L.get(m,''))]
        if h:out['路和地点'].append([s[:200],sorted(set(h))])
    return out
DAILY=re.compile('日常|闲聊|闲谈|聊天|散步|休息|休整|睡|歇|吃饭|午饭|晚饭|早饭|早餐|宵夜|喝茶|喝酒|茶话|购物|买|卖|询价|补给|进货|打工|兼职|值班|巡逻|帮工|搬货|送货|跑腿|差事|天气|下雨|雨停|晴|雪后|传闻|听说|见闻|看报|晨报|新闻|近况|探望|练习|训练|自修|修炼|复习|做饭|料理|打扫|整理|维修|保养|种|浇水|钓鱼|逛|集市|摊')
def keys(o,w=False):
    """读到或写到的状态、线索、关系编号"""
    s=json.dumps(o,ensure_ascii=False);return set(re.findall(r'"(?:key|fact|state|fact_id|state_id|item|from_item|into_item)": "([^"]+)"',s))
def sort_all(d):
    """粗分：真奇遇 / 只是事件 / 拿不准。真奇遇：只来一次，而且有前因、有后续，或者当场有真冲突。只是事件：能反复来，做不做后面都一样，模型自己就写得出来。"""
    S=d['package']['starting_config'];E={};auto={r['def_id'] for r in (S.get('storylets') or {}).get('autonomous_rules') or []}
    for q in [S.get('storylets') or {}]+[(o.get('starting_config_patch') or {}).get('storylets') or {} for o in d.get('opening_presets') or []]:
        for e in flat(q.get('storylets')):
            if isinstance(e,dict) and e.get('id'):E.setdefault(e['id'],e)
    rd,wr=collections.defaultdict(set),collections.defaultdict(set)
    for i,e in E.items():
        for k in keys([e.get('preconditions'),[c.get('requires') for c in e.get('choices') or []]]):rd[k].add(i)
        for k in keys([[c.get('hooks') for c in e.get('choices') or []]]):wr[k].add(i)
    for k in keys([S.get('edge_requirements'),S.get('story_outcomes'),S.get('secrets')]):rd[k].add('*')
    lim=max(12,len(E)//25);com={k for k in wr if len(wr[k])>lim};out={'真奇遇':[],'只是事件':[],'拿不准':[]}
    for i,e in E.items():
        if not e.get('player_facing'):continue
        w=keys([[c.get('hooks') for c in e.get('choices') or []]])-com;r=keys(e.get('preconditions'))-com
        nxt=any(rd[k]-{i} for k in w);pre=any(wr[k]-{i} for k in r);txt=(e.get('title') or '')+(e.get('summary') or '')+''.join(c.get('label') or '' for c in e.get('choices') or [])
        real=len(R.findall(txt));day=bool(DAILY.search((e.get('title') or '')+(e.get('summary') or '')));one=bool(e.get('once'));p=judge(e);form=p and p[0]=='主体'
        n=(2 if nxt else 0)+(2 if e.get('thread') else 0)+(1 if pre else 0)+(1 if one else -2)+(1 if real>=2 else 0)+(1 if real>=5 else 0)-(1 if day else 0)-(2 if form else 0)-(1 if len(e.get('choices') or [])<2 else 0)
        if 'size:big' in (e.get('tags') or []):n+=1
        if 'size:small' in (e.get('tags') or []):n-=2
        out['真奇遇' if n>=3 else '只是事件' if n<=0 else '拿不准'].append((i,e.get('title') or '',(e.get('summary') or '')[:70],n))
    return out
if __name__=='__main__':
    ar=sys.argv[1:];full='--全' in ar;js=ar[ar.index('--json')+1] if '--json' in ar else None;R_=[]
    for p in [x for x in ar if x.endswith('.json') and x!=js]:
        r=check(p);R_.append(r);c=collections.Counter(x[0] for x in r['奇遇']);print(f"\n# {r['包']}　给玩家的奇遇 {r['给玩家的奇遇']}　主体 {c['主体']}　夹带 {c['夹带']}　放行 {c['放行']}　世界书查问 {len(r['世界书'])}　总则查问 {len(r['总则'])}　人物卡 {len(r['人物卡'])}　路 {len(r['路和地点'])}")
        for k in('主体','夹带')+(('放行',) if full else ()):
            for x in r['奇遇']:
                if x[0]==k:print(f"[{k}] {x[1]}《{x[2]}》{x[3]}　选项：{' / '.join(str(y) for y in x[4])}　字眼：{'、'.join(x[5][:6])}")
        if '--分' in ar:
            z=sort_all(json.load(open(p,encoding='utf-8-sig')));print('【粗分】',{k:len(v) for k,v in z.items()})
            for k,v in z.items():
                for x in sorted(v,key=lambda x:-x[3]):print(f'<{k}> {x[0]}《{x[1]}》{x[2]}')
        for k in('总则','世界书','人物卡','路和地点'):
            for x in r[k]:print(f'[{k}]',*x)
    if js:json.dump(R_,open(js,'w',encoding='utf8'),ensure_ascii=False,indent=1)
