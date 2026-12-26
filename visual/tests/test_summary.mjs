import test from "node:test";
import assert from "node:assert/strict";
import {summarize,pairedCase,completedRows} from "../js/summary.mjs";
const row=(gen,wavesMean,wavesBest,wins)=>({gen,eval:{wavesMean,wavesBest,wins,validEpisodes:4},sharedFood:{effective:2}});
test("Se conserva el campeón del manifiesto aunque sea G0 y no la mayor media",()=>{
  const s=summarize([row(0,7.5,10,1),row(1,8,9,0)],{bestHistoricalGen:0});
  assert.equal(s.best.gen,0);
  assert.deepEqual([s.delta,s.peak,s.wins,s.count,s.shared],[0.5,10,1,8,4]);
});
test("Una generación no permite inferir progreso y un dato ausente no equivale a cero",()=>{
  const s=summarize([{gen:0,eval:{wavesMean:5}}],{});
  assert.deepEqual([s.delta,s.wins,s.count,s.shared,s.peak],[null,null,null,null,null]);
});
test("El azar comparte las condiciones del campeón, incluso con cooperación desactivada",()=>{
  const e={id:"test",config:{scenarioId:"rush",difficulty:"hard",cooperation:false,wavesTarget:8,seed:4294967295}};
  const p=pairedCase(e,0,"random");
  assert.equal(p.left.generation,0);
  assert.equal(p.right.kind,"random");
  assert.deepEqual([p.left.cooperation,p.right.cooperation,p.seed,p.scenarioId,p.difficulty,p.wavesTarget],[false,false,100002,"rush","hard",8]);
});

test("El avance no mezcla 18 generaciones completadas con G18",()=>{
  const rows=Array.from({length:19},(_,gen)=>row(gen,5,8,0));
  const snapshot=completedRows(rows,18);
  assert.equal(snapshot.length,18);
  assert.equal(snapshot.at(-1).gen,17);
  assert.equal(completedRows(rows,0).length,0);
  assert.equal(completedRows(rows,19).at(-1).gen,18);
});
