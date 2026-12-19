import type { SeatsUpdate } from '~/types/api'

const HIDDEN_CLOSE_MS = 60_000

export default defineNuxtPlugin(() => {
  const live = useLiveSeats()
  const statuses = useLiveStatus()
  const connection = useLiveConnection()
  const version = useLiveVersion()
  const capacities = useLiveCapacity()

  let receivedSnapshot = false
  let source: EventSource | null = null
  let hiddenTimer: ReturnType<typeof setTimeout> | null = null

  function connect() {
    if (source) return

    source = new EventSource('/api/live/seats')

    source.addEventListener('open', () => {
      connection.value = { status: 'online', readyState: source?.readyState ?? 1 }
    })

    source.addEventListener('error', () => {
      // Браузер сам переподключится; readyState показывает, ждём соединение
      // (0) или поток закрыт (2).
      connection.value = { status: 'offline', readyState: source?.readyState ?? 2 }
    })

    source.addEventListener('snapshot', (message) => {
      const items: SeatsUpdate[] = JSON.parse((message as MessageEvent).data)
      live.value = Object.fromEntries(items.map(item => [item.event_id, item.free_seats]))
      statuses.value = Object.fromEntries(
        items.filter(item => item.status).map(item => [item.event_id, item.status as string]),
      )
      capacities.value = Object.fromEntries(
        items.filter(item => item.capacity).map(item => [item.event_id, item.capacity as number]),
      )
      // За время разрыва в афише могли появиться новые мероприятия.
      if (receivedSnapshot) version.value += 1
      receivedSnapshot = true
    })

    source.addEventListener('seats', (message) => {
      const item: SeatsUpdate = JSON.parse((message as MessageEvent).data)
      const wasPublished = statuses.value[item.event_id] === 'published'
      live.value[item.event_id] = item.free_seats
      if (item.status) statuses.value[item.event_id] = item.status
      if (item.capacity) capacities.value[item.event_id] = item.capacity
      if (item.status && wasPublished !== (item.status === 'published')) {
        version.value += 1
      }
    })
  }

  function disconnect() {
    source?.close()
    source = null
    connection.value = { status: 'offline', readyState: 2 }
  }

  function onVisibilityChange() {
    if (document.visibilityState === 'hidden') {
      hiddenTimer = setTimeout(() => {
        if (document.visibilityState === 'hidden') disconnect()
      }, HIDDEN_CLOSE_MS)
      return
    }

    if (hiddenTimer) clearTimeout(hiddenTimer)
    hiddenTimer = null
    connect()
  }

  onNuxtReady(() => {
    connect()
    if (document.visibilityState === 'hidden') onVisibilityChange()
    document.addEventListener('visibilitychange', onVisibilityChange)
  })
})
