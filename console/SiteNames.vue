<script setup lang="ts">
import {ref} from 'vue'
import {request} from './session'
import {learn,trouble,type Names} from './names'
import NameSign from './NameSign.vue'
const props=defineProps<{naming:{revision:number,names:Names,central:boolean},auth:Record<string,string>}>()
const emit=defineEmits<{done:[]}>()
const editing=ref(false),busy=ref(false),draft=ref<Names>({}),wrong=ref(''),error=ref('')
function start(){
 draft.value={...props.naming.names}
 error.value=wrong.value=''
 editing.value=true
}
async function save(){
 if(busy.value)return
 busy.value=true
 error.value=wrong.value=''
 try{
  const saved=await request('/workbench/management/actions',props.auth,{action:'NAMES',revision:props.naming.revision,names:draft.value})
  learn(saved.names)
  editing.value=false
  emit('done')
 }catch(e){
  const issue=e as Error&{field?:string},code=issue.message.split(' ')[0]
  error.value=trouble(code,issue.field)||'没能确认是否保存成功，请刷新后核对名称。'
  wrong.value=issue.field||''
  // Somebody else was faster. Show what they saved before anything is typed again.
  if(code==='STALE_NAMES'){editing.value=false;emit('done')}
 }finally{busy.value=false}
}
</script>
<template>
<section data-testid="site-names">
 <form @submit.prevent="save">
  <div class="spread">
   <h2>仓库、店铺和工位名称</h2>
   <button v-if="!editing&&!naming.central" type="button" data-testid="names-edit" @click="start">修改名称</button>
  </div>
  <NameSign class="board" :names="editing?draft:naming.names" :editing="editing" :disabled="busy" :wrong="wrong" @change="draft=$event"/>
  <p v-if="error" role="alert" class="warning" data-testid="names-error">{{error}}</p>
  <p v-if="naming.central">名称**跟着中央机走**，请在中央机上修改。</p>
  <template v-else-if="editing">
   <p>留空就显示编号。之后生成的文件用新名称，**旧证据和已导出的文件不会变**。</p>
   <div class="choices">
    <button type="submit" class="solid" data-testid="names-save" :disabled="busy">保存名称</button>
    <button type="button" :disabled="busy" @click="editing=false;error=''">取消</button>
   </div>
  </template>
 </form>
</section>
</template>
<style scoped>
form{display:grid;grid-template-columns:minmax(0,1fr);gap:14px;margin:0}
.spread{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px}.choices{display:flex;flex-wrap:wrap;gap:10px}
h2{margin:0}.board{margin-top:4px}
p{margin:0;color:var(--sub);font-size:13px}.warning{font-size:14px}
</style>
