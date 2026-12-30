<script setup lang="ts">
import {region} from './region'
import {computed,onMounted,ref} from 'vue'
import {lean} from './line'
// Shipped on the left, returned on the right. The beam leans as far as the two weights differ.
const props=defineProps<{out?:number|null,back?:number|null,outTitle?:string,backTitle?:string,hang?:boolean}>()
const settled=ref(false)
const known=computed(()=>props.out!=null&&props.back!=null)
const gap=computed(()=>known.value?props.back!-props.out!:0)
const tilt=computed(()=>settled.value&&known.value?lean(props.out!,props.back!):0)
const drop=computed(()=>171*Math.sin(tilt.value*Math.PI/180))
const grams=(n:number)=>n.toLocaleString(region.value.locale)+' g'
const plates=computed(()=>[{key:'out',title:props.outTitle||'发出',net:props.out},{key:'back',title:props.backTitle||'退回',net:props.back}])
onMounted(()=>requestAnimationFrame(()=>{settled.value=true}))
</script>
<template>
<div class="scale" :class="{off:gap,idle:!known,hang}" data-testid="scale" :style="{'--drop':drop,'--tilt':-tilt+'deg','--needle':tilt*2.2+'deg'}">
 <p class="gap"><template v-if="!known">等两边都称重</template><template v-else-if="!gap">重量一致</template><template v-else><span>{{gap<0?'少':'多'}}</span> <strong>{{grams(Math.abs(gap))}}</strong></template></p>
 <div class="frame">
  <svg viewBox="0 0 640 84" aria-hidden="true">
   <g class="left"><path class="cord" d="M149 30L62 84M149 30L236 84"/></g><g class="right"><path class="cord" d="M491 30L404 84M491 30L578 84"/></g>
   <path class="dial" d="M301 91a64 64 0 0 0 38 0M320 88v8"/><path class="needle" d="M320 30V90"/>
   <g class="beam"><path d="M149 30H491"/><circle cx="149" cy="30" r="7"/><circle cx="491" cy="30" r="7"/></g><circle class="pivot" cx="320" cy="30" r="12"/>
  </svg>
  <div class="pans">
   <div v-for="plate in plates" :key="plate.key" class="pan" :class="plate.key"><slot :name="plate.key"><div class="plate"><span>{{plate.title}}</span><strong>{{plate.net==null?'待称重':grams(plate.net)}}</strong></div></slot></div>
  </div>
 </div>
</div>
</template>
<style scoped>
.scale{--u:calc(100cqw/640);container-type:inline-size;margin:10px 0 18px;min-width:0}
.gap{margin:0 0 4px!important;text-align:center;font:600 24px/1.25 var(--num);color:var(--ink)}
.off .gap{color:var(--late-ink)}.idle .gap{font-size:15px;font-weight:500;color:var(--sub)}
.gap strong{font-weight:700}.gap span{font-size:.78em}
.frame{--u:calc(100cqw/640);position:relative;padding-bottom:calc(var(--u)*34)}
.frame::before{content:"";position:absolute;z-index:0;left:calc(50% - var(--u)*8);width:calc(var(--u)*16);top:calc(var(--u)*30);bottom:6px;background:var(--off);clip-path:polygon(30% 0,70% 0,100% 100%,0 100%)}
.frame::after{content:"";position:absolute;left:50%;bottom:0;translate:-50% 0;width:calc(var(--u)*190);max-width:200px;height:9px;border-radius:5px;background:var(--off)}
svg{position:relative;z-index:2;display:block;width:100%;overflow:visible;pointer-events:none;fill:none;stroke-linecap:round}
.beam{stroke:var(--ink);stroke-width:9;fill:var(--ink);transform:rotate(var(--tilt));transform-origin:320px 30px}.beam circle{stroke:none}
.pivot{fill:white;stroke:var(--ink);stroke-width:7}
.cord{stroke:var(--ink);stroke-width:2}
.needle{stroke:var(--ink);stroke-width:3.5;transform:rotate(var(--needle));transform-origin:320px 30px}.off .needle{stroke:var(--late)}
.dial{stroke:var(--sub);stroke-width:2.5}
.left{transform:translateY(calc(var(--drop)*1px))}.right{transform:translateY(calc(var(--drop)*-1px))}
.pans{position:relative;z-index:1;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:calc(var(--u)*56);align-items:start}
.pan{min-width:0;transform:translateY(calc(var(--drop)*var(--u)))}.pan.back{transform:translateY(calc(var(--drop)*var(--u)*-1))}
.beam,.needle,.left,.right,.pan{transition:transform 1s cubic-bezier(.3,1.7,.45,1)}
.plate{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:0 10px;padding:12px 16px;border-radius:8px;background:white;border:1px solid var(--control)}
.plate span{font-size:14px;color:var(--sub)}
.plate strong{font:600 26px/1.25 var(--num);color:var(--ink);white-space:nowrap}
.idle :is(.beam,.pivot){stroke:var(--off)}.idle .beam circle{fill:var(--off)}.idle :is(.cord,.needle){stroke:var(--off)}
.idle .plate strong{font-size:18px}
@container (max-width:480px){.plate{padding:8px 10px}.plate strong{font-size:19px}.gap{font-size:20px}
 .hang .pans{grid-template-columns:minmax(0,1fr);gap:16px}}
</style>
