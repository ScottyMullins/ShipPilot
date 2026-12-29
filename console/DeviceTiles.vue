<script setup lang="ts">
import {deviceNames} from './manage'
defineProps<{serials:Record<string,string>,faults?:string[]}>()
const shapes:Record<string,string>={
 top:'M3 8h11v8H3zM14 10l6-3v10l-6-3M8 4v4',side:'M3 8h11v8H3zM14 10l6-3v10l-6-3',
 scale:'M4 19h16l-2-7H6zM5 12h14M12 12V7M8 7h8',scanner:'M4 5v14M7 5v14M10.500 5v14M13 5v14M17 5v14M20 5v14',
}
</script>
<template>
<ul class="tiles">
 <li v-for="(serial,key) in serials" :key="key" :class="{fault:faults?.includes(String(key))}">
  <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="shapes[key]"/></svg>
  <b>{{deviceNames[key as keyof typeof deviceNames]||key}}</b><small>{{serial}}</small>
  <span>{{faults?.includes(String(key))?'待排查':'无异常'}}</span>
 </li>
</ul>
</template>
<style scoped>
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:10px;margin:14px 0;padding:0;list-style:none}
li{position:relative;display:grid;gap:1px;padding:12px;border:1px solid var(--edge);border-radius:10px;font-size:14px}
svg{width:30px;height:30px;margin-bottom:6px;fill:none;stroke:var(--teal);stroke-width:1.700;stroke-linecap:round;stroke-linejoin:round}
small{font:500 13px/1.4 var(--num);color:var(--sub);overflow-wrap:anywhere}
span{position:absolute;top:12px;right:12px;display:flex;align-items:center;gap:6px;font-size:12px;color:var(--sub)}
span::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--out)}
.fault{border-color:var(--late);background:var(--wait-bg)}.fault svg{stroke:var(--late-ink)}.fault span{color:var(--late-ink);font-weight:600}.fault span::before{background:var(--late)}
</style>
