// A keyboard may reopen a complete word before deleting it. A cancelled
// replacement can produce the same final empty string. Prefer the original
// text unless a caret and a sequence of shrinking reports support deletion.
const segmenter = typeof Intl.Segmenter === 'function'
  ? new Intl.Segmenter('en', {granularity:'grapheme'}) : undefined
function countLetters(text:string){
 return segmenter ? Array.from(segmenter.segment(text)).length : Array.from(text).length
}
export function deletingWord(value:string,start:number,end:number,cursor:number|undefined,reports:string[]){
 if(cursor===undefined||cursor<start||cursor>end||end<=start||!reports.length)return false
 const span=value.slice(start,end)
 const before=value.slice(0,start),after=value.slice(end)
 if(/\s/u.test(span)||/[\p{L}\p{M}\p{N}]$/u.test(before)||/^[\p{L}\p{M}\p{N}]/u.test(after))return false
 const first=reports[0]
 // Some keyboards echo one complete grapheme before removing it, or
 // extend the reopened word and then shrink back through its exact text.
 // A new candidate that grows again is not evidence of deletion.
 if(first===span&&reports.length===1&&countLetters(span)===1)return true
 if(first.length>span.length&&first.startsWith(span)){
   const back=reports.indexOf(span)
   if(back<1)return false
   for(let i=1;i<=back;i++){
     if(!reports[i-1].startsWith(reports[i])||reports[i]===reports[i-1])return false
   }
   reports=reports.slice(back)
   if(reports.length===1)return countLetters(span)===1
 }
 const lost=Math.min(countLetters(span)-countLetters(reports[0]),Array.from(span).length-Array.from(reports[0]).length)
 if(lost>2)return false
 // A deletion may remove a prefix, suffix or a continuous range around
 // the caret. Prefix/suffix lengths avoid scanning all possible splits.
 const at=cursor-start
 let previous=span
 let steps=0
 for(const part of reports){
   if(part===previous)continue
   if(!part||part.length>=previous.length)return false
   if(!span.startsWith(part)){
     let left=0,right=0
     while(left<part.length&&left<at&&span[left]===part[left])left++
     while(right<part.length&&right<span.length-at&&span[span.length-1-right]===part[part.length-1-right])right++
     if(left+right<part.length)return false
   }
   previous=part
   steps++
 }
 return steps>=2||steps===1&&countLetters(previous)===1&&lost<=1
}
