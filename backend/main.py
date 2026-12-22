import time, sqlite3, secrets, networkx as nx, re, os, json, hmac, hashlib, random, asyncio, httpx
from fastapi import FastAPI, WebSocket, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
load_dotenv()
E=os.getenv; SECRET=E("SECRET","change-me").encode(); KEY=E("AGENT_KEY","prabandh-agent")
gates=[{"id":f"G{i+1}","cap":6000,"n":n} for i,n in enumerate([5400,4200,2100,1500,5700,3300,1800,2700])]
hotels=[{"id":i,"name":n,"rooms":r,"total":t,"gate":g} for i,n,r,t,g in [("H1","Nerul Stay (sample)",4,120,"G1"),("H2","Seawoods Inn (sample)",46,90,"G3"),("H3","Belapur Suites (sample)",71,100,"G7")]]
transit=[{"id":i,"name":n,"load":l,"gate":g,"pos":[a,b]} for i,n,l,g,a,b in [("T1","Nerul station",86,"G1",19.0334,73.0181),("T2","Juinagar station",48,"G4",19.0555,73.0183),("T3","Seawoods station",57,"G7",19.0218,73.0191)]]
feed=[]; history={g["id"]:[g["n"]] for g in gates}; offers={}; stats={"offers":0,"accepted":0}; clients=set(); plan=[]; last=[]; BASE={g["id"]:g["n"] for g in gates}
pct=lambda g:round(100*g["n"]/g["cap"])
def state():
    out=[]
    for g in gates:
        h=history[g["id"]]; v=(h[-1]-h[0])/max(1,len(h)-1); f=[max(0,min(100,round(100*(g["n"]+v*k)/g["cap"]))) for k in(3,6,12)]; f=[0,0,0] if g.get("closed") else f; top=max(pct(g),f[1])
        out.append({**g,"pct":pct(g),"forecast":f,"risk":"critical" if top>80 else "high" if top>60 else "medium" if top>30 else "low"})
    return {"gates":out,"hotels":hotels,"transit":transit,"feed":feed[:12],"stats":stats,"plan":plan,"notices":notices}
async def push():
    for c in list(clients):
        try: await c.send_json(state())
        except Exception: clients.discard(c)
def log(a,m): feed.insert(0,{"agent":a,"msg":m}); del feed[40:]
def graph():
    nodes=[{"id":"V","label":"DY Patil Stadium","type":"venue"}]+[{"id":g["id"],"label":g["id"],"type":"gate"} for g in gates]+[{"id":x["id"],"label":x["name"],"type":t} for t,l in (("hotel",hotels),("transit",transit)) for x in l]
    edges=[[g["id"],"V"] for g in gates]+[[x["id"],x["gate"]] for x in hotels+transit]
    if E("NEO4J_URI"):
        try:
            from neo4j import GraphDatabase
            with GraphDatabase.driver(E("NEO4J_URI"),auth=("neo4j",E("NEO4J_PASSWORD",""))) as d:
                d.execute_query("UNWIND $n AS x MERGE (p:Place{id:x.id}) SET p+=x",n=nodes)
                d.execute_query("UNWIND $e AS x MATCH (a:Place{id:x[0]}),(b:Place{id:x[1]}) MERGE (a)-[:LINKS]->(b)",e=edges)
                r=d.execute_query("MATCH (a:Place)-[:LINKS]->(b) RETURN a.id,b.id").records
                return {"source":"neo4j","nodes":nodes,"edges":[list(x.values()) for x in r]}
        except Exception as ex: log("Graph",f"Neo4j unavailable: {type(ex).__name__}")
    return {"source":"memory","nodes":nodes,"edges":edges}
async def llm(q):
    facts=json.dumps({k:state()[k] for k in("gates","hotels","transit","food") if k in state()})
    if E("GROQ_API_KEY"):
        try:
            async with httpx.AsyncClient(timeout=20) as c:
                r=await c.post("https://api.groq.com/openai/v1/chat/completions",headers={"Authorization":"Bearer "+E("GROQ_API_KEY")},
                  json={"model":E("GROQ_MODEL","openai/gpt-oss-120b"),"messages":[{"role":"system","content":"You are PRABANDH's helper at DY Patil Stadium. Answer briefly in plain text from this simulated data only. In an emergency tell the person to go to the nearest steward or call 112. Data: "+facts},{"role":"user","content":q}]})
                r.raise_for_status(); return r.json()["choices"][0]["message"]["content"]
        except Exception as ex: log("Ask",f"Groq failed: {type(ex).__name__}")
    g=min(gates,key=pct); return f"Offline mode (set GROQ_API_KEY in backend/.env). {g['id']} is the least crowded gate at {pct(g)}%."
async def run(name,d):
    if name=="watch":
        hot=[f"{g['id']} {g['pct']}%" for g in state()["gates"] if g["risk"] in("high","critical")]
        if hot and [h.split()[0] for h in hot]!=last: last[:]=[h.split()[0] for h in hot]; log("Capacity watcher","High load: "+", ".join(hot))
        res={"alerts":hot}
    elif name=="concierge":
        here=d.get("gate","G1"); i=int(here[1:])
        path=network(here)["path"]; g=next(x for x in gates if x["id"]==path[-1])
        h=max(hotels,key=lambda x:x["rooms"]); t=min(transit,key=lambda x:x["load"])
        stats["offers"]+=1; oid=str(stats["offers"])
        res=offers[oid]={"id":oid,"from":here,"gate":g["id"],"path":path,"text":f"Follow {' → '.join(path)}. {g['id']} is {pct(g)}% full. Leave via {t['name']} ({t['load']}% load). Rooms: {h['name']}, {h['rooms']} free. Sample offer: food voucher."}
        log("Concierge",f"Offered {g['id']} to someone stuck at {here}")
    else:
        q=str(d.get("q",""))[:500]; a=await llm(q); res={"answer":a,"nodes":sorted(set(re.findall(r"\b[GHT]\d\b",q+" "+a)))}
    await push(); return res
async def agent(name,d):
    if E("N8N_URL"):
        try:
            async with httpx.AsyncClient(timeout=30) as c:
                r=await c.post(f"{E('N8N_URL')}/webhook/{name}",json=d); r.raise_for_status(); return r.json()
        except Exception: log("n8n","Unreachable, agent ran in backend")
    return await run(name,d)
app=FastAPI()
origins=[origin.strip() for origin in E("FRONTEND_ORIGINS","http://localhost:5173").split(",") if origin.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_credentials=True,allow_methods=["*"],allow_headers=["*"])
sign=lambda r:r+"."+hmac.new(SECRET,r.encode(),hashlib.sha256).hexdigest()
def need(a,*roles):
    t=(a or "").removeprefix("Bearer "); r=t.split(".")[0]
    if r.split("-")[0] not in roles or not hmac.compare_digest(t.encode(),sign(r).encode()): raise HTTPException(401,"Please sign in")
    return r.split("-")[-1]
db=sqlite3.connect("users.db",check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name,email UNIQUE,pw,role,info)")
hp=lambda p,s:s+":"+hashlib.pbkdf2_hmac("sha256",p.encode(),s.encode(),100000).hex()
def session(uid,name,role,info): return {"token":sign(f"{role}-{uid}"),"role":role,"name":name,"info":info}
@app.post("/signup")
def signup(d:dict):
    name,email,pw,role,info=[str(d.get(k,"")).strip() for k in("name","email","password","role","info")]
    if not name or "@" not in email or len(pw)<6 or role not in("organizer","attendee","partner"): raise HTTPException(400,"Enter a name, a valid email and a password of 6 or more characters")
    if role=="organizer" and d.get("code")!=E("ADMIN_CODE","PRABANDH-ADMIN"): raise HTTPException(403,"Wrong admin code")
    if role=="attendee" and not d.get("consent"): raise HTTPException(400,"Please accept the consent box")
    try: c=db.execute("INSERT INTO users(name,email,pw,role,info) VALUES(?,?,?,?,?)",(name,email.lower(),hp(pw,secrets.token_hex(8)),role,info)); db.commit()
    except sqlite3.IntegrityError: raise HTTPException(409,"That email already has an account. Log in instead.")
    return session(c.lastrowid,name,role,info)
@app.post("/login")
def login(d:dict):
    u=db.execute("SELECT id,name,pw,role,info FROM users WHERE email=?",(str(d.get("email","")).lower(),)).fetchone()
    if u and hmac.compare_digest(u[2],hp(str(d.get("password","")),u[2].split(":")[0])): return session(u[0],u[1],u[3],u[4])
    raise HTTPException(401,"Wrong email or password")
requests=[]; notices=[]
@app.get("/requests")
def get_requests(authorization:str=Header(None)):
    need(authorization,"organizer"); return requests[:30]
@app.post("/escalate/{gid}/{action}")
async def escalate(gid:str,action:str,authorization:str=Header(None)):
    need(authorization,"organizer"); by={g["id"]:g for g in gates}
    if gid not in by or action not in("stewards","divert"): raise HTTPException(404,"Unknown action")
    free=min((g for g in gates if not g.get("closed") and g["id"]!=gid),key=pct)
    if action=="divert":
        before=pct(by[gid]); k=min(600,by[gid]["n"],free["cap"]-free["n"]); by[gid]["n"]-=k; free["n"]+=k
        record("Divert",gid,before); msg=f"{gid} is busy. Please use {free['id']}."
    else: msg=f"Stewards sent to {gid}."
    notices.insert(0,msg); del notices[5:]; log("Escalation",msg); await push(); return {"message":msg}
@app.get("/network")
def network(start:str="G1"):
    base=graph(); G=nx.Graph()
    load={g["id"]:pct(g) for g in gates}; shut={g["id"] for g in gates if g.get("closed")}
    G.add_edges_from(base["edges"],walk=2)
    G.add_edges_from([(f"G{i+1}",f"G{(i+1)%8+1}") for i in range(8)],walk=1)
    pos=nx.spring_layout(G,seed=7,k=.6)
    goal=min((g for g in load if g not in shut and g!=start),key=load.get,default=start)
    H=G.subgraph([n for n in G if n!="V" and (n==start or n not in shut)])
    path=nx.shortest_path(H,start,goal,weight=lambda a,b,d:d["walk"]*(1+load.get(b,0)/50)+8*sum(i["gate"]==b and i["status"]!="Resolved" for i in ops["incidents"])) if start in H and nx.has_path(H,start,goal) else []
    return {"source":base["source"],"nodes":[{**n,"x":float(pos[n["id"]][0]),"y":float(pos[n["id"]][1])} for n in base["nodes"]],"edges":list(G.edges()),"path":path}
@app.get("/graph")
def get_graph(): return graph()
@app.post("/ask")
async def ask(d:dict,authorization:str=Header(None)):
    need(authorization,"organizer","attendee","partner"); return await agent("ask",d)
@app.post("/stuck")
async def stuck(d:dict,authorization:str=Header(None)):
    uid=need(authorization,"attendee")
    if d.get("gate") not in history: raise HTTPException(400,"Unknown gate")
    res=await agent("concierge",d)
    who=db.execute("SELECT name FROM users WHERE id=?",(uid,)).fetchone()
    requests.insert(0,{**res,"uid":uid,"name":who[0] if who else "Guest","status":"Offer sent"}); return res
@app.post("/accept/{oid}")
async def accept(oid:str,authorization:str=Header(None)):
    uid=need(authorization,"attendee"); mine=next((r for r in requests if r["id"]==oid and r["uid"]==uid),None)
    o=offers.pop(oid,None) if mine else None
    if mine and o: mine["status"]="Accepted"
    if not o: raise HTTPException(404,"Offer expired")
    for g in gates:
        if g["id"]==o["from"]: g["n"]=max(0,g["n"]-1)
        if g["id"]==o["gate"]: g["n"]=min(g["cap"],g["n"]+1)
    stats["accepted"]+=1; on_accept(oid); st=min(transit,key=lambda x:x["load"]); st["load"]=min(100,st["load"]+1); await push(); return {"ok":True}
@app.post("/surge/{gid}")
async def surge(gid:str,authorization:str=Header(None)):
    need(authorization,"organizer")
    for g in gates:
        if g["id"]==gid and not g.get("closed"): g["n"]=min(g["cap"],g["n"]+1200); history[gid].append(g["n"]); log("What-if",f"Surge added at {gid}")
    await run("watch",{}); return {"ok":True}
@app.post("/hotel/{hid}")
async def hotel(hid:str,d:dict,authorization:str=Header(None)):
    need(authorization,"partner")
    for h in hotels:
        if h["id"]==hid: h["rooms"]=max(0,min(h["total"],int(d.get("rooms",0))))
    await push(); return {"ok":True}
@app.post("/plan/{choice}")
async def decide(choice:str,authorization:str=Header(None)):
    need(authorization,"organizer"); by={g["id"]:g for g in gates}
    if choice=="approve":
        for m in plan:
            a,z=by[m["from"]],by[m["to"]]
            if z.get("closed"): continue
            before=pct(a); k=max(0,min(m["people"],a["n"],z["cap"]-z["n"])); a["n"]-=k; z["n"]+=k; record("Approved plan",m["from"],before)
    log("Organizer",f"Plan {'approved' if choice=='approve' else 'rejected'}"); plan.clear(); await push(); return {"ok":True}
@app.post("/close/{gid}")
async def close(gid:str,authorization:str=Header(None)):
    need(authorization,"organizer"); i=next((i for i,g in enumerate(gates) if g["id"]==gid),None)
    if i is None: raise HTTPException(404,"Unknown gate")
    g=gates[i]; g["closed"]=not g.get("closed")
    if g["closed"]:
        near=[x for x in (gates[i-1],gates[(i+1)%8]) if not x.get("closed")]
        for x in near: x["n"]=min(x["cap"],x["n"]+g["n"]//len(near)); history[x["id"]][:]=[x["n"]]
        if near: g["n"]=0
    plan.clear(); log("What-if",f"{gid} {'closed' if g['closed'] else 'reopened'}"); await run("watch",{}); return {"ok":True}
@app.post("/agents/run/{name}")
async def agent_run(name:str,d:dict,x_agent_key:str=Header(None)):
    if x_agent_key!=KEY or name not in("watch","concierge","ask"): raise HTTPException(401)
    return await run(name,d)
@app.websocket("/ws")
async def ws(s:WebSocket):
    await s.accept(); clients.add(s); await s.send_json(state())
    try:
        while True: await s.receive_text()
    except Exception: clients.discard(s)
async def simulate():
    n=0
    while True:
        await asyncio.sleep(3); n+=1
        for g in gates:
            if g.get("closed"): continue
            g["n"]=max(300,min(g["cap"],g["n"]+random.randint(-120,120)+(BASE[g["id"]]-g["n"])//20)); h=history[g["id"]]; h.append(g["n"]); del h[:-5]
        if n%10==0 and not E("N8N_URL"): await run("watch",{})
        await push()
@app.on_event("startup")
async def start(): app.state.sim=asyncio.create_task(simulate())

# ---- live operations: phases, incidents, announcements, bookings, history, saving ----
from pathlib import Path
SAVE=Path("state.json"); PHASES={"Entry rush":(1.0,60),"Show running":(.5,30),"Exit rush":(1.12,85),"Delayed start":(1.1,70)}
ops={"phase":"Entry rush","announcement":"","incidents":[],"bookings":[],"history":[],"next":1}
initial=json.dumps([gates,hotels,transit])
def save(): SAVE.write_text(json.dumps([gates,hotels,transit,stats,requests,feed,notices,ops]))
if SAVE.exists():
    for cur,old in zip([gates,hotels,transit,stats,requests,feed,notices,ops],json.loads(SAVE.read_text())):
        if isinstance(cur,list): cur[:]=old
        else: cur.update(old)
    history.update({g["id"]:[g["n"]] for g in gates})
_state=state
def state():
    d=_state(); open_=[i for i in ops["incidents"] if i["status"]!="Resolved"]
    d.update(phase=ops["phase"],announcement=ops["announcement"],alerts={g["id"]:sum(i["gate"]==g["id"] for i in open_) for g in gates},open=len(open_))
    return d
def uname(uid): r=db.execute("SELECT name FROM users WHERE id=?",(uid,)).fetchone(); return r[0] if r else "Guest"
def new(box,**kw):
    item={"id":ops["next"],"time":time.strftime("%H:%M"),**kw}; ops["next"]+=1; ops[box].insert(0,item); del ops[box][50:]; return item
async def changed(who,msg): log(who,msg); save(); await push()
@app.get("/mine")
def mine(authorization:str=Header(None)):
    t=(authorization or "")[7:]; uid=need(authorization,"organizer","attendee","partner"); role=t.split("-")[0]
    own=lambda l:[x for x in l if role!="attendee" or x["uid"]==uid]
    return {"incidents":[] if role=="partner" else own(ops["incidents"]),"bookings":own(ops["bookings"]),"history":ops["history"]}
@app.post("/incidents")
async def report(d:dict,authorization:str=Header(None)):
    uid=need(authorization,"attendee"); kind=d.get("kind"); gate=d.get("gate")
    if kind not in("Crowd crush","Medical","Lost child","Blocked exit") or gate not in history: raise HTTPException(400,"Choose a type and a gate")
    new("incidents",uid=uid,name=uname(uid),kind=kind,gate=gate,note=str(d.get("note",""))[:200],status="Open")
    await changed("Incident",f"{kind} reported at {gate}"); return {"ok":True}
@app.post("/incidents/{iid}/{status}")
async def handle(iid:int,status:str,authorization:str=Header(None)):
    need(authorization,"organizer"); i=next((x for x in ops["incidents"] if x["id"]==iid),None)
    if not i or status not in("Responding","Resolved"): raise HTTPException(404,"Not found")
    i["status"]=status; await changed("Incident",f"{i['kind']} at {i['gate']}: {status}"); return {"ok":True}
@app.post("/control")
async def control(d:dict,authorization:str=Header(None)):
    need(authorization,"organizer")
    if d.get("phase") in PHASES: ops["phase"]=d["phase"]; await changed("Organizer","Event phase: "+d["phase"])
    if "announcement" in d: ops["announcement"]=str(d["announcement"])[:200]; await changed("Organizer","Announcement updated")
    return {"ok":True}
@app.post("/book/{hid}")
async def book(hid:str,authorization:str=Header(None)):
    uid=need(authorization,"attendee"); h=next((x for x in hotels if x["id"]==hid),None)
    if not h or h["rooms"]<1: raise HTTPException(409,"No rooms left there")
    if any(b["uid"]==uid and b["status"]!="Cancelled" for b in ops["bookings"]): raise HTTPException(409,"You already have a room. Cancel it first.")
    h["rooms"]-=1; new("bookings",uid=uid,name=uname(uid),hid=hid,hotel=h["name"],status="Requested"); await changed("Booking","Room requested at "+h["name"]); return {"ok":True}
@app.post("/bookings/{bid}/{status}")
async def booking(bid:int,status:str,authorization:str=Header(None)):
    uid=need(authorization,"attendee","partner"); role=authorization[7:].split("-")[0]
    b=next((x for x in ops["bookings"] if x["id"]==bid and x["status"]!="Cancelled"),None)
    if not b or status!={"attendee":"Cancelled","partner":"Confirmed"}[role] or (role=="attendee" and b["uid"]!=uid): raise HTTPException(404,"Not found")
    b["status"]=status
    if status=="Cancelled":
        for h in hotels:
            if h["id"]==b["hid"]: h["rooms"]=min(h["total"],h["rooms"]+1)
    await changed("Booking",f"{b['hotel']}: {status}"); return {"ok":True}
@app.post("/reset")
async def reset(authorization:str=Header(None)):
    need(authorization,"organizer")
    for cur,old in zip([gates,hotels,transit],json.loads(initial)): cur[:]=old
    for l in(requests,feed,notices,plan): l.clear()
    offers.clear(); stats.update(offers=0,accepted=0); ops.update(phase="Entry rush",announcement="",incidents=[],bookings=[],history=[],impact=[],runs=[],offers_by={k:[0,0] for k in ops["offers_by"]})
    history.update({g["id"]:[g["n"]] for g in gates}); await changed("Organizer","Demo data reset"); return {"ok":True}
async def simulate():
    n=0
    while True:
        await asyncio.sleep(3); n+=1; factor,station=PHASES[ops["phase"]]
        for g in gates:
            if not g.get("closed") and not external(): g["n"]=max(300,min(g["cap"],g["n"]+random.randint(-100,100)+int(BASE[g["id"]]*factor-g["n"])//12))
            h=history[g["id"]]; h.append(g["n"]); del h[:-5]
        for t in transit: t["load"]=max(5,min(100,t["load"]+random.randint(-3,3)+(station-t["load"])//10))
        ops["history"].append({"t":time.strftime("%H:%M:%S"),"total":sum(g["n"] for g in gates),"gates":[pct(g) for g in gates]}); del ops["history"][:-60]
        if n%10==0 and not E("N8N_URL"): await run("watch",{})
        save(); await push()

# ---- prediction (XGBoost), optimisation (OR-Tools), influence, impact, services ----
import math, numpy as np, xgboost as xgb
from ortools.graph.python import min_cost_flow
rng=np.random.default_rng(1); X=np.column_stack([rng.uniform(5,100,6000),rng.uniform(20,110,6000),rng.choice([3,6,12],6000)])
Y=np.clip(X[:,1]+(X[:,0]-X[:,1])*(11/12)**X[:,2]+rng.normal(0,np.sqrt(X[:,2])),0,100)
model=xgb.train({"max_depth":5,"eta":.15},xgb.DMatrix(X,Y),80)
food=[{"name":f"Food court {c}","gate":g,"cap":200,"now":n} for c,g,n in(("North","G1",150),("East","G3",60),("South","G5",180),("West","G7",40))]
ops.setdefault("impact",[]); ops.setdefault("runs",[]); ops.setdefault("offers_by",{k:[0,0] for k in("Food voucher","Free shuttle","Priority entry","Off-peak credit")})
def record(action,gate,before): new("impact",action=action,gate=gate,before=before,after=pct(next(g for g in gates if g["id"]==gate)))
def on_accept(oid):
    r=next((x for x in requests if x["id"]==oid),None)
    if r and r.get("incentive") in ops["offers_by"]: ops["offers_by"][r["incentive"]][1]+=1
_state2=state
def state():
    d=_state2(); factor=PHASES[ops["phase"]][0]
    for g in d["gates"]:
        if g.get("closed"): g.update(forecast=[0,0,0],eta=None,confidence=[100,100,100]); continue
        target=min(110,100*BASE[g["id"]]*factor/g["cap"]); p=g["pct"]
        f=[round(float(v)) for v in model.predict(xgb.DMatrix(np.array([[p,target,k] for k in(3,6,12)])))]
        eta=0 if p>80 else (5*math.ceil(math.log((target-80)/(target-p))/math.log(11/12)) if target>80 else None)
        g.update(forecast=f,eta=eta,confidence=[92,88,80],risk="critical" if max(p,f[1])>80 else "high" if max(p,f[1])>60 else "medium" if max(p,f[1])>30 else "low")
    for x in food: x["now"]=max(10,min(x["cap"],round(x["cap"]*(.12+.85*next(g["pct"] for g in d["gates"] if g["id"]==x["gate"])/100)+random.randint(-4,4))))
    d.update(food=food,version=3,pending=sum(x["status"]=="Requested" for x in ops["bookings"]),rooms=sum(h["rooms"] for h in hotels)); return d
_run=run
async def run(name,d):
    t=time.time(); res=await _run(name,d)
    if name=="concierge":
        steps=max(0,len(res["path"])-2)
        chance={k:(a+1)/(n+2)*(1-.08*steps) for k,(n,a) in ops["offers_by"].items()}; best=max(chance,key=chance.get); ops["offers_by"][best][0]+=1
        res.update(incentive=best,likelihood=round(100*chance[best]))
        res["text"]=res["text"].replace("Sample offer: food voucher.",f"Your reward (simulated): {best}. Why: {res['gate']} has the most space on a short walk.")
    new("runs",agent=name,status="ok",ms=round(1000*(time.time()-t))); return res
@app.post("/plan")
async def make_plan(authorization:str=Header(None)):
    need(authorization,"organizer"); plan.clear(); live=[(i,g) for i,g in enumerate(gates) if not g.get("closed")]
    over={i:g["n"]-int(.7*g["cap"]) for i,g in live if g["n"]>.7*g["cap"]}; under={i:int(.7*g["cap"])-g["n"] for i,g in live if g["n"]<.7*g["cap"]}
    if over and under:
        f=min_cost_flow.SimpleMinCostFlow(); total=sum(over.values())
        for i,v in over.items():
            f.add_arc_with_capacity_and_unit_cost(8,i,v,0)
            for j,room in under.items(): f.add_arc_with_capacity_and_unit_cost(i,j,min(v,room),min(abs(i-j),8-abs(i-j)))
        for j,room in under.items(): f.add_arc_with_capacity_and_unit_cost(j,9,room,0)
        f.set_node_supply(8,total); f.set_node_supply(9,-total)
        if f.solve_max_flow_with_min_cost()==f.OPTIMAL:
            left={i:gates[i]["n"] for i in over}
            for a in range(f.num_arcs()):
                i,j,k=f.tail(a),f.head(a),f.flow(a)
                if i<8 and j<8 and k>0:
                    before=round(100*left[i]/gates[i]["cap"]); left[i]-=k
                    plan.append({"from":gates[i]["id"],"to":gates[j]["id"],"people":k,"before":before,"after":round(100*left[i]/gates[i]["cap"])})
    await push(); return {"moves":len(plan)}
@app.get("/insights")
def insights(authorization:str=Header(None)):
    need(authorization,"organizer"); return {k:ops[k] for k in("impact","runs","offers_by")}
@app.get("/graph/subgraph")
def subgraph(center:str="V",hops:int=1):
    n=network(); G=nx.Graph(n["edges"])
    if center not in G: raise HTTPException(404,"Unknown node")
    keep=set(nx.ego_graph(G,center,radius=max(0,min(hops,4))))
    return {"nodes":[x for x in n["nodes"] if x["id"] in keep],"edges":[e for e in n["edges"] if e[0] in keep and e[1] in keep]}

_state3=state
def state():
    d=_state3(); adv=[]; open_=[g for g in d["gates"] if not g.get("closed")]; free=min(open_,key=lambda g:g["pct"])
    for g in sorted(open_,key=lambda g:-g["pct"]):
        if g["pct"]>80: adv.append({"for":"organizer","level":"critical","text":f"{g['id']} is {g['pct']}% full. Divert people to {free['id']} ({free['pct']}%).","page":"gates"})
        elif g["eta"] is not None and g["eta"]<=30: adv.append({"for":"organizer","level":"warn","text":f"{g['id']} is expected to turn critical in {g['eta']} min. Brief stewards now.","page":"predict"})
    if d["open"]: adv.append({"for":"organizer","level":"critical","text":f"{d['open']} incident(s) need a response.","page":"incidents"})
    adv.append({"for":"attendee","level":"info","text":f"Freest gate right now: {free['id']} ({free['pct']}% full).","page":"help"})
    q=min(d["food"],key=lambda x:x["now"]/x["cap"]); adv.append({"for":"attendee","level":"info","text":f"Shortest food queue: {q['name']} (about {max(1,round(q['now']/18))} min).","page":"services"})
    if d["pending"]: adv.append({"for":"partner","level":"warn","text":f"{d['pending']} room request(s) are waiting for you.","page":"bookings"})
    for h in hotels:
        g=next(x for x in d["gates"] if x["id"]==h["gate"])
        if g["pct"]>70 and h["rooms"]<15: adv.append({"for":"partner","level":"warn","text":f"{h['name']}: only {h['rooms']} rooms left while {g['id']} is {g['pct']}% full.","page":"rooms"})
    d["advice"]=adv; return d
@app.post("/demo/scenario")
async def scenario(authorization:str=Header(None)):
    need(authorization,"organizer"); ops["phase"]="Exit rush"
    for gid in("G5","G1"):
        g=next(x for x in gates if x["id"]==gid); g["n"]=min(g["cap"],g["n"]+1300); history[gid].append(g["n"])
    new("incidents",uid=0,name="Demo visitor",kind="Medical",gate="G5",note="Synthetic demo report",status="Open")
    new("incidents",uid=0,name="Demo visitor",kind="Blocked exit",gate="G1",note="Synthetic demo report",status="Open")
    for gid in("G5","G1","G2"):
        res=await run("concierge",{"gate":gid}); requests.insert(0,{**res,"uid":0,"name":"Demo visitor at "+gid,"status":"Offer sent"})
    h=hotels[1]; h["rooms"]=max(0,h["rooms"]-1); new("bookings",uid=0,name="Demo visitor",hid=h["id"],hotel=h["name"],status="Requested")
    await changed("Organizer","Demo scenario: exit surge, 2 incidents, 3 help requests, 1 room request"); return {"ok":True}

# ---- data intake, replay, retraining, GPS ----
ops["source"]="synthetic"; ops.setdefault("last",0)
series={g["id"]:[] for g in gates}; live_model=None; replay_task=None
minfo={"trained_on":"synthetic data","rows":6000,"retrained":None,"rmse":None}
def external():
    if ops["source"]=="live" and time.time()-ops["last"]>20: ops["source"]="synthetic"
    return ops["source"]!="synthetic"
def retrain():
    global live_model
    X,Y=[],[]
    for v in series.values():
        for t in range(12,len(v)):
            for k in(3,6,12):
                if t+k<len(v): X.append([v[t],sum(v[t-12:t])/12,k]); Y.append(v[t+k])
    if len(X)<150: return
    X=np.array(X,float); Y=np.array(Y,float); idx=np.random.default_rng(2).permutation(len(X)); cut=int(.8*len(X)); tr,te=idx[:cut],idx[cut:]
    live_model=xgb.train({"max_depth":4,"eta":.2},xgb.DMatrix(X[tr],Y[tr]),50); res=Y[te]-live_model.predict(xgb.DMatrix(X[te]))
    minfo.update(trained_on="live or replayed data",rows=len(X),retrained=time.strftime("%H:%M:%S"),rmse=[round(float(np.sqrt(np.mean(res[X[te][:,2]==k]**2))),1) for k in(3,6,12)])
def apply_counts(counts):
    for g in gates:
        if g["id"] in counts and not g.get("closed"):
            g["n"]=max(0,min(g["cap"],int(counts[g["id"]]))); history[g["id"]].append(g["n"]); del history[g["id"]][:-5]; series[g["id"]].append(pct(g)); del series[g["id"]][:-600]
    ops["ticks"]=ops.get("ticks",0)+1
    if ops["ticks"]%20==0: retrain()
_state4=state
def state():
    d=_state4(); src=ops["source"]; d["source"]={"synthetic":"SYNTHETIC DATA","live":"LIVE FEED","replay":"REPLAY: "+ops.get("replay_name","")}[src]; d["source_kind"]=src; d["model"]=dict(minfo,last=ops["last"]); d["replay"]={"i":ops.get("replay_i",0),"n":ops.get("replay_total",1)} if src=="replay" else None
    if src!="synthetic" and live_model is not None and minfo["rmse"]:
        for g in d["gates"]:
            v=series[g["id"]]
            if g.get("closed") or len(v)<12: continue
            f=[max(0,min(100,round(float(p)))) for p in live_model.predict(xgb.DMatrix(np.array([[g["pct"],sum(v[-12:])/12,k] for k in(3,6,12)],float)))]
            top=max(g["pct"],f[1]); g.update(forecast=f,eta=0 if g["pct"]>80 else next((t for t,x in zip((15,30,60),f) if x>80),None),confidence=[max(40,round(100-3*r)) for r in minfo["rmse"]],risk="critical" if top>80 else "high" if top>60 else "medium" if top>30 else "low")
    return d
@app.post("/ingest")
async def ingest(d:dict,x_ingest_key:str=Header(None)):
    if x_ingest_key!=KEY: raise HTTPException(401,"Bad ingest key")
    counts=d.get("counts")
    if not isinstance(counts,dict) or not counts: raise HTTPException(400,'Send {"counts":{"G1":1234,"G2":900}}')
    ops["source"]="live"; ops["last"]=time.time(); apply_counts(counts); await push(); return {"ok":True,"gates_updated":len([k for k in counts if k in history])}
SAMPLE=Path("sample_match.csv")
if not SAMPLE.exists(): SAMPLE.write_text("minute,"+",".join(g["id"] for g in gates)+"\n"+"\n".join(str(t)+","+",".join(str(int(min(g["cap"],max(0,BASE[g["id"]]*(.25+.75*math.sin(math.pi*t/120)**2)*1.15+random.randint(-150,150))))) for g in gates) for t in range(120)))
def parse_csv(text):
    ln=[l.strip() for l in text.strip().splitlines() if l.strip()]; head=[h.strip() for h in ln[0].split(",")]; cols=[h for h in head if h in history]
    if not cols or len(ln)<3 or len(ln)>2001: raise HTTPException(400,"CSV needs a header like minute,G1,G2,... and 2 to 2000 rows")
    try: return [{h:int(float(l.split(",")[head.index(h)])) for h in cols} for l in ln[1:]]
    except Exception: raise HTTPException(400,"CSV has a row that is not numbers")
async def play(rows,name):
    ops.update(source="replay",replay_name=name,ticks=0,replay_total=len(rows))
    for k,r in enumerate(rows):
        if ops["source"]!="replay": return
        ops["replay_i"]=k+1
        ops["last"]=time.time(); apply_counts(r); await push(); await asyncio.sleep(1)
    if ops["source"]=="replay": retrain(); ops["source"]="synthetic"; log("Replay","Finished "+name); await push()
@app.post("/replay/start")
async def replay_start(d:dict,authorization:str=Header(None)):
    global replay_task; need(authorization,"organizer"); rows=parse_csv(d["csv"] if d.get("csv") else SAMPLE.read_text())
    if replay_task and not replay_task.done(): replay_task.cancel()
    name=str(d.get("name") or "sample match")[:40]; replay_task=asyncio.create_task(play(rows,name)); await changed("Replay","Started: "+name); return {"rows":len(rows)}
@app.post("/replay/stop")
async def replay_stop(authorization:str=Header(None)):
    need(authorization,"organizer"); ops["source"]="synthetic"; await changed("Replay","Stopped. Back to synthetic data"); return {"ok":True}
@app.post("/locate")
def locate(d:dict,authorization:str=Header(None)):
    need(authorization,"attendee")
    try: la,lo=float(d["lat"]),float(d["lon"])
    except Exception: raise HTTPException(400,"No location received")
    def dist(g):
        a=(int(g["id"][1:])-1)*math.pi/4; gl,go=19.042+.00102*math.cos(a),73.0266+.00014+.00108*math.sin(a)
        return 6371000*math.hypot(math.radians(go-lo)*math.cos(math.radians(la)),math.radians(gl-la))
    g=min(gates,key=dist); mtr=round(dist(g))
    if mtr>800: return {"gate":None,"message":f"You are about {round(mtr/1000,1)} km from the stadium, so your gate was not changed."}
    return {"gate":g["id"],"message":f"Nearest gate: {g['id']}, about {mtr} m away. GPS can be off by 10 to 50 m, so check the sign on the gate."}
