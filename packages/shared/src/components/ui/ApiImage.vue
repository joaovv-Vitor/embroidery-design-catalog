<script setup lang="ts">
import { onBeforeUnmount, ref, useAttrs, watch } from 'vue'

import {
  loadApiAsset,
  releaseApiAsset,
} from '@catalogo-runtime/services/api'

defineOptions({ inheritAttrs: false })

const props = defineProps<{
  path: string
  alt: string
}>()
const emit = defineEmits<{
  load: [event: Event]
  error: []
}>()
const attrs = useAttrs()
const resolvedUrl = ref<string | null>(null)
let request: AbortController | null = null

function releaseCurrentUrl(): void {
  if (resolvedUrl.value) releaseApiAsset(resolvedUrl.value)
  resolvedUrl.value = null
}

watch(
  () => props.path,
  async (path) => {
    request?.abort()
    releaseCurrentUrl()

    const currentRequest = new AbortController()
    request = currentRequest
    try {
      const url = await loadApiAsset(path, currentRequest.signal)
      if (currentRequest.signal.aborted) {
        releaseApiAsset(url)
        return
      }
      resolvedUrl.value = url
    } catch {
      if (!currentRequest.signal.aborted) emit('error')
    }
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  request?.abort()
  releaseCurrentUrl()
})
</script>

<template>
  <img
    v-bind="attrs"
    :src="resolvedUrl ?? undefined"
    :alt="alt"
    @load="emit('load', $event)"
    @error="emit('error')"
  />
</template>
