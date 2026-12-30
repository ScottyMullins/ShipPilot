import {computed, ref} from 'vue'

// Codes stay in records, links and signatures. People read the names they gave their warehouse, shop and stations.
export type Code = 'WH1'|'SHOP-A'|'ST-03'|'ST-04'|'RC-02'|'RC-03'
export type Names = Partial<Record<Code,string>>
export const labels:Record<Code,string> = {
  'WH1':'仓库','SHOP-A':'店铺','ST-03':'发货工位','ST-04':'备用发货工位','RC-02':'退货工位','RC-03':'备用退货工位',
}
export const names = ref<Names>({})
// On a networked station PC the names come from the central PC and cannot be changed.
export const central = ref(false)
export function learn(found?:Names){names.value = found||{}}

const codes = '(?<![\\w-])(?:WH1 仓|WH1|SHOP-A|ST-0[34]|RC-0[23])(?![\\w-])'
const inside = new RegExp(codes)
const shape = computed(() => {
  // A name with a code inside it, such as "ST-04 spare", stays as it is once it is in place.
  const own = Object.values(names.value).filter(n => inside.test(n)).sort((a,b) => b.length-a.length)
  return new RegExp([...own.map(n => n.replace(/[\\^$.*+?()[\]{}|]/g,'\\$&')),codes].join('|'),'g')
})
/** Put the names where a finished text has the codes. */
export function swap(text:string):string {
  const known = names.value
  if (!Object.keys(known).length) return text
  return text.replace(shape.value, hit => known[(hit==='WH1 仓' ? 'WH1' : hit) as Code]||hit)
}
/** Name and code together, for files that people compare with the signed record. */
export function checked(code:string):string {
  const name = names.value[code as Code]
  return name ? name+' '+code : code
}

const troubles:Record<string,(label:string)=>string> = {
  NAME_LONG:label => `「${label}」的名称太长，最多 16 个汉字或 32 个字母。`,
  NAME_MARKS:label => `「${label}」的名称要用文字或数字开头，符号只能用空格和 - _ . · & ' # + ( )。`,
  NAME_TAKEN:label => `「${label}」和别的名称或编号重复了，请换一个。`,
  NAME_CENTRAL:() => '名称由中央机统一管理，请在中央机上修改。',
  STALE_NAMES:() => '名称刚被别人改过。请核对最新的名称，再重新修改。',
}
export function trouble(code?:string, field?:string):string {
  return troubles[code||'']?.(labels[field as Code]||'名称')||''
}
