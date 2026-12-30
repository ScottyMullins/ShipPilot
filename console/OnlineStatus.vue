<script lang="ts">
// Kept in memory across navigation between account settings and the operational desks.
let unreachable=false
</script>
<script setup lang="ts">
import {onMounted,onUnmounted,ref} from 'vue'
import {language} from './locale'
import {invalidate,principal,pollingAllowed} from './identity'

// A restored network interface does not prove that the warehouse server is reachable.
// Only the read-only identity handshake may clear the offline warning.
const state=ref<'up'|'checking'|'down'>(navigator.onLine&&!unreachable?'up':'down')
let active:AbortController|undefined
let timer=0
function stop(){
  window.clearTimeout(timer)
  active?.abort()
  active=undefined
}
function disconnected(){
  stop()
  unreachable=true
  state.value='down'
  timer=window.setTimeout(check,12000)
}
async function check(){
  if(active)return
  if(!navigator.onLine){disconnected();return}
  const owner=principal.value
  if(state.value!=='up')state.value='checking'
  const current=active=new AbortController()
  const timeout=window.setTimeout(()=>current.abort(),8000)
  try {
    const response=await fetch('/identity/status',{cache:'no-store',redirect:'error',signal:current.signal})
    const info=response.ok&&await response.json()
    if(current!==active)return
    if(info.hosted!==true||info.secure!==true||info.setup!==false)throw Error()
    unreachable=false
    state.value='up'
    if(owner&&owner===principal.value&&pollingAllowed()&&info.user?.username!==owner.username)invalidate()
  } catch {
    if(current===active){unreachable=true;state.value='down'}
  } finally {
    window.clearTimeout(timeout)
    if(current===active){
      active=undefined
      window.clearTimeout(timer)
      timer=window.setTimeout(check,state.value==='up'?45000:12000)
    }
  }
}
onMounted(()=>{
  window.addEventListener('offline',disconnected)
  window.addEventListener('online',check)
  if(state.value==='down'){unreachable=true;void check()}
  else timer=window.setTimeout(check,45000)
})
onUnmounted(()=>{
  stop()
  window.removeEventListener('offline',disconnected)
  window.removeEventListener('online',check)
})
</script>
<template>
 <div class="link-status" role="status" data-testid="online-status" :data-state="state" data-verbatim>
   <span class="link-dot"></span>
   <span v-if="state==='up'">{{language==='en'?'Online · Simulated data':'已联网 · 模拟数据'}}</span>
   <template v-else>
     <span>{{language==='en'?'Connection lost. Check the last save before resubmitting.':'连接中断。请先核对上次保存结果，再决定是否重新提交。'}}</span>
     <button type="button" data-testid="online-check" :disabled="state==='checking'" @click="check">{{state==='checking'?(language==='en'?'Checking…':'正在检查…'):(language==='en'?'Check connection':'检查连接')}}</button>
   </template>
 </div>
</template>
<style scoped>
.link-status{display:flex;align-items:center;gap:7px;color:var(--teal);font-size:13px;font-weight:600;line-height:1.4;margin-right:auto;min-width:0}
.link-dot{width:8px;height:8px;flex:none;border-radius:50%;background:currentColor}
.link-status:not([data-state=up]){color:var(--wait);background:var(--wait-bg);flex-wrap:wrap;padding:6px 10px;border-radius:6px;flex-basis:100%;margin-block:6px}
.link-status span:not(.link-dot){flex:1 1 130px}
#app .link-status button{color:inherit;font:inherit;background:transparent;border:0;padding:6px 4px;text-decoration:underline;cursor:pointer}
#app .link-status button:disabled{cursor:wait}
@media(max-width:760px){.link-status{font-size:12px}}
</style>
