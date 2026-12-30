<script setup lang="ts">
import {names, type Code} from './names'
// Where people compare a page with the signed record, the code stands behind the name.
defineProps<{code:string}>()
</script>
<template><span>{{names[code as Code]||code}}<code v-if="names[code as Code]" class="behind">{{code}}</code></span></template>
<style scoped>.behind{margin-left:.45em;font-size:.88em;color:var(--sub)}</style>
