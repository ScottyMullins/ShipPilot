<script setup lang="ts">
import {computed} from 'vue'
import {language} from './locale'
import {shortName} from './region'

const props=defineProps<{kind:'carrier'|'platform',labels:Record<string,string>}>()
const value=defineModel<string>({required:true})
const en=computed(()=>language.value==='en')
const title=computed(()=>props.kind==='carrier'?(en.value?'Shipping carriers':'物流承运商'):(en.value?'Sales platforms':'销售平台'))
const options=computed(()=>Object.entries(props.labels).sort((a,b)=>a[1].localeCompare(b[1],'en')))
const list=computed(()=>value.value.toUpperCase().split(/[,，\s]+/).filter(Boolean))
function add(event:Event){
  const selector=event.target as HTMLSelectElement
  if(selector.value)value.value=[...list.value,selector.value].join(', ')
  selector.value=''
}
</script>

<template>
<div class="codes" data-verbatim>
  <label>
    {{title}}
    <textarea :data-testid="'region-'+kind+'s'" v-model="value" rows="3" required spellcheck="false" autocapitalize="characters"></textarea>
  </label>
  <select :aria-label="(en?'Add to ':'添加到')+title" :data-testid="'region-add-'+kind" @change="add" :disabled="list.length>=24">
    <option value="">{{en?'Add from directory…':'从名录添加…'}}</option>
    <option v-for="[code,name] in options" :key="code" :value="code" :disabled="list.includes(code)">{{name}} · {{code}}</option>
  </select>
  <div class="list">
    <span v-for="(code,i) in list.slice(0,24)" :key="i">{{shortName(code,labels)}}<small v-if="!i"> · {{en?'Default':'默认'}}</small></span>
  </div>
</div>
</template>

<style scoped>
.codes,label{display:grid;align-content:start;min-width:0;gap:8px}
label{font-size:14px;font-weight:600}
textarea,select{box-sizing:border-box;width:100%;min-width:0;max-width:100%;background:white;padding:9px 12px;color:var(--ink);border-radius:6px;border:1px solid var(--control);font:400 14px/1.5 var(--sans)}
textarea{resize:vertical;min-height:66px}
select:focus-visible,textarea:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.list{display:flex;flex-wrap:wrap;gap:4px;font:400 12px/1.5 var(--sans);color:var(--sub)}
.list span{min-width:0;padding:2px 7px;border-radius:5px;background:var(--paper,#f4f6f7);overflow-wrap:anywhere}
.list span:first-child{color:var(--teal);background:var(--teal-bg)}
small{font:inherit}
</style>
