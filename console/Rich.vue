<script setup lang="ts">
import {computed} from 'vue'
import {ui} from './locale'
// Write the words that matter between **stars**. The whole sentence is translated at once, stars included.
const props=defineProps<{text:string}>()
const parts=computed(()=>String(ui(props.text)).split('**'))
</script>
<template><template v-for="(part,i) in parts" :key="i"><b v-if="i%2">{{part}}</b><template v-else>{{part}}</template></template></template>
