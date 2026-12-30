<script setup lang="ts">
import {region} from './region'
import {computed} from 'vue'
import {ui} from './locale'
// Two weights on one ruler, with the difference between them filled in.
const props=defineProps<{from:number,to:number,fromName:string,toName:string}>()
const top=computed(()=>{const m=Math.max(props.from,props.to,1),unit=10**Math.floor(Math.log10(m));return [1,1.5,2,3,4,5,6,8,10].map(k=>k*unit).find(v=>v>=m*1.08)||m*1.2})
const ticks=computed(()=>Array.from({length:6},(_,i)=>Math.round(top.value/5*i)))
const at=(n:number)=>(n/top.value*100)+'%'
const low=computed(()=>Math.min(props.from,props.to)),high=computed(()=>Math.max(props.from,props.to))
const marks=computed(()=>[{title:props.fromName,value:props.from},{title:props.toName,value:props.to}].sort((a,b)=>a.value-b.value))
</script>
<template>
<div class="ruler">
 <div class="names"><span v-for="(m,i) in marks" :key="m.title" :class="i?'high':'low'" :style="i?{left:at(m.value)}:{right:`calc(100% - ${at(m.value)})`}">{{ui(m.title)}} <b>{{m.value.toLocaleString(region.locale)}}</b></span></div>
 <div class="gauge"><i class="fill" :style="{left:at(low),width:at(high-low)}"></i><i v-for="t in ticks" :key="t" class="tick" :style="{left:at(t)}"></i></div>
 <div class="figures" aria-hidden="true"><span v-for="t in ticks" :key="t" :style="{left:at(t)}">{{t.toLocaleString(region.locale)}}</span></div>
</div>
</template>
<style scoped>
.ruler{margin:6px 34px 2px 8px;font:500 13px/1.4 var(--num);color:var(--sub)}
.names{position:relative;height:22px}.names span{position:absolute;white-space:nowrap;color:var(--ink)}.names .low{padding-right:6px}.names .high{padding-left:6px}
.gauge{position:relative;height:26px;border-bottom:2px solid var(--ink);background:repeating-linear-gradient(90deg,var(--control) 0 1px,transparent 1px 2%) left bottom/100% 7px no-repeat}
.tick{position:absolute;bottom:0;width:2px;height:14px;margin-left:-1px;background:var(--ink)}
.fill{position:absolute;top:0;bottom:0;background:color-mix(in srgb,var(--late) 26%,white);border:solid var(--late);border-width:0 2px}
.figures{position:relative;height:18px;margin-top:2px}.figures span{position:absolute;translate:-50% 0;white-space:nowrap}
</style>
