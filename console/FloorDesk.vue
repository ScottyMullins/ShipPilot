<script setup lang="ts">
import type {Lab,Site} from './session'
import FloorCapture from './FloorCapture.vue'
import FloorArchive from './FloorArchive.vue'
import FloorInspect from './FloorInspect.vue'
import {computed,ref,watch} from 'vue'

const props=defineProps<{lab:Lab,desk:'shipping'|'returns',panel:string,focusId?:string}>()
const emit=defineEmits<{(event:'panel',value:'capture'|'archive'|'inspect'):void}>()
const station=computed<Site>(()=>props.desk==='shipping'?'ST-03':'RC-02')
const target=ref(props.focusId),recent=ref(''),evidence=ref('')
watch(()=>props.focusId,id=>{target.value=id;evidence.value=''})
function inspect(id:string,eid:string){
 target.value=id;evidence.value=eid
 emit('panel','inspect')
}
</script>

<template>
<div class="floor" :data-station="station">
 <FloorCapture v-if="panel==='capture'" :trial="lab.trial" :key="station" :station="station" :focus-id="target"
   @archive="id=>{recent=id;emit('panel','archive')}"/>
 <FloorArchive v-else-if="panel==='archive'" :key="station" :station="station" :highlight="recent"
   @inspect="inspect" @capture="emit('panel','capture')"/>
 <FloorInspect v-else-if="panel==='inspect'&&station==='RC-02'" :key="target"
   :focus-id="target" :evidence="evidence" @capture="rid=>{target=rid;emit('panel','capture')}"/>
</div>
</template>

<style scoped>
.floor{min-width:0;color:var(--ink);overflow-wrap:anywhere}
.floor :deep(section){min-width:0;border-radius:10px;padding:var(--pad)}
.floor :deep(.spread){display:flex;flex-wrap:wrap;align-items:center;gap:10px;justify-content:space-between}
.floor :deep(.flow){display:grid;grid-template-columns:minmax(0,1fr);gap:14px;min-width:0;align-content:start}
.floor :deep(.field){display:grid;grid-template-columns:minmax(0,1fr);gap:5px;font-size:13px;color:var(--sub);min-width:0}
.floor :deep(.field input),.floor :deep(select){width:100%;min-width:0;border:1px solid var(--control);padding:9px 11px;font:14px/1.5 inherit;font-family:inherit;font-size:14px;border-radius:6px;color:var(--ink);background:white}
.floor :deep(input:disabled){background:var(--calm-bg);color:var(--sub)}
.floor :deep(button){min-height:40px;line-height:1.4;word-break:normal}
.floor :deep(.code){font-family:var(--mono);font-variant-numeric:tabular-nums}
.floor :deep(.quiet-link){border:0;padding:4px 2px;background:none;color:var(--teal);text-decoration:underline;text-underline-offset:4px;font-weight:600}
.floor :deep(.note-box){background:var(--calm-bg);border-radius:6px;padding:12px 14px}
.floor :deep(.flexline){display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.floor :deep(.notice),.floor :deep(.warning){margin:0}
.floor :deep(.strong){font-size:18px;color:var(--ink);font-weight:650}
.floor :deep(.details-fields){margin-top:12px}
.floor :deep(select:focus-visible){outline:3px solid var(--focus);outline-offset:2px}
</style>
