<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {principal} from './identity'
import {language} from './locale'
import {region,setRegion,pendingRegion,refreshRegion,settingsBusy as busy,settingsIntent,regionBlocked,businessIntent,
  reviewBusy,reviewProblem,type Region,type Preset} from './region'
import RegionCodes from './RegionCodes.vue'
import {request} from './session'
import {saveOnce,checkReceipt,closeMissing} from './receipts'

const props=defineProps<{auth:Record<string,string>,central:boolean}>()
const en=computed(()=>language.value==='en')
const status=ref(''),failure=ref('')
const country=ref(''),locale=ref(''),warehouse=ref(''),factory=ref('')
const selected=computed(()=>region.value.presets.find(p=>p.country===country.value))
const countries=computed(()=>new Intl.DisplayNames([en.value?'en':'zh-CN'],{type:'region'}))
const regionLabel=(p:Preset)=>en.value?p.name:countries.value.of(p.country)||p.name
const preview=computed(()=>{
  try {
    const date=new Intl.DateTimeFormat(locale.value,{timeZone:tz.value,dateStyle:'medium',timeStyle:'short'}).format(new Date())
    const amount=new Intl.NumberFormat(locale.value,{style:'currency',currency:currency.value}).format(12345)
    return date+' · '+amount
  } catch { return '' }
})
function preset(code:string){
  const p=region.value.presets.find(item=>item.country===code)
  if(p)fill({...p,warehouse:p.warehouses[0],factory:p.factories[0]})
}
const tz=ref(''),currency=ref(''),carriers=ref(''),platforms=ref('')
const codes=(text:string)=>text.trim().split(/[,，\s]+/).filter(Boolean).map(code=>code.toUpperCase())
const valid=(items:string[])=>items.length>0 && items.length<=24 && new Set(items).size===items.length &&
  items.every(code=>/^[A-Z][A-Z0-9_-]{0,31}$/.test(code))
const invalid=computed(()=>!valid(codes(carriers.value))||!valid(codes(platforms.value)))
const facilityOK=(name:string)=>Array.from(name.trim()).length<=80 && /^[\p{L}\p{N}](?:[^<>\p{C}\p{Z}]| )*$/u.test(name.trim())
const badSite=computed(()=>!facilityOK(warehouse.value)||!facilityOK(factory.value))
const dirty=computed(()=>country.value!==region.value.country||locale.value!==region.value.locale||
  warehouse.value.trim()!==region.value.warehouse||factory.value.trim()!==region.value.factory||
  tz.value!==region.value.time_zone || currency.value!==region.value.currency ||
  codes(carriers.value).join()!==region.value.carriers.join() || codes(platforms.value).join()!==region.value.platforms.join())
const messages=computed<Record<string,string>>(()=>en.value?{
  STALE_REGION:'A supervisor has changed the settings. Compare the versions above before saving. Your edits are still here.',
  REGION_FIELDS:'Check the time zone, currency and codes. Each list needs 1–24 distinct codes.',
  REGION_ZONE_UNSUPPORTED:'This browser cannot read the warehouse time zone. Update the browser or select a compatible zone on another device, then reload.',
  REGION_CENTRAL:'Change these settings on the central service.',
  REGION_DENIED:'Your account cannot change these settings.',
  RECEIPT_UNSUPPORTED:'This service cannot confirm settings changes. Reload the workbench before saving. No change was sent.',
  CLOSED:'Unsent request closed. Review the draft before submitting.',
  UNKNOWN:'Unable to confirm the settings. Check your connection and verify the last request.',
  SAVED:'Saved for this warehouse. Other workstations will be asked to review the changes.',
  MERGED:'Your edits are still in the form. Untouched fields now use the new settings. Check the form before saving.',
  REGION_REVISION_LIMIT:'Cannot create another revision. Contact support.',
  RECEIPT_UNKNOWN:'No matching confirmation yet. Check again before making any changes.',
  RECEIPT_LOCAL:'Cannot verify pending changes on this device. Keep this browser profile and contact a supervisor.',
  CONFIRMED:'Original save confirmed. Compare any later changes above before applying them.',
  LOADED:'Current settings loaded.'
}:{
  STALE_REGION:'其他主管已保存新设置。请在上方核对差异后再保存。你的修改仍保留在表单内。',
  REGION_FIELDS:'请核对时区、币种和代码。每组需要 1 至 24 个不同的代码。',
  REGION_ZONE_UNSUPPORTED:'当前浏览器不支持仓库时区。请更新浏览器或在其他设备上选择兼容的时区，然后重新加载。',
  REGION_CENTRAL:'请在中央服务上修改设置。',
  REGION_DENIED:'当前账号无权修改这些设置。',
  RECEIPT_UNSUPPORTED:'当前服务无法核对设置回执，本次未提交。请重新加载工作台。',
  CLOSED:'未入账请求已关闭，提交前请核对草稿。',
  UNKNOWN:'无法确认当前设置，请检查连接并核对上次请求。',
  SAVED:'仓库设置已保存。其他工作台将收到变更提示，核对后生效。',
  MERGED:'表单保留了你的更改，其他字段已更新。保存前请逐项核对。',
  REGION_REVISION_LIMIT:'无法创建新版本，请联系技术支持。',
  RECEIPT_UNKNOWN:'尚未查到匹配的回执。修改前请再次核对。',
  RECEIPT_LOCAL:'当前设备无法核对待确认的修改，请保留浏览器数据并联系主管。',
  CONFIRMED:'已核实原保存请求。如有后续变更，请在上方核对后应用。',
  LOADED:'已加载当前设置。'
})
function fill(config:Pick<Region,'country'|'locale'|'warehouse'|'factory'|'time_zone'|'currency'|'carriers'|'platforms'>) {
  country.value=config.country
  locale.value=config.locale
  warehouse.value=config.warehouse
  factory.value=config.factory
  tz.value=config.time_zone
  currency.value=config.currency
  carriers.value=config.carriers.join(', ')
  platforms.value=config.platforms.join(', ')
}
fill(region.value)
// Apply only untouched fields. A remote change must never promote an old draft
// to a write over the supervisor's newer settings without a second review.
watch(region,(latest,old)=>{
  if(busy.value)return
  if(country.value===old.country)country.value=latest.country
  if(locale.value===old.locale)locale.value=latest.locale
  if(warehouse.value===old.warehouse)warehouse.value=latest.warehouse
  if(factory.value===old.factory)factory.value=latest.factory
  if(tz.value===old.time_zone)tz.value=latest.time_zone
  if(currency.value===old.currency)currency.value=latest.currency
  if(codes(carriers.value).join()===old.carriers.join())carriers.value=latest.carriers.join(', ')
  if(codes(platforms.value).join()===old.platforms.join())platforms.value=latest.platforms.join(', ')
  failure.value=''
  status.value=dirty.value?'MERGED':'LOADED'
},{flush:'sync'})
const locked=computed(()=>busy.value||reviewBusy.value||regionBlocked.value||businessIntent.value)
const cannotSave=computed(()=>locked.value||!!settingsIntent.value||props.central||badSite.value||!preview.value||
  invalid.value||!dirty.value||!!pendingRegion.value||!!reviewProblem.value||failure.value==='STALE_REGION')
async function retirePending(){
  if(locked.value||!settingsIntent.value)return
  busy.value=true
  try{
    if(await closeMissing('region',en.value)){
      failure.value=''
      status.value='CLOSED'
    }
  }catch{failure.value='RECEIPT_UNKNOWN'}
  finally{busy.value=false}
}
async function update(save:boolean,retry=false) {
  if(locked.value||(!retry&&!!settingsIntent.value)||retry&&!settingsIntent.value||save&&!retry&&cannotSave.value)return
  if(!save&&dirty.value&&!window.confirm(en.value?'Discard your changes and reload the saved settings?':'放弃当前修改并加载已保存的设置？'))return
  busy.value=true
  failure.value=status.value=''
  const owner=principal.value
  try {
    if(retry){
      await checkReceipt('region')
      if(principal.value!==owner)return
      status.value='CONFIRMED'
      await refreshRegion()
      return
    }
    if(save){
      const result=await saveOnce('region',{action:'region',command_id:crypto.randomUUID(),revision:region.value.revision,country:country.value,locale:locale.value,
      warehouse:warehouse.value.trim(),factory:factory.value.trim(),time_zone:tz.value,currency:currency.value,
      carriers:codes(carriers.value),platforms:codes(platforms.value)})
      if(principal.value!==owner)return
      // A missing follow-up read cannot undo the authenticated receipt.
      const current:Region|undefined=await request('/region').catch(()=>undefined)
      if(principal.value!==owner)return
      if(!current||current.revision!==result.revision){
        status.value='CONFIRMED'
        await refreshRegion()
        return
      }
      setRegion(current)
      fill(current)
      status.value='SAVED'
      return
    }
    const result:Region=await request('/region',props.auth)
    if(principal.value!==owner)return
    setRegion(result)
    fill(result)
    status.value='LOADED'
  } catch(error){
    if(principal.value!==owner)return
    const code=(error as Error).message.split(' ')[0]
    failure.value=Object.hasOwn(messages.value,code)?code:'UNKNOWN'
    if(code==='STALE_REGION')void refreshRegion()
  } finally {if(principal.value===owner)busy.value=false}
}
</script>

<template>
<section data-testid="region-panel" data-verbatim>
  <form @submit.prevent="update(true)" @input="status='';if(failure!=='STALE_REGION')failure=''">
    <h2>{{en?'Regional settings':'区域设置'}}</h2>
    <p>{{en?'Choose a region to fill in its local settings, then adjust each field as needed. The interface language stays separate.':'选择地区后自动填入当地设置，各项均可单独调整。界面语言可另行选择。'}}</p>
    <fieldset :disabled="busy||central||!!settingsIntent">
      <label>{{en?'Country or region':'国家或地区'}}
        <select data-testid="region-country" :value="country" @change="preset(($event.target as HTMLSelectElement).value)">
          <option v-for="area in region.presets" :key="area.country" :value="area.country">{{regionLabel(area)}}</option>
        </select>
      </label>
      <label>{{en?'Date and number format':'日期和数字格式'}}
        <select data-testid="region-locale" v-model="locale">
          <option v-for="area in region.presets" :key="area.locale" :value="area.locale">{{area.local_language}} · {{area.locale}}</option>
        </select>
      </label>
      <label>{{en?'Time zone':'时区'}}
        <select data-testid="region-zone" v-model="tz">
          <option v-for="name in region.zones" :key="name" :value="name">{{name}}</option>
        </select>
      </label>
      <label>{{en?'New order ledger currency':'新订单账本币种'}}
        <select data-testid="region-currency" v-model="currency">
          <option v-for="code in region.currencies" :key="code" :value="code">{{code}}</option>
        </select>
      </label>
      <p v-if="preview" class="preview" data-testid="region-preview">{{en?'Local time and sample amount':'当地时间与金额示例'}} · <b>{{preview}}</b></p>
      <p v-else class="warning" role="alert">{{en?'The selected time zone is unavailable on this device. Choose a different zone.':'设备不支持所选时区，请改用其他时区。'}}</p>
      <p>{{en?'A simulated ledger keeps its original currency. This setting does not convert amounts or change AI billing.':'模拟账本沿用创建时的币种。这里的设置不会换算金额，也不会改变 AI 服务的计费币种。'}}</p>
      <label>{{en?'Warehouse':'仓库'}}
        <input list="warehouse-list" data-testid="region-warehouse" v-model="warehouse" required autocomplete="off">
        <datalist id="warehouse-list"><option v-for="name in selected?.warehouses" :key="name" :value="name"></option></datalist>
      </label>
      <label>{{en?'Factory':'工厂'}}
        <input list="factory-list" data-testid="region-factory" v-model="factory" required autocomplete="off">
        <datalist id="factory-list"><option v-for="name in selected?.factories" :key="name" :value="name"></option></datalist>
      </label>
      <p>{{en?'Choose an example or enter your own location. Names are for simulation only and imply no affiliation.':'可选择示例或填写自己的地点。示例名称只用于模拟，不代表任何合作关系。'}}</p>
      <p>{{en?'Full location names are for display. Set the short name for printed documents separately below. It must fit 32 narrow or 16 wide characters and use supported print characters.':'完整地点名称用于界面显示。请在下方单独设置单据简称，最多 32 个窄字符或 16 个宽字符，需使用打印字体支持的字符。'}}</p>
      <p v-if="badSite" class="warning" role="alert">{{en?'Enter 1–80 characters per location. Start with a letter or number and omit angle brackets.':'地点名称限 1 至 80 个字符，以文字或数字开头，不能包含尖括号。'}}</p>
      <RegionCodes v-model="carriers" kind="carrier" :labels="region.carrier_names"/>
      <RegionCodes v-model="platforms" kind="platform" :labels="region.platform_names"/>
      <p>{{en?'Enter 1–24 codes per list, separated by commas or lines. The first code is the default. Codes label simulated orders only. They do not connect external services.':'每组最多 24 个代码，用逗号或换行分隔，首项为默认值。代码仅用于标记模拟订单，不会连接外部服务。'}}</p>
      <p v-if="invalid" class="warning" role="alert" data-testid="region-invalid">{{en?'Use 1–32 characters per code. Start with A–Z, then use letters, digits, hyphens or underscores. Keep each list nonempty and omit duplicates.':'每个代码限 1 至 32 位，以英文字母开头，只能含英文字母、数字、短横线或下划线。每组至少一项，同组代码不能重复。'}}</p>
    </fieldset>
    <p v-if="central">{{messages.REGION_CENTRAL}}</p>
    <p v-else-if="businessIntent" role="alert" class="warning" data-testid="region-await-order">{{en?'Check the pending action in Orders before changing these settings.':'请先到订单中心核实待确认操作，再修改设置。'}}</p>
    <div v-else class="buttons">
      <button v-if="settingsIntent" data-testid="region-retry" type="button" class="solid" :disabled="locked" @click="update(true,true)">{{en?'Verify the original save':'核对原保存请求'}}</button>
      <button v-else data-testid="region-save" type="submit" class="solid" :disabled="cannotSave">{{en?'Save settings':'保存设置'}}</button>
      <button v-if="settingsIntent" data-testid="region-close" type="button" :disabled="locked" @click="retirePending">{{en?'Close unsent request':'关闭未入账请求'}}</button>
      <button data-testid="region-reset" type="button" :disabled="locked||!!settingsIntent||!!pendingRegion" @click="update(false)">{{en?'Reload saved settings':'重新加载已保存的设置'}}</button>
    </div>
    <p v-if="failure" data-testid="region-error" class="warning" role="alert">{{messages[failure]}}</p>
    <p v-if="status" data-testid="region-status" class="ok" role="status">{{messages[status]}}</p>
  </form>
</section>
</template>

<style scoped>
form,fieldset{display:grid;gap:14px;min-width:0;margin:0}
fieldset{grid-template-columns:repeat(2,minmax(0,1fr));padding:0;border:0}
h2,p{margin:0}
p{grid-column:1/-1;color:var(--sub);font-size:14px;line-height:1.5}
label{display:grid;gap:6px;font-size:14px;font-weight:600;min-width:0}
select,input{min-width:0;display:block;box-sizing:border-box;width:100%;max-width:100%;border-radius:6px;border:1px solid var(--control);padding:9px 12px;color:var(--ink);background:white;font:400 14px/1.5 var(--sans)}
.preview{background:var(--teal-bg);color:var(--teal);padding:9px 12px;border-radius:6px}
select:focus-visible,input:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.buttons{display:flex;flex-wrap:wrap;gap:10px}
.ok{color:var(--calm)}
@media(max-width:680px){fieldset{grid-template-columns:minmax(0,1fr)}}
</style>
