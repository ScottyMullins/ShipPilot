<script setup lang="ts">
import {ui} from './locale'
// The same line as on the start page: a parcel leaves, reaches the customer and may come back.
const out=['下单','装箱','封存'],back=['售后','收件','风控']
</script>
<template>
<svg class="loop" viewBox="0 0 330 280" fill="none" role="img" :aria-label="String(ui('包裹从出库到退回的线路'))">
 <path class="out" d="M34 78H226"/><path class="far" d="M226 78C318 78 318 202 226 202"/><path class="back" d="M226 202H34"/>
 <g v-for="(name,i) in out" :key="name"><circle class="stop" :cx="34+i*96" cy="78" r="9"/><text :x="34+i*96" y="50" :text-anchor="i?'middle':'start'" :dx="i?0:-9">{{ui(name)}}</text></g>
 <g v-for="(name,i) in back" :key="name"><circle class="stop blue" :cx="226-i*96" cy="202" r="9"/><text :x="226-i*96" y="236" :text-anchor="i<2?'middle':'start'" :dx="i<2?0:-9">{{ui(name)}}</text></g>
 <circle class="customer" cx="295" cy="140" r="30"/><text class="who" x="295" y="145" text-anchor="middle">{{ui('客户')}}</text>
 <rect class="box" x="-8" y="-8" width="16" height="16" rx="3"/>
</svg>
</template>
<style scoped>
.loop{display:block;overflow:visible}
path{stroke-width:9;stroke-linecap:round}.out{stroke:#31a892}.back{stroke:#6f8fdc}.far{stroke:#4c5d78;stroke-dasharray:.1 17}
.stop{fill:var(--rail);stroke:#31a892;stroke-width:5}.stop.blue{stroke:#6f8fdc}
.customer{fill:var(--rail);stroke:#4c5d78;stroke-width:3}
text{fill:#e7edf5;font:600 14px var(--sans)}.who{font-size:12px}
.box{fill:#f0a040;stroke:var(--rail);stroke-width:2;offset-path:path("M34 78H226C318 78 318 202 226 202H34");offset-rotate:0deg;animation:travel 15s cubic-bezier(.45,.05,.55,.95) infinite}
@keyframes travel{0%{offset-distance:0%}92%,100%{offset-distance:100%}}
@media(prefers-reduced-motion:reduce){.box{animation:none;offset-distance:33%}}
</style>
