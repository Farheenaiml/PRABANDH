import {useEffect,useRef,useState} from "react";
import * as T from "three";
import {OrbitControls} from "three/examples/jsm/controls/OrbitControls.js";
import {EffectComposer} from "three/examples/jsm/postprocessing/EffectComposer.js";
import {RenderPass} from "three/examples/jsm/postprocessing/RenderPass.js";
import {UnrealBloomPass} from "three/examples/jsm/postprocessing/UnrealBloomPass.js";
import {OutputPass} from "three/examples/jsm/postprocessing/OutputPass.js";
export const status=g=>g.closed?"Closed":g.pct>=90?"Full":g.pct>60?"Crowded":"Free";
export const color=p=>p>=90?"#ff5d6c":p>60?"#ffb547":"#2fd08a";
const tone=g=>g.closed?"#6b7890":color(g.pct),A=Math.PI/4;
const at=(a,R,y)=>new T.Vector3(R*Math.sin(a),y,R*Math.cos(a)),mid=id=>(id.slice(1)-.5)*A;
export default function Stadium({gates,path=[]}){
  const box=useRef(),live=useRef(),[sel,setSel]=useState("G1");live.current={gates,path};
  useEffect(()=>{
    const el=box.current,scene=new T.Scene(),cam=new T.PerspectiveCamera(36,1,1,200),r=new T.WebGLRenderer({antialias:true});
    scene.background=new T.Color("#0a0b0e");el.appendChild(r.domElement);cam.position.set(0,19,27);
    const c=new OrbitControls(cam,r.domElement);c.target.set(0,1,0);c.autoRotate=!matchMedia("(prefers-reduced-motion: reduce)").matches;c.autoRotateSpeed=.7;c.maxPolarAngle=1.4;
    const comp=new EffectComposer(r),bloom=new UnrealBloomPass(new T.Vector2(256,256),.32,.35,.25);comp.addPass(new RenderPass(scene,cam));comp.addPass(bloom);comp.addPass(new OutputPass());
    const world=new T.Group();world.scale.x=1.25;scene.add(world);
    const put=x=>(world.add(x),x),glow=(o,col,op)=>new o({color:col,transparent:true,opacity:op,blending:T.AdditiveBlending,depthWrite:false,side:T.DoubleSide});
    const lines=(pts,col,op)=>put(new T.LineSegments(new T.BufferGeometry().setFromPoints(pts),glow(T.LineBasicMaterial,col,op)));
    const ring=(R,y,col,op)=>{const p=[];for(let i=0;i<128;i++)p.push(at(i*Math.PI/64,R,y),at((i+1)*Math.PI/64,R,y));lines(p,col,op)};
    for(let R=11;R<=16;R+=1.25)ring(R,-.1,"#2a6fd6",.25);
    const floor=[],wall=[],roof=[];
    for(let i=0;i<96;i++){const a=i*Math.PI/48,n=a+Math.PI/48;floor.push(at(a,11,-.1),at(a,i%4?11.6:16,-.1));wall.push(at(a,9.2,0),at(a,9.2,3),at(a,9.2,.8),at(n,9.2,2.4));roof.push(at(a,9.8,3.3),at(a,5.8,4.6),at(a,9.2,3),at(a,9.8,3.3))}
    lines(floor,"#2a6fd6",.25);lines(wall,"#3d9bff",.3);lines(roof,"#6fc3ff",.32);
    [0,.8,1.6,2.4,3].forEach(y=>ring(9.2,y,"#3d9bff",.55));for(let k=0;k<=8;k++)ring(9.8-k*.5,3.3+k*.1625,"#9ad8ff",k%8?.35:.95);
    put(new T.Mesh(new T.CylinderGeometry(9.2,9.2,3,96,1,true),glow(T.MeshBasicMaterial,"#1b5fc4",.07))).position.y=1.5;
    put(new T.Mesh(new T.CircleGeometry(3.9,64),glow(T.MeshBasicMaterial,"#2b8cff",.22))).rotation.x=-Math.PI/2;
    [3.9,2.6,.9].forEach(R=>ring(R,.05,"#aee2ff",.7));
    const parts=Array.from({length:8},(_,i)=>{
      const id="G"+(i+1),s=i*A,seat=[];
      for(let row=0;row<9;row++)for(let k=0;k<30;k++)seat.push(at(s+.05+k*(A-.1)/29,4.4+row*.46,.2+row*.3));
      seat.sort(()=>Math.random()-.5);
      const geo=new T.BufferGeometry().setFromPoints(seat),dots=put(new T.Points(geo,glow(T.PointsMaterial,"#fff",.95)));dots.material.size=.14;
      const faint=put(new T.Points(geo.clone(),glow(T.PointsMaterial,"#2a6fd6",.3)));faint.material.size=.09;
      const beam=put(new T.Mesh(new T.CylinderGeometry(.35,.55,1,20,1,true),glow(T.MeshBasicMaterial,"#fff",.2)));beam.position.copy(at(mid(id),10.3,0));beam.userData.id=id;
      const flow=put(new T.InstancedMesh(new T.SphereGeometry(.09,6,4),glow(T.MeshBasicMaterial,"#fff",.9),30));flow.frustumCulled=false;
      const cv=document.createElement("canvas");cv.width=256;cv.height=96;const tex=new T.CanvasTexture(cv),tag=put(new T.Sprite(new T.SpriteMaterial({map:tex,depthTest:false,transparent:true,opacity:.92})));tag.scale.set(3.2/1.25,1.2,1);
      return{id,geo,dots,beam,flow,tag,tex,x:cv.getContext("2d"),key:""};
    });
    const runners=put(new T.InstancedMesh(new T.SphereGeometry(.22,10,8),new T.MeshBasicMaterial({color:"#ffffff"}),14));runners.frustumCulled=false;
    let curve,routeKey,trail;const o=new T.Object3D(),ray=new T.Raycaster();
    const scan=put(new T.Mesh(new T.TorusGeometry(10,.03,6,128),glow(T.MeshBasicMaterial,"#8fd4ff",.6)));scan.rotation.x=Math.PI/2;
    r.domElement.onclick=e=>{const b=r.domElement.getBoundingClientRect();ray.setFromCamera(new T.Vector2((e.clientX-b.left)/b.width*2-1,1-(e.clientY-b.top)/b.height*2),cam);const h=ray.intersectObjects(parts.map(p=>p.beam))[0];if(h)setSel(h.object.userData.id)};
    const size=()=>{const w=el.clientWidth,h=Math.max(340,Math.min(w*.56,620));r.setSize(w,h);comp.setSize(w,h);cam.aspect=w/h;cam.fov=w<600?54:36;cam.updateProjectionMatrix()};size();addEventListener("resize",size);
    r.setAnimationLoop(t=>{
      const {gates,path}=live.current;
      gates.forEach((g,i)=>{const p=parts[i],col=tone(g),key=g.pct+status(g),H=1+g.pct/22,m=mid(p.id);
        if(p.key!==key){p.key=key;p.dots.material.color.set(col);p.beam.material.color.set(col);p.flow.material.color.set(col);p.geo.setDrawRange(0,Math.round(2.7*g.pct));p.beam.scale.y=H;p.beam.position.y=H/2;p.tag.position.copy(at(m,11,H+1));
          const x=p.x;x.clearRect(0,0,256,96);x.fillStyle="rgba(6,16,34,.85)";x.fillRect(0,0,256,96);x.strokeStyle=col;x.lineWidth=5;x.strokeRect(2,2,252,92);x.fillStyle="#fff";x.font="700 36px sans-serif";x.fillText(g.id+"  "+g.pct+"%",18,42);x.fillStyle=col;x.fillText(status(g),18,80);p.tex.needsUpdate=true}
        p.flow.count=g.closed?0:Math.round(g.pct*.3);
        for(let k=0;k<p.flow.count;k++){const f=(k/30+t/(g.pct>=90?24000:8000))%1;o.position.copy(at(m+((k*7)%9-4)*.025,14.5-4*f,.1));o.updateMatrix();p.flow.setMatrixAt(k,o.matrix)}
        p.flow.instanceMatrix.needsUpdate=true});
      if(routeKey!==path.join()){routeKey=path.join();if(trail){world.remove(trail);trail.geometry.dispose()}curve=trail=null;
        if(path.length>1){const pts=[at(mid(path[0]),10.3,.5)];path.slice(1).forEach((id,i)=>{let a=mid(path[i]),d=mid(id)-a;d=Math.atan2(Math.sin(d),Math.cos(d));for(let k=1;k<=8;k++)pts.push(at(a+d*k/8,10.3,.5))});
          curve=new T.CatmullRomCurve3(pts);trail=put(new T.Mesh(new T.TubeGeometry(curve,80,.09,8),glow(T.MeshBasicMaterial,"#ffffff",.7)))}}
      runners.visible=!!curve;if(curve){for(let k=0;k<14;k++){o.position.copy(curve.getPointAt((k/14+t/5000)%1));o.updateMatrix();runners.setMatrixAt(k,o.matrix)}runners.instanceMatrix.needsUpdate=true}
      scan.position.y=(t/1100)%4.8;c.update();comp.render()});
    return()=>{removeEventListener("resize",size);r.setAnimationLoop(null);c.dispose();comp.dispose();r.dispose();r.forceContextLoss();el.innerHTML=""};
  },[]);
  const g=gates.find(x=>x.id===sel);
  return <div><div className="holo" ref={box} role="img" aria-label="Holographic stadium with live crowd at each gate"/>
    <div className="groups">{["Full","Crowded","Free","Closed"].map(k=><div key={k}><b>{k}</b><div className="row">{gates.filter(x=>status(x)===k).map(x=><button className="chip" key={x.id} style={{color:tone(x)}} onClick={()=>setSel(x.id)}>{x.id} {x.pct}%</button>)}</div></div>)}</div>
    <p>{g.id}: {status(g)}, {g.n} of {g.cap} people, {g.forecast[1]}% expected in 30 min.</p></div>;
}
