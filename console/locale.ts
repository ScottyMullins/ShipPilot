import {ref, watchEffect} from 'vue'
import catalog from './english.json'

type Language = 'en' | 'zh-CN'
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
function lookup(text:string):string {
  return Object.hasOwn(english,text)?english[text]:text
}
export function ui(value:unknown, fragments=true):unknown {
  if(language.value!=='en'||typeof value!=='string'||!han.test(value)) return value
  const exact=lookup(value.trim())
  if(exact!==value.trim())return value.replace(value.trim(),()=>exact)
  if(!fragments){
    if(value.includes('、'))return value.split('、').map(lookup).join(', ')
    return value
  }
  return value.replace(/\p{Script=Han}+/gu,lookup)
    .replace(/。/g,'. ').replace(/，/g,', ').replace(/：/g,': ')
    .replace(/（/g,' (').replace(/）/g,')').replace(/、/g,', ').trim()
}
const title=ref('发货留证 · 一期联调台')
export function pageTitle(text:string){title.value=text}
watchEffect(()=>{
  document.documentElement.lang=language.value
  document.title=title.value.split(' · ').map(s=>ui(s)).join(' · ')
})
