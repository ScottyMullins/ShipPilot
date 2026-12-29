<script setup lang="ts">
import {computed} from 'vue'
import {ui} from './locale'
import {board,checked,elapsed,loads,notes,stale,stopsOf,type Stop,type Waiting} from './line'
import {allowed,available,type Desk,type Tone} from './workbench'
const props=defineProps<{system:Record<string,string>}>()
const emit=defineEmits<{open:[desk:Desk,panel:string,id?:string],account:[panel:string]}>()
const ways:Record<Tone,string>={out:'出库方向',back:'退回方向',depot:'管理',base:'系统'}
const stops=computed(()=>stopsOf())
const rows=computed(()=>(['out','back','depot','base'] as Tone[]).map(tone=>({tone,stops:tone==='base'
 ?Object.entries(props.system).map(([panel,name],i)=>({id:'base-'+panel,panel,name,code:'D'+(i+1),tone,open:true,desk:undefined}))
 :stops.value.filter(s=>s.tone===tone)})).filter(r=>r.stops.length))
const open=computed(()=>stops.value.filter(s=>s.open||loads.value[s.id]))
const total=computed(()=>open.value.reduce((n,s)=>n+(loads.value[s.id]?.count||0),0))
const late=computed(()=>open.value.reduce((n,s)=>n+(loads.value[s.id]?.late||0),0))
const entry=(s:{desk?:Desk,panel:string,open:boolean})=>s.open&&s.desk&&Object.keys(available(s.desk))[0]===s.panel?s.desk:undefined
const load=(id:string)=>loads.value[id]
function pick(s:{desk?:Desk,panel:string}){if(s.desk)emit('open',s.desk,s.panel);else emit('account',s.panel)}

const clock=new Intl.DateTimeFormat('zh-CN',{timeZone:'Asia/Shanghai',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})
function moment(at:string){
 const part=Object.fromEntries(clock.formatToParts(new Date(at)).map(p=>[p.type,p.value]))
 const today=clock.format(new Date(checked.value)).slice(0,5)===clock.format(new Date(at)).slice(0,5)
 return (today?'':part.month+'-'+part.day+' ')+part.hour+':'+part.minute
}
const at=(id:string)=>stops.value.find(s=>s.id===id)
// A case can also be read at the review stop, so a supervisor may follow it from there.
function place(w:Waiting):Stop|undefined{
 const here=at(w.stop)
 return here?.open?here:w.stop.startsWith('service-')?stops.value.find(s=>s.id==='risk-triage'&&s.open):undefined
}
function follow(w:Waiting){
 const s=place(w)
 if(s)emit('open',s.desk,s.panel,s.desk==='manage'||s.panel==='archive'||s.panel==='binding'?undefined:w.stop==='shipping-capture'?w.order||undefined:w.ref)
}
const shown=computed(()=>board.value.slice(0,8))
const single=computed(()=>allowed().length===1)
</script>

<template>
<div class="network" data-testid="line-map">
 <div class="intro">
  <h1><em v-if="late">{{`${late} 件快到期`}}</em> <span>{{total?`${total} 件在等处理`:'线路畅通，没有积压'}}</span></h1>
  <p class="key"><b>点一个站，进入那一步。</b><span><i class="box"></i>一格是一件</span><span><i class="box late"></i>快到期或有异常</span><span v-if="single"><i class="ring"></i>灰色的站由其他岗位处理</span></p>
  <p v-if="stale" class="warning" role="alert">部分件数没有更新，请检查网络后刷新。</p>
 </div>
 <div class="rows">
  <template v-for="row in rows" :key="row.tone">
   <div class="track" :class="{lone:row.stops.length===1}" :data-tone="row.tone">
    <span class="way">{{ways[row.tone]}}</span>
    <component v-for="stop in row.stops" :is="stop.open?'button':'span'" :key="stop.id" class="stop" :class="{shut:!stop.open,busy:load(stop.id)?.late}"
      :data-stop="stop.id" :data-desk="entry(stop)" @click="stop.open&&pick(stop)">
     <span class="pile" aria-hidden="true"><i v-for="n in Math.min(load(stop.id)?.count||0,row.tone==='depot'?10:20)" :key="n" class="box" :class="{late:n<=load(stop.id).late,more:load(stop.id).count>20&&n>15}"></i></span>
     <span class="dot" aria-hidden="true"></span>
     <span class="name"><b>{{ui(stop.name)}}</b><small><span>{{stop.code}}</span><span v-if="load(stop.id)?.count" class="count">{{`${load(stop.id).count} 件`}}</span></small></span>
    </component>
   </div>
   <div v-if="row.tone==='out'" class="bend"><span>客户</span></div>
  </template>
 </div>
 <section class="board" data-testid="line-board">
  <p v-if="!shown.length" class="clear"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12.5l5 5L20 6.5"/></svg>{{single?'你这里没有等着处理的单。':'没有等着处理的单。'}}</p>
  <template v-else>
   <div class="head" aria-hidden="true"><span>最晚处理</span><span>单号</span><span>停在</span><span>要做什么</span><span>已等</span></div>
   <component v-for="w in shown" :is="place(w)?'button':'div'" :key="w.stop+w.ref" class="due" :class="{late:w.late}" :data-waiting="w.ref" @click="follow(w)">
    <span class="when">{{w.due?moment(w.due):['TO_PACK','UPLOAD','HELD','CLAIM','INCIDENT','HANDOVER','DEVICE'].includes(w.note)?'—':'待核对'}}</span>
    <span class="ref"><b>{{w.order||w.ref}}</b></span>
    <span class="at"><i>{{at(w.stop)?.code}}</i>{{ui(at(w.stop)?.name)}}</span>
    <span class="todo"><b>{{ui(notes[w.note]?.[0])}}</b><small>{{ui(notes[w.note]?.[1])}}</small></span>
    <span class="wait">{{w.since&&checked?elapsed(w.since,checked):'—'}}</span>
   </component>
   <p v-if="board.length>shown.length" class="rest">{{`还有 ${board.length-shown.length} 件，到对应的站里查看。`}}</p>
  </template>
 </section>
</div>
</template>

<style scoped>
.network{display:grid;grid-template-columns:minmax(0,1fr);gap:22px;color:var(--ink)}
h1{font-size:30px;line-height:1.3;font-weight:700;letter-spacing:0;margin:0}
h1 em{font-style:normal;color:var(--late-ink);margin-right:.35em}
.key{display:flex;flex-wrap:wrap;gap:4px 20px;align-items:center;margin:4px 0 0;font-size:14px}
.key b{color:var(--ink)}.key span{display:inline-flex;align-items:center;gap:7px}
.box{display:block;width:10px;height:10px;border-radius:2px;background:var(--ink)}
.box.late{background:var(--late)}
.ring{width:12px;height:12px;border-radius:50%;border:3px solid var(--off)}
.rows{--w:104px;--turn:92px;--name:42px;position:relative;display:grid;gap:22px;padding:30px calc(var(--turn) + 30px) 6px 0}
html:lang(en) .rows{--name:62px}
.lone::before{display:none}
.track{--c:var(--out);position:relative;display:flex;justify-content:space-between;min-width:0}
.track[data-tone=back]{--c:var(--back);flex-direction:row-reverse}
.track[data-tone=depot]{--c:var(--depot)}.track[data-tone=base]{--c:var(--base)}
.track[data-tone=depot],.track[data-tone=base]{margin-right:calc((var(--turn) + 30px)*-1)}
.track::before{content:"";position:absolute;left:calc(var(--w)/2);right:calc(var(--w)/2);top:69px;height:10px;border-radius:5px;background:var(--c)}
.track[data-tone=back]::before{top:calc(var(--name) + 13px)}
.track[data-tone=depot]::before,.track[data-tone=base]::before{top:42px;height:6px}
.way{position:absolute;left:0;top:-27px;font-size:13px;font-weight:700;color:var(--c)}
.track[data-tone=back] .way{top:auto;bottom:0}
.track[data-tone=depot] .way,.track[data-tone=base] .way{top:-6px}
.way::after{content:" →"}.track[data-tone=back] .way::after{content:""}.track[data-tone=back] .way::before{content:"← "}
.track[data-tone=depot] .way::after,.track[data-tone=base] .way::after{content:""}
.stop{position:relative;flex:0 0 var(--w);min-width:0;display:grid;grid-template-rows:56px 28px var(--name);gap:4px;justify-items:center;padding:0;border:0;border-radius:8px;background:none;color:inherit;font-size:15px;line-height:1.3;text-align:center}
.track[data-tone=back] .stop{grid-template-rows:var(--name) 28px 56px}
.track[data-tone=back] .name{grid-row:1;align-self:end}.track[data-tone=back] .dot{grid-row:2}.track[data-tone=back] .pile{grid-row:3;align-content:start}
.track:is([data-tone=depot],[data-tone=base]) .stop{grid-template-rows:27px 28px minmax(var(--name),auto)}
.pile{width:62px;display:flex;flex-wrap:wrap-reverse;justify-content:center;align-content:flex-start;gap:3px}
.track[data-tone=back] .pile{flex-wrap:wrap}
.pile .more{opacity:.35}
.dot{align-self:center;width:26px;height:26px;border-radius:50%;background:white;border:6px solid var(--c);transition:transform .15s,box-shadow .15s}
.track:is([data-tone=depot],[data-tone=base]) .dot{width:20px;height:20px;border-width:5px}
.busy .dot{background:var(--late);border-color:white;box-shadow:0 0 0 7px color-mix(in srgb,var(--late) 24%,transparent)}
.name b{display:block;font-weight:700;overflow-wrap:anywhere}
.name small{display:flex;justify-content:center;gap:7px;font:500 13px/1.4 var(--num);letter-spacing:0;color:var(--sub)}
.name .count{color:var(--ink);font-weight:600}.busy .count{color:var(--late-ink)}
.stop:not(.shut):hover{background:none}
.stop:not(.shut):hover .dot{transform:scale(1.15)}
.stop:not(.shut):hover .name b{color:var(--c);text-decoration:underline;text-underline-offset:4px}
.shut{color:var(--sub)}.shut .dot{border-color:var(--off);width:18px;height:18px;border-width:4px}.shut .name b{font-weight:500}
.stop:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.bend{position:absolute;right:30px;top:99px;width:calc(var(--turn) + var(--w)/2 - 6px);height:calc(var(--name)*2 + 68px);border:10px dotted var(--off);border-left:0;border-radius:0 77px 77px 0}
.bend span{position:absolute;right:-37px;top:50%;translate:0 -50%;display:grid;place-items:center;width:66px;height:66px;border-radius:50%;background:white;border:3px solid var(--off);font-size:14px;font-weight:700;color:var(--ink)}
html:lang(en) .bend span{font-size:12px}
.board{padding:10px 22px 12px;border:0;border-radius:12px;background:var(--rail);color:#e7edf5;font-size:15px}
.board .head,.board .due{display:grid;grid-template-columns:116px minmax(110px,1fr) minmax(120px,1.2fr) minmax(220px,3fr) 84px;gap:14px;align-items:center;width:100%;text-align:left}
.board .head{color:var(--rail-sub);font-size:13px;padding:6px 0 8px}
.board .due{padding:9px 0;border:0;border-top:1px solid var(--rail-edge);border-radius:0;background:none;color:inherit;font-size:15px;line-height:1.4}
.board button.due:hover{background:#22344f;box-shadow:-10px 0 #22344f,10px 0 #22344f}
.board .due:focus-visible{outline:3px solid var(--focus);outline-offset:0}
.board :is(.when,.ref,.wait,i){font-family:var(--num);font-variant-numeric:tabular-nums;font-style:normal}
.board b{color:white}.board i{color:var(--rail-sub);margin-right:8px}
.board .todo{display:flex;flex-wrap:wrap;gap:0 10px;align-items:baseline}
.board .todo small{font-size:14px;font-weight:400;color:#b9c6d8;letter-spacing:0}
.board .late :is(.when,.wait){color:#ffbe62;font-weight:600}
.board .rest,.board .clear{color:var(--rail-sub);font-size:14px;margin:0;padding:8px 0 2px}
.board .rest{border-top:1px solid var(--rail-edge)}
.board .clear{display:flex;align-items:center;gap:10px;color:#e7edf5;padding:10px 0}
.clear svg{width:20px;height:20px;fill:none;stroke:#5fd0bb;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}
@media(min-width:941px) and (max-width:1240px){.rows{--w:84px;--turn:70px}.stop{font-size:14px}}
@media(max-width:940px){
 h1{font-size:23px}
 .rows{padding:0;gap:0}.bend{position:relative;inset:auto;width:auto;height:58px;border:0;border-radius:0}
 .bend::before{content:"";position:absolute;left:12px;top:0;bottom:0;border-left:8px dotted var(--off)}
 .bend span,html:lang(en) .bend span{right:auto;left:36px;width:auto;height:30px;padding:0 14px;border-radius:15px;font-size:13px}
 .track,.track[data-tone=back]{flex-direction:column;margin-right:0}
 .track:is([data-tone=depot],[data-tone=base]){margin:20px 0 0}
 .track::before,.track[data-tone=back]::before,.track[data-tone]::before{left:12px;right:auto;top:26px;bottom:26px;width:8px;height:auto}
 .way{display:none}
 .stop,.track[data-tone=back] .stop,.track[data-tone] .stop{flex:0 0 auto;width:100%;min-height:52px;grid-template:auto/32px minmax(0,1fr) auto;gap:12px;align-items:center;justify-items:start;text-align:left}
 .track[data-tone] .stop .dot{grid-area:1/1;justify-self:center}
 .track[data-tone] .stop .name{grid-area:1/2;align-self:center}
 .track[data-tone] .stop .pile{grid-area:1/3;align-content:center;justify-content:flex-end;flex-wrap:wrap}
 .name small{justify-content:flex-start}.pile i:nth-child(n+11){display:none}
 .board{padding:4px 14px 10px}.board .head{display:none}
 .board .due{grid-template-columns:minmax(0,1fr) auto;gap:2px 12px;padding:11px 0}.board .due:first-of-type{border-top:0}
 .board :is(.when,.wait){text-align:right}.board .ref{grid-area:1/1}.board .when{grid-area:1/2}.board .todo{grid-area:2/1/3/3}.board .at{grid-area:3/1;font-size:13px;color:#b9c6d8}.board .wait{grid-area:3/2;font-size:13px}
}
</style>
