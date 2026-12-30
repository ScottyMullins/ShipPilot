<script setup lang="ts">
import {region} from './region'
import {computed} from 'vue'
// What a gross weight is made of. Only the goods count in a comparison, so they carry the ink.
const props=defineProps<{title:string,goods:number,parts:{title:string,g:number,odd?:boolean}[]}>()
const all=computed(()=>[{title:'商品',g:props.goods,odd:false,goods:true},...props.parts.map(p=>({...p,odd:!!p.odd,goods:false}))].filter(p=>p.g>0))
const total=computed(()=>all.value.reduce((n,p)=>n+p.g,0))
const grams=(n:number)=>n.toLocaleString(region.value.locale)+' g'
</script>
<template>
<div class="parts">
 <p><span>{{title}}</span> <b>{{grams(total)}}</b></p>
 <div class="gauge" aria-hidden="true"><i v-for="p in all" :key="p.title" :class="{goods:p.goods,odd:p.odd}" :style="{flexGrow:p.g}"></i></div>
 <ul><li v-for="p in all" :key="p.title" :class="{goods:p.goods,odd:p.odd}"><i aria-hidden="true"></i>{{p.title}} <b>{{grams(p.g)}}</b></li></ul>
</div>
</template>
<style scoped>
.parts{margin:10px 0 4px;font-size:13px;font-variant-numeric:tabular-nums}
p{display:flex;justify-content:space-between;margin:0 0 5px!important;font-size:13px;color:var(--sub)}
b{font-family:var(--num);font-weight:600;color:var(--ink)}
.gauge{display:flex;gap:2px;height:14px;border-radius:4px;overflow:hidden}
.gauge i{min-width:3px;background:var(--off)}.gauge .goods{background:var(--ink)}.gauge .odd{background:var(--late)}
ul{display:flex;flex-wrap:wrap;gap:2px 18px;margin:6px 0 0;padding:0;list-style:none;color:var(--sub)}
li{display:flex;align-items:center;gap:6px}li i{width:9px;height:9px;border-radius:2px;background:var(--off)}li.goods i{background:var(--ink)}li.odd i{background:var(--late)}
</style>
