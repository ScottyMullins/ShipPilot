<script setup lang="ts">
import {computed} from 'vue'
import {lean} from './line'
const props=defineProps<{out:number,back:number}>()
const tilt=computed(()=>lean(props.out,props.back)*2)
</script>
<template>
<svg class="mini-scale" :class="{off:out!==back}" width="46" height="26" viewBox="0 0 46 26" aria-hidden="true">
 <path class="post" d="M23 9V23M16 24h14"/><g :transform="`rotate(${-tilt} 23 9)`"><path d="M6 9H40"/><circle cx="6" cy="12.500" r="3.500"/><circle cx="40" cy="12.500" r="3.500"/></g>
</svg>
</template>
<style scoped>
svg{flex:none;fill:currentColor;stroke:currentColor;stroke-width:3;stroke-linecap:round;color:var(--ink);overflow:visible}
circle{stroke:none}.post{stroke:var(--off);stroke-width:2.5}.off{color:var(--late)}
</style>
