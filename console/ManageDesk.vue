<script setup lang="ts">
import {zone} from './region'
import {principal,secure,can} from './identity'
import { computed, onUnmounted, ref, watch } from 'vue'
import { request, type Lab, type Site } from './session'
import {
  actions, alerts, duration, incidentLabels, pilotModes, supervisors,
  type Action, type Actor, type Kind,
} from './shift'
import {
  advice, download, duties, faulty, hints, localTime, roles, sites, statuses,
  type State, type Trail,
} from './manage'

const emit=defineEmits<{open:[desk:'service'|'shipping'|'returns'|'manage',panel:string]}>()
const props = defineProps<{ lab: Lab & {net_enabled?:boolean}, panel: string }>()
const base = '/workbench/management/'
const data = ref<State>()
const trail = ref<Trail>()
import {ui} from './locale'
import {learn,swap} from './names'
import SiteHandover from './SiteHandover.vue'
import SiteName from './SiteName.vue'
import SiteNames from './SiteNames.vue'
import RegionSettings from './RegionSettings.vue'
import FieldRecord from './FieldRecord.vue'
import LiveRecord from './LiveRecord.vue'
import FleetDesk from './FleetDesk.vue'
import NetDesk from './NetDesk.vue'
import DeviceTiles from './DeviceTiles.vue'
import Rich from './Rich.vue'
import SquareField from './SquareField.vue'
const actor = ref<Actor>((principal.value?.username||'lead') as Actor)
const people=ref<string[]>([]),recipient=ref('')
const who=(id:Actor)=>secure.value?id:supervisors[id]
const station = ref<Site>('ST-03')
const issue = ref<Kind>('CAMERA')
const reason = ref('')
const confirmed = ref(false)
const filter = ref('')
const role = ref('')
const credentials = ref<Record<string,string>>({})
const error = ref('')
const message = ref('')
const busy = ref(false)
const seconds = ref(0)
const limit = ref(20)
const current = computed(() => data.value?.sites[station.value])
const owner = computed(() => current.value?.owner === actor.value)
const incident = computed(() => current.value?.incident)
const enabled = computed(() => !busy.value && data.value?.gate.write_enabled)
const canResume = computed(() => enabled.value && incident.value?.check?.passed && seconds.value > 0
  && !!incident.value.claimed && actor.value !== incident.value.claimed && incident.value.scenario === 'NORMAL'
  && !current.value?.snapshot.active && !current.value?.snapshot.pending && !current.value?.snapshot.problems.length)
const shownRoles=computed(()=>secure.value?Object.fromEntries((data.value?.staff||[]).map(r=>[r.role_code,r.permission])):roles)
const staff = computed(() => (data.value?.staff || []).filter(row =>
  (!role.value || role.value === row.role_code) && row.actor_id.toLowerCase().includes(filter.value.trim().toLowerCase())))
const visibleEvents = computed(() => (trail.value?.events || []).filter(row =>
  [row.actor,row.action,row.detail,swap(row.detail),row.resource,swap(row.resource),row.request,...(row.names||[]).flat()].join(' ').toLowerCase().includes(filter.value.trim().toLowerCase())))
const totals = computed(() => {
  const c = data.value?.counts
  return c ? [
    ['订单',c.orders],['有效包裹',c.parcels],['已关联证据',c.evidence],['售后申请',c.cases],
  ] : []
})
const load = computed(() => {
  const c = data.value?.counts
  if (!c) return []
  return [
    {title:'待退回',count:c.waiting,look:'line' as const},{title:'复核中',count:c.reviewing,look:'ink' as const},{title:'待补证',count:c.gaps,look:'late' as const},
    {title:'等平台结果',count:Math.max(0,c.active-c.waiting-c.reviewing-c.gaps),look:'soft' as const},{title:'已办结',count:c.cases-c.active,look:'open' as const},
  ]
})
// One place, one line: several counts can lead to the same stop.
const followups = computed(() => {
  const c = data.value?.counts
  if (!c) return []
  return [
    {place:'案件与补证',code:'B10',items:[{n:c.due,title:'已超期或两小时内到期'},{n:c.gaps,title:'待补证'},{n:c.unknown,title:'期限待核对'},{n:c.blocked,title:'导出失败或受阻'}]},
    {place:'封存签收',code:'A4 · B4',items:[{n:c.flagged,title:'证据待签或隔离'}]},
    {place:'停复工与交接',code:'C3',items:[{n:data.value!.notices.length,title:'更正待登记'}]},
  ].map(p => ({...p,items:p.items.filter(i => i.n>0)})).filter(p => p.items.length)
})
function handover(post:State['sites'][Site]) {
  const {active,pending,waiting,problems} = post.snapshot
  return [
    active&&'**先封存**在途录像。', pending&&'**按单核对回执**，未签收的原件先留着。', waiting&&'**清点待处理包裹**，逐单交代去向。',
    post.incident&&'**告警没结**，要交代处理到哪一步。', (problems.length||post.device.issues.length)&&'**设备或账目待核对**。',
  ].filter(Boolean) as string[]
}
let generation = 0
let until = 0
const timer = window.setInterval(() => {
  seconds.value = Math.max(0,Math.ceil((until-performance.now())/1000))
},1000)
onUnmounted(() => { generation++; window.clearInterval(timer) })

async function refresh(path?:string, body?:object, success?:string) {
  const id = ++generation
  busy.value = true
  confirmed.value = false
  message.value = error.value = ''
  const overview = props.panel !== 'audit'
  const user = actor.value
  try {
    const lab: Lab = await request('/lab/state')
    if (generation !== id) return
    if (secure.value) learn(lab.names)
    people.value=(lab.managers||[]).filter(id=>id!==user)
    if(!people.value.includes(recipient.value)||path)recipient.value=''
    const auth = lab.auth[user]
    if (!auth || !lab.pilot || !props.lab.pilot) throw Error('请从本次模拟入口重新进入。')
    if (path) {
      try {
        const result = await request(path, auth, body)
        if (generation !== id) return
        message.value = result.issues?.length ? '自检发现异常，请按提示排查。' : success || '操作已登记。'
        reason.value = ''
        credentials.value = {}
      } catch(e) {
        if (generation !== id) return
        const detail = (e as Error).message
        error.value = hints[detail.split(' ')[0]] || '未能确认处理结果，请刷新核对。'+detail
      }
    }
    if (overview) {
      const state: State = await request(base+'state',auth)
      if (generation !== id) return
      data.value = state
      seconds.value = incident.value?.remaining_s || 0
      until = performance.now() + seconds.value * 1000
    } else {
      const history: Trail = await request(base+'audit',auth)
      if (generation === id) trail.value = history
    }
  } catch(e) {
    if (generation !== id) return
    data.value = undefined
    trail.value = undefined
    error.value = '无法核对最新状态，操作已暂停。请检查本机服务后刷新。'+(e as Error).message
  } finally {
    if (generation === id) busy.value = false
  }
}
watch(() => props.panel, () => {
  filter.value = role.value = reason.value = ''
  recipient.value=''
  limit.value = 20
  credentials.value = {}
  data.value = undefined
  trail.value = undefined
  void refresh()
}, {immediate:true})
function choose(site:Site, user:Actor) {
  if (busy.value) return
  recipient.value=''
  station.value = site
  actor.value = user
  reason.value = ''
  credentials.value = {}
  data.value = undefined
  void refresh()
}
function shift(action: Action) {
  const post = current.value
  if (!post || busy.value || (secure.value && action==='HANDOVER' && !people.value.includes(recipient.value))) return
  const detail = secure.value&&action==='HANDOVER'?{recipient:recipient.value}:action==='ALERT' ? {kind:issue.value} : action==='CHECK' ? {scenario:'NORMAL'} : {}
  void refresh('/shift/actions',{station:post.station,action,revision:post.revision,...detail},post.station+' 已记录 · '+actions[action])
}
function gate() {
  if (!data.value || !reason.value.trim() || !confirmed.value || busy.value) return
  const { revision, write_enabled } = data.value.gate
  void refresh(base+'actions',{action:'GATE',revision,enable:!write_enabled,reason:reason.value.trim()},
    write_enabled?'店铺已暂停新增。':'店铺已恢复模拟写入，请逐台核对工位许可。')
}
function retest(site:Site) {
  if (!data.value || busy.value) return
  void refresh(base+'actions',{action:'TEST',station:site,checked_at:data.value.sites[site].device.at},site+' 设备自检通过。')
}
function record(id:string) {
  if (!credentials.value[id]?.trim() || busy.value) return
  void refresh(base+'actions',{action:'NOTICE',delivery_id:id,reference:credentials.value[id].trim()},'更正通知凭据已登记。')
}
</script>

<template>
<div class="management" data-testid="management" :aria-busy="busy">
  <div class="spread toolbar">
    <span v-if="data">{{ ui(data.shop) }} · {{ data.warehouse }}　{{ who(actor) }}　{{ localTime(data.at) }} 更新</span>
    <span v-else>本店记录 · {{ who(actor) }} · {{zone}}</span>
    <div class="choices">
      <button v-if="panel==='overview' && data" :disabled="busy" class="solid" @click="download(data)">下载运营报表</button>
      <button :disabled="busy" @click="refresh()">{{ busy ? '正在核对…' : '刷新数据' }}</button>
    </div>
  </div>
  <p v-if="error" class="warning" role="alert">{{ error }}</p>
  <p v-if="message" class="notice" role="status">{{ message }}</p>
  <template v-if="data">
    <p v-if="!data.gate.write_enabled" class="warning" data-testid="shop-paused">
      已暂停本店新增作业。{{ data.gate.reason }}　原件和在途记录保留。
    </p>
    <template v-if="panel==='overview'">
      <section data-testid="manage-overview">
        <div class="spread"><h2>本店业务量</h2><span class="sub">{{lab.hosted?'服务器累计':lab.storage?'本机累计':'本次模拟会话累计'}} · {{localTime(data.at)}} 更新</span></div>
        <dl class="figures">
          <div v-for="[label,value] in totals" :key="label">
            <dt>{{ label }}</dt><dd>{{ value }}</dd>
          </div>
        </dl>
        <template v-if="data.counts.cases">
          <h3>售后走到哪一步 <small>未关单 {{ data.counts.active }} 件</small></h3>
          <SquareField :groups="load"/>
        </template>
      </section>
      <div class="split uneven">
        <section data-testid="wh-shift">
          <h2>两个工位，能不能交班</h2>
          <article v-for="post in data.sites" :key="post.station" class="record post">
            <div class="spread">
              <strong><code>{{ui(post.station)}}</code> {{sites[post.station]}}</strong>
              <b class="state" :class="{bad:handover(post).length||post.handover}">{{post.handover?'正在等 '+who(post.handover.to)+' 签收':handover(post).length?`先处理 ${handover(post).length} 项`:'可以交班'}}</b>
            </div>
            <dl class="counts">
              <div :class="{on:post.snapshot.active}"><dt>在途</dt><dd>{{post.snapshot.active}}</dd></div>
              <div :class="{on:post.snapshot.pending}"><dt>待核验</dt><dd>{{post.snapshot.pending}}</dd></div>
              <div :class="{on:post.snapshot.waiting}"><dt>待处理</dt><dd>{{post.snapshot.waiting}}</dd></div>
              <div><dt>已核验</dt><dd>{{post.snapshot.verified}}</dd></div>
            </dl>
            <div class="barrier" role="img" :aria-label="'已核验 '+post.snapshot.verified+'，待核验 '+post.snapshot.pending">
              <span v-if="post.snapshot.verified" :style="{ flexGrow: post.snapshot.verified }"></span>
              <i v-if="post.snapshot.pending" :style="{ flexGrow: post.snapshot.pending }"></i>
            </div>
            <p v-if="post.incident" class="bad">{{ incidentLabels[post.incident.kind] }}，暂停新单</p>
            <p v-else-if="post.snapshot.problems.length" class="bad">{{ alerts[post.snapshot.problems[0]] || post.snapshot.problems[0] }}</p>
            <ul v-if="handover(post).length"><li v-for="tip in handover(post)" :key="tip"><Rich :text="tip"/></li></ul>
            <p class="sub">{{ who(post.owner) }} 负责 · {{ pilotModes[post.snapshot.pilot_mode] }}</p>
          </article>
          <p><Rich text="**先刷新，再和接班人核对实物与回执。**数量为零，也要逐单确认归属。"/></p>
        </section>
        <section>
          <h2>需要跟进</h2>
          <article v-for="spot in followups" :key="spot.place" class="record">
            <strong class="spot"><code>{{spot.code}}</code>{{spot.place}}</strong>
            <p v-for="item in spot.items" :key="item.title" class="spread"><span>{{item.title}}</span><b class="bad number">{{item.n}}</b></p>
          </article>
          <p v-if="!followups.length" class="clear"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12.5l5 5L20 6.5"/></svg>没有需要跟进的事。</p>
          <p v-else class="sub">同一案件可能同时算在几项里。</p>
        </section>
      </div>
    </template>
    <template v-else-if="panel==='stations'">
      <NetDesk v-if="secure && lab.storage && lab.net_enabled && can('manage')" />
      <FleetDesk v-if="secure && !lab.hosted && lab.storage && can('manage')" />
      <div class="split">
        <section v-for="post in data.sites" :key="post.station" :data-testid="'device-'+post.station">
          <div class="spread"><h2>{{ sites[post.station] }} · {{ post.station }}</h2>
            <button :disabled="busy || !!post.snapshot.active" @click="retest(post.station)">运行自检</button>
          </div>
          <p v-if="post.snapshot.active" class="warning">有在途录像，封存后再自检。</p>
          <p v-else-if="post.snapshot.problems.length" class="warning">
            {{ post.snapshot.problems.map(key=>alerts[key] || key).join('、') }}。备用工位 {{ post.device.fallback }}。
          </p>
          <DeviceTiles :serials="post.device.serials" :faults="faulty([...post.snapshot.problems,...post.device.issues])"/>
          <p class="sub trail-line"><span>参考件 <b>{{ post.device.calibration_mg.map(n=>n/1000+' g').join(' / ') }}</b></span><span>最近自检 <b>{{ localTime(post.device.at) }}</b></span><span>上次正常 <b>{{ localTime(post.device.last_good) }}</b></span><span>{{ post.device.firmware }}</span></p>
        </section>
      </div>
      <RegionSettings v-if="secure && can('manage')" :auth="lab.auth[actor]||{}" :central="data.naming.central"/>
      <SiteNames v-if="secure" :naming="data.naming" :auth="lab.auth[actor]||{}" @done="refresh()"/>
      <FieldRecord v-if="!lab.hosted"/>
      <LiveRecord v-if="!lab.hosted && secure && can('manage')" />
      <section>
        <div class="spread"><h2>录像存储空间</h2><strong>{{ advice[data.storage.action] }}</strong></div>
        <div class="barrier disk" role="img" :aria-label="'已用 '+data.storage.used_percent+'%'"><span :class="{tight:data.storage.action!=='NORMAL'}" :style="{width:data.storage.used_percent+'%'}"></span></div>
        <p class="spread"><span>可用 <b>{{ (data.storage.free/1073741824).toFixed(1) }} GiB</b></span><span>已用 <b>{{ data.storage.used_percent }}%</b></span></p>
        <p v-if="data.storage.seconds_left!=null">按目前的录制速度，还能录 <b>{{ duration(data.storage.seconds_left) }}</b>。已扣除最长一单和保留空间。</p>
        <p v-else class="sub">还没有录制速率记录，暂时无法估算剩余时长。</p>
      </section>
    </template>
    <section v-else-if="panel==='access'" data-testid="access-roster">
      <div class="spread"><h2>本店授权清单</h2><span class="sub">匹配 {{ staff.length }} 项</span></div>
      <p>仅显示当前仓库的业务授权。停复工和双人审批另行核验。此处**不能修改账号权限或查看原件**。</p>
      <div class="choices filters">
        <input v-model.trim="filter" type="search" aria-label="查找账号" placeholder="按账号查找">
        <select v-model="role" aria-label="筛选岗位">
          <option value="">全部岗位</option>
          <option v-for="(name,key) in shownRoles" :key="key" :value="key">{{ name }}</option>
        </select>
      </div>
      <article v-for="row in staff" :key="row.actor_id+'-'+row.role_code" class="record person">
        <b>{{ row.actor_id }}</b>
        <span>{{ row.permission || roles[row.role_code] || row.role_code }}</span>
        <span class="sub">{{ duties[row.role_code] }}</span>
        <span :class="row.status==='ACTIVE'?'ok':'bad'">{{ statuses[row.status] }}</span>
        <span class="sub">{{ row.expires_at?localTime(row.expires_at)+' 到期':'长期有效' }}</span>
      </article>
      <p v-if="!staff.length">没有匹配的本店授权，请检查账号或切换岗位。</p>
    </section>
    <template v-else-if="panel==='control' && current">
      <div class="spread">
        <div class="choices" aria-label="值守工位">
          <button v-for="(name,key) in sites" :key="key" :aria-pressed="station===key" :disabled="busy" @click="choose(key,actor)">{{ name }} {{ key }}</button>
        </div>
        <div v-if="!secure" class="choices" aria-label="模拟主管身份">
          <button v-for="(name,key) in supervisors" :key="key" :aria-pressed="actor===key" :disabled="busy" @click="choose(station,key)">{{ name }}</button>
        </div>
      </div>
      <div class="split">
        <section data-testid="shift-control">
          <div class="spread">
            <h2>{{ station }} 当班处置</h2>
            <strong>{{ who(current.owner) }} 负责</strong>
          </div>
          <p>在途 {{ current.snapshot.active }} 单　待核验 {{ current.snapshot.pending }} 单　{{ pilotModes[current.snapshot.pilot_mode] }}</p>
          <p v-if="current.snapshot.problems.length" class="warning">{{ current.snapshot.problems.map(key=>alerts[key] || key).join('、') }}</p>
          <template v-if="current.handover">
            <p class="warning">已暂停新单，等待 {{ who(current.handover.to) }} 接班。签收后，新主管须重新认领未结告警。</p>
            <div class="choices filters">
              <button v-if="actor===current.handover.to" :disabled="!enabled" class="solid" @click="shift('ACCEPT')">签收接班</button>
              <button v-if="owner" class="danger" :disabled="!enabled" @click="shift('CANCEL')">撤回交班</button>
            </div>
          </template>
          <template v-else-if="incident">
            <p class="warning">{{ incidentLabels[incident.kind] }}，本工位已暂停新单。{{ incident.action }}</p>
            <p v-if="incident.claimed">{{ who(incident.claimed) }} 已认领。复测通过后，由另一位主管复核。</p>
            <p v-else>请当班主管认领并复测。</p>
            <p v-if="incident.check" :class="incident.check.passed?'notice':'warning'">
              {{ incident.check.summary }}　{{ incident.check.passed ? (seconds>0?'复核还剩 '+seconds+' 秒':'结果已过期，请重新复测') : '请排查后重试' }}
            </p>
            <div class="choices filters">
              <button v-if="!incident.claimed" class="solid" :disabled="!owner || !enabled" @click="shift('CLAIM')">认领告警</button>
              <button v-else-if="actor===incident.claimed" class="solid" :disabled="!enabled || !!current.snapshot.active" @click="shift('CHECK')">运行模拟复测</button>
              <button v-else class="solid" :disabled="!canResume" @click="shift('RESUME')">复核并解除告警</button>
            </div>
            <p v-if="current.snapshot.pending">待核验清零后才能复工。</p>
          </template>
          <template v-else>
            <h3>登记现场告警</h3>
            <div class="choices">
              <select v-model="issue" aria-label="告警类型" :disabled="busy">
                <option v-for="(label,key) in incidentLabels" :key="key" :value="key">{{ label }}</option>
              </select>
              <button class="danger" :disabled="busy" @click="shift('ALERT')">暂停本工位新单</button>
            </div>
          </template>
          <div v-if="!current.handover" class="record">
            <p>交班会**暂停本工位新单**，已开录的包裹**须先封存**。</p>
            <label v-if="secure&&owner&&people.length">接班主管<select v-model="recipient" data-testid="wh-recipient" :disabled="busy"><option value="" disabled>请选择接班主管</option><option v-for="id in people" :key="id">{{id}}</option></select></label>
            <p v-if="secure&&owner&&!people.length">还没有可接班的主管，请先安排**另一名主管登录并完成改密**。</p>
            <button :disabled="!owner || !enabled || !!current.snapshot.active||secure&&!recipient" @click="shift('HANDOVER')">发起交班</button>
          </div>
          <details v-if="current.recent.length">
            <summary>最近值守记录</summary>
            <p v-for="item in current.recent" :key="item.revision">{{ localTime(item.at) }} · {{ supervisors[item.actor] || item.actor }} · {{ actions[item.action] || item.action }}</p>
          </details>
        </section>
        <section data-testid="store-control">
          <SiteHandover v-if="secure" :key="station+'-'+current.revision" :station="station" @done="refresh()"/>
          <div class="spread"><h2>全店停复工</h2><strong>{{ data.gate.write_enabled ? '模拟运行' : '暂停新增' }}</strong></div>
          <p>店铺 {{ ui(data.shop) }} · 版本 {{ data.gate.revision }} · 任务领取 {{ data.gate.workers_enabled?'开启':'暂停' }}</p>
          <p>上次依据为 {{ data.gate.reason==='isolated simulation'?'初始模拟配置':data.gate.reason }}。</p>
          <p class="warning">操作**影响两个工位**。恢复模拟写入后，**外发和回收仍关闭**。已停用的设备批次须重新复核。</p>
          <label class="reason">操作依据
            <input v-model="reason" :disabled="busy" maxlength="200" @input="confirmed=false" placeholder="填写异常原因或恢复依据">
          </label>
          <label class="confirm"><input v-model="confirmed" type="checkbox" :disabled="busy || !reason.trim()">已核对两个工位的影响范围</label>
          <button :class="data.gate.write_enabled?'danger':'solid'" :disabled="busy || !confirmed || !reason.trim()" @click="gate">{{ data.gate.write_enabled?'暂停全店新增':'恢复模拟写入' }}</button>
        </section>
      </div>
      <section>
        <h2>更正通知</h2>
        <p v-if="!data.notices.length">暂无需要登记的通知。</p>
        <article v-for="notice in data.notices" :key="notice.delivery_id" class="record">
          <strong>{{ notice.return_id }} · 接收方 {{ notice.recipient_ref }}</strong>
          <p>{{ notice.owner_id }} 应在 {{ localTime(notice.due_at) }} 前核对通知，系统仅登记已有凭据。</p>
          <div class="choices filters">
            <input v-model="credentials[notice.delivery_id]" maxlength="120" :aria-label="notice.return_id+' 通知凭据编号'" placeholder="已有通知凭据编号">
            <button :disabled="busy || !credentials[notice.delivery_id]?.trim()" @click="record(notice.delivery_id)">登记凭据</button>
          </div>
        </article>
      </section>
    </template>
  </template>
  <section v-else-if="panel==='audit' && trail" data-testid="management-audit">
    <h2>本店操作记录</h2>
    <p v-if="!trail.verified" class="warning" role="alert">审计链核验未通过，已停止展示。请**暂停外发**并在工程联调台核查原始记录。</p>
    <template v-else>
      <p class="notice">**本地审计链连续**。仅展示已确认归属的订单、售后、更正和管理操作，外部时间与锚点仍须**单独核验**。</p>
      <div class="choices filters">
        <input type="search" v-model="filter" aria-label="筛选审计记录" placeholder="账号、单号、操作或请求编号" @input="limit=20">
        <span class="sub">{{ visibleEvents.length }} 条</span>
      </div>
      <article v-for="event in visibleEvents.slice(0,limit)" :key="event.request" class="record">
        <div class="spread"><strong>{{ event.detail }}</strong><span class="sub">{{ localTime(event.at) }}</span></div>
        <p v-for="[code,before,after] in event.names||[]" :key="code" data-verbatim data-testid="renamed"><code>{{code}}</code>　{{before||code}} → <b>{{after||code}}</b></p>
        <p>{{ event.actor }} · <SiteName :code="event.resource"/> · {{ event.action }}</p>
        <details><summary>核对请求编号</summary><code>{{ event.request }}</code></details>
      </article>
      <button v-if="visibleEvents.length>limit" @click="limit+=20">再看 20 条</button>
      <p v-if="!visibleEvents.length">当前没有匹配的记录。</p>
    </template>
  </section>
</div>
</template>

<style scoped>
.management{display:grid;grid-template-columns:minmax(0,1fr);gap:14px;overflow-wrap:anywhere;color:var(--ink)}
.management section{min-width:0;padding:var(--pad);border-radius:10px}
.management .spread,.management .choices{display:flex;align-items:center;flex-wrap:wrap;gap:10px}
.management .spread{justify-content:space-between}
.management .toolbar,.management .sub{font-size:13px;color:var(--sub)}
.management .split{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}
.management .figures,.management .readout,.management dd{margin:0}
.management .split.uneven{grid-template-columns:minmax(0,3fr) minmax(0,2fr)}
.management .figures{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:14px 0 6px}
.management .figures div{position:relative;display:grid;gap:0 12px;padding:0 0 26px}
.management .figures div::before{content:"";position:absolute;left:0;right:0;bottom:7px;height:5px;background:var(--out)}
.management .figures div::after{content:"";position:absolute;left:0;bottom:0;box-sizing:border-box;width:19px;height:19px;border:5px solid var(--out);border-radius:50%;background:white}
.management .figures div:last-child::before{display:none}
.management .figures div:last-child::after{border-color:var(--back)}
.management .figures dt{font-size:14px;color:var(--sub)}
.management .figures dd{font:700 34px/1.15 var(--num)}
.management h3{display:flex;align-items:baseline;gap:10px;margin:22px 0 8px}
.management .number,.management .record code,.management b{font-family:var(--num)}
.management .post strong code{font-weight:inherit}
.management .post .state{font-family:var(--sans);color:var(--out)}.management .post .state.bad{color:var(--late-ink)}
.management .counts{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:10px 0 0}
.management .counts dt{font-size:13px;color:var(--sub)}
.management .counts dd{font:600 24px/1.2 var(--num);color:var(--ink)}
.management .counts .on dd{color:var(--late-ink)}
.management .post ul{margin:8px 0 0;padding:0;list-style:none;color:var(--sub)}
.management .post li{padding-left:16px;position:relative;margin-top:3px}
.management .post li::before{content:"";position:absolute;left:1px;top:8px;width:8px;height:8px;border-radius:2px;background:var(--late)}
.management .post li b,.management p b{color:var(--ink)}
.management .spot{display:flex;align-items:baseline;gap:9px}.management .spot code{font-size:13px;color:var(--sub)}
.management .record p.spread{margin-top:3px}.management .record p .bad{color:var(--late-ink);font-size:18px}
.management .clear{display:flex;align-items:center;gap:10px;color:var(--ink)}
.management .clear svg{width:20px;height:20px;fill:none;stroke:var(--out);stroke-width:3;stroke-linecap:round;stroke-linejoin:round}
.management .trail-line{display:flex;flex-wrap:wrap;gap:2px 18px;margin:0}
.management .disk{height:14px;margin:14px 0 4px}.management .disk span{border-radius:4px}.management .disk .tight{background:var(--late)}
.management .record,.management .readout div{border-top:1px solid var(--edge);padding-top:13px;margin-top:13px;font-size:14px}
.management .readout div{display:flex;flex-wrap:wrap;gap:5px 12px;justify-content:space-between;font-variant-numeric:tabular-nums}
.management .readout dt{color:var(--sub)}
.management .record p{margin-top:5px}
.management .barrier{display:flex;gap:2px;margin:10px 0 6px;height:8px;border-radius:4px;background:var(--edge);overflow:hidden}
.management .barrier span{background:var(--teal)}
.management .barrier i{background:var(--wait-edge)}
.management .filters,.management .record button,.management .reason{margin-top:14px}
.management .reason{align-items:stretch;flex-direction:column}
.management .confirm{margin:10px 0;font-size:14px}
.management .confirm input{flex-shrink:0}
.management button,.management select,.management input:not([type=checkbox]){font:inherit;font-size:14px;padding:8px 14px;max-width:100%;min-height:40px}
.management select{color:var(--ink);border:1px solid var(--control);border-radius:6px;background:white;min-width:0}
.management select:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.management .ok{color:var(--calm)}
.management .person{display:grid;grid-template-columns:1.2fr 1fr 2.2fr .65fr 1.8fr;gap:10px;align-items:center}
.management .warning,.management .notice{margin:10px 0 0}
.management > .notice,.management > .warning{margin:0}
.management [aria-pressed=true]{border-color:var(--teal);color:var(--teal);background:var(--teal-bg);font-weight:600}
.management details{border:0;padding:8px 0 0}
.management summary{color:var(--teal)}
.management :is(p,.record)+.choices{margin-top:10px}
@media(max-width:940px){.management .person{grid-template-columns:repeat(2,minmax(0,1fr))}.management .person .sub{grid-column:1/-1}.management .person span.ok,.management .person span.bad{grid-column:2;grid-row:1;text-align:right}.management .person span:nth-child(2){grid-column:1/-1}}
@media(max-width:830px){.management .split,.management .split.uneven{grid-template-columns:minmax(0,1fr)}}
@media(max-width:610px){.management section{padding:16px}.management .figures dd{font-size:24px}.management .figures dt{font-size:12px}.management .choices{gap:7px}.management button{padding-inline:10px}.management .filters input:not([type=checkbox]){flex-basis:100%;width:100%}}
</style>
