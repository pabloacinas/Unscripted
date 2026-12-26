export const number = n => Number.isFinite(n) ? n.toLocaleString("es-ES",{maximumFractionDigits:Math.abs(n)>0&&Math.abs(n)<0.01?4:2}) : "—";

export function summarize(rows,exp){
  const first=rows[0],last=rows.at(-1);
  const a=first?.eval?.wavesMean,b=last?.eval?.wavesMean;
  const delta=Number.isFinite(a)&&Number.isFinite(b)&&rows.length>1 ? +(b-a).toFixed(4) : null;
  const sum=(field,key)=>rows.length&&rows.every(r=>Number.isFinite(r[field]?.[key])) ?
    rows.reduce((n,r)=>n+r[field][key],0) : null;
  const peaks=rows.map(r=>r.eval?.wavesBest).filter(Number.isFinite);
  return {first,last,delta,peak:peaks.length?Math.max(...peaks):null,
    best:rows.find(r=>r.gen===exp.bestHistoricalGen),
    wins:sum("eval","wins"),count:sum("eval","validEpisodes"),shared:sum("sharedFood","effective")};
}

export function pairedCase(exp,left,right){
  const c=exp.config;
  const side=g=>g==="random"?{kind:"random",cooperation:c.cooperation}:
    {kind:"champion",experimentId:exp.id,generation:g,cooperation:c.cooperation};
  return {left:side(left),right:side(right),scenarioId:c.scenarioId,difficulty:c.difficulty,
    wavesTarget:c.wavesTarget,cooperation:c.cooperation,seed:(Number(c.seed)+100003)>>>0};
}

// A generation may finish between the status request and the metrics request.
export function completedRows(rows, count) {
  return rows.filter(row => row.gen < count);
}
