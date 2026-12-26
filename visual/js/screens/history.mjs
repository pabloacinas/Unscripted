import {api} from "../api.mjs";
import {TRAINING_STATES} from "../constants.mjs";
import {el as h} from "../ui_helpers.mjs";

export function createHistoryScreen(root, app) {
  async function mount() {
    const list=h("div",{class:"shelf"},"Buscando experimentos…");
    const btn=(text,fn,primary=false)=>h("button",{class:"btn"+(primary?" btn-primary":""),onClick:fn},text);
    root.replaceChildren(h("header",{class:"topbar"},
      h("div",{class:"topbar-left"},btn("← Menú",()=>app.navigate("menu")),h("h1",{},"Mis experimentos")),
      btn("+ Nuevo experimento",()=>app.navigate("new"),true)),list);
    try {
      const [{experiments},health]=await Promise.all([api.listExperiments(),api.health()]);
      if(!experiments.length){list.textContent="Aún no tienes experimentos. Crea el primero para empezar.";return;}
      list.replaceChildren(...experiments.map(e=>{
        const active=health.activeExperimentId===e.id;
        const partial=!e.frozen&&!e.readOnly&&e.status!=="completed";
        const status=!active&&e.status==="running"?"Interrumpido":TRAINING_STATES[e.status]||e.status;
        const go=view=>()=>app.journey(e.id,view);
        const date=e.createdAt?new Date(e.createdAt).toLocaleString("es-ES",{dateStyle:"medium",timeStyle:"short"}):"Fecha sin registrar";
        return h("article",{class:"panel shelfRow"},
          h("div",{},h("h2",{},e.name),h("small",{},date)),
          h("div",{},h("strong",{},status),h("p",{},e.generationsCompleted+" / "+e.generationsPlanned+" generaciones")),
          h("div",{},h("small",{},e.isPilot001?"Mejor registro":"Mejor partida"),h("p",{},e.generationsCompleted?e.bestWaves+" oleadas":"Pendiente")),
          h("div",{class:"actions"},partial&&btn(active?"Ver progreso":e.resumable?"Continuar":"Abrir",go("training"),true),
          e.generationsCompleted>0&&btn("Resultados",go("results"),!partial),
          e.generationsCompleted>0&&btn("Visor",go("viewer"))));
      }));
    }catch(err){list.replaceChildren(err.message,btn("Reintentar",mount));}
  }
  return {mount};
}
