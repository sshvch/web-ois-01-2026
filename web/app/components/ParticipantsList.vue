<script setup lang="ts">
import type { Participant } from '~/types/api'

const props = defineProps<{ eventId: number }>()

// server: false — список запрашивается только в браузере, в HTML от сервера его нет.
const { data: participants, error } = await useFetch<Participant[]>(
  () => `/bff/events/${props.eventId}/participants`,
  { server: false },
)
</script>

<template>
  <section v-if="participants || error" class="participants">
    <h2>Участники ({{ participants?.length ?? 0 }})</h2>
    <p v-if="error" class="form__error" role="alert">{{ apiErrorMessage(error) }}</p>
    <p v-else-if="!participants?.length" class="empty">Пока никто не записался</p>
    <ol v-else class="participants__list">
      <li v-for="person in participants" :key="person.user_id">
        <span>{{ person.full_name }}</span>
        <time :datetime="person.created_at">{{ formatDateTime(person.created_at) }}</time>
      </li>
    </ol>
  </section>
</template>
