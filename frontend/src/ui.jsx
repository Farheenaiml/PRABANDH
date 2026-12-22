import {useEffect,useRef,useState} from "react";
import {createRoot} from "react-dom/client";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import Stadium,{color} from "./Stadium.jsx";
import {apiUrl,websocketUrl} from "./api.js";
const V=[19.042,73.0266];
async function api(path,body,token){
  const r=await fetch(apiUrl(path),body?{method:"POST",headers:{"Content-Type":"application/json",Authorization:"Bearer "+token},body:JSON.stringify(body)}:{});
  const d=await r.json().catch(()=>({})); if(!r.ok)throw Error(d.detail||"Server not reachable"); return d;
}
function useLive(){
  const [s,set]=useState(null);
  useEffect(()=>{let ws,t,off;const go=()=>{ws=new WebSocket(websocketUrl("/ws"));ws.onmessage=e=>set(JSON.parse(e.data));ws.onclose=()=>{if(!off)t=setTimeout(go,2000)}};go();return()=>{off=true;clearTimeout(t);ws.close()}},[]);
  return s;
}
const gp=id=>{const a=(id.slice(1)-1)*Math.PI/4;return [V[0]+.00102*Math.cos(a),V[1]+.00014+.00108*Math.sin(a)]};
function useRoute(s,from){const [p,set]=useState([]);useEffect(()=>{let on=true;api("/network?start="+from).then(d=>on&&set(d.path));return()=>{on=false}},[from,s.gates.map(g=>Math.round(g.pct/10)+""+!!g.closed+s.alerts[g.id]).join()]);return p}
function LiveMap({s,path=[],me}){
  const el=useRef(),map=useRef(),layer=useRef(),seen=useRef("");
  useEffect(()=>{const m=map.current=L.map(el.current).setView(V,18);const T=(url,a,c="")=>L.tileLayer(url,{attribution:a,maxZoom:19,className:c}),OSM="https://tile.openstreetmap.org/{z}/{x}/{y}.png",A="© OpenStreetMap contributors";
    const street=T(OSM,A).addTo(m);
    L.control.layers({Street:street,Dark:T(OSM,A,"dark-tiles"),Satellite:T("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}","Tiles © Esri")},null,{position:"topright"}).addTo(m);layer.current=L.layerGroup().addTo(m);return()=>{m.remove();seen.current=""}},[]);
  useEffect(()=>{const l=layer.current;l.clearLayers();
    s.gates.forEach(g=>L.circleMarker(gp(g.id),{color:g.closed?"#8a96a3":color(g.pct),radius:10,fillOpacity:.7}).bindTooltip(`${g.id} ${g.pct}%${s.alerts[g.id]?" ⚠":""}`,{permanent:true,direction:"top"}).addTo(l));
    const t=[...s.transit].sort((a,b)=>a.load-b.load)[0];s.transit.forEach(x=>L.circleMarker(x.pos,{color:color(x.load),radius:8}).bindTooltip(`${x.name} ${x.load}%`).addTo(l));
    if(me){L.circle([me.lat,me.lon],{radius:me.accuracy||25,color:"#1a5cff",weight:1}).addTo(l);L.circleMarker([me.lat,me.lon],{radius:7,color:"#fff",fillColor:"#1a5cff",fillOpacity:1,weight:3}).bindTooltip("Your location").addTo(l)}
    if(path.length){const pts=path.map(gp);L.polyline(pts,{className:"routeline",weight:7,color:"#1a5cff"}).addTo(l);L.tooltip({permanent:true,direction:"bottom",offset:[0,14]}).setLatLng(pts.at(-1)).setContent(`Exit here, then head to ${t.name}`).addTo(l);
      L.marker(pts[0],{icon:L.divIcon({className:"you",iconSize:[20,20]})}).bindTooltip("You are here").addTo(l);
      if(seen.current!==path.join()){seen.current=path.join();map.current.flyToBounds(pts,{padding:[70,70],maxZoom:18})}}},[s,path,me]);
  return <div ref={el} className="map"/>;
}
function Graph({s,hl=[],start="G1"}){
  const [g,set]=useState(null),[from,setFrom]=useState(start);
  useEffect(()=>{api("/network?start="+from).then(set)},[from,s.gates.map(x=>x.pct>60).join()]);
  if(!g)return <p>Loading graph</p>;
  const P=Object.fromEntries(g.nodes.map(n=>[n.id,[400+n.x*330,270+n.y*225]])),on=(a,b)=>{const i=g.path.indexOf(a),j=g.path.indexOf(b);return i>=0&&j>=0&&Math.abs(i-j)===1};
  return <><div className="row">Best route from <Pick s={s} value={from} set={setFrom}/><b>{g.path.join(" to ")||"gate is shut"}</b></div>
  <svg viewBox="0 0 800 540" width="100%">{g.edges.map(([a,b])=><line key={a+b} className={on(a,b)?"edge route":"edge"} x1={P[a][0]} y1={P[a][1]} x2={P[b][0]} y2={P[b][1]}/>)}
  {g.nodes.map((n,i)=>{const q=s.gates.find(x=>x.id===n.id);return <g key={n.id} transform={`translate(${P[n.id]})`}><g className="node" style={{animationDelay:i*60+"ms"}}>{(q&&q.pct>80||hl.includes(n.id))&&<circle className="pulse" r="18" fill="none" stroke={q?color(q.pct):"#1f4e79"}/>}<circle r={n.type==="venue"?24:15} fill={q?color(q.pct):n.type==="hotel"?"#7a6a9e":"#1f4e79"}/><text y="34" textAnchor="middle" fontSize="13">{n.label}</text></g></g>})}</svg><small>Layout and route by NetworkX. Data: {g.source}.</small></>;
}
function Chat({token,s}){
  const [hl,setHl]=useState(null);
  const [q,setQ]=useState(""),[log,setLog]=useState([]),[busy,setBusy]=useState(false);
  const send=async()=>{if(!q.trim()||busy)return;const t=q;setQ("");setBusy(true);setLog(l=>[...l,"You: "+t]);
    try{const d=await api("/ask",{q:t},token);setLog(l=>[...l,"PRABANDH: "+d.answer]);setHl(d.nodes||[])}catch(e){setLog(l=>[...l,e.message])}setBusy(false)};
  return <section><h2>Ask PRABANDH</h2>{log.map((m,i)=><p key={i} className="msg">{m}</p>)}<div className="row"><input aria-label="Question" value={q} placeholder="Which gate is free?" onChange={e=>setQ(e.target.value)} onKeyDown={e=>e.key==="Enter"&&send()}/><button onClick={send}>{busy?"Asking":"Ask"}</button></div>{hl&&<Graph s={s} hl={hl}/>}</section>;
}
const Gates=({s})=><section><h2>Gate forecast</h2><table><tbody><tr><th>Gate</th><th>Now</th><th>15 min</th><th>30 min</th><th>60 min</th><th>Risk</th></tr>{s.gates.map(g=><tr key={g.id}><td>{g.id}</td><td>{g.pct}%</td>{g.forecast.map((v,i)=><td key={i}>{v}%</td>)}<td style={{color:color(Math.max(g.pct,g.forecast[1]))}}>{g.closed?"closed":g.risk}</td></tr>)}</tbody></table></section>;
const Pick=({s,value,set})=><select aria-label="Gate" value={value} onChange={e=>set(e.target.value)}>{s.gates.map(g=><option key={g.id}>{g.id}</option>)}</select>;
export {api,useLive,LiveMap,Graph,Chat,Gates,Pick};
export {useRoute};
