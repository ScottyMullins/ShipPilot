<script setup lang="ts">
import {region} from './region'
import EvidenceView from './EvidenceView.vue'
import type {Step} from './dossier'
defineProps<{title:string,detail:string,state:string,framed:boolean,query?:Record<string,string>,seal?:Step}>()
</script>
<template>
<figure>
 <EvidenceView v-if="seal?.files" :key="seal.version" :title="title" :files="seal.files" :query="query!" :data-testid="'proof-view-'+seal.station"/>
 <b v-else-if="framed" class="unseen due">{{state}}</b>
 <figcaption>
  <span>{{title}}<small>{{detail}}</small></span>
  <span v-if="seal" class="net"><strong>{{seal.net_g!.toLocaleString(region.locale)}}<i>g</i></strong><small>签收净重</small></span>
  <b v-else-if="!framed" class="due">{{state}}</b>
 </figcaption>
</figure>
</template>
