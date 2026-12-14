export type LiveConnection = {
  status: 'connecting' | 'online' | 'offline'
  readyState: number
}

export const useLiveConnection = () => useState<LiveConnection>(
  'live-connection',
  () => ({ status: 'connecting', readyState: 0 }),
)
