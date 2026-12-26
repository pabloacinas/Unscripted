import {api,ExperimentSocket} from "../api.mjs";
import {AGENTS,ACTION_LABELS} from "../constants.mjs";
import {el as h} from "../ui_helpers.mjs";
import {WorldRenderer} from "../render/world_renderer.mjs";
import {normalizeEpisodeTrace} from "../pilot001_compat.mjs";
import {renderProtagonistsPanel} from "../components/protagonists.mjs";
import {pairedCase} from "../summary.mjs";

const div=(cls,...kids)=>h("div",{class:cls},...kids);
const button=(text,onClick,disabled=false)=>h("button",{class:"btn",onClick,disabled},text);
const option=(text,val,selected=false)=>h("option",{value:val,selected},text);
export function mountPlayer({app,root,data,params,go,head}){
  const e=data.experiment,gens=data.generationsAvailable;
  const live=params.view==="live",dual=params.view==="compare";
  const eps=data.episodes.map(ep=>({...ep,generation:ep.generation??(/^gen-\d+$/.test(ep.episodeId)?Number(ep.episodeId.slice(4)):null)}));
  const first=gens[0],last=gens.at(-1),best=gens.includes(e.bestHistoricalGen)?e.bestHistoricalGen:null;
  let index=Math.max(0,eps.findIndex(ep=>ep.generation===(params.generation??best??first)));
  let socket,timer,dead=false,serial=0,traces=[],tick=0,end=0,selected=0;
  let sides=[first,last],current;
  const nav=div("actions"),status=div("matchInfo"),stage=div(dual?"arena pair":"arena");
  const canvases=Array.from({length:dual?2:1},()=>h("canvas",{"aria-label":"Partida de supervivencia"}));
  const captions=canvases.map(()=>div("caption"));
  canvases.forEach((c,i)=>stage.append(div("fieldView",c,captions[i])));
  const roster=div("roster"),inspector=div("inspector-box"),cards=div("protagonists-grid");
  const advanced=h("details",{class:"advanced-box",onToggle:()=>paintRoster()},h("summary",{},"Inspección avanzada"),cards,inspector);
  if(!dual)stage.append(div("squad",roster,advanced));
  const range=h("input",{type:"range","aria-label":"Posición de la partida",min:0,max:0,value:0,onInput:()=>{pause();show(+range.value);}});
  const clock=h("output",{},"—");
  const speed=h("select",{"aria-label":"Velocidad",onChange:()=>{if(timer)play();}},[0.5,1,2,4,8].map(x=>option(x+"×",x,x===1)));
  const start=button("▶ Reproducir",()=>timer?pause():play());
  start.classList.add("btn-primary");
  const restart=button("Reiniciar",()=>{pause();show(0);});
  const transport=div("transport",start,restart,range,clock,speed);
  const bottom=div("comparison");
  root.append(nav,status,stage);
  if(!live)root.append(transport);
  if(dual)root.append(bottom);
  const renders=canvases.map(c=>new WorldRenderer(c,{settings:app.settings}));
  function pause(){clearInterval(timer);timer=null;start.textContent="▶ Reproducir";}
  function play(){
    pause();
    if(!end)return;
    if(tick===end)show(0);
    start.textContent="Ⅱ Pausar";
    timer=setInterval(()=>{show(tick+1);if(tick>=end)pause();},1000/(10*Number(speed.value)));
  }
  function show(i){
    if(!traces.length)return;
    tick=Math.min(i,end);range.value=tick;clock.textContent=tick+" / "+end;
    traces.forEach((trace,k)=>{
      const j=Math.min(tick,trace.frames.length-1),frame=trace.frames[j];
      renders[k].setFrame(frame,trace.frames[j-1],1);
      const label=dual?(sides[k]==="random"?"Azar":"Campeón G"+sides[k]):"";
      captions[k].textContent=[label,j===trace.frames.length-1?"Fin":"Oleada "+frame.wave,frame.agents.filter(a=>a.alive).length+" de 4 vivos"].filter(Boolean).join(" · ");
      if(!dual){current={...trace,frame};paintRoster();}
    });
  }
  function paintRoster(){
    if(!current)return;
    const {frame,actionNames,obsNames}=current;
    if(!roster.children.length){
      for(const meta of AGENTS){
        const row=div("survivor",h("img",{src:meta.portrait,alt:"",class:"pixel"}),
          div("",h("strong",{style:{color:meta.accent}},meta.name+(e.isPilot001?" · "+meta.legacy:"")),h("p",{})),
          div("vitals",...["Salud","Hambre","Energía"].map(l=>h("span",{},l+" ",h("b",{})))));
        roster.append(row);
      }
    }
    for(const a of frame.agents){
      const row=roster.children[a.id];
      row.querySelector("p").textContent=!a.alive?"Caído":ACTION_LABELS[actionNames?.[a.action]]||"En espera";
      row.querySelectorAll("b").forEach((b,j)=>b.textContent=[a.hp,a.hunger,a.energy][j]??"—");
    }
    if(!advanced.open)return;
    renderProtagonistsPanel({cardsRoot:cards,inspectorRoot:inspector,frame,actionNames,obsNames,selectedId:selected,
      isPilot001:e.isPilot001,onSelect:id=>{selected=id;renders[0].selectAgent(id);socket?.setOptions({inspectAgentId:id});paintRoster();},
      onOpenNeural:id=>app.openLab(e.id,"neural",{agentId:id,generation:eps[index]?.generation})});
    if(live||e.isPilot001)inspector.querySelector("button")?.remove();
  }
  function comparison([a,b]){
    const label=g=>g==="random"?"Azar":"G"+g;
    const delta=b.result.wavesCompleted-a.result.wavesCompleted;
    const phrase=delta===0?"Ambos superaron el mismo número de oleadas.":label(sides[delta>0?1:0])+" superó "+Math.abs(delta)+(Math.abs(delta)===1?" oleada más.":" oleadas más.");
    const row=(...values)=>h("tr",{},values.map(v=>h("td",{},v)));
    bottom.replaceChildren(h("table",{},row("Resultado final",...sides.map(label)),
      row("Oleadas",a.result.wavesCompleted,b.result.wavesCompleted),
      row("Supervivientes",a.result.survivors,b.result.survivors),
      row("Victoria completa",...[a,b].map(t=>t.result.won?"Sí":"No"))),
      div("",h("h3",{},phrase),h("p",{class:"muted"},"Mismo terreno, dificultad y oleadas. Una partida no basta para decidir qué equipo es mejor.")));
  }
  async function load(){
    const token=++serial;
    pause();traces=[];current=null;end=0;
    start.disabled=restart.disabled=range.disabled=true;
    stage.style.visibility="hidden";bottom.replaceChildren();status.textContent="Preparando la partida…";
    try{
      const ep=eps[index];
      const raw=dual?await api.compareSync(pairedCase(e,...sides)):await api.getEpisode(e.id,ep.episodeId);
      if(dead||token!==serial)return;
      traces=(dual?[raw.leftTrace,raw.rightTrace]:[raw]).map(t=>normalizeEpisodeTrace({...t,seed:t.seed??t.episodeMeta?.seed},{isPilot001:e.isPilot001}));
      if(traces.some(t=>!t.frames.length))throw Error("Faltan los datos de esta partida.");
      if(dual){
        status.textContent="Dos reconstrucciones sincronizadas · Cada equipo se detiene al terminar su partida.";
        comparison(traces);
      }else{
        const r=raw.result||{};
        status.replaceChildren(h("strong",{},e.isPilot001||ep.saved?"Grabación original":"Reconstrucción del campeón G"+ep.generation),
          h("span",{},"Resultado final · "+(r.wavesCompleted??r.waves_cleared??"—")+" oleadas · "+(r.survivors??r.alive_end??"—")+" de 4 vivos"+(r.won?" · Victoria completa":"")));
      }
      stage.style.visibility="";
      traces.forEach((t,i)=>renders[i].setArena(t));
      end=Math.max(...traces.map(t=>t.frames.length))-1;range.max=end;
      start.disabled=restart.disabled=range.disabled=false;
      show(0);
    }catch(err){if(!dead&&token===serial)status.replaceChildren(err.message,button("Reintentar",load));}
  }
  if(live){
    const overview=div("muted"),sample=h("strong",{},"Buscando un equipo…");
    head.append(overview);
    status.append(sample,h("span",{},"Partida de muestra. El entrenamiento sigue en paralelo."));
    socket=new ExperimentSocket(e.id,{onMessage:p=>{
      if(dead)return;
      if(p.type==="training_status"){
        overview.textContent="Progreso global · "+p.generation+" de "+p.generationsPlanned;
        if(p.state==="completed")go("results");
        else if(p.state!=="running")go("training");
      }else if(p.type==="sim_frame"&&p.source==="live"){
        sample.textContent=p.teamLabel;
        renders[0].setArena(p);renders[0].setFrame(p.frame,current?.frame);
        current=p;captions[0].textContent="Oleada "+p.frame.wave;paintRoster();
      }
    }});
    socket.lastOptions.targetFps=app.settings.targetFps||10;
    socket.connect();
  }else if(dual){
    head.append(button("Volver al visor",()=>go("viewer")));
    function choose(a,b){
      sides=[a,b];nav.replaceChildren();
      for(const [text,x,y] of [["Primera y última",first,last],["Primera y mejor",first,best],["Mejor y azar",best,"random"]]){
        const shortcut=button(text,()=>choose(x,y),x==null||y==null||x===y);
        shortcut.classList.toggle("active",a===x&&b===y&&!shortcut.disabled);nav.append(shortcut);
      }
      for(const i of [0,1]){
        const choices=i?[...gens,"random"]:gens;
        nav.append(h("select",{"aria-label":i?"Equipo derecho":"Equipo izquierdo",onChange:ev=>{
          const next=[...sides];next[i]=ev.target.value==="random"?"random":+ev.target.value;choose(...next);
        }},choices.map(g=>option(g==="random"?"Azar":"Campeón G"+g,g,g===sides[i]))));
      }
      load();
    }
    choose(first,last===first?"random":last);
  }else if(eps.length){
    if(!e.isPilot001&&gens.length)head.append(button("Comparar generaciones",()=>go("compare")));
    const select=h("select",{"aria-label":"Generación y equipo",onChange:ev=>jump(+ev.target.value)},eps.map((ep,i)=>option(ep.label,i)));
    const prev=button("← Anterior",()=>jump(index-1)),next=button("Siguiente →",()=>jump(index+1));
    nav.append(prev,select,next);
    for(const [label,g] of [["Primera",first],["Última",last],["Mejor",best]]){
      if(g!=null)nav.append(button(label,()=>jump(eps.findIndex(ep=>ep.generation===g&&(!e.isPilot001||eps[index].runId===ep.runId)))));
    }
    function jump(i){
      if(!eps[i])return;
      index=i;select.value=i;prev.disabled=!i;next.disabled=i===eps.length-1;load();
    }
    jump(index);
  }else status.textContent="No hay partidas ni equipos guardados para reproducir.";
  return ()=>{dead=true;pause();socket?.close();renders.forEach(r=>r.destroy());};
}
