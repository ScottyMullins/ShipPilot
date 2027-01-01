export type Ticket={command_id:string, fingerprint:string, action:string}
export type Receipt=Ticket & {status:string,replayed:boolean,oid?:number|string,cid?:number|string,source?:string,version?:number,revision?:number,volume?:number,seed?:number,end_day?:string}

export function matchesReceipt(expected:Ticket, reply:Receipt, checking:boolean){
  const fields=[expected?.action,expected?.command_id,expected?.fingerprint]
  return typeof checking==='boolean' && fields.every(v=>typeof v==='string'&&!!v.trim()) &&
    reply?.status==='committed' &&
    reply.command_id===expected.command_id && reply.fingerprint===expected.fingerprint &&
    reply.action===expected.action && typeof reply.replayed==='boolean' &&
    (!checking || reply.replayed===true)
}
