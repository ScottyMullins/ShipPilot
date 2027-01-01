import {request} from './session'
import {ref} from 'vue'
import {principal, pollingAllowed} from './identity'
import type {Unconfirmed} from './workbench'

export const observations=ref({ok:0,tried:0,elapsed:0,issue:''})
export function recordProbe(issue:string,elapsed:number){
 const last=observations.value
 observations.value={ok:last.ok+(issue?0:1),tried:last.tried+1,elapsed:Math.round(elapsed),issue}
}
const sleep=(ms:number)=>new Promise<void>(resolve=>window.setTimeout(resolve,ms))
// Limit retries to read-only list/detail routes. Never replay account or business POSTs here.
export async function transfer(path:string,init:RequestInit,hosted:boolean){
 const owner=principal.value
 const retry=hosted&&init.method==='GET'&&/^\/(orders|hosting|mobile|workbench|business)\//.test(path)
 const expired=()=>init.signal?.aborted||principal.value!==owner||(owner&&!pollingAllowed())
 for(let n=0;;n++){
   if(n>0){
     await sleep(450*2**(n-1)+Math.floor(Math.random()*180))
     if(expired()||!navigator.onLine)throw Error('NETWORK')
   }
   const deadline=AbortSignal.timeout(init.method==='GET'?18000:150000)
   const signal=init.signal?AbortSignal.any([init.signal,deadline]):deadline
   try{
     const response=await fetch(path,{...init,redirect:'error',signal})
     if(!retry||n>=2||![502,503,504].includes(response.status)||response.headers.has('Retry-After'))return response
     await response.body?.cancel()
   }catch(e){
     if(hosted&&!expired())window.dispatchEvent(new Event('ship-network-check'))
     if(!retry||n>=2||expired()||!navigator.onLine)throw e
   }
 }
}

export async function intent(slot:string,op:'load'|'stage'|'clear',item?:Unconfirmed){
 const body=op==='load'?undefined:op==='clear'?{op,slot,key:item!.key}:{op,slot,...item}
 const reply=await request('/hosting/recovery'+(body?'':'?slot='+encodeURIComponent(slot)),{},body)
 if(!('pending' in reply))throw Error('RECOVERY_UNCONFIRMED')
 if((op==='stage'&&reply.pending?.key!==item!.key)||(op==='clear'&&reply.pending!==null))throw Error('RECOVERY_UNCONFIRMED')
 return (reply.pending??undefined) as Unconfirmed|undefined
}
