import type {RecordFile} from './chain'
import {client,invalidate,pollingAllowed,principal,snapshotSignal} from './identity'

// Both legs open on the moment the goods were weighed, so the two pictures can be compared.
const stills=['intake/product.png','intake/inspection.png','evidence/lock.png','evidence/terminal.png']
export const cover=(files:RecordFile[])=>stills.map(name=>files.find(f=>f.name===name)).find(Boolean)||files.find(f=>f.name.endsWith('.png'))

// One authenticated file read. Resolves to undefined once the viewer has left, signed out or changed account.
export async function readFile(path:string,params:Record<string,string>,leave:AbortController,auth:Record<string,string>={},size?:number){
 if(!pollingAllowed())return
 const owner=principal.value,signal=snapshotSignal()
 const stale=()=>leave.signal.aborted||!pollingAllowed()||owner!==principal.value
 const stop=()=>leave.abort()
 signal.addEventListener('abort',stop,{once:true})
 try{
  const response=await fetch(path+'?'+new URLSearchParams(params),{cache:'no-store',headers:{...auth,...client()},signal:leave.signal})
  if(stale())return
  if(response.status===401){invalidate();return}
  if(!response.ok)throw Error()
  const blob=await response.blob()
  if(stale())return
  if(!blob.size||(size!==undefined&&blob.size!==size))throw Error()
  return blob
 }catch(e){
  if(!stale())throw e
 }finally{signal.removeEventListener('abort',stop)}
}
