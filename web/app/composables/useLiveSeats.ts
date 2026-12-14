import type { MaybeRefOrGetter } from 'vue'
import type { EventItem } from '~/types/api'

export const useLiveSeats = () => useState<Record<number, number>>('live-seats', () => ({}))
export const useLiveStatus = () => useState<Record<number, string>>('live-status', () => ({}))
export const useLiveCapacity = () => useState<Record<number, number>>('live-capacity', () => ({}))
export const useLiveVersion = () => useState<number>('live-version', () => 0)

export function useFreeSeats(event: MaybeRefOrGetter<Pick<EventItem, 'id' | 'free_seats' | 'status'>>) {
    const live = useLiveSeats()
    const statuses = useLiveStatus()
    return computed(() => {
        const { id, free_seats, status } = toValue(event)
        const liveStatus = statuses.value[id] ?? status
        // У отменённого или отклонённого мероприятия мест нет, даже если
        // в снимке страницы осталось старое число.
        if (liveStatus !== 'published') return 0
        return live.value[id] ?? free_seats
    })
}
