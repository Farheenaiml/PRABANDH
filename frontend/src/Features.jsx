import {useEffect,useState} from "react";
import {api,Pick} from "./ui.jsx";
import {apiUrl} from "./api.js";
import {color} from "./Stadium.jsx";
function useMine(s,u){const [d,set]=useState({incidents:[],bookings:[],history:[]});useEffect(()=>{fetch(apiUrl("/mine"),{headers:{Authorization:"Bearer "+u.token}}).then(r=>r.ok&&r.json()).then(x=>x&&set(x))},[s]);return d}
function useAct(u){const [msg,set]=useState("");return [msg,(path,body={},done="Done.")=>api(path,body,u.token).then(()=>set(done)).catch(e=>set(e.message))]}
export function Incidents({s,u,gate,setGate}){
  const d=useMine(s,u),[msg,act]=useAct(u),[kind,setKind]=useState("Crowd crush"),[note,setNote]=useState(""),org=u.role==="organizer";
  return <>{!org&&<section><p className="notice">In an emergency, go to the nearest steward or call 112. This demo does not contact emergency services.</p><div className="row"><select aria-label="Type" value={kind} onChange={e=>setKind(e.target.value)}>{["Crowd crush","Medical","Lost child","Blocked exit"].map(k=><option key={k}>{k}</option>)}</select><Pick s={s} value={gate} set={setGate}/><input aria-label="Details" placeholder="Details (optional)" value={note} onChange={e=>setNote(e.target.value)}/><button onClick={()=>act("/incidents",{kind,gate,note},"Report sent.")}>Send report</button></div></section>}
    <p role="status">{msg}</p><div className="cards">{d.incidents.map(i=><section key={i.id}><div className="cardhead"><h2>{i.kind} at {i.gate}</h2><span className="pill" style={{color:i.status==="Resolved"?"#2fd08a":i.status==="Open"?"#ff5d6c":"#ffb547"}}>{i.status}</span></div><p className="muted">{i.time} · {i.name}{i.note&&" · "+i.note}</p>{org&&i.status!=="Resolved"&&<div className="row"><button onClick={()=>act(`/incidents/${i.id}/Responding`)}>Responding</button><button className="alt" onClick={()=>act(`/incidents/${i.id}/Resolved`)}>Resolved</button></div>}</section>)}</div>{!d.incidents.length&&<p className="muted">No reports yet. Attendees send them from Report a problem. Organizers can press Run demo scenario on the Dashboard to see this page in action.</p>}</>;
}
export function Control({s,u}){
  const [msg,act]=useAct(u),[text,setText]=useState("");
  return <><p role="status">{msg}</p><section><h2>Event phase: {s.phase}</h2><div className="tabs">{["Entry rush","Show running","Exit rush","Delayed start"].map(p=><button key={p} aria-pressed={p===s.phase} onClick={()=>act("/control",{phase:p},"Phase set to "+p)}>{p}</button>)}</div></section>
    <section><h2>Announcement</h2><div className="row"><input aria-label="Announcement" value={text} onChange={e=>setText(e.target.value)} placeholder="Gate 4 is open for exit"/><button onClick={()=>act("/control",{announcement:text},"Sent.")}>Send to everyone</button><button className="alt" onClick={()=>act("/control",{announcement:""},"Cleared.")}>Clear</button></div></section>
    <section><h2>Demo data</h2><button className="alt" onClick={()=>act("/reset",{},"Demo data reset.")}>Reset to starting state</button></section></>;
}
const List=({items,u,act})=>items.map(b=><section key={b.id}><div className="cardhead"><h2>{b.hotel}</h2><span className="pill">{b.status}</span></div><p className="muted">{b.time} · {b.name}</p>{u.role==="partner"&&b.status==="Requested"&&<button onClick={()=>act(`/bookings/${b.id}/Confirmed`)}>Confirm</button>}{u.role==="attendee"&&b.status!=="Cancelled"&&<button className="alt" onClick={()=>act(`/bookings/${b.id}/Cancelled`)}>Cancel booking</button>}</section>);
export function Stay({s,u}){
  const d=useMine(s,u),[msg,act]=useAct(u);
  return <><p role="status">{msg}</p><div className="cards">{s.hotels.map(h=><section key={h.id}><h2>{h.name}</h2><div className="big">{h.rooms}<small> rooms free near {h.gate}</small></div><button disabled={!h.rooms} onClick={()=>act("/book/"+h.id,{},"Room requested.")}>Request a room</button></section>)}</div><h2>My bookings</h2><div className="cards"><List items={d.bookings} u={u} act={act}/></div></>;
}
export function Bookings({s,u}){const d=useMine(s,u),[msg,act]=useAct(u);return <><p role="status">{msg}</p><div className="cards"><List items={d.bookings} u={u} act={act}/></div>{!d.bookings.length&&<p className="muted">No requests yet. Attendees request rooms from Book a room. Free rooms and the crowd at the nearby gate decide how many to expect.</p>}</>}
export function Analytics({s,u}){
  const h=useMine(s,u).history,line=(v,max)=>v.map((y,i)=>`${i*600/Math.max(1,v.length-1)},${110-y/max*100}`).join(" ");
  const chart=(v,max,c)=><svg viewBox="0 0 600 120" width="100%"><polyline points={line(v,max)} stroke={c} strokeWidth="2.5" fill="none"/></svg>;
  return <><div className="stats">{[["Peak people",Math.max(0,...h.map(x=>x.total)).toLocaleString("en-IN")],["Open incidents",s.open],["Offer acceptance",s.stats.offers?Math.round(100*s.stats.accepted/s.stats.offers)+"%":"-"]].map(([a,b])=><p key={a}><span className="mono">{a}</span><b>{b}</b></p>)}</div>
    <section><h2>People at all gates</h2>{chart(h.map(x=>x.total),48000,"#f4f4f2")}</section><div className="cards">{s.gates.map((g,i)=><section key={g.id}><div className="cardhead"><h2>{g.id}</h2><span className="mono">{g.pct}%</span></div>{chart(h.map(x=>x.gates[i]),100,color(g.pct))}</section>)}</div></>;
}
