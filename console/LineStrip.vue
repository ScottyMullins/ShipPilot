<script setup lang="ts">
import {nextTick,ref,watch} from 'vue'
import {ui} from './locale'
import type {Tab} from './line'
const props=defineProps<{tabs:Tab[],label:string}>()
defineEmits<{pick:[tab:Tab]}>()
const strip=ref<HTMLElement>()
// On a narrow screen the line runs past the edge, so keep the present stop in sight.
watch(()=>props.tabs.find(t=>t.current&&!t.fixed)?.key,async()=>{
 await nextTick()
 const box=strip.value,stop=box?.querySelector<HTMLElement>('.node.on:not(.fixed)')
 if(box&&stop)box.scrollLeft=stop.offsetLeft-(box.clientWidth-stop.offsetWidth)/2
},{immediate:true})
</script>

<template>
<nav ref="strip" class="panels" :aria-label="String(ui(label))">
 <component v-for="tab in tabs" :is="tab.fixed?'span':'button'" :key="tab.key" class="node" :class="{zone:tab.zone,on:tab.current,fixed:tab.fixed}" :data-tone="tab.tone"
  :data-panel="tab.panel" :data-desk="tab.desk" :aria-current="tab.current?'page':undefined" @click="!tab.fixed&&$emit('pick',tab)">
  <i class="dot" aria-hidden="true"></i><span class="label">{{ui(tab.name)}}</span><b v-if="tab.load?.count" class="load" :class="{late:tab.load.late}">{{tab.load.count}}</b>
 </component>
</nav>
</template>

<style scoped>
.panels{position:relative;display:flex;flex-wrap:nowrap;align-items:flex-start;gap:0;margin:0;padding:14px clamp(12px,2.2vw,36px) 12px;overflow-x:auto;scrollbar-width:none;background:white;border-bottom:1px solid var(--edge)}
.panels::-webkit-scrollbar{display:none}
.node{--c:var(--out);position:relative;flex:0 1 auto;min-width:104px;max-width:176px;display:grid;grid-template-columns:auto auto;grid-template-rows:22px auto;justify-content:center;align-items:center;gap:7px 5px;padding:0 6px;border:0;border-radius:0;background:none;color:var(--sub);font-size:14px;line-height:1.25;font-weight:500;text-align:center}
.node[data-tone=back]{--c:var(--back)}.node[data-tone=depot]{--c:var(--depot)}.node[data-tone=base]{--c:var(--base)}
.node::before{content:"";position:absolute;top:8px;left:0;right:0;height:6px;background:var(--c)}
.node:first-child::before{left:50%}.node:last-child::before{right:50%}.node:only-child::before{display:none}
.dot{position:relative;grid-column:1/-1;justify-self:center;width:20px;height:20px;border-radius:50%;background:white;border:5px solid var(--c);transition:transform .15s}
html .panels .label{min-width:0;overflow-wrap:break-word}
html:lang(zh-CN) .panels .label{white-space:nowrap}
.node:not(.fixed):hover{background:none;color:var(--ink)}
.node:not(.fixed):hover .dot{transform:scale(1.2)}
.node.on{color:var(--ink);font-weight:700}
.node.on .dot{background:var(--c);box-shadow:0 0 0 3px white,0 0 0 6px color-mix(in srgb,var(--c) 32%,white)}
.load{font:600 13px/1 var(--num);color:var(--sub);background:var(--calm-bg);border-radius:4px;padding:3px 5px}
.load.late{color:white;background:var(--late)}
.zone{min-width:88px}
.zone .dot{display:none}
.zone .label{position:relative;grid-column:1/-1;justify-self:center;padding:0 11px;height:24px;line-height:20px;border:2px solid var(--c);border-radius:12px;background:white;color:var(--c);font-size:13px;font-weight:600;white-space:nowrap}
.zone .load{grid-column:1/-1;justify-self:center}
.zone:not(.fixed):hover .label,.zone.on .label{background:var(--c);color:white}
.node:focus-visible{outline:3px solid var(--focus);outline-offset:-1px;border-radius:6px}
@media(max-width:940px){.panels{padding-block:10px 9px}.node{min-width:88px;padding-inline:6px;font-size:13px}.zone{min-width:72px}}
</style>
