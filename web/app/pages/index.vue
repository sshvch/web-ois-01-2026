<script setup lang="ts">
import type { Club, EventPage } from '~/types/api'

const PAGE_SIZE = 6
const DAYS_AHEAD = 7

const route = useRoute()
const config = useRuntimeConfig()

const clubId = computed(() => Number(route.query.club) || undefined)
const page = computed(() => Math.max(1, Number(route.query.page) || 1))
const daysActive = computed(() => route.query.days === '7')

// «Сегодня» по Томску. Считаем один раз на сервере и передаём клиенту,
// чтобы при гидратации не получилось другой даты.
function tomskToday(): string {
  return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Tomsk' }).format(new Date())
}

function addDays(isoDate: string, days: number): string {
  const [year, month, day] = isoDate.split('-').map(Number)
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10)
}

const today = useState('today-tomsk', tomskToday)
const dateRange = computed(() =>
  daysActive.value
    ? { date_from: today.value, date_to: addDays(today.value, DAYS_AHEAD) }
    : {},
)

const { data: clubs } = await useFetch<Club[]>('/api/clubs')

const { data: afisha, error } = await useFetch<EventPage>('/api/events', {
  query: { club_id: clubId, page, size: PAGE_SIZE, ...dateRange.value },
})

if (error.value) {
  throw createError({ status: 502, statusText: 'Bad Gateway', message: 'Не удалось загрузить афишу', fatal: true })
}

const pages = computed(() => Math.ceil((afisha.value?.total ?? 0) / PAGE_SIZE))

function afishaLink(options: { club?: number; page?: number; days?: boolean } = {}) {
  const query: Record<string, string> = {}
  if (options.club) query.club = String(options.club)
  if (options.days) query.days = '7'
  if ((options.page ?? 1) > 1) query.page = String(options.page)
  return { path: '/', query }
}

const description = 'Лекции, турниры, кино и мастер-классы студенческих клубов. Записаться можно онлайн.'
useSeoMeta({
  title: 'Афиша',
  description,
  ogTitle: 'Афиша студенческих клубов · WEB-ОИС',
  ogDescription: description,
  ogImage: `${config.public.siteUrl}/og-default.png`,
  ogUrl: config.public.siteUrl,
  ogType: 'website',
  ogLocale: 'ru_RU',
  twitterCard: 'summary_large_image',
})
</script>

<template>
  <div>
    <h1>Афиша</h1>

    <div class="filters-row">
      <nav class="filters" aria-label="Клубы">
        <NuxtLink :to="afishaLink({ days: daysActive })" class="chip" :class="{ 'chip--active': !clubId }">Все</NuxtLink>
        <NuxtLink
          v-for="club in clubs"
          :key="club.id"
          :to="afishaLink({ club: club.id, days: daysActive })"
          class="chip"
          :class="{ 'chip--active': club.id === clubId }"
        >
          {{ club.name }}
        </NuxtLink>
      </nav>

      <nav class="filters" aria-label="Даты">
        <NuxtLink :to="afishaLink({ club: clubId })" class="chip" :class="{ 'chip--active': !daysActive }">Все даты</NuxtLink>
        <NuxtLink
          :to="afishaLink({ club: clubId, days: true })"
          class="chip"
          :class="{ 'chip--active': daysActive }"
        >
          Ближайшие 7 дней
        </NuxtLink>
      </nav>
    </div>

    <p v-if="!afisha?.items.length" class="empty">Здесь пока пусто — загляните позже.</p>

    <div v-else class="grid">
      <EventCard v-for="event in afisha.items" :key="event.id" :event="event" />
    </div>

    <nav v-if="pages > 1" class="pager" aria-label="Страницы">
      <NuxtLink v-if="page > 1" :to="afishaLink({ club: clubId, page: page - 1, days: daysActive })">← Раньше</NuxtLink>
      <span>Страница {{ page }} из {{ pages }}</span>
      <NuxtLink v-if="page < pages" :to="afishaLink({ club: clubId, page: page + 1, days: daysActive })">Позже →</NuxtLink>
    </nav>
  </div>
</template>
