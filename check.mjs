import {validateIndex,validateTrace,validateMetrics} from './visual/data.mjs';
const base=process.argv[2]||'http://127.0.0.1:8765';
async function read(path){
  const res=await fetch(base+path);
  if(!res.ok || +res.headers.get("content-length")>16777216)throw Error(path);
  return res.json();
}
const index=await read('/data/index.json');
validateIndex(index);
let traces=0,gifts=0;
for(const run of index.runs){
  validateMetrics(await read(run.metricsUrl),run);
  for(const ep of run.replays){
    const trace=await read(ep.traceUrl);
    validateTrace(trace,run,ep);
    traces++;
    for(const frame of trace.frames)for(const e of frame.events)if(e.type==='give')gifts++;
  }
}
console.log({traces,gifts});
