import {computed, shallowRef} from 'vue'
import {pollingAllowed, principal} from './identity'
import {request} from './session'
import {receiptChange,outstanding} from './receipts'

type Area = {
  country:string, locale:string, time_zone:string, currency:string, carriers:string[], platforms:string[]
}
export type Preset = Area & {
  name:string, local_language:string, warehouses:string[], factories:string[]
}
export type Region = Area & {
  revision:number, warehouse:string, factory:string, zones:string[], currencies:string[],
  presets:Preset[], platform_names:Record<string,string>, carrier_names:Record<string,string>
}

// The isolated engineering demo has no sign-in or saved warehouse settings.
const demo:Region={
  revision:0, country:'US', locale:'en-US', time_zone:'America/Los_Angeles', currency:'USD',
  carriers:['UPS','FEDEX','USPS','DHL','ONTRAC'], platforms:['AMAZON','EBAY','WALMART','SAMS_CLUB','SHOPIFY','ETSY','TARGET'],
  warehouse:'', factory:'', presets:[], platform_names:{}, carrier_names:{}, zones:[], currencies:[]
}
export const region=shallowRef<Region>(demo)
export const zone=computed(()=>region.value.time_zone)
export const pendingRegion=shallowRef<Region>()
export const regionBlocked=shallowRef(false)
export const settingsBusy=shallowRef(false)
export const settingsIntent=computed(()=>{
  void receiptChange.value
  try{return !!outstanding('region')}catch{return true}
})
export const businessIntent=computed(()=>{
  void receiptChange.value
  try{return !!outstanding('orders')||!!outstanding('dossier')}catch{return true}
})
export const reviewBusy=shallowRef(false)
export const reviewProblem=shallowRef('')
export const reviewBlocked=computed(()=>regionBlocked.value||businessIntent.value||settingsBusy.value||settingsIntent.value)
let checking:Promise<void>|undefined
function validate(config:Region) {
  if(!Number.isSafeInteger(config?.revision)||config.revision<0||config.revision>2147483647||
     !Array.isArray(config.carriers)||!config.carriers.length||!Array.isArray(config.platforms)||!config.platforms.length||
     !config.zones?.includes(config.time_zone)||!config.currencies?.includes(config.currency)||
     !config.presets?.some(p=>p.locale===config.locale)||!config.presets.some(p=>p.country===config.country)) {
    throw Error('REGION_FIELDS')
  }
  // Never silently interpret times in the device zone on an older browser.
  try { formatter(config.time_zone) }
  catch { throw Error('REGION_ZONE_UNSUPPORTED') }
}
export function setRegion(config:Region=demo) {
  if(config===demo){
    regionBlocked.value=settingsBusy.value=false
  }else validate(config)
  pendingRegion.value=undefined
  reviewProblem.value=''
  checking=undefined
  reviewBusy.value=false
  region.value={...demo,...config}
}
export const siteFields=['country','locale','time_zone','currency','warehouse','factory','platforms','carriers'] as const
function same(left:Region,right:Region) {
  return left.revision===right.revision&&siteFields.every(k=>String(left[k])===String(right[k]))
}
// An observation never rebases an open form. A confirmation is for one particular
// version only, and a second supervisor may publish another change during review.
async function check(approved?:Region) {
  const base=region.value, owner=principal.value
  const active=()=>owner===principal.value&&base===region.value&&pollingAllowed()
  try{
    const latest:Region=await request('/region')
    if(!active())return
    validate(latest)
    // A delayed response cannot withdraw a newer review or roll back a live view.
    if(latest.revision<Math.max(base.revision,pendingRegion.value?.revision??0))return
    reviewProblem.value=''
    if(approved&&same(latest,approved)&&!reviewBlocked.value){
      setRegion(latest)
    }else if(!pendingRegion.value||!same(latest,pendingRegion.value)){
      pendingRegion.value=same(latest,base)?undefined:latest
    }
  }catch(error){
    if(active())reviewProblem.value=(error as Error).message==='REGION_ZONE_UNSUPPORTED'?'zone':'offline'
  }
}
export async function refreshRegion() {
  if(!pollingAllowed()||reviewBusy.value||!region.value.warehouse)return
  if(!checking)checking=check()
  const task=checking
  try{await task}finally{if(checking===task)checking=undefined}
}
export async function acceptRegion() {
  const approved=pendingRegion.value, base=region.value
  if(!approved||reviewBlocked.value||reviewBusy.value)return
  reviewBusy.value=true
  try{
    await checking
    if(base===region.value&&approved===pendingRegion.value&&!reviewBlocked.value)await check(approved)
  }finally{
    if(base===region.value)reviewBusy.value=false
  }
}
export const shortName=(code:string,labels:Record<string,string>)=>Object.hasOwn(labels,code)?labels[code]:code
export const platformName=(code:string)=>shortName(code,region.value.platform_names)
export const carrierName=(code:string)=>shortName(code,region.value.carrier_names)

function formatter(timeZone:string) {
  return new Intl.DateTimeFormat('en-GB-u-ca-gregory-nu-latn',{
    timeZone, year:'numeric', month:'2-digit', day:'2-digit',
    hourCycle:'h23', hour:'2-digit', minute:'2-digit', second:'2-digit'
  })
}
const clock=computed(()=>formatter(zone.value))

// Date inputs and time comparisons need a stable format, regardless of the display locale.
export function fixedStamp(value:string|number|Date) {
  const date=value instanceof Date?value:new Date(value)
  if(!Number.isFinite(date.getTime()))return '—'
  const p=Object.fromEntries(clock.value.formatToParts(date).map(part=>[part.type,part.value]))
  return p.year.padStart(4,'0')+'-'+p.month+'-'+p.day+' '+p.hour+':'+p.minute+':'+p.second
}
export function siteMinute(iso:string|null) {
  return iso?fixedStamp(iso).slice(0,16).replace(' ','T'):''
}

const clocks=computed(()=>{
  const {locale,time_zone:timeZone}=region.value
  const local=(fields:Intl.DateTimeFormatOptions)=>new Intl.DateTimeFormat(locale,{timeZone,...fields})
  return {
    full:local({dateStyle:'short',timeStyle:'medium'}),
    minute:local({dateStyle:'short',timeStyle:'short'}),
    compact:local({month:'numeric',day:'numeric',hour:'numeric',minute:'2-digit'}),
    time:local({timeStyle:'short'}),
    seconds:local({timeStyle:'medium'})
  }
})
export function siteStamp(value:string|number|Date, style:keyof typeof clocks.value='full'){
  const date=value instanceof Date?value:new Date(value)
  return Number.isFinite(date.getTime())?clocks.value[style].format(date):'—'
}

// Try the offsets on both sides of a possible clock change. A gap has no match,
// a repeated minute has two. In either case staff must choose an unambiguous time.
export function instant(local:string) {
  if(!/^\d{4}-\d\d-\d\dT\d\d:\d\d$/.test(local))return NaN
  const wall=Date.parse(local+':00Z')
  if(!Number.isFinite(wall))return NaN
  const matches=new Set<number>()
  for(const delta of [-86400000,0,86400000]){
    const probe=wall+delta
    const offset=Date.parse(fixedStamp(probe).replace(' ','T')+'Z')-probe
    const candidate=wall-offset
    if(fixedStamp(candidate).replace(' ','T')===local+':00')matches.add(candidate)
  }
  return matches.size===1?[...matches][0]:NaN
}

export const wholeUnits=(currency:string)=>currency==='JPY'||currency==='KRW'
const numberFormats=new Map<string,Intl.NumberFormat>()
const knownCurrencies=new Set(Intl.supportedValuesOf('currency'))
export function price(cents:number|undefined, currency:string|undefined,locale=region.value.locale){
  if(typeof cents!=='number'||!Number.isSafeInteger(cents)||typeof currency!=='string'||!knownCurrencies.has(currency))return ''
  // Preserve fractional amounts on any historical record, including zero-decimal currencies.
  const decimals=wholeUnits(currency)&&cents%100===0?0:2
  try{
    locale=typeof locale==='string'&&locale?Intl.NumberFormat.supportedLocalesOf([locale])[0]||'en-US':'en-US'
  }catch{locale='en-US'}
  const key=locale+'-'+currency+'-'+decimals
  let format=numberFormats.get(key)
  if(!format){
    format=new Intl.NumberFormat(locale,{style:'currency',currency,currencyDisplay:'code',minimumFractionDigits:decimals,maximumFractionDigits:decimals})
    numberFormats.set(key,format)
  }
  // Feed decimal digits directly to Intl, avoiding rounding in a floating quotient.
  const raw=String(Math.abs(cents)).padStart(3,'0')
  const amount=(cents<0?'-':'')+raw.slice(0,-2)+'.'+raw.slice(-2)
  return (format.format as (value:string|number)=>string)(amount)
}
