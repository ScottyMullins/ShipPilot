import {ref, watchEffect} from 'vue'
import catalog from './english.json'
import {swap} from './names'

export type Language = 'en' | 'zh-CN'
const key='shippilot.locale'
function saved():Language {
  try {return localStorage.getItem(key)==='zh-CN'?'zh-CN':'en'} catch {return 'en'}
}
export const language=ref<Language>(saved())
export function choose(value:Language) {
  language.value=value
  try {localStorage.setItem(key,value)} catch { /* This tab can still switch languages. */ }
}
const english:Readonly<Record<string,string>>=catalog
const han=/\p{Script=Han}/u
const chinese=/[\p{Script=Han}、。，：；（）]/u
function lookup(text:string):string {
  return Object.hasOwn(english,text)?english[text]:text
}
function words(text:string):string {
  return text.replace(/\p{Script=Han}+/gu,lookup)
    .replace(/。/g,'. ').replace(/，/g,', ').replace(/：/g,': ').replace(/；/g,'; ')
    .replace(/（/g,' (').replace(/）/g,')').replace(/、/g,', ')
}
// Keys with {1} and {2} match sentences built around values, so English can put them in its own order.
const composed=Object.keys(english).filter(key=>key.includes('{1}')).sort((a,b)=>b.length-a.length).map(key=>{
  const fixed=key.split(/\{\d\}/)
  return {target:english[key],short:(key.match(/\p{Script=Han}/gu)||[]).length<4,
    shape:new RegExp('^'+fixed.map(s=>s.replace(/[\\^$.*+?()[\]{}|]/g,'\\$&')).join('(.+?)')+'$','su')}
})
function label(value:string):string {
  const plain=han.test(value)&&lookup(value)===value?words(value):lookup(value)
  return han.test(plain)?value:plain
}
function compose(text:string):string|undefined {
  for(const {target,short,shape} of composed){
    const values=shape.exec(text)?.slice(1).map(label)
    // A short key could also match typed text, so it applies only to labels the catalog knows.
    if(values&&!(short&&values.some(v=>han.test(v))))return target.replace(/\{(\d)\}/g,(_,n)=>values[Number(n)-1])
  }
}
function translate(value:unknown, fragments:boolean):unknown {
  if(language.value!=='en'||typeof value!=='string'||!chinese.test(value)) return value
  const text=value.trim(),exact=lookup(text)
  if(exact!==text)return value.replace(text,()=>exact)
  const sentence=compose(text)
  if(sentence!==undefined)return value.replace(text,()=>sentence)
  if(!fragments){
    if(value.includes('、'))return value.split('、').map(lookup).join(', ')
    return value
  }
  return han.test(value)?words(value).trim():words(value)
}
// Every text on a page passes here. The names people chose come last, so they are never translated.
export function ui(value:unknown, fragments=true):unknown {
  const text=translate(value,fragments)
  return typeof text==='string'?swap(text):text
}
const title=ref('发货留证 · 一期联调台')
export function pageTitle(text:string){title.value=text}
watchEffect(()=>{
  document.documentElement.lang=language.value
  document.title=title.value.split(' · ').map(s=>ui(s)).join(' · ')
})
