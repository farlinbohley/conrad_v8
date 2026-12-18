const data=require('fs').readFileSync(0,'utf8').trim().split('\n');
const model=require('../prototype/engine.js')(require('../prototype/packed.json'));
const result=data.map(line=>{
  const row=line.trim().split(/\s+/),q=row.map(Number);
  return model.every({time:q.slice(0,6),temp:q[6],ph:q[7],ec:q[8],rain:q[9]?q.slice(10,14):null,
    lat:q[14],lon:q[15],code:row[16]}).join(' ');
});
process.stdout.write(result.join('\n')+'\n');
