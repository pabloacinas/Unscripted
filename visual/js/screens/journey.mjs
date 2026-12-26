import {api} from "../api.mjs";
import {formatDuration,TRAINING_STATES} from "../constants.mjs";
import {el as h,toast} from "../ui_helpers.mjs";
import {createLineChartCard} from "../components/charts.mjs";
import {number as n,summarize,completedRows} from "../summary.mjs";
import {mountPlayer} from "./player.mjs";

const div=(cls,...children)=>h("div",{class:cls},...children);
const note=text=>h("p",{class:"muted"},text);
const btn=(text,onClick,primary=false)=>h("button",{class:"btn"+(primary?" btn-primary":""),onClick},text);
const victories=count=>n(count)+(count===1?" victoria":" victorias");
const stat=(label,value,detail)=>div("stat",h("span",{},label),h("strong",{},value),detail&&note(detail));
function chart(rows,e){
  const series=[{label:e.isPilot001?"Media histórica":"Campeón en pruebas internas",color:"#e8bc74",values:rows.map(r=>r.eval?.wavesMean)}];
  if(!e.isPilot001)series.push({label:"Media de la población al entrenar",color:"#66d2c4",values:rows.map(r=>r.train?.wavesMean)});
  return createLineChartCard({title:"Oleadas superadas por generación",explain:"G0 es la primera generación. Cada punto representa una media.",
    xLabels:rows.map(r=>"G"+r.gen),series,yMin:0,yMax:e.config?.wavesTarget||10,yFormat:n,emptyText:"Aquí aparecerá la primera generación al completarse."});
}
export function createJourney(root,app){
  let cleanup;
  function unmount(){cleanup?.();root.replaceChildren();}
  async function mount(params){
    const {id,view}=params;
    const go=(v,opts)=>app.journey(id,v,opts);
    const training=view==="training", results=view==="results";
    let disposed=false,timer,graph,stopPlayer;
    cleanup=()=>{disposed=true;clearTimeout(timer);graph?._destroy?.();stopPlayer?.();};
    root.classList.toggle("theater",!training&&!results);
    root.textContent="Abriendo experimento…";
    try{
      const [data,metrics]=await Promise.all([api.getExperiment(id),api.getMetrics(id)]);
      if(disposed)return;
      const e=data.experiment,rows=metrics.generations;
      const s=summarize(rows,e);
      const done=e.status==="completed";
      if((training&&(done||e.frozen||e.readOnly))||(view==="live"&&done))return go("results");
      const library=()=>app.navigate("history");
      const back=training||results?btn("← Mis experimentos",library):view==="live"?btn("← Entrenamiento",()=>go("training")):btn("← Resultados",()=>go("results"));
      const title=({training:"Entrenamiento",results:done||e.isPilot001?"Resultados":"Resultados parciales",viewer:"Visor de generaciones",compare:"Comparación",live:"Partida en directo"})[view];
      document.title=title+" · "+e.name+" · Unscripted";
      const head=div("topbar",div("topbar-left",back,div("",h("h1",{tabindex:"-1"},title),note(e.name))));
      root.replaceChildren(head);
      head.querySelector("h1").focus({preventScroll:true});
      if(!training&&!results){
        stopPlayer=mountPlayer({app,root,data,params,go,head});
        return;
      }
      if(results){
        if(!done&&!e.readOnly&&!e.frozen)head.append(btn("Ver entrenamiento",()=>go("training")));
        const has=data.episodes?.length>0;
        if(has)head.append(div("actions",!e.isPilot001&&data.generationsAvailable.length>0&&btn("Comparar generaciones",()=>go("compare")),btn("▶ Ver partidas",()=>go("viewer"),true)));
        if(!rows.length){root.append(note("Aún no se ha completado ninguna generación."));return;}
        const {delta,first,last,best,shared,wins,count,peak}=s;
        const phrase=delta===null?"Todavía no hay dos medias para comparar":delta===0?"La media se mantuvo":(delta>0?"La media subió ":"La media bajó ")+n(Math.abs(delta))+(Math.abs(delta)===1?" oleada":" oleadas");
        const source=e.isPilot001?"Media histórica de las réplicas del piloto.":"Media de cada campeón en las mismas pruebas internas. Una diferencia por sí sola no demuestra aprendizaje.";
        const independent=data.independent;
        const sharing=e.isPilot001?"Consulta el informe del piloto para ver los datos históricos.":e.config.cooperation===false?"Compartir comida estaba desactivado.":(shared===null?"Sin registro de entregas.":n(shared)+(shared===1?" ración compartida":" raciones compartidas")+" en pruebas internas.")+" No se ha demostrado cooperación aprendida.";
        graph=chart(rows,e);
        root.append(div("recap",
          div("eyebrow",e.generationsCompleted+" de "+e.generationsPlanned+" generaciones"),
          h("h2",{},phrase),note(source),
          div("stats",stat("Inicio · G"+first.gen,n(first.eval?.wavesMean)),stat("Final · G"+last.gen,n(last.eval?.wavesMean)),
          stat(e.isPilot001?"Mejor media":"Mejor partida",n(peak)+" oleadas"),stat("Victorias completas",n(wins)+" de "+n(count)))),
          div("analysisGrid",div("stack",graph,note(e.isPilot001?"Las victorias del Piloto 001 corresponden a los episodios de validación histórica de las cuatro réplicas.":"Una victoria exige superar todas las oleadas con los cuatro vivos. Las victorias cuentan las pruebas internas de todas las generaciones.")),
            div("panel insights",
              h("h3",{},e.isPilot001?"Archivo del Piloto 001":best?"Mejor equipo · G"+best.gen:"Mejor equipo sin identificar"),
              note(e.isPilot001?"Hay varias réplicas. El visor conserva sus grabaciones por separado.":best?n(best.eval.wavesMean)+" oleadas de media y "+victories(best.eval.wins)+". Se priorizan las victorias y después la media de oleadas.":"No hay un campeón histórico registrado."),
              h("h3",{},"Cooperación"),note(sharing),
              h("h3",{},"Evaluación independiente"),note(independent?"G"+independent.generation+" · "+n(independent.mean)+" oleadas de media y "+victories(independent.wins)+" en "+independent.valid+" casos reservados.":e.isPilot001?"Consulta el informe histórico en los detalles avanzados.":"Sin evaluación independiente vinculada a este experimento."))),
          h("details",{class:"advanced-box"},h("summary",{},"Detalles avanzados e informes"),
            div("actions advanced-inner",btn("Laboratorio científico",()=>app.openLab(id)),btn("Informe y exportación",()=>app.openReport(id)),
            !e.isPilot001&&btn("Simulador avanzado",()=>app.openSimulation(id)))));
        return;
      }
      let busy=false,version=-1;
      const count=h("h2",{}),state=div("eyebrow"),bar=h("progress",{"aria-label":"Generaciones completadas",max:e.generationsPlanned});
      const stats=div("stats"),controls=div("actions"),plot=div(""),hint=note("");
      root.append(div("recap",state,count,bar,stats),div("controlRow",controls,hint),plot);
      async function control(action){
        if(busy)return;
        busy=true;
        controls.querySelectorAll("button").forEach(b=>b.disabled=true);
        hint.textContent="Aplicando cambios…";
        try{
          const r=await api.controlExperiment(id,action);
          if(!disposed){
            if(r.checkpointSaved)toast("Progreso guardado en Mis experimentos.");
            go("training");
          }
        }catch(err){
          busy=false;toast(err.message,{error:true});
          if(!disposed)go("training");
        }
      }
      let previous="";
      async function refresh(initial){
        try{
          const cur=initial||await api.getExperiment(id);
          if(disposed)return;
          const exp=cur.experiment,t=cur.training;
          if(exp.status==="completed")return go("results");
          const running=t?.state==="running",saved=exp.resumable;
          const status=!t&&exp.status==="running"?"Interrumpido":TRAINING_STATES[exp.status]||exp.status;
          const g=exp.generationsCompleted;
          if(version!==g){
            const r=completedRows(initial?rows:(await api.getMetrics(id)).generations,g);
            if(disposed)return;
            graph?._destroy?.();graph=chart(r,exp);plot.replaceChildren(graph);
            version=r.length;
            const summary=summarize(r,exp);
            stats.replaceChildren(stat("Tiempo transcurrido",div("elapsed")),stat("Tiempo restante estimado",div("eta")),
              stat("Mejor partida",n(summary.peak),"Oleadas en pruebas internas"),
              stat("Media de la población",n(summary.last?.train?.wavesMean),summary.last?"Oleadas al entrenar · G"+summary.last.gen:"Esperando la primera generación"));
            stats.dataset.wall=r.at(-1)?.wallSeconds??"";
          }
          state.textContent=status;
          count.textContent=version+" de "+exp.generationsPlanned+" generaciones completadas";
          bar.value=version;
          stats.querySelector(".elapsed").textContent=formatDuration(t?.elapsedSeconds??(stats.dataset.wall?Number(stats.dataset.wall):null));
          stats.querySelector(".eta").textContent=running?formatDuration(t.etaSeconds):"—";
          if(!busy&&previous!==status+!!g+saved){
            previous=status+!!g+saved;
            controls.replaceChildren();
            if(running)controls.append(btn("Pausar y guardar",()=>control("pause_training"),true),
              btn("Detener y guardar",()=>control("stop_and_save")),btn("Ver en directo",()=>go("live")));
            else if(exp.status!=="saving"){
              if(saved||!g)controls.append(btn(saved?"Reanudar":"Iniciar",()=>control(saved?"resume_training":"start"),true));
              if(g)controls.append(btn("Resultados parciales",()=>go("results")));
            }
            hint.textContent=t?.error||(running?"Al terminar se abrirán los resultados.":saved?"Puedes continuar desde el último guardado.":g?"No hay un guardado para reanudar.":"");
          }
        }catch(err){if(!disposed){state.textContent="Conexión interrumpida. Reintentando…";previous="";}}
        if(!disposed)timer=setTimeout(refresh,1000);
      }
      refresh(data);
    }catch(err){if(!disposed)root.replaceChildren(note(err.message),btn("Mis experimentos",()=>app.navigate("history")));}
  }
  return {mount,unmount};
}
