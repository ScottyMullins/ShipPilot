<script setup lang="ts">
import LanguagePicker from "./LanguagePicker.vue"
import OnlineStatus from './OnlineStatus.vue'
import {computed} from 'vue'
import {enterprise,type Principal} from './identity'
import IdentityCredentials from './IdentityCredentials.vue'
import IdentityParcel from './IdentityParcel.vue'

const props=defineProps<{online?:boolean,setup:boolean,user?:Principal,message?:string}>()
const emit=defineEmits<{signed:[user:Principal],logout:[]}>()
const flow=computed(()=>props.setup?'setup':props.user?.must_change?'password':'login')
const headings={setup:'创建首个管理员',password:'设置个人密码',login:'登录工作台'}
</script>
<template>
<div class="identity-entry" data-testid="iam-login" :data-flow="flow">
 <main class="login-sheet">
   <div class="cover">
     <div class="logo"><svg width="30" height="30" viewBox="0 0 26 26" fill="none" aria-hidden="true"><path d="M4 7h13a5.8 5.8 0 0 1 0 11.6h-6" stroke="#31a892" stroke-width="4.4" stroke-linecap="round"/><circle cx="6.4" cy="18.6" r="4" fill="white" stroke="#6f8fdc" stroke-width="3.4"/></svg>发货留证</div>
     <IdentityParcel class="scene"/>
     <div><p class="motto">每件包裹，出去和回来都有**录像**和**重量**。</p>
     <div v-if="enterprise" class="location"><span>企业独立站点</span></div><div v-else class="location"><span>WH1 仓</span><span>{{'SHOP-A'}}</span></div></div>
   </div>
   <div class="entry">
     <div v-if="online" class="server"><OnlineStatus/><LanguagePicker/></div>
     <LanguagePicker v-else/>
     <h1>{{headings[flow]}}</h1>
     <p v-if="setup">输入**初始化码**，它就在启动程序的窗口里。管理员可以创建账号、分配岗位和查阅安全记录。</p>
     <p v-else-if="flow==='password'">账号 <b>{{user?.username}}</b> 正在使用临时密码。修改后才能进入工作台。</p>
     <p v-else>请使用管理员分配的**个人账号**。登录后只显示**已授权的岗位**。</p>
     <p v-if="message" :class="message==='已安全退出。'?'notice':'warning'" role="status">{{message}}</p>
     <IdentityCredentials :key="flow" :flow="flow" :user="user" @signed="emit('signed',$event)" @logout="emit('logout')"/>
     <p v-if="flow==='login'" class="forgot">忘记密码，或在新电脑上登录受限，请**联系账号管理员**。</p>
   </div>
 </main>
 <p v-if="enterprise" class="footnote">仅限本企业授权人员使用。离开工位前请退出登录。</p>
 <p v-else class="footnote">当前环境使用模拟订单与设备，**请勿录入真实面单**。</p>
</div>
</template>
<style scoped>
.identity-entry{min-height:100vh;min-height:100dvh;display:grid;align-content:center;gap:18px;padding:28px;background:var(--calm-bg);color:var(--ink);grid-template-columns:minmax(0,1fr);overflow-wrap:anywhere}
.login-sheet{margin:auto;padding:0;width:100%;max-width:970px;display:grid;grid-template-columns:45% minmax(0,1fr);border-radius:10px;overflow:hidden;background:white;box-shadow:0 18px 56px #17263c1a,0 0 0 1px #17263c0d}
.cover{display:flex;flex-direction:column;gap:25px;min-width:0;justify-content:space-between;color:var(--rail-ink);background:var(--rail);padding:37px}
.logo{display:flex;align-items:center;gap:13px;font-size:18px;font-weight:700;letter-spacing:.065em}
.scene{width:100%;margin:auto}
.motto{margin:0 0 14px;font-size:16px;color:#c5d0df}.motto :deep(b){color:white}
.location{display:flex;flex-wrap:wrap;align-items:center;gap:4px 14px;font-size:14px;color:var(--rail-sub)}
.location span+span{padding-left:14px;border-left:1px solid var(--rail-edge)}
.entry{display:grid;grid-template-columns:minmax(0,1fr);align-content:center;padding:clamp(32px,4vw,58px) clamp(32px,4.5vw,69px);min-width:0;min-height:534px}
.server{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:6px 12px;margin-bottom:16px}
.entry .server .language-picker{margin-bottom:0;margin-left:auto}
.entry h1{font-size:28px;line-height:1.3;margin:0}
.entry .forgot{font-size:13px;margin-top:16px}
.footnote{text-align:center;font-size:13px;margin:0}
.identity-entry[data-flow=setup] .entry{padding-block:27px}
@media(max-width:760px){
 .identity-entry{padding:16px;gap:14px}.login-sheet{max-width:470px;grid-template-columns:minmax(0,1fr);border-radius:10px}
 .scene,.motto{display:none}.cover{display:flex;flex-direction:row;align-items:center;padding:18px 22px;gap:10px}
 .logo{font-size:18px;gap:9px}.logo svg{width:27px;height:29px}.entry{padding:27px 24px;min-height:unset}.entry h1{font-size:18px}
 .location span+span{display:none}.location{font-size:13px}.footnote{font-size:12px}.entry :deep(form){gap:13px}
}
@media(max-width:365px){.identity-entry{padding:9px}.entry{padding:22px 17px}}
</style>
