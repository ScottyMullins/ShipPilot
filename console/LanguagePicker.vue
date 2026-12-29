<script setup lang="ts">
import {language,choose} from './locale'
</script>
<template>
  <div class="language-picker" role="group" :aria-label="language==='en'?'Language':'界面语言'" data-testid="language">
    <button type="button" lang="en" :aria-pressed="language==='en'" @click="choose('en')">English</button>
    <button type="button" lang="zh-CN" :aria-pressed="language==='zh-CN'" @click="choose('zh-CN')">中文</button>
  </div>
</template>
<style>
.language-picker{display:inline-flex;flex:0 0 auto;gap:2px;align-items:center;border:1px solid #cadbdc;padding:3px;background:#f2f7f7;border-radius:9px;line-height:1.25}
.entry .language-picker{justify-self:end;margin-bottom:16px}
#app .language-picker button{display:block;position:static;white-space:nowrap;font:600 13px/1.4 system-ui,sans-serif;letter-spacing:0;cursor:pointer;border:0;border-radius:6px;color:#304d58;background:transparent;padding:6px 10px;min-height:30px;width:auto;height:auto;box-shadow:none;margin:0}
#app .language-picker button[aria-pressed=true]{background:#076b62;color:#fff}
#app .language-picker button:hover{box-shadow:inset 0 0 0 1px #26897e}
#app .language-picker button:focus-visible{outline:3px solid #2876b9;outline-offset:2px}
#app .strip:has(.language-picker){height:auto;min-height:62px;flex-wrap:wrap;padding-block:9px;gap:7px 12px}
#app header .bar:has(.language-picker){height:auto;min-height:64px;flex-wrap:wrap;padding-block:8px;gap:9px}
html:lang(en) .work-shell .roles button{white-space:normal;line-height:1.25;text-align:left;overflow-wrap:anywhere}
html:lang(en) .work-shell .panels{flex-wrap:wrap;gap:3px 18px}
html:lang(en) .work-shell .panels button{white-space:normal;line-height:1.3}
html:lang(en) .work-shell :is(button,th,td,label,h1,h2,h3,p,span){overflow-wrap:anywhere}
@media(max-width:760px){#app .strip:has(.language-picker){gap:6px 8px}#app .strip .language-picker{margin-left:auto}#app .language-picker button{padding:6px 8px}}
</style>
