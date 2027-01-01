<script setup lang="ts">
import {region,refreshRegion} from './region'
import {deletingWord} from './wordDeletion'
import {language} from './locale'
import {claims,displayId,matchesDossier} from './orderCases'
import {saveOnce,checkOriginalProof,closeMissing} from './receipts'
import type {Ticket} from './receiptMatch'
import {computed,ref,shallowRef,nextTick,onBeforeUpdate,onUpdated,onMounted,onBeforeUnmount,onUnmounted,watch} from 'vue'
import ProofDraftChoice from './ProofDraftChoice.vue'
import {request,type Lab} from './session'
import {can,principal} from './identity'
import {go,guardEditor,type Desk} from './workbench'
import {scenarios,price,type Order} from './orders'
import {conditions,fileLabel,formatTime} from './chain'
import ChainDesk from './ChainDesk.vue'
import AdvicePanel from './AdvicePanel.vue'
import ChainFiles from './ChainFiles.vue'
import EvidenceView from './EvidenceView.vue'
import LegCard from './LegCard.vue'
import Ruler from './Ruler.vue'
import Scale from './Scale.vue'
import StepLine from './StepLine.vue'
import {cover} from './evidence'
import {operation,phase,decisions,progress,problems,download,type Step,type RecordState} from './dossier'

const props=defineProps<{source:'SIM'|'DESK',order:Order,desk:Desk,lab:Lab,cid:string,disabled:boolean}>()
const emit=defineEmits<{changed:[],choose:[cid:string],locked:[value:boolean]}>()
const scope={source:props.source,oid:String(props.order.id)}
const snapshot=ref<RecordState>(),busy=ref(false),error=ref(''),ok=ref(''),synced=ref(false)
const cid=computed(()=>props.cid),en=computed(()=>language.value==='en')
const composing=ref(false),interrupted=ref(false)
const officeNote=ref<HTMLInputElement>(),releaseNote=ref<HTMLInputElement>()
const record=computed(()=>snapshot.value&&matchesDossier(props.source,props.order,snapshot.value)?snapshot.value:undefined)
const pending=ref<{action:string,command_id:string,[k:string]:unknown}>()
let original:Ticket|undefined
const note=ref(''),decision=ref(''),confirmed=ref(false),image=ref(''),picker=ref<HTMLInputElement>()
const alternative=shallowRef<{previous:string,field:HTMLInputElement,peer?:boolean,extra?:string}>()
const active=computed(()=>claims(props.source,props.order)?.get(cid.value))
const chosen=computed(()=>active.value&&record.value?.cases.find(c=>c.cid===cid.value))
const frozen=computed(()=>chosen.value?.existing?.some(c=>c.held)||active.value?.state==='CANCELLED')
const office=can('manage')||can('risk')||can('service')
const manager=can('manage')&&can('approve')
const sim=props.source==='SIM'
const capture=props.desk==='shipping'||props.desk==='returns'
const lane=props.desk==='returns'?'returns':'shipping'
const ticket=computed(()=>lane==='returns'?cid.value:'')
const entries=computed(()=>record.value?.events.filter(e=>e.cid===''&&['prepare','release','seal'].includes(e.action)||
  !!chosen.value&&e.cid===cid.value)||[])
function leg(ref:string){
 return [...entries.value].reverse().find(e=>e.cid===ref&&['prepare','release','seal'].includes(e.action))
}
const job=computed(()=>leg(ticket.value))
const signed=computed(()=>entries.value.filter(e=>e.action==='seal'))
const legs=computed(()=>{
 const inbound=chosen.value?.physical?[cid.value]:[]
 // A station is never sent the other lane's records, so it cannot say whether that side was filmed.
 return (office?['',...inbound]:lane==='returns'?inbound:['']).map(ref=>{
  const last=leg(ref),seal=last?.action==='seal'?last:undefined,still=seal?.files&&cover(seal.files)
  return {ref,seal,title:ref?'退回原片':'发货原片',book:ref?active.value?.net:props.order.net,
   detail:still?fileLabel(still.name):ref?'退货工位 RC-02':'发货工位 ST-03',state:last?.action==='prepare'?'待归档':'待采集'}
 })
})
const framed=computed(()=>legs.value.some(l=>l.seal?.files))
// Draw a weight difference once: as figures when they match the server's own sentence, otherwise keep that sentence.
const gaps=computed(()=>legs.value.flatMap(({ref,seal,book})=>{
 const net=seal?.net_g,label=ref?'退货':'发货'
 const text=`${label}账面 ${book} 克，模拟采集 ${net} 克`
 return book!=null&&net!=null&&chosen.value?.warnings?.includes(text)?[{text,book,net,title:label+'实采比账面'+(net<book?'少':'多')}]:[]
}))
const cautions=computed(()=>(chosen.value?.warnings||[]).filter(w=>!gaps.value.some(g=>g.text===w)))
const grams=(n:number)=>n.toLocaleString(region.value.locale)+' g'
const supplements=computed(()=>entries.value.filter(e=>e.action==='submit'&&e.files?.length))
const stage=computed(()=>chosen.value?.stage||'')
// The next person acts on this conclusion and its reason, so keep it out of the folded history.
const verdict=computed(()=>{
 const from=stage.value==='REWORK'?['reject','withdraw']:['MORE','JUDGED','REQUESTED','APPROVED'].includes(stage.value)?['judge']:[]
 return [...entries.value].reverse().find(e=>from.includes(e.action))
})
const archive=computed(()=>[...entries.value].reverse().find(e=>['approve','export'].includes(e.action)))
const locked=computed(()=>busy.value||!!pending.value)
const length=computed(()=>Array.from(note.value.trim()).length)
const invalid=computed(()=>length.value<4||length.value>240||
 /[\p{C}\p{Zl}\p{Zp}]|[^\S ]/u.test(note.value)||
 !/[^\p{M}\p{Z}\p{Default_Ignorable_Code_Point}\u2800]/u.test(note.value))
const help=computed(()=>en.value?'Enter 4–240 printable characters.':'请填写 4 至 240 个可打印字符。')
const valid=computed(()=>!alternative.value&&!invalid.value&&!locked.value&&!props.disabled&&!composing.value&&!frozen.value)
watch(()=>locked.value||composing.value,value=>emit('locked',value),{flush:'sync'})
const needsAck=computed(()=>!!chosen.value?.warnings?.length&&decision.value!=='MORE')
const name=(c:string)=>sim?'MA-'+c.padStart(8,'0'):c
const fileParams=(e:Step)=>({...scope,version:String(e.version)})
const empty=()=>{interrupted.value=false;alternative.value=undefined;note.value='';decision.value='';confirmed.value=false;image.value='';synced.value=false;if(picker.value)picker.value.value=''}
const dirty=computed(()=>!!(alternative.value||note.value||decision.value||confirmed.value||image.value))
function takeFieldEdit(compare=false){
 if(composing.value||locked.value)return false
 const field=[officeNote.value,releaseNote.value].find(f=>f?.isConnected&&!f.disabled&&f.value!==note.value)
 if(!field)return false
 if(compare)alternative.value={...alternative.value,previous:alternative.value?.previous??note.value,field}
 note.value=field.value
 return true
}
// An editing tool can set the DOM value without dispatching input. Vue's
// next v-model update would then overwrite it, even on an unrelated change.
// Scope the comparison to the same case and the last painted model only.
let paintedCase=cid.value,paintedText=note.value
onBeforeUpdate(()=>{
 if(paintedCase===cid.value&&paintedText===note.value&&record.value&&!frozen.value){
  if(word)protectPeer(word.field)
  else takeFieldEdit(true)
 }
})
onUpdated(()=>{paintedCase=cid.value;paintedText=note.value})
async function chooseDraft(restore:boolean|'extra'){
 const draft=alternative.value
 if(!draft||!draft.field.isConnected||locked.value||props.disabled||composing.value||frozen.value)return
 if(takeFieldEdit(true))return
 alternative.value=undefined
 if(restore)note.value=restore==='extra'?(draft.extra??draft.previous):draft.previous
 error.value=''
 await nextTick()
 if(draft.field.isConnected&&!draft.field.disabled)draft.field.focus()
}
function mayLeave(){
 if(locked.value||composing.value)return false
 takeFieldEdit()
 return !dirty.value||window.confirm(en.value?'Discard the unsaved note and attachments for this case?':'放弃这笔售后未保存的说明和附件？')
}
const release=guardEditor(()=>{
 takeFieldEdit()
 if(!dirty.value&&!composing.value)return true
 return window.confirm(en.value?'Leave this case? Unsaved text and attachments will be lost.':'离开此案？未保存的文字和附件将丢失。')
})
type NoteField=HTMLInputElement&{composing?:boolean}
// A keyboard or pointer selection before composition is evidence of a
// replacement. A range opened by the input method itself is not.
// Issue a distinct owner on every visit, even a return to the same claim.
// A detached input retains the framework's model listeners. Reject events
// before they can touch the new draft, including during keyed unmount.
let visit={}
const owners=new WeakMap<NoteField,object>()
const vNoteOwner={
 beforeMount(field:NoteField){owners.set(field,visit)},
 beforeUnmount(field:NoteField){
  owners.delete(field)
  field.composing=false
  if(word?.field===field)finishNote()
 }
}
function owns(field:NoteField){
 return field.isConnected&&owners.get(field)===visit&&
   (officeNote.value===field||releaseNote.value===field)
}
function rejectRetired(event:Event){
 const field=event.target as NoteField
 if(owns(field))return false
 field.composing=false
 event.stopImmediatePropagation()
 return true
}
// A worker with two roles can see both inputs. A tool may have written to
// the other one without an event. Capture it before Vue mirrors this edit.
function protectPeer(field:NoteField){
 const other:NoteField|undefined=field===officeNote.value?releaseNote.value:officeNote.value
 if(!owns(field)||!other||!owns(other)||other.disabled||other.composing||
    other.value===note.value||other.value===paintedText)return
 // Pin the first offer until an explicit choice. A later tool edit must
 // not replace the only copy of that draft while the operator types.
 const previous=alternative.value?.previous??other.value
 const extra=other.value===previous?alternative.value?.extra:other.value
 alternative.value={field,previous,extra,peer:true}
 // A cancelled composition can leave the model unchanged. Consume the
 // captured value so a later render cannot reclassify it as a fresh edit.
 other.value=note.value
}
let warningUntil=0
function interruptedInput(){
 warningUntil=performance.now()+2500
 interrupted.value=true
}
function edited(){
 // A single keystroke can interrupt a candidate and produce a second
 // input in the same turn. Keep the warning through that edit.
 if(performance.now()>=warningUntil)interrupted.value=false
}
let selection:{field:NoteField,value:string,from:number,to:number}|undefined
function rememberSelection(event:Event){
 // A missing compositionend can leave the first word open. Keep a later
 // selection for the next word without changing the current word's decision.
 const field=event.target as NoteField
 if(!owns(field)||document.activeElement!==field)return
 const from=field.selectionStart??0,to=field.selectionEnd??0
 selection={field,value:field.value,from,to}
}
// During a busy frame a trusted click can arrive before the selection
// catches up. Only a stationary, unmodified mouse click ends a selection.
// A direction change alone can also be a script reselecting the same text.
let mousePick:{field:NoteField,x:number,y:number,from:number,to:number,value:string}|undefined
function startPick(e:PointerEvent){
 mousePick=undefined
 const field=e.target as NoteField
 if(!e.isTrusted||!e.isPrimary||e.pointerType!=='mouse'||e.button!==0||
    e.shiftKey||e.ctrlKey||e.metaKey||e.altKey||!owns(field))return
 const from=field.selectionStart??0,to=field.selectionEnd??0
 if(from!==to)mousePick={field,x:e.clientX,y:e.clientY,from,to,value:field.value}
}
function movePick(e:PointerEvent){
 if(mousePick&&(Math.abs(e.clientX-mousePick.x)>1||Math.abs(e.clientY-mousePick.y)>1))mousePick=undefined
}
function clearPick(){mousePick=undefined}
function endPick(e:MouseEvent){
 const pick=mousePick
 clearPick()
 if(!pick||!e.isTrusted||e.defaultPrevented||e.detail!==1||e.button!==0||
    e.shiftKey||e.ctrlKey||e.metaKey||e.altKey||pick.field!==e.target||
    Math.abs(e.clientX-pick.x)>1||Math.abs(e.clientY-pick.y)>1)return
 const {field,from,to,value}=pick
 if(!owns(field)||field!==document.activeElement||field.value!==value||
    field.selectionStart!==from||field.selectionEnd!==to)return
 selection={field,value,from:to,to}
}
const rangeEvents={pointerdown:startPick,pointermove:movePick,pointercancel:clearPick,dragstart:clearPick,click:endPick,
                   compositionupdate:reportWord,focus:rememberSelection,select:rememberSelection,selectionchange:rememberSelection,
                   keyup:rememberSelection,pointerup:rememberSelection}
let word:{field:NoteField,base:string,last:string,from:number,to:number,own:boolean,replacing?:boolean,
  selected:boolean,reports:string[],cursor?:number,escape?:boolean,blurred?:boolean}|undefined
function beginNote(event:Event){
 const field=event.target as NoteField
 if(rejectRetired(event)||field.disabled)return
 clearPick()
 if(word&&word.field!==field){
  if(document.activeElement!==field){event.stopImmediatePropagation();return}
  resolveBlur(word)
 }
 // Mark it in capture. A reactive render can precede the framework's
 // bubble listener and reset a tool's unreported selection and value.
 field.composing=true
 protectPeer(field)
 const selected=selection?.field===field&&selection.value===field.value&&
   selection.from!==selection.to&&selection.from===field.selectionStart&&selection.to===field.selectionEnd
 let cursor=selection?.field===field&&selection.value===field.value&&selection.from===selection.to?
   selection.from:undefined
 selection=undefined
 if(word?.field===field&&composing.value&&field.value===word.last){
  // The old IME may never have finished. A new selection belongs to the
  // next word. Map it onto the confirmed text before the IME writes, and
  // leave an external replacement and its selection completely untouched.
  const {base,last,from,to}=word
  if(last!==base)interruptedInput()
  const limit=last.length-(base.length-to)
  if(cursor!==undefined)cursor=cursor<=from?cursor:cursor<limit?to:to+cursor-limit
  let a=field.selectionStart??0,b=field.selectionEnd??0
  const direction=field.selectionDirection??'none'
  if(a===0&&b===last.length&&b>0)b=base.length
  else if(a>=from&&b<=limit){a=from;b=to}
  else{
   const map=(pos:number)=>pos<=from?pos:pos<limit?to:to+pos-limit
   a=map(a)
   b=map(b)
  }
  field.value=base
  field.setSelectionRange(a,b,direction)
 }
 word={field,base:field.value,last:field.value,from:field.selectionStart??0,to:field.selectionEnd??0,own:false,selected,cursor,reports:[]}
 composing.value=true
}
function finishNote(){
 if(word)word.field.composing=false
 clearPick()
 selection=undefined
 composing.value=false
 word=undefined
}
function guardChange(event:Event){
 if(rejectRetired(event))return
 // Vue also interprets change as a composition end. A candidate at
 // focus loss has no confirmation yet. Give the native end priority.
 if(word)event.stopImmediatePropagation()
}
function endNote(event:CompositionEvent){
 if(rejectRetired(event))return
 const draft=word
 if(!draft||event.target!==draft.field){
  event.stopImmediatePropagation()
  return
 }
 const {field,base,from,to}=draft
 const left=base.slice(0,from),right=base.slice(to)
 if(event.data===''&&from!==to&&field.value===left+right&&
    (draft.selected||draft.escape||!deletingWord(base,from,to,draft.cursor,draft.reports))){
  field.value=base
  field.setSelectionRange(from,to)
 }else if(event.data&&draft.blurred&&field.value===draft.last){
  field.value=left+event.data+right
 }
 // Consume the completion here. There must be no second model input
 // treated as a tool edit when a cancelled selection was restored.
 protectPeer(field)
 note.value=field.value
 edited()
 finishNote()
}
function markEscape(event:KeyboardEvent){
 if(word&&event.target===word.field)word.escape=event.key==='Escape'||event.code==='Escape'
}
function reportWord(event:CompositionEvent){
 if(word&&event.target===word.field&&event.data&&word.reports.at(-1)!==event.data)
   word.reports.push(event.data)
}
// Some input methods stop without compositionend when a text tool replaces
// the field. Preserve the replacement and exclude the last unaccepted span.
function trackNote(event:Event){
 if(rejectRetired(event))return
 const field=event.target as NoteField
 if(word&&word.field!==field){
  if(document.activeElement!==field){
   if(event.type==='input'&&!(event as InputEvent).isComposing)protectPeer(word.field)
   event.stopImmediatePropagation()
   return
  }
  resolveBlur(word)
 }
 if(event.type==='input'&&!word&&!(event as InputEvent).isComposing){
  // A render can run between capture and Vue's model listener. Commit this
  // reported edit first so the comparison cannot mistake it for a silent one.
  protectPeer(field)
  note.value=field.value
  edited()
 }
 if(event.type==='input')selection=undefined
 if(event.type==='input'&&alternative.value?.field===event.target&&!alternative.value?.peer&&!(event as InputEvent).isComposing)
  alternative.value=undefined
 const prior=word
 if(!prior||!composing.value||event.target!==prior.field)return
 const e=event as InputEvent
 const own=e.isComposing||/composition/i.test(e.inputType??'')
 const now=field.value
 if(event.type==='beforeinput'){
  prior.own=own
  // WebKit can drop the first keystroke if we change a full selection during
  // beforeinput. Leave it intact and consume the browser's actual input.
  prior.replacing=!own&&!!now&&field.selectionStart===0&&field.selectionEnd===now.length
  if(prior.replacing)return
 }
 if(own||prior.own){
  if(event.type==='input'){
   const {base,from,to}=prior
   const left=base.slice(0,from),right=base.slice(to)
   const part=now.slice(from,now.length-right.length)
   if(part&&now===left+part+right&&prior.reports.at(-1)!==part)prior.reports.push(part)
   prior.own=false
   prior.last=now
  }
  return
 }
 if(event.type==='input'&&!prior.replacing&&now===prior.last&&e.inputType!=='insertReplacementText')return
 const {base,last,from,to}=prior
 const left=base.slice(0,from),right=base.slice(to)
 const start=field.selectionStart??0,caret=field.selectionEnd??now.length
 const end=last.length-right.length
 const candidate=last!==base&&end>from&&last.startsWith(left)&&last.endsWith(right)?last.slice(from,end):''
 if(event.type==='beforeinput'&&now===last){
  const deletingCandidate=candidate&&start>=from&&caret<=end&&(
   /^delete(?:Content|Word|SoftLine|HardLine)Backward$/.test(e.inputType)&&caret>from||
   /^delete(?:Content|Word|SoftLine|HardLine)Forward$/.test(e.inputType)&&start<end)
  if(deletingCandidate){
   // One key cancels the open word. Do not also delete an adjacent character.
   if(!event.cancelable){field.setSelectionRange(from,end);return}
   event.preventDefault()
  }
  // Preserve both endpoints across a removed provisional span. Otherwise
  // typing at Home or replacing a range inserts at the old composition point.
  const map=(pos:number)=>pos<=from?pos:pos>=end?to+pos-end:from
  field.value=base
  if(!candidate||deletingCandidate||start>=from&&caret<=end)field.setSelectionRange(from,to)
  else field.setSelectionRange(map(start),map(caret))
 }else if(event.type==='input'&&!prior.replacing&&candidate){
  // A matching prefix alone cannot distinguish an append from a replacement.
  // Only remove a provisional insertion when the reported delta proves it.
  const inserted=e.data
  if(from===to&&e.inputType==='insertText'&&inserted&&caret>=end+inserted.length&&
     now.slice(caret-inserted.length,caret)===inserted&&now.slice(0,caret-inserted.length)+now.slice(caret)===last){
   field.setRangeText('',from,end,'preserve')
  }else if(!e.inputType&&now.includes(candidate)){
   alternative.value??={field,previous:base}
  }
 }
 protectPeer(field)
 field.composing=false
 finishNote()
 note.value=field.value
 interruptedInput()
}
function resolveBlur(draft:NonNullable<typeof word>){
 const {field,base,last}=draft
 if(word!==draft||!owns(field))return
 protectPeer(field)
 if(field.value!==last&&field.value!==base){
  alternative.value??={previous:base,field}
  note.value=field.value
 }else note.value=field.value=base
 finishNote()
 interruptedInput()
}
function blurNote(event:FocusEvent){
 if(rejectRetired(event))return
 clearPick()
 if(selection?.field===event.target)selection=undefined
 const draft=word
 if(!draft||draft.field!==event.target)return
 draft.blurred=true
 // An external replacement is already visible at blur. Show the pending
 // choice now, even if the timer below is delayed by a busy tab. The
 // composition lock still prevents accepting it before the end settles.
 protectPeer(draft.field)
 if(draft.field.value!==draft.last&&draft.field.value!==draft.base)
  alternative.value??={field:draft.field,previous:draft.base}
 // Some keyboards finish after blur. A newer composition, another visit
 // or a retired field invalidates this callback without touching the note.
 setTimeout(()=>resolveBlur(draft),0)
}
defineExpose({mayLeave})
function leavePage(event:BeforeUnloadEvent){
 takeFieldEdit()
 // The first word may be visible before the editor emits a committed value.
 if(dirty.value||composing.value||pending.value){event.preventDefault();event.returnValue=true}
}
function pick(event:Event){
 const input=event.target as HTMLSelectElement
 if(props.disabled||!mayLeave()){input.value=cid.value;return}
 emit('choose',input.value)
}
let alive=true,sequence=0
watch(cid,()=>{visit={};warningUntil=0;sequence++;finishNote();empty();ok.value='';error.value=''}, {flush:'sync'})
function fail(e:unknown){
 const reason=e instanceof Error?e.message:''
 error.value=reason.startsWith('STALE_REGION')?(en.value?'Site settings changed. Review them before saving.':'地区设置已变化，保存前请重新核对。'):
  problems[reason.split(' ')[0]]||'操作未完成，请核对网络连接和登录状态。'
 if(reason.startsWith('STALE_REGION'))void refreshRegion().catch(()=>{})
}
async function read(){
 const token=++sequence,user=principal.value
 const current=()=>alive&&token===sequence&&principal.value===user
 try{
  const data=await request('/dossier/state?'+new URLSearchParams(scope)) as RecordState
  if(!current())return
  if(data?.source!==scope.source||data.oid!==scope.oid||!Number.isSafeInteger(data.version)||data.version<0||
     !Array.isArray(data.events)||data.events.some(step=>!step||typeof step.action!=='string')||
     !Array.isArray(data.cases)||data.cases.some(item=>!item||typeof item.cid!=='string'))throw Error('DOSSIER_CHANGED')
  snapshot.value=data
  if(cid.value&&data.cases.filter(c=>c.cid===cid.value).length!==1)emit('choose','')
  if(!record.value)emit('changed')
 }catch(e){
  if(!current())return
  snapshot.value=undefined
  fail(e)
  if(/HTTP (401|403|404)/.test(String(e)))emit('choose','')
 }
}
async function reload(){
 if(!mayLeave())return
 empty()
 busy.value=true;error.value='';ok.value=''
 try{await read()}finally{busy.value=false}
}
function send(action:string,extra:Record<string,unknown>={}){
 const data=record.value
 if(!data||locked.value||props.disabled||composing.value)return
 if(takeFieldEdit(true)||alternative.value){
  error.value=en.value?'The note changed. Review the text before continuing.':'说明已变化，请核对后再继续。'
  return
 }
 const laneOp=['prepare','release','seal'].includes(action)
 if('note' in extra&&!valid.value)return
 if((!laneOp||ticket.value)&&(!chosen.value||frozen.value))return
 pending.value={...scope,cid:laneOp?ticket.value:cid.value,revision:data.revision,version:data.version,
  action,command_id:crypto.randomUUID(),region_revision:region.value.revision,...extra}
 void commit(false)
}
async function commit(checking:boolean){
 const cmd=pending.value
 if(!cmd||busy.value)return
 busy.value=true;error.value='';ok.value=''
 try{
  const result=checking?await checkOriginalProof(cmd):await saveOnce('dossier',cmd,false,t=>{original=t})
  if(!alive||result.command_id!==cmd.command_id)return
  original=undefined
  pending.value=undefined
  ok.value=(result.replayed?'已核对原提交。':'')+operation[cmd.action]+'成功'
  empty()
  await read()
 }catch(e){
  if(!alive)return
  fail(e)
  if(!checking&&!original)pending.value=undefined
 }
 finally{busy.value=false}
}
async function retirePending(){
 const cmd=pending.value
 if(!cmd||busy.value)return
 busy.value=true
 try{
  if(original?.command_id!==cmd.command_id)throw Error('RECEIPT_UNKNOWN')
  if(await closeMissing('dossier',en.value,false,original)&&alive&&pending.value===cmd){
   original=undefined
   pending.value=undefined
   error.value=''
   ok.value=en.value?'Unsent request closed. Review the draft before submitting.':'未入账请求已关闭，提交前请核对草稿。'
  }
 }catch{
  if(alive)error.value=en.value?'Could not close this request. Check the original action.':'无法关闭此请求，请核对原操作。'
 }finally{busy.value=false}
}
async function save(item:Step){
 if(props.disabled||locked.value||item.cid!==cid.value||!chosen.value||frozen.value)return
 takeFieldEdit(true)
 busy.value=true;error.value=''
 try{await download(scope,item);ok.value='申诉包校验通过，已开始下载。'}
 catch(e){fail(e)}finally{busy.value=false}
}
function choose(){
 // Read an edit before FileReader locks the form. Waiting until Vue updates
 // the disabled input would replace the visible text with the older model.
 takeFieldEdit(true)
 const file=picker.value?.files?.[0]
 image.value='';error.value=''
 if(!file)return
 if(!['image/png','image/jpeg'].includes(file.type)||file.size>2097152){
  error.value=problems.DOSSIER_PHOTO
  if(picker.value)picker.value.value=''
  return
 }
 const reader=new FileReader(),target=cid.value
 busy.value=true
 reader.onload=()=>{if(target===cid.value)image.value=String(reader.result).split(',')[1]}
 reader.onerror=()=>{error.value=problems.DOSSIER_PHOTO}
 reader.onloadend=()=>{busy.value=false}
 reader.readAsDataURL(file)
}
onMounted(()=>{window.addEventListener('beforeunload',leavePage);void reload()})
onBeforeUnmount(()=>{visit={};finishNote()})
onUnmounted(()=>{release();alive=false;sequence++;window.removeEventListener('beforeunload',leavePage)})
</script>

<template>
<section class="dossier" data-testid="dossier" :aria-busy="busy">
 <header class="case-heading">
  <h2>{{displayId(source,order.id,'MO-')}}</h2>
  <b v-if="stage" class="stage" :data-stage="stage" data-testid="proof-stage">{{phase[stage]}}</b>
  <button :disabled="locked||disabled||composing" @click="reload" data-testid="proof-refresh">刷新证据</button>
 </header>
 <p v-if="error" role="alert" class="bad">{{error}}</p>
 <p v-if="interrupted" role="alert" class="bad" data-testid="proof-interruption">{{en?'Input was interrupted. Check the note before submitting.':'输入中断，请核对说明后再提交。'}}</p>
 <p v-if="ok" role="status" class="good" data-testid="proof-ok">{{ok}}</p>
 <p v-if="pending&&!busy" class="bad" role="alert">{{en?'Receipt unconfirmed. Do not submit again.':'提交结果待确认，请勿重新登记。'}}
  <button data-testid="proof-check" @click="commit(true)">{{en?'Check receipt':'核对原回执'}}</button>
  <button data-testid="proof-close" @click="retirePending">{{en?'Close unsent request':'关闭未入账请求'}}</button>
 </p>
 <p v-if="snapshot&&!record&&!busy&&!disabled" class="bad" role="alert">{{en?'Case records changed. Refresh to confirm ownership.':'案件记录已变化，请刷新并核对归属。'}}</p>
 <p v-if="busy" role="status">正在核对单据与文件…</p>
 <template v-if="record">
  <div class="case-pick" v-if="record.cases.length">
   <label>售后单<select :disabled="locked||disabled||composing" data-testid="proof-case" :value="cid" @change="pick">
    <option v-if="!chosen" value="" disabled>{{en?'Select a case':'请选择售后单'}}</option>
    <option v-for="item in record.cases" :key="item.cid" :value="item.cid" :disabled="claims(source,order)?.get(item.cid)?.state==='CANCELLED'">{{name(item.cid)}} · {{item.physical?'实物退回':'仅退款'}}</option>
   </select></label>
   <div v-if="active">{{scenarios[active.scenario]||active.kind}}　{{price(active.cents,order.currency)}}</div>
  </div>
  <p v-else>**尚未登记售后**。发货原片将供本单后续售后共同核对。</p>
  <section v-if="chosen?.existing" class="case-trail">
   <h3>工位案件 · 第 {{chosen.round_no}} 轮</h3>
   <p>原工位结论　{{chosen.decision||'暂无'}}。下方模拟复核不会改写工位判定。</p>
   <p v-for="(entry,i) in chosen.existing" :key="i">{{entry.station}}　{{entry.net!=null?entry.net+' g':'未称重'}}　{{entry.held?'已冻结或待改绑':entry.integrity==='VERIFIED'&&entry.completeness==='COMPLETE'?'原件已核验':'材料待核实'}}</p>
  </section>
  <StepLine v-if="chosen" class="journey" :steps="progress(stage==='APPROVED'&&archive?.action==='export'?'DONE':stage)"/>
  <Scale v-if="legs.length===2" :key="cid" class="legs" :class="{plain:!framed}" :hang="framed" :out="legs[0].seal?.net_g" :back="legs[1].seal?.net_g" aria-label="原片与称重">
   <template v-for="(leg,i) in legs" #[i?'back':'out'] :key="leg.ref"><LegCard :title="leg.title" :detail="leg.detail" :state="leg.state" :seal="leg.seal" :framed="framed" :query="leg.seal&&fileParams(leg.seal)"/></template>
  </Scale>
  <div v-else-if="legs.length||chosen" class="legs row-of" :class="{plain:!framed}" aria-label="原片与称重">
   <LegCard v-for="leg in legs" :key="leg.ref" :title="leg.title" :detail="leg.detail" :state="leg.state" :seal="leg.seal" :framed="framed" :query="leg.seal&&fileParams(leg.seal)"/>
   <figure v-if="chosen&&!chosen.physical">
    <b v-if="framed" class="unseen">无需收件</b>
    <figcaption><span>退回原片<small>仅退款申请</small></span><b v-if="!framed">无需收件</b></figcaption>
   </figure>
  </div>
  <p v-if="signed.some(row=>!row.files)" class="origin">当前账号可以核对回执和称重。查看原片**需具备原件读取权限**。</p>
  <div v-for="gap in gaps" :key="gap.text" class="difference" data-testid="proof-difference">
   <p><span>{{gap.title}}</span> <strong>{{grams(Math.abs(gap.book-gap.net))}}</strong></p>
   <Ruler :from="gap.book" :to="gap.net" from-name="账面" to-name="实采"/>
  </div>
  <p v-if="chosen?.missing?.length" class="gaps">待补齐　{{chosen.missing.join('、')}}</p>
  <p class="gaps" v-for="msg in cautions" :key="msg">{{msg}}</p>
  <div v-if="office&&chosen&&supplements.length" class="legs row-of extra" aria-label="售后附图">
   <figure v-for="row in supplements" :key="row.version">
    <EvidenceView title="售后附图" :files="row.files!" :query="fileParams(row)"/>
    <figcaption><span>售后附图<small>{{formatTime(row.at)}}</small></span></figcaption>
   </figure>
  </div>
  <p class="origin">当前使用**模拟设备**。采集读数与订单账面值分别保留，补录画面**仅证明本次演练过程**。</p>
  <section class="capture-task" v-if="capture&&(lane==='shipping'||chosen?.physical&&!frozen)&&job?.action!=='seal'">
   <template v-if="!job||job.action==='release'">
    <p>系统将为{{ticket?name(ticket):'本单发货'}}分配独立采集编号。</p>
    <button class="primary" data-testid="proof-prepare" :disabled="locked" @click="send('prepare')">分配{{ticket?'退货':'发货'}}采集编号</button>
   </template>
   <template v-else-if="job.action==='prepare'&&job.parcel">
    <p>本次编号　<b data-testid="proof-parcel">{{job.parcel}}</b></p>
    <ChainDesk :key="job.parcel" :lab="lab" :desk="lane" :ticket="job.parcel" @synced="synced=$event"/>
    <button class="primary" :disabled="locked||!synced" @click="send('seal')" data-testid="proof-seal">{{sim&&order.state==='WAIT'?'归档原片并模拟发货':sim&&ticket&&active?.state==='OPEN'?'归档原片并登记收件':'核验回执并关联订单'}}</button>
    <details v-if="!synced"><summary>编号未用或采集已隔离</summary>
     <label>结束原因<input ref="releaseNote" :key="cid" autocomplete="off" v-note-owner v-model="note" :disabled="locked" v-on="rangeEvents" @compositionstart.capture="beginNote" @keydown="markEscape" @compositionend.capture="endNote" @beforeinput="trackNote" @input.capture="trackNote" @change.capture="guardChange" @blur="blurNote"></label>
     <small v-if="note&&invalid&&!composing" role="status">{{help}}</small>
     <button class="danger" :disabled="!valid" @click="send('release',{note})">结束本次编号</button>
     <ProofDraftChoice v-if="alternative&&alternative.field===releaseNote" :previous="alternative.previous" :extra="alternative.extra" :en="en" :disabled="locked||disabled||composing" @choose="chooseDraft"/>
    </details>
   </template>
  </section>
  <section v-if="office&&chosen&&!frozen" :key="cid" class="judgement">
   <h3>售后处理</h3>
   <div v-if="verdict" class="verdict" data-testid="proof-verdict">
    <b>{{operation[verdict.action]}} {{verdict.decision&&decisions[verdict.decision]}}</b>
    <p v-if="verdict.note">{{verdict.note}}</p>
    <small>{{formatTime(verdict.at)}}　{{verdict.actor}}</small>
   </div>
   <p v-if="stage==='MORE'">风控要求补证。请**按上方意见补充材料**后再复核。</p>
   <p v-if="stage==='APPROVED'">申诉材料已获批准。**追加证据会使原批准失效**，已下载的文件**不能远程收回**。</p>
   <label>处理说明
    <input ref="officeNote" v-note-owner v-model="note" autocomplete="off" :disabled="locked" v-on="rangeEvents" @compositionstart.capture="beginNote" @keydown="markEscape" @compositionend.capture="endNote" @beforeinput="trackNote" @input.capture="trackNote" @change.capture="guardChange" @blur="blurNote" data-testid="proof-note" :aria-invalid="!!note&&invalid" aria-describedby="proof-length" placeholder="写明查验依据，至少 4 个字，勿填个人信息">
   </label>
   <small id="proof-length" role="status" v-show="note&&invalid&&!composing">{{help}}</small>
   <div v-if="can('service')||can('manage')">
    <label>补拍照片（选填，模拟样本）<input ref="picker" data-testid="proof-image" :disabled="locked" type="file" accept="image/png,image/jpeg" @change="choose"></label>
    <button data-testid="proof-submit" :disabled="!valid" @click="send('submit',{note,image})">提交售后证据</button>
   </div>
   <div v-if="(can('risk')||manager)&&!['REQUESTED','APPROVED'].includes(stage)">
    <label>风控意见<select data-testid="proof-decision" :disabled="locked" v-model="decision">
     <option value="">请根据证据选择</option>
     <option v-for="(text,key) in decisions" :key="key" :value="key">{{text}}</option>
    </select></label>
    <label v-if="needsAck"><input data-testid="proof-confirm" v-model="confirmed" :disabled="locked" type="checkbox">已核对上方差异，并在处理说明中记录依据</label>
    <button class="primary" data-testid="proof-judge" :disabled="!valid||!decision||(decision!=='MORE'&&(!!chosen.missing?.length||stage==='MORE'||(needsAck&&!confirmed)))" @click="send('judge',{note,decision,confirmed})">保存风控意见</button>
   </div>
   <button v-if="stage==='JUDGED'&&(can('service')||manager||can('appeal'))" data-testid="proof-request" :disabled="!valid" class="primary" @click="send('request',{note})">申请生成申诉包</button>
   <div v-if="stage==='REQUESTED'&&manager">
    <p>申请人　{{chosen.requested_by}}。请由其他主管审批。</p>
    <button class="primary" :disabled="!valid||principal?.username===chosen.requested_by" data-testid="proof-approve" @click="send('approve',{note})">批准制包</button>
    <button :disabled="!valid||principal?.username===chosen.requested_by" @click="send('reject',{note})">退回重核</button>
   </div>
   <div v-if="stage==='APPROVED'&&manager">
    <template v-if="archive?.action==='export'">
     <button class="primary" data-testid="proof-download" :disabled="locked" @click="save(archive)">校验并下载申诉包</button>
     <details><summary>申诉包校验信息</summary>SHA-256　{{archive.sha256}}<br>公钥指纹　{{archive.pin}}</details>
    </template>
    <button v-else class="primary" data-testid="proof-export" :disabled="locked" @click="send('export')">生成内部申诉包</button>
    <button class="danger" data-testid="proof-withdraw" :disabled="!valid" @click="send('withdraw',{note})">撤回下载授权</button>
   </div>
   <ProofDraftChoice v-if="alternative&&alternative.field===officeNote" :previous="alternative.previous" :extra="alternative.extra" :en="en" :disabled="locked||disabled||composing" @choose="chooseDraft"/>
   <p class="origin">制包**只用于内部核对**，未向平台发送材料或执行退款。</p>
   <button v-if="!sim&&(can('appeal')||can('approve'))" @click="go('service','appeal',cid)">打开原工位申诉交付</button>
   <button v-if="!sim&&can('risk')" @click="go('risk','triage',cid)">打开工位案件</button>
  </section>
  <details v-for="row in signed" :key="row.version" class="sealed" :data-testid="'proof-leg-'+row.station">
   <summary>{{row.station==='ST-03'?'发货录像与称重':'退货拆包与验货'}} · 已归档</summary>
   <p v-if="row.parcel">采集编号　{{row.parcel}}</p>
   <p>签收回执　{{row.receipt}}<br>入库时间　{{formatTime(row.received_at!)}}</p>
   <p v-if="row.weights">毛重 {{row.gross_g}} g，商品实称 {{row.weights.goods_g}} g，包装 {{row.weights.packaging_g}} g，冰袋 {{row.weights.ice_g}} g，其他 {{row.weights.other_g}} g</p>
   <p v-if="row.condition">验货　{{conditions[row.condition as keyof typeof conditions]}}　{{row.note}}</p>
   <ChainFiles v-if="row.files" :dossier="fileParams(row)" :auth="{}" :station="row.station!" :row="{files:row.files,parcel:row.parcel!,attempt:row.attempt!}"/>
   <p v-else>当前账号可以核对回执和称重。查看原片**需具备原件读取权限**。</p>
  </details>
  <template v-if="office&&chosen">
   <details v-for="row in supplements" :key="row.version">
    <summary>售后附图 · {{formatTime(row.at)}}</summary>
    <p>{{row.note}}</p>
    <ChainFiles :auth="{}" :station="'service'" :dossier="fileParams(row)" :row="{files:row.files!,parcel:'claim',attempt:String(row.version)}"/>
   </details>
   <AdvicePanel v-if="!frozen&&(can('risk')||can('manage'))" :key="cid+'-'+record.version+'-'+record.revision" :scope="{...scope,cid}"/>
  </template>
  <details class="case-trail" v-if="entries.length">
   <summary>处理记录 · {{entries.length}}</summary>
   <ol><li v-for="row in [...entries].reverse()" :key="row.version">
    <b>{{operation[row.action]}} {{row.decision&&decisions[row.decision]}}</b>
    <small>{{formatTime(row.at)}}　{{row.actor}}</small>
    <div v-if="row.note">{{row.note}}</div>
   </li></ol>
  </details>
 </template>
</section>
</template>
<style src="./dossier.css"></style>
