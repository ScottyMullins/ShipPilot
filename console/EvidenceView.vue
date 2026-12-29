<script setup lang="ts">
import {computed,onMounted,onUnmounted,ref} from 'vue'
import type {RecordFile} from './chain'
import {cover,readFile} from './evidence'

// A still shows at once. The server transcodes a replay on request, so fetch it only when someone asks for it.
const props=defineProps<{title:string,query:Record<string,string>,files:RecordFile[]}>()
const names={top:'俯视录像',side:'侧视录像'}
type Angle=keyof typeof names
const still=ref(''),clip=ref(''),angle=ref<Angle|''>(''),loading=ref(false),failed=ref(false)
const has=(name:string)=>props.files.some(f=>f.name===name)
const folder=has('intake/top.ts')||has('intake/side.ts')?'intake':'clips'
const angles=(Object.keys(names) as Angle[]).filter(a=>has(folder+'/'+a+'.ts'))
const first=cover(props.files)
const message=computed(()=>failed.value?'画面读取失败，请重试或下载原片核对。':loading.value?'正在读取画面…':first||angle.value?'':'没有可预览的画面。')
let leave=new AbortController()
function clear(){
 leave.abort()
 if(clip.value)URL.revokeObjectURL(clip.value)
 clip.value='';angle.value='';loading.value=false;failed.value=false
}
async function load(name:string,show:(blob:Blob)=>void,size?:number){
 const turn=leave=new AbortController()
 loading.value=true
 try{
  const blob=await readFile('/dossier/file',{...props.query,name},turn,{},size)
  if(blob)show(blob)
 }catch{failed.value=true}
 finally{if(turn===leave)loading.value=false}
}
function play(a:Angle){
 const close=angle.value===a&&!failed.value
 clear()
 if(close)return
 angle.value=a
 void load('previews/'+(folder==='intake'?'intake-':'')+a+'.mp4',blob=>{clip.value=URL.createObjectURL(blob.slice(0,blob.size,'video/mp4'))})
}
onMounted(()=>{if(first)void load(first.name,blob=>{still.value=URL.createObjectURL(blob)},first.bytes)})
onUnmounted(()=>{clear();if(still.value)URL.revokeObjectURL(still.value)})
</script>
<template>
 <div class="footage" :aria-busy="loading">
  <div class="screen">
   <video v-if="clip" :src="clip" :aria-label="title" controls autoplay muted playsinline @error="failed=true"></video>
   <img v-else-if="still" :src="still" :alt="title" @error="failed=true">
   <p v-if="message" role="status">{{message}}</p>
  </div>
  <div v-if="angles.length" class="angles">
   <button v-for="a in angles" :key="a" type="button" :data-angle="a" :aria-pressed="angle===a" @click="play(a)">
    <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="angle===a?'M7 7h10v10H7z':'M8 5v14l11-7z'"/></svg>{{names[a]}}
   </button>
  </div>
 </div>
</template>
<style scoped>
.screen{position:relative;aspect-ratio:16/9;border-radius:6px;overflow:hidden;background:var(--rail);color:var(--rail-ink)}
.footage .screen :is(img,video){display:block;width:100%;height:100%;max-width:none;object-fit:contain}
.footage .screen p{position:absolute;inset:auto 0 0;margin:0;padding:8px 12px;font-size:13px;color:inherit;background:#102632d9}
.angles{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
.angles button{display:flex;align-items:center;gap:4px;min-height:32px;padding:4px 10px 4px 6px;font-size:13px;color:var(--teal)}
.angles button[aria-pressed=true]{border-color:var(--teal);background:var(--teal-bg);font-weight:600}
.angles svg{width:16px;height:16px;fill:currentColor}
</style>
