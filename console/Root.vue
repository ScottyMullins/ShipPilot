<script setup lang="ts">
import LanguagePicker from "./LanguagePicker.vue"
import OnlineStatus from './OnlineStatus.vue'
import {pageTitle} from "./locale"
import {deferred} from "./deferred"
import {ref,computed,onMounted,onUnmounted} from 'vue'
import {defineAsyncComponent} from 'vue'
const App=defineAsyncComponent(()=>import('./App.vue'))
let launchBusiness=openBusiness
const business=ref(false)
const BusinessDesk=deferred(()=>import('./BusinessDesk.vue'))
const Workbench=deferred(()=>import('./Workbench.vue'))
import IdentityLogin from './IdentityLogin.vue'
const IdentityAdmin=deferred(()=>import('./IdentityAdmin.vue'))
const StorageAdmin=deferred(()=>import('./StorageAdmin.vue'))
const ContinuityAdmin=deferred(()=>import('./ContinuityAdmin.vue'))
const SwitchAdmin=deferred(()=>import('./SwitchAdmin.vue'))
const FaultAdmin=deferred(()=>import('./FaultAdmin.vue'))
import {principal,enterprise,secure,can,iam,pollingAllowed,type Principal} from './identity'
import {openBusiness,request,type Lab} from './session'
import {central,learn} from './names'
import {refreshRegion,setRegion,type Region} from './region'
import {primeReceipts} from './receipts'
import LineStrip from './LineStrip.vue'
import {route,restore,allowed,go,openMap,trialEnabled,stampEnabled,chainEnabled,chainStation,hosted} from './workbench'
const loaded=ref(false),failure=ref(''),setup=ref(false),message=ref(''),lab=ref<Lab>(),account=ref('')
const online=ref(false)
const businessRole=()=>['shipping','returns','service','risk','manage'].some(can)
function profile(){business.value=false;account.value='profile';route.value=undefined}
const withStorage=computed(()=>can('accounts')&&!hosted.value&&!!lab.value?.storage)
const withContinuity=computed(()=>withStorage.value&&!!lab.value?.continuity)
const withSwitch=computed(()=>withStorage.value&&!!lab.value?.switching)
const withFault=computed(()=>withStorage.value&&!!lab.value?.faults)
const panels=computed<Record<string,string>>(()=>{
 const items:Record<string,string>={}
 if(can('accounts')){
   items.users='账号管理'
   items.roles='岗位权限'
   items.events='安全记录'
   if(withStorage.value)items.storage='备份与恢复'
   if(withContinuity.value)items.continuity='恢复核查'
   if(withSwitch.value)items.switch='升级与回滚'
   if(withFault.value)items.fault='故障与恢复'
 }
 items.profile='我的账号'
 return items
})
// The map shows the system pages. The person's own account stays in the top bar only.
const system=computed(()=>Object.fromEntries(Object.entries(panels.value).filter(([k])=>k!=='profile')))
const tabs=computed(()=>Object.entries(panels.value).map(([panel,name])=>({key:panel,panel,name,tone:'base' as const,current:panel===account.value})))
let serial=0,timer=0,lastActivity=0
function enter(){
 if(!principal.value||principal.value.must_change)return
 if(enterprise.value){
   route.value=undefined
   business.value=businessRole()
   account.value=business.value?'':can('accounts')?'users':'profile'
   pageTitle(business.value?'正式业务 · 发货留证':'账号管理 · 发货留证')
   return
 }
 const choices=allowed()
 restore()
 if(!route.value&&choices.length>1)openMap()
 else if(!route.value&&choices.length)go(choices[0])
 account.value=choices.length?'':'users'
 if(account.value)pageTitle('账号管理 · 发货留证')
}
function reset(msg=''){
 ++serial
 // A server shows its names only to people who have signed in.
 if(hosted.value)learn()
 setRegion()
 trialEnabled.value=false
 hosted.value=false
 chainEnabled.value=false
 chainStation.value=''
 stampEnabled.value=false
 business.value=false
 principal.value=undefined
 lab.value=undefined
 route.value=undefined
 message.value=msg
 failure.value=''
 account.value=''
 pageTitle('登录 · 发货留证')
 history.replaceState(null,'',location.pathname)
}
const logoutFailed=ref(false)
async function signed(user:Principal){
 logoutFailed.value=false
 failure.value=''
 const profileChange=account.value==='profile'&&principal.value?.username===user.username
 const batch=++serial
 message.value=''
 setup.value=false
 principal.value=user
 if(user.must_change)return
 try{
   const [snapshot,settings]:[Lab,Region]=await Promise.all([request('/lab/state'),request('/region')])
   if(batch===serial&&!enterprise.value)await primeReceipts().catch(()=>{})
   if(batch!==serial)return
   setRegion(settings)
   learn(snapshot.names)
   trialEnabled.value=!!snapshot.trial&&!!snapshot.storage
   hosted.value=online.value=!!snapshot.hosted
   chainEnabled.value=!!snapshot.chain
 chainStation.value=snapshot.chain_station||''
   stampEnabled.value=!!snapshot.faults&&!!snapshot.storage
   attempts=0
   lab.value=snapshot
   if(!profileChange)enter()
   if(launchBusiness&&!enterprise.value){
     launchBusiness=false
     business.value=!!snapshot.storage&&!snapshot.chain_station&&['shipping','returns','service','risk','manage'].some(can)
   }
 }catch(error){
   if(batch!==serial)return
   if(!(error instanceof Error&&error.message==='REGION_ZONE_UNSUPPORTED'))scheduleReconnect()
   failure.value=error instanceof Error&&error.message==='REGION_ZONE_UNSUPPORTED'
     ?'当前浏览器不支持仓库时区。请更新浏览器，或请主管在其他设备上选择兼容的时区，然后重新连接。'
     :online.value?'无法确认登录状态，请检查工作台连接。':'工作台未加载，请检查启动窗口后重试。'
 }
}
let reconnectTimer=0, attempts=0
function reconnect(){
 if(failure.value&&!logoutFailed.value&&navigator.onLine&&!document.hidden)retry()
}
function scheduleReconnect(){
 window.clearTimeout(reconnectTimer)
 if(location.protocol!=='https:'||logoutFailed.value)return
 reconnectTimer=window.setTimeout(()=>{
   if(!failure.value||logoutFailed.value)return
   if(!navigator.onLine||document.hidden)scheduleReconnect()
   else reconnect()
 },Math.min(60,2**Math.min(6,++attempts))*1000+Math.random()*450)
}
async function boot(){
 failure.value=''
 try{
   const resp=await fetch('/identity/status',{cache:'no-store',signal:AbortSignal.timeout(18000),redirect:'error'})
   if(!resp.ok)throw Error()
   const status=await resp.json()
   if(typeof status.secure!=='boolean')throw Error()
   secure.value=status.secure
   enterprise.value=status.enterprise===true
   online.value=secure.value&&status.hosted===true
   if(secure.value){
     sessionStorage.removeItem('demo')
     setup.value=status.setup
     learn(status.names)
     central.value=!!status.central
     pageTitle('登录 · 发货留证')
     if(status.user)await signed(status.user)
   }
   loaded.value=true
 }catch{failure.value='无法确认登录状态，请检查工作台连接。';scheduleReconnect()}
}
function expired(){reset('登录状态已变化，请重新登录。')}
async function logout(){
 try{await iam('logout');reset('已安全退出。')}
 catch{if(principal.value){logoutFailed.value=true;failure.value='退出未完成，请保持工位有人值守，检查连接后重试。'}}
}
function activity(event:Event){
 // pointerdown / keydown precedes the click. An exit must never race a keepalive.
 if(!secure.value||!pollingAllowed()||Date.now()-lastActivity<60000)return
 if(event.target instanceof Element&&event.target.closest('[data-session-exit]'))return
 lastActivity=Date.now()
 void request('/lab/state',{'X-Active':'1'}).catch(()=>{})
}
function pop(){if(secure.value)enter()}
function checkRegion(){
 if(secure.value&&lab.value&&!document.hidden&&pollingAllowed())void refreshRegion()
}
function retry(){window.clearTimeout(reconnectTimer);if(principal.value)void signed(principal.value);else void boot()}
onMounted(()=>{
 window.addEventListener('online',reconnect)
 window.addEventListener('identity-ended',expired)
 window.addEventListener('popstate',pop)
 window.addEventListener('pointerdown',activity)
 window.addEventListener('keydown',activity)
 document.addEventListener('visibilitychange',checkRegion)
 window.addEventListener('online',checkRegion)
 timer=window.setInterval(()=>{
   if(secure.value&&pollingAllowed())void iam('me').catch(()=>{})
   checkRegion()
 },12000)
 void boot()
})
onUnmounted(()=>{
 window.clearTimeout(reconnectTimer)
 window.removeEventListener('online',reconnect)
 window.removeEventListener('identity-ended',expired)
 window.removeEventListener('popstate',pop)
 window.removeEventListener('pointerdown',activity)
 window.removeEventListener('keydown',activity)
 document.removeEventListener('visibilitychange',checkRegion)
 window.removeEventListener('online',checkRegion)
 clearInterval(timer)
})
</script>
<template>
 <main v-if="failure" role="alert"><LanguagePicker/> {{failure}} <button v-if="!principal||!logoutFailed" data-testid="wh-reconnect" @click="retry">重新连接</button> <button v-if="principal" data-session-exit data-testid="wh-exit" @click="logout">{{logoutFailed?'重新退出':'退出登录'}}</button></main>
 <p v-else-if="!loaded" role="status">正在连接工作台…</p>
 <App v-else-if="!secure"/>
 <IdentityLogin v-else-if="!principal||principal.must_change" :user="principal" :setup="setup" :online="online" :message="message" @signed="signed" @logout="logout"/>
 <p v-else-if="!lab" role="status">正在载入岗位…</p>
 <BusinessDesk v-else-if="business" :key="principal.username" @exit="enterprise?profile():business=false" @logout="logout"/>
 <Workbench v-else-if="!account&&route" @business="business=true" :lab="lab" :system="system" @account="p=>account=p||'profile'" @logout="logout"/>
 <div v-else class="work-shell account-shell" data-tone="base" data-testid="identity-shell">
    <header class="strip">
     <span class="mark"><svg width="26" height="26" viewBox="0 0 26 26" fill="none" aria-hidden="true"><path d="M4 7h13a5.8 5.8 0 0 1 0 11.6h-6" stroke="var(--out)" stroke-width="4.4" stroke-linecap="round"/><circle cx="6.4" cy="18.6" r="4" fill="white" stroke="var(--back)" stroke-width="3.4"/></svg><span>发货留证</span></span>
     <span v-if="enterprise" class="place" data-verbatim><b>{{principal.tenant}}</b> {{principal.shop}} · {{principal.warehouse}}</span>
     <span v-else class="place"><b>WH1 仓</b><span class="store">{{'SHOP-A'}}</span></span><OnlineStatus v-if="online"/><span v-else class="badge">模拟环境</span>
     <LanguagePicker/>
     <button v-if="enterprise?businessRole():allowed().length" @click="enter">返回工作台</button>
     <button data-session-exit data-testid="iam-logout" @click="logout">退出登录</button>
    </header>
    <LineStrip :tabs="tabs" label="账号功能" @pick="tab=>account=tab.panel!"/>
    <main class="work-main">
     <div class="mast"><h1>{{panels[account]}}</h1><span class="person">{{can('accounts')?'安全管理':'个人设置'}}<i aria-hidden="true"></i>{{principal.display}}</span></div>
     <StorageAdmin v-if="withStorage&&account==='storage'" :user="principal"/>
     <ContinuityAdmin v-else-if="withContinuity&&account==='continuity'" :user="principal"/>
     <SwitchAdmin v-else-if="withSwitch&&account==='switch'" :user="principal"/>
     <FaultAdmin v-else-if="withFault&&account==='fault'" :user="principal"/>
     <IdentityAdmin v-else :key="account" :panel="account" :user="principal" @signed="signed"/>
     <footer v-if="lab.hosted">账号与业务记录保存在服务器。离开工位前请退出登录。</footer>
     <footer v-else-if="lab.storage">账号、业务和安全记录保存在本机。离开工位前请退出登录。</footer>
     <footer v-else>本机保留账号、授权和安全记录。模拟业务数据在关闭启动程序后清空。</footer>
    </main>
 </div>
</template>
<style scoped src="./workbench.css"></style>
