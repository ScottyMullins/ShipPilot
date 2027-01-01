<script setup lang="ts">
defineProps<{previous:string,extra?:string,en:boolean,disabled:boolean}>()
const emit=defineEmits<{choose:[restore:boolean|'extra']}>()
</script>

<template>
 <div class="proof-draft-choice" data-verbatim>
  <p role="status">{{en?'The note changed outside this editor. Choose which version to keep before submitting.':'输入工具已改写说明。请选定要保留的版本后再提交。'}}</p>
  <p>{{en?'Previous draft':'上一版草稿'}}</p>
  <bdi data-testid="proof-draft-previous" dir="auto">{{previous||(en?'(empty)':'（空白）')}}</bdi>
  <template v-if="extra!==undefined">
   <p>{{en?'Other input':'另一输入框的文字'}}</p>
   <bdi data-testid="proof-draft-extra" dir="auto">{{extra||(en?'(empty)':'（空白）')}}</bdi>
  </template>
  <div>
   <button type="button" data-testid="proof-draft-keep" :disabled="disabled" @click="emit('choose',false)">{{en?'Keep current text':'保留当前文字'}}</button>
   <button type="button" data-testid="proof-draft-restore" :disabled="disabled" @click="emit('choose',true)">{{en?'Restore previous draft':'恢复上一版'}}</button>
   <button v-if="extra!==undefined" type="button" data-testid="proof-draft-use-extra" :disabled="disabled" @click="emit('choose','extra')">{{en?'Use other input':'使用另一输入框的文字'}}</button>
  </div>
 </div>
</template>

<style scoped>
.proof-draft-choice{min-width:0;padding:12px;border-left:4px solid var(--wait);background:var(--wait-bg);overflow-wrap:anywhere}
.proof-draft-choice p{margin:0 0 6px}
.proof-draft-choice bdi{display:block;white-space:pre-wrap;max-height:10rem;overflow:auto;margin-bottom:8px}
.proof-draft-choice>div{display:flex;flex-wrap:wrap;gap:6px}
.proof-draft-choice button{white-space:normal;max-width:100%}
</style>
