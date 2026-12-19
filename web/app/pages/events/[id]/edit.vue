<script setup lang="ts">
import type { Club, EventItem, Room } from '~/types/api'

definePageMeta({
  middleware: () => {
    if (!useUser().value) {
      throw createError({ status: 403, statusText: 'Forbidden', message: 'Нет прав на изменение мероприятия', fatal: true })
    }
  },
})
useSeoMeta({ title: 'Изменить мероприятие', robots: 'noindex' })

const route = useRoute()
const user = useUser()

const id = String(route.params.id)
if (!/^\d+$/.test(id)) {
  throw createError({ status: 404, statusText: 'Not Found', message: 'Такого мероприятия нет', fatal: true })
}

const { data: event, error } = await useFetch<EventItem>(`/api/events/${id}`)

if (error.value) {
  const notFound = error.value.status === 404 || error.value.status === 422
  throw createError({
    status: notFound ? 404 : 502,
    statusText: notFound ? 'Not Found' : 'Bad Gateway',
    message: notFound ? 'Такого мероприятия нет' : 'Не удалось загрузить мероприятие',
    fatal: true,
  })
}

const canManage = computed(() => {
  if (!user.value || !event.value) return false
  return user.value.role === 'admin'
    || user.value.clubs.some(club => club.id === event.value!.club_id)
})

if (!canManage.value) {
  throw createError({
    status: 403,
    statusText: 'Forbidden',
    message: 'Менять мероприятие может только организатор его клуба или администратор',
    fatal: true,
  })
}

const { data: options } = await useFetch<{ clubs: Club[], rooms: Room[] }>('/bff/event-form')
</script>

<template>
  <EventForm v-if="event && options" :clubs="options.clubs" :rooms="options.rooms" :event="event" />
</template>
