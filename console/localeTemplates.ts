import {parse} from 'vue/compiler-sfc'
import type {TemplateChildNode} from '@vue/compiler-dom'
import type {Plugin} from 'vite'

// Localize the presentation layer only. Keep the original strings used by
// v-model, permission checks, API payloads, filtering and signed exports.
const han = /\p{Script=Han}/u
const chinese = /[\p{Script=Han}、。，：；（）]/u
const labels = new Set(['alt','aria-label','title','placeholder','aria-description','aria-valuetext'])
const rawField = /(?:^|[.?\[])(?:username|display|actor|actor_name|display_name|person|operator|reason|target|name|filename|path|file|path_hint|product|product_name|shop|customer|sku|remark|memo|comment|note|notes|review_note|reason_text|address|barcode|tracking|code|order_id|source_id|description|raw|userInput)(?:$|[?\].\s])/i
// Reasons written by the system and names looked up in a label table are interface text, unlike what people type.
const uiField = /^(?:name|(?:hit|t|r|c|row|now|profile|current|event|data\.(?:g01|comparison)|alerts\.get\(k\)!|data\.tasks\.find\(.+\)\?)\.reason|e\.action==='failed'\?.+|(?:names|supervisors|materialLabels)\[.+|desks\[s\.target\]\.short|(?:current|desks\[[^\]]+\]|desk|role|d|tab)\.name|catalog\.items\.filter\(.+\.join\('、'\))$/
const escaped = (s:string) => s.replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;')
const quoted = (s:string) => escaped(JSON.stringify(s))
type Change = [number,number,string]

export function localize(source:string):string {
  const {descriptor,errors}=parse(source)
  if(errors.length) throw errors[0]
  const edits:Change[]=[]
  function visit(node:TemplateChildNode) {
    const {start,end,source:raw}=node.loc
    if(node.type===2 && chinese.test(node.content)) {
      const text=node.content.trim()
      const before=raw.match(/^\s*/)?.[0]||'', after=raw.match(/\s*$/)?.[0]||''
      // Words between **stars** matter most. Rich translates the sentence as a whole and prints them in bold.
      if(text.includes('**')) {edits.push([start.offset,end.offset,before+'<Rich text="'+escaped(text)+'"/>'+after]);return}
      edits.push([start.offset,end.offset,before+'{{ $ui('+JSON.stringify(text)+') }}'+after])
    } else if(node.type===5) {
      const {start:a,end:b,source:expr}=node.content.loc
      // Beside a person's own text, translate only whole phrases, such as the 系统 in "actor==='system'?'系统':actor".
      const typed=rawField.test(expr)&&!uiField.test(expr.trim())
      if(!typed||(han.test(expr)&&!/\bui\(/.test(expr)))
        edits.push([a.offset,b.offset,'$ui(('+expr+'), '+(!typed&&han.test(expr)||expr.trim()==='item.info')+')'])
    } else if(node.type===1) {
      if(['pre','script','style'].includes(node.tag) || node.props.some(p=>p.name==='data-verbatim')) return
      // Identifiers stay as they are, but a placeholder such as "id||'未申请'" is a phrase.
      if(node.tag==='code') {node.children.forEach(c=>{if(c.type===5 && han.test(c.content.loc.source)) visit(c)}); return}
      // Vue uses option text as the form value when no value was provided.
      if(node.tag==='option' && !node.props.some(p=>p.type===6?p.name==='value':p.arg?.loc.source==='value')) {
        const content=node.children[0]
        if(node.children.length!==1 || !content) return
        let attr=''
        if(content.type===5) attr=' :value="'+content.content.loc.source.replaceAll('"','&quot;')+'"'
        else if(content.type===2) attr=' :value="'+quoted(content.content)+'"'
        else return
        const at=start.offset+7
        edits.push([at,at,attr])
      }
      for(const p of node.props) {
        if(p.type===6 && labels.has(p.name) && p.value && han.test(p.value.content))
          edits.push([p.loc.start.offset,p.loc.end.offset,':'+p.name+'="$ui('+quoted(p.value.content)+')"'])
        if(p.type===7 && p.name==='bind' && p.arg && labels.has(p.arg.loc.source) && p.exp) {
          const loc=p.exp.loc
          edits.push([loc.start.offset,loc.end.offset,'$ui(('+loc.source+'), true)'])
        }
      }
      if(node.tag!=='textarea') node.children.forEach(visit)
    }
  }
  descriptor.template?.ast?.children.forEach(visit)
  for(const [start,end,value] of edits.sort((a,b)=>b[0]-a[0])) source=source.slice(0,start)+value+source.slice(end)
  return source
}
export function localizeTemplates():Plugin {
  return {
    name:'shippilot-locales',enforce:'pre',
    transform(code,id) {
      if(!id.endsWith('.vue') || id.endsWith('/LanguagePicker.vue') || !han.test(code))return
      return {code:localize(code),map:null}
    }
  }
}
