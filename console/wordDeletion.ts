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
 const lost=Math.min(countLetters(span)-countLetters(first),Array.from(span).length-Array.from(first).length)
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
