<script setup lang="ts">
import {nextTick, ref, watch} from 'vue'
import {ui} from './locale'
import {labels, type Code, type Names} from './names'
// The stations as they stand on the line. The same drawing shows the names and takes new ones.
const props = defineProps<{names:Names, editing?:boolean, disabled?:boolean, wrong?:string}>()
const emit = defineEmits<{change:[names:Names]}>()
const groups:{tone:string, codes:Code[]}[] = [
  {tone:'depot',codes:['WH1','SHOP-A']},{tone:'out',codes:['ST-03','ST-04']},{tone:'back',codes:['RC-02','RC-03']},
]
const sign = ref<HTMLElement>()
watch(() => props.wrong, async code => {
  await nextTick()
  if (code) sign.value?.querySelector<HTMLInputElement>(`[data-code="${code}"]`)?.focus()
})
const put = (code:Code, event:Event) => emit('change',{...props.names,[code]:(event.target as HTMLInputElement).value})
</script>
<template>
<div ref="sign" class="sign" :class="{editing}">
  <div v-for="group in groups" :key="group.tone" class="group" :data-tone="group.tone">
    <component v-for="code in group.codes" :is="editing?'label':'div'" :key="code" class="spot">
      <i aria-hidden="true"></i>
      <span class="what">{{ui(labels[code])}} <code>{{code}}</code></span>
      <input v-if="editing" :value="names[code]||''" :placeholder="code" :disabled="disabled" :data-code="code" :data-testid="'name-'+code"
        :aria-invalid="wrong===code||undefined" maxlength="64" autocomplete="off" :spellcheck="false" @input="put(code,$event)">
      <b v-else :class="{plain:!names[code]}" :data-testid="'name-'+code">{{names[code]||code}}</b>
    </component>
  </div>
</div>
</template>
<style scoped>
.sign{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px 28px}
.group{--c:var(--depot);position:relative;display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.group[data-tone=out]{--c:var(--out)}.group[data-tone=back]{--c:var(--back)}
.group::before{content:"";position:absolute;top:7px;left:10px;right:calc(50% - 26px);height:6px;background:var(--c)}
.spot{position:relative;display:grid;grid-template-columns:minmax(0,1fr);align-content:start;gap:3px;min-width:0;color:var(--ink);font-size:14px;cursor:default}
.spot i{width:20px;height:20px;margin-bottom:5px;border:5px solid var(--c);border-radius:50%;background:white}
.what{font-size:13px;font-weight:400;color:var(--sub);line-height:1.5}
.what code{font:500 13px var(--num);color:inherit}
.spot b{font-size:18px;font-weight:700;line-height:1.35;overflow-wrap:anywhere}
.spot b.plain{font-family:var(--num);font-weight:500;color:var(--sub)}
.spot input{width:100%;min-width:0;min-height:40px;padding:8px 11px;border:1px solid var(--control);border-radius:6px;background:white;font:400 14px/1.5 var(--sans)}
.spot input::placeholder{color:var(--sub);opacity:.75}
.spot input[aria-invalid]{border-color:var(--late);background:var(--wait-bg)}
</style>
