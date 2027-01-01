<script lang="ts">
// Kept in memory across navigation between account settings and the operational desks.
let unreachable=false
</script>
<script setup lang="ts">
import {onMounted,onUnmounted,ref} from 'vue'
import {recordProbe,observations} from './link'
import {language} from './locale'
import {invalidate,principal,pollingAllowed} from './identity'

defineProps<{business?:boolean}>()

// A restored network interface does not prove that the warehouse server is reachable.
// Only the read-only identity handshake may clear the offline warning.
const state=ref<'up'|'checking'|'down'>(navigator.onLine&&!unreachable?'up':'down')
let active:AbortController|undefined
let timer=0,misses=0
function schedule(){
 window.clearTimeout(timer)
 timer=window.setTimeout(check,state.value==='up'?45000:Math.min(60000,2000*2**Math.min(5,misses++))+Math.random()*450)
}
function stop(){
  window.clearTimeout(timer)
  active?.abort()
  active=undefined
}
function disconnected(){
  stop()
  unreachable=true
  state.value='down'
  recordProbe('offline',0)
  schedule()
}
async function check(){
  if(active||document.hidden)return
  if(!navigator.onLine){disconnected();return}
  const owner=principal.value
  const start=performance.now()
  let cause='network'
  if(state.value!=='up')state.value='checking'
  const current=active=new AbortController()
  const timeout=window.setTimeout(()=>current.abort(),8000)
  try {
    const response=await fetch('/identity/status',{headers:{'X-Link-Client':'windows'},cache:'no-store',redirect:'error',signal:current.signal})
    cause=response.ok?'invalid':String(response.status)
    const info=response.ok&&await response.json()
    if(current!==active)return
    if(info.hosted!==true||info.secure!==true||info.setup!==false)throw Error()
    recordProbe('',performance.now()-start)
    misses=0
    unreachable=false
    state.value='up'
    if(owner&&owner===principal.value&&pollingAllowed()&&info.user?.username!==owner.username)invalidate()
  } catch {
    if(current===active){recordProbe(current.signal.aborted?'timeout':cause,performance.now()-start);unreachable=true;state.value='down'}
  } finally {
    window.clearTimeout(timeout)
    if(current===active){
      active=undefined
      window.clearTimeout(timer)
      schedule()
    }
  }
}
function visibility(){if(document.hidden)stop();else void check()}
onMounted(()=>{
  document.addEventListener('visibilitychange',visibility)
  window.addEventListener('ship-network-check',check)
  window.addEventListener('offline',disconnected)
  window.addEventListener('online',check)
  if(state.value==='down')unreachable=true
  void check()
})
onUnmounted(()=>{
  window.removeEventListener('ship-network-check',check)
  document.removeEventListener('visibilitychange',visibility)
  stop()
  window.removeEventListener('offline',disconnected)
  window.removeEventListener('online',check)
})
</script>
<template>
 <div class="link-status" role="status" data-testid="online-status" :data-state="state" data-verbatim>
   <span class="link-dot"></span>
   <span v-if="state==='up'&&business">{{language==='en'?'Online':'已联网'}}</span>
   <span v-else-if="state==='up'">{{language==='en'?'Online · Simulated data':'已联网 · 模拟数据'}}</span>
   <template v-else>
     <span>{{language==='en'?'Connection lost. Check the last save before resubmitting.':'连接中断。请先核对上次保存结果，再决定是否重新提交。'}}</span>
     <button type="button" data-testid="online-check" :disabled="state==='checking'" @click="check">{{state==='checking'?(language==='en'?'Checking…':'正在检查…'):(language==='en'?'Check connection':'检查连接')}}</button>
   </template>
   <details class="link-detail" data-testid="link-details">
    <summary>{{language==='en'?'Network':'网络诊断'}}</summary>
    <div>{{language==='en'?'Successful checks':'检查通过'}} {{observations.ok}} / {{observations.tried}} · {{observations.elapsed}} ms</div>
    <div v-if="observations.issue">{{language==='en'?({offline:'Device offline',timeout:'Timed out',network:'Network or secure connection failed',invalid:'Unexpected reply'} as Record<string,string>)[observations.issue]||'HTTP '+observations.issue:({offline:'设备离线',timeout:'连接超时',network:'网络或安全连接失败',invalid:'响应格式异常'} as Record<string,string>)[observations.issue]||'HTTP '+observations.issue}}</div>
    <button type="button" @click="check">{{language==='en'?'Check now':'立即检查'}}</button>
   </details>
 </div>
</template>
<style scoped>
.link-status{display:flex;align-items:center;gap:7px;color:var(--teal);font-size:13px;font-weight:600;line-height:1.4;margin-right:auto;min-width:0}
.link-detail{font-weight:400;overflow-wrap:anywhere}.link-detail summary{cursor:pointer}.link-detail[open]{flex:1 0 100%}.link-status:has(details[open]){flex-wrap:wrap}
.link-dot{width:8px;height:8px;flex:none;border-radius:50%;background:currentColor}
.link-status:not([data-state=up]){color:var(--wait);background:var(--wait-bg);flex-wrap:wrap;padding:6px 10px;border-radius:6px;flex-basis:100%;margin-block:6px}
.link-status span:not(.link-dot){flex:1 1 130px}
#app .link-status button{color:inherit;font:inherit;background:transparent;border:0;padding:6px 4px;text-decoration:underline;cursor:pointer}
#app .link-status button:disabled{cursor:wait}
@media(max-width:760px){.link-status{font-size:12px}}
</style>
