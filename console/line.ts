import {computed, ref} from 'vue'
import {can} from './identity'
import {request, type Lab} from './session'
import {allowed, available, desks, network, roles, type Desk, type Tone} from './workbench'

export type Waiting = {stop:string,ref:string,order:string|null,note:string,since:string|null,due:string|null,late:boolean}
export type Load = {count:number,late:number}
export type Stop = {id:string,desk:Desk,panel:string,name:string,code:string,tone:Tone,open:boolean}
type Report = {desk:Desk,at:string,stops:Record<string,Load>,board:Waiting[]}

const reports = ref<Partial<Record<Desk,Report>>>({})
export const checked = ref('')
export const stale = ref(false)

// The desk that opens a page several desks share: stay at the present one if it has the page.
export function owner(panel:string, here?:Desk) {
  const choices = allowed().filter(d => panel in available(d))
  return here && choices.includes(here) ? here : choices[0]
}
export function stopsOf(here?:Desk):Stop[] {
  return network.flatMap(({tone,stops}) => stops.flatMap(([d,panel,code]) => {
    const shared = panel==='orders' || panel==='samples'
    const desk = shared ? owner(panel,here) : d
    const name = desk && available(desk)[panel]
    // Staff see the rest of the route in grey, so they know where a parcel goes next.
    const known = tone==='depot' ? undefined : (desks[d].panels as Record<string,string>)[panel]
    return name || known ? [{id:(desk||d)+'-'+panel, desk:desk||d, panel, code, tone, name:name||known!, open:!!name}] : []
  }))
}
export const loads = computed(() => {
  const all:Record<string,Load> = {...reports.value.manage?.stops}
  for (const d of roles) if (d!=='manage') Object.assign(all, reports.value[d]?.stops)
  return all
})
export const board = computed(() => {
  const seen = new Set<string>()
  return roles.flatMap(d => reports.value[d]?.board||[]).filter(w => {
    const key = w.stop+' '+w.ref
    return seen.has(key) ? false : !!seen.add(key)
  }).sort((a,b) => Number(b.late)-Number(a.late) || Number(!a.due)-Number(!b.due)
    || (a.due||'').localeCompare(b.due||'') || (a.since||'~').localeCompare(b.since||'~'))
})
// On a working page the line shrinks to one strip. The present desk is spelled out, the others fold into one stop each.
export type Tab = {key:string,name:string,tone:Tone,zone?:boolean,fixed?:boolean,current?:boolean,load?:Load,desk?:Desk,panel?:string,go?:[Desk,string]}
function sum(stops:Stop[]):Load {
  return stops.reduce((all,s) => ({count:all.count+(loads.value[s.id]?.count||0),late:all.late+(loads.value[s.id]?.late||0)}),{count:0,late:0})
}
export function stripOf(here:Desk, panel:string):Tab[] {
  const tabs:Tab[] = [], groups:Stop[][] = []
  for (const s of stopsOf(here)) if (s.open) {
    const last = groups.at(-1)
    if (last && last[0].desk===s.desk && last[0].panel!=='orders') last.push(s)
    else groups.push([s])
  }
  let labelled = false
  for (const group of groups) {
    const {desk,tone} = group[0], first = Object.keys(available(desk))[0], main = group.some(s => s.panel===first)
    if (desk===here || group[0].panel==='orders') {
      if (group[0].panel!=='orders' && !labelled) {
        labelled = true
        tabs.push({key:desk,name:desks[desk].short,tone,zone:true,fixed:true,current:true,desk})
      }
      for (const s of group) tabs.push({key:s.id,name:s.name,tone,panel:s.panel,current:s.panel===panel,load:loads.value[s.id],go:[s.desk,s.panel]})
    } else {
      const alone = group.length===1
      tabs.push({key:desk+group[0].panel,name:alone?group[0].name:desks[desk].short,tone,zone:!alone,load:sum(group),
        desk:main?desk:undefined,go:[desk,main?first:group[0].panel]})
    }
  }
  return tabs
}
let serial = 0
export function clearLine() {
  serial++
  reports.value = {}
  checked.value = ''
  stale.value = false
}
export async function readLine(lab:Lab) {
  const turn = ++serial
  const wanted = roles.filter(d => can(d))
  const found = await Promise.allSettled(wanted.map(d => request('/workbench/line?desk='+d, lab.auth[desks[d].actor])))
  if (turn!==serial) return
  const next:Partial<Record<Desk,Report>> = {}
  found.forEach((r,i) => { if (r.status==='fulfilled') next[wanted[i]] = r.value as Report })
  stale.value = found.some(r => r.status==='rejected')
  reports.value = next
  checked.value = Object.values(next)[0]?.at||checked.value
}

// What a waiting parcel needs, action first.
export const notes:Record<string,[string,string]> = {
  TO_PACK:['扫码装箱','还没有发货录像'],
  UPLOAD:['核对回执','已封存，等待签收'],
  HELD:['交主管核对','原件已冻结'],
  WAIT_RETURN:['核对退件号','等退件到仓'],
  UNINSPECTED:['拆箱验货','已收件，还没有检查记录'],
  NEED_INFO:['补齐材料','缺件，暂时不能复核'],
  OPEN:['开始复核','新申请'],
  IN_REVIEW:['核对重量和录像','等待人工意见'],
  DECIDED:['登记平台结果','已有人工意见'],
  CLAIM:['审批归属','录像对应的包裹待定'],
  INCIDENT:['认领告警并复测','工位已停新单'],
  HANDOVER:['签收接班','交班进行中'],
  DEVICE:['运行自检','设备异常'],
  NOTICE:['登记更正凭据','更正通知未登记'],
}
export function elapsed(from:string, to:string) {
  const minutes = Math.max(0, Math.round((Date.parse(to)-Date.parse(from))/60000))
  if (minutes<60) return `${minutes} 分钟`
  return minutes<2880 ? `${Math.round(minutes/60)} 小时` : `${Math.round(minutes/1440)} 天`
}

export type Leg = {title:string,state:'done'|'now'|'late'|'next',tone?:Tone,at?:string}
// How far a balance leans, in degrees. A small difference still shows, and a large one stops at the end of the scale.
export function lean(out:number, back:number) {
  if (out===back) return 0
  return Math.sign(out-back)*Math.min(8, 1.8+Math.abs(out-back)/Math.max(out,back,1)*18)
}
