<script setup lang="ts">
import type { ViewersUpdate } from '~/types/api'

const props = defineProps<{ eventId: number }>()

const count = ref<number | null>(null)
let source: EventSource | null = null
let hiddenTimer: ReturnType<typeof setTimeout> | null = null

function connect() {
  if (source) return

  source = new EventSource(`/api/live/events/${props.eventId}/viewers`)

  source.addEventListener('viewers', (message) => {
    const data: ViewersUpdate = JSON.parse((message as MessageEvent).data)
    count.value = data.viewers
  })
}

function disconnect() {
  source?.close()
  source = null
}

function onVisibilityChange() {
  if (document.visibilityState === 'hidden') {
    hiddenTimer = setTimeout(() => {
      if (document.visibilityState === 'hidden') disconnect()
    }, 60_000)
    return
  }

  if (hiddenTimer) clearTimeout(hiddenTimer)
  hiddenTimer = null
  // Новый поток сразу присылает снимок: пока вкладка спала, число изменилось.
  connect()
}

onMounted(() => {
  if (document.visibilityState === "hidden") onVisibilityChange()
  connect()
  document.addEventListener('visibilitychange', onVisibilityChange)
})

onBeforeUnmount(() => {
  disconnect()
  document.removeEventListener('visibilitychange', onVisibilityChange)
  if (hiddenTimer) clearTimeout(hiddenTimer)
})
</script>

<template>
  <p class="viewers">
    Сейчас смотрят: <strong>{{ count ?? '—' }}</strong>
  </p>
</template>
