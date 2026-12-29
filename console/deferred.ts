import {defineAsyncComponent, h, type Component} from 'vue'
import {ui} from './locale'

const text=(value:string)=>ui(value) as string

export function deferred<T extends Component>(loader:()=>Promise<{default:T}>){
  return defineAsyncComponent<T>({
    loader, delay:250, timeout:30000,
    loadingComponent:()=>h('p',{role:'status'},text('正在载入页面…')),
    errorComponent:()=>h('section',{role:'alert',class:'warning'},[
      h('p',text('未能载入页面。请先确认在途作业已封存，记下未确认的单号，检查连接后再重新载入。')),
      h('button',{onClick:()=>location.reload()},text('重新载入页面'))
    ]),
    onError(_err,retry,fail,attempts){if(attempts===1)window.setTimeout(retry,700);else fail()}
  })
}
