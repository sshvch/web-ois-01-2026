<script setup lang="ts">
import type { Club, Room } from '~/types/api'

definePageMeta({ middleware: 'organizer' })
useSeoMeta({ title: 'Новое мероприятие', robots: 'noindex' })

const { data: options } = await useFetch<{ clubs: Club[], rooms: Room[] }>('/bff/event-form')
</script>

<template>
  <EventForm v-if="options" :clubs="options.clubs" :rooms="options.rooms" />
</template>
