import {t,fault} from './business'
import {region} from './region'

export type Area=number[]
export type Choice={id:string,ms:number|null,crop:Area,masks:Area[]}
export type View={side:string,ms:number|null,sha256:string}
export type Preview={permit:{expires:number,views:View[]},signature:string,images:string[]}
export type Frame={slot:number,count:number|null,product:string,quality:string,confidence:string,package:string,defect:string,mark:string,zone:string}
export type Job={
  job:string,actor:string,at:string,revision:number,stale:boolean,status:string,issue:string|null,
  views:View[],can_review:boolean,reviewer:string|null,review:{decision:string,note:string}|null,
  result:{score:number|null,band:string,points:Record<string,number>,gaps:string[],frames:Frame[],
  elapsed_ms:number,tokens:number|null,echoed:boolean,
  differences:{field:string,source:string,before:string|number|boolean,after:string|number|boolean}[]}|null}
export type State={enabled:boolean,can_manage:boolean,owner?:boolean,revision:number,available:boolean,daily?:number,
  model:string,effort:string,inbox:{ref:string,claim:string,status:string,job:string,at:string}[],jobs:Job[],
  spend?:{limit:number,site_limit:number,today:number,calls:number,tokens:number,day:string,billing_zone:string,
    estimated:number|null,currency:string|null,held:number|null,month_limit:number|null,alerts:string[],
    business:{fee:number|null,calls:number,failed:number,tokens:number}}}
export function fee(n:number|null,currency:string|null){
  if(n===null||!currency)return '—'
  return new Intl.NumberFormat(region.value.locale,{style:'currency',currency,maximumFractionDigits:6}).format(n/1000000)
}
const codes:Record<string,string>={
  QUEUED:'等待发送',SENDING:'正在发送，无法撤回',DONE:'等待人工复核',FAILED:'调用失败',WITHHELD:'授权或记录已变，结果已隔离',
  INTERRUPTED:'处理中断',REVIEWED:'已复核',CANCELLED:'已取消',AGREE:'与证据一致',DISAGREE:'与证据不符',MORE_EVIDENCE:'需要补证',
  PRODUCT:'品类不符',COUNT:'数量差异',PACKAGE:'包装异常',DAMAGE:'可见损伤',WEIGHT:'重量差异',CONFLICT:'多图结论不一致',
  UNCLEAR:'清晰度或可信度不足',MISSING_PRODUCT:'无法确定品类',MISSING_PACKAGE:'包装不明',MISSING_COUNT:'无法确定件数',
  SURFACE:'表面不可判断',CATALOG:'商品名称未匹配到品类',ORDER:'订单与发货',RETURN:'发货与退货',SHIP:'发货',
  HIGH:'高',CHECK:'需核对',LOW:'低',MEDIUM:'中',UNKNOWN:'未知',CLEAR:'清晰',BLUR:'模糊',DARK:'过暗',GLARE:'过曝',BLOCKED:'遮挡',
  APPLE:'苹果',PEAR:'梨',ORANGE:'橙子',KIWI:'猕猴桃',GRAPE:'葡萄',POMELO:'柚子',PEACH:'桃子',MANGO:'芒果',SWEET_POTATO:'红薯',
  YAM:'山药',POTATO:'土豆',CHESTNUT:'板栗',HAZELNUT:'榛子',DATE:'枣',WALNUT:'核桃',CORN:'玉米',LOTUS:'莲藕',OTHER:'其他',MIXED:'混合',
  CLOTHING:'服装',FOOTWEAR:'鞋',ELECTRONICS:'电子产品',ACCESSORY:'配件',COSMETIC:'化妆品',TOY:'玩具',BOOK:'书',HOUSEWARE:'家居用品',
  FOOD:'食品',BEVERAGE:'饮料',INTACT:'完好',TORN:'破损',WET:'受潮',OPEN:'开封',NONE:'未见',NORMAL:'正常',BRUISE:'磕伤',BREAK:'断裂',
  MOLD:'疑似霉斑',LEAK:'渗漏',ROT:'疑似腐烂',GREEN_PATCH:'绿斑',BROWN_PATCH:'褐斑',EXPOSED_FLESH:'缺口',FOREIGN:'异物',
  TL:'左上',TC:'上中',TR:'右上',ML:'左中',MC:'中间',MR:'右中',BL:'左下',BC:'下中',BR:'右下',
  product:'品类',count:'数量',net_g:'净重（克）',package:'包装',damaged:'可见损伤',true:'有',false:'无'
}
const en:Record<string,string>={SENDING:'Sending · cannot recall',DONE:'Awaiting review',WITHHELD:'Result withheld after a change',
  ORDER:'Order vs shipment',RETURN:'Shipment vs return',PRODUCT:'Category differs',COUNT:'Quantity differs',WEIGHT:'Weight differs',
  DAMAGE:'Visible damage',PACKAGE:'Packaging issue',CONFLICT:'Views disagree',CATALOG:'Unmatched catalog category',SURFACE:'Surface unknown',
  net_g:'Net weight (g)',CHECK:'Check manually',UNCLEAR:'Unclear or low confidence',true:'Yes',false:'No'}
export function word(x:string|number|boolean){
  const s=String(x)
  return t(en[s]||s[0].toUpperCase()+s.slice(1).toLowerCase().replaceAll('_',' '),codes[s]||s)
}
export function issue(code?:string){
  const reasons:Record<string,string>={
    AI_DISABLED:t('Cloud recognition is unavailable.','云端识别未配置。'),
    AI_CONSENT:t('Confirm both privacy and submission.','请确认脱敏和发送授权。'),
    AI_BUDGET:t('Daily call limit reached.','已达每日调用限额。'),
    AI_COST:t('Spending paused. Check the monthly budget and reservations.','费用控制已暂停调用，请检查月度预算和预留金额。'),
    CALL_WARNING:t('At least 80% of the daily limit used.','今日调用已达到限额的 80%。'),
    COST_WARNING:t('At least 80% of the monthly budget used.','月度预算已用至少 80%。'),
    UNPRICED:t('No price schedule. Calls are limited, money is not.','未配置单价，仅限制次数，不限制金额。'),
    CALL_FAILURE:t('Some site calls failed this month.','本月站点有调用失败。'),
    UNSETTLED:t('Check unsettled charges.','请核对未结算费用。'),
    INSPECT_BUSY:t('The queue is busy. Check the job list first.','队列繁忙，请先检查任务列表。'),
    INSPECT_WORKER:t('Sending stopped. Ask the operator to check the queue and restart the service.','发送已暂停，请运维检查队列并重启服务。'),
    INSPECT_LEDGER:t('Cannot check the billing ledger. Contact the operator.','无法核对费用记录，请联系运维。'),
    INSPECT_VIEW:t('Open the submitted views again before saving.','请重新打开本任务的发送画面后再保存。'),
    INSPECT_OFF:t('A supervisor must enable inspection for this roster.','需主管为当前授权人员启用识别。'),
    INSPECT_PAIR:t('Include both shipment and return views.','退货对比须同时选取发货与退货画面。'),
    INSPECT_SMALL:t('Choose a larger crop.','请扩大裁剪区域。'),
    INSPECT_SIZE:t('Crop more tightly. Each image must fit in 1 MiB.','请缩小选区，每张图最多 1 MiB。'),
    INSPECT_FRAME:t('Cannot read that video position. Try another time.','无法解码此帧，请选择其他时刻。'),
    INSPECT_LABEL:t('A barcode remains. Mask the label or crop it out.','仍检测到条码，请遮盖或裁掉面单。'),
    INSPECT_SCANNER:t('Barcode check unavailable. Nothing sent.','条码检查不可用，未发送。'),
    INSPECT_SENT:t('Dispatch already started. Check status.','发送已开始，请查看状态。'),
    INSPECT_UNKNOWN:t('Delivery uncertain. Check usage before any new submission.','发送状态不明，重新提交前请核对账单。'),
    RATE:t('Rate limited. Wait before authorizing another call.','已限流，请稍后再授权。'),
    AUTH:t('Check the service credentials.','请管理员检查服务凭据。'),
    BALANCE:t('Check the provider balance.','请核对服务余额。')
  }
  for(const k of ['INSPECT_CHANGED','AI_PREVIEW','INSPECT_EXPIRED'])reasons[k]=t('Approval expired or the record changed. Reload and preview again.','授权过期或记录已变更，请重新加载并预览。')
  for(const k of ['INSPECT_USED','INSPECT_DUPLICATE'])reasons[k]=t('Already requested. Refresh the history.','已经申请，请刷新记录。')
  for(const k of ['NETWORK','NETWORK_TIMEOUT','UNAVAILABLE'])reasons[k]=t('No confirmed response. Check charges before retrying.','未确认响应，重试前请先核对费用。')
  for(const k of ['MODEL_MISMATCH','EFFORT_MISMATCH','INVALID_OUTPUT','INCOMPLETE','REQUEST'])reasons[k]=t('Response rejected. Use manual review.','响应未通过校验，请人工复核。')
  return code&&reasons[code]||fault(code)
}
