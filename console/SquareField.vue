<script setup lang="ts">
import {region} from './region'
import {computed} from 'vue'
import {ui} from './locale'
// The same squares as on the map: one square is one parcel, until there are too many to count by eye.
const props=defineProps<{groups:{title:string,count:number,look:'line'|'late'|'ink'|'soft'|'open'}[]}>()
const shown=computed(()=>props.groups.filter(g=>g.count>0))
const total=computed(()=>shown.value.reduce((n,g)=>n+g.count,0))
const unit=computed(()=>Math.max(1,Math.ceil(total.value/120)))
</script>
<template>
<div class="field-of">
 <div class="squares" aria-hidden="true"><template v-for="g in shown" :key="g.title"><i v-for="n in Math.ceil(g.count/unit)" :key="n" :class="g.look"></i></template></div>
 <ul><li v-for="g in shown" :key="g.title"><i aria-hidden="true" :class="g.look"></i>{{ui(g.title)}} <b>{{g.count.toLocaleString(region.locale)}}</b></li><li v-if="unit>1" class="unit">{{ui(`一格约 ${unit} 件`)}}</li></ul>
</div>
</template>
<style scoped>
.squares{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0 10px}
i{display:block;flex:none;width:14px;height:14px;border-radius:3px;background:var(--ink)}
i.line{background:var(--back)}i.soft{background:#9fb3d9}i.late{background:var(--late)}i.open{background:white;border:2px solid var(--off)}
ul{display:flex;flex-wrap:wrap;gap:3px 20px;margin:0;padding:0;list-style:none;color:var(--sub)}
li{display:flex;align-items:center;gap:7px}li i{width:10px;height:10px;border-radius:2px}
b{font:600 16px/1.4 var(--num);color:var(--ink)}
</style>
