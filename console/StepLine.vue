<script setup lang="ts">
import {ui} from './locale'
import type {Leg} from './line'
// The way one parcel or case has come so far, drawn like the map: solid behind it, open ahead.
defineProps<{steps:Leg[],small?:boolean}>()
</script>
<template>
<ol class="steps-line" :class="{small}">
 <li v-for="step in steps" :key="step.title" :class="step.state" :data-tone="step.tone" :aria-current="step.state==='now'||step.state==='late'?'step':undefined">
  <i aria-hidden="true"></i><span><b>{{ui(step.title)}}</b><small v-if="step.at">{{step.at}}</small></span>
 </li>
</ol>
</template>
<style scoped>
.steps-line{isolation:isolate;display:flex;list-style:none;margin:0;padding:0;min-width:0}
li{--c:var(--out);position:relative;flex:1 1 0;min-width:0;display:grid;align-content:start;justify-items:center;gap:6px;text-align:center;font-size:13px;line-height:1.3;color:var(--ink)}
li[data-tone=back]{--c:var(--back)}
li::before{content:"";position:absolute;top:7px;left:-50%;width:100%;height:5px;background:var(--c)}
li:first-child::before{display:none}
li.next::before{background:var(--edge)}
i{position:relative;z-index:1;width:19px;height:19px;border-radius:50%;background:var(--c);border:5px solid var(--c)}
.now i,.late i{background:white;box-shadow:0 0 0 3px white,0 0 0 6px color-mix(in srgb,var(--c) 28%,white)}
.late i{border-color:var(--late);box-shadow:0 0 0 3px white,0 0 0 6px color-mix(in srgb,var(--late) 30%,white)}
.next i{background:white;border-color:var(--off)}
b{display:block;font-weight:600}.next b{font-weight:500;color:var(--sub)}
small{font:500 12px/1.4 var(--num);color:var(--sub);letter-spacing:0}
.small{padding:3px 0}
.small li{flex:0 0 20px;gap:0;justify-items:start}.small li:last-child{flex-basis:11px}.small span{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.small i{width:9px;height:9px;border-width:2px}.small li::before{top:3px;left:-20px;width:20px;height:3px}
.small :is(.now,.late) i{width:11px;height:11px;margin:-1px;border-width:3px;box-shadow:none}
@media(max-width:360px){li{font-size:11px;letter-spacing:-.02em}}
</style>
