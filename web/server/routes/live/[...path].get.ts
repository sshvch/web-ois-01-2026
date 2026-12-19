// Закрываем подписку в API вместе с соединением браузера.
export default defineEventHandler(async (event) => {
  const path = getRouterParam(event, 'path') ?? ''
  if (!/^(seats|events\/\d+\/viewers)$/.test(path)) {
    throw createError({ statusCode: 404 })
  }

  const controller = new AbortController()
  event.node.res.once('close', () => controller.abort())
  const { apiInternalUrl } = useRuntimeConfig(event)
  return proxyRequest(event, apiInternalUrl + '/api/live/' + path, {
    fetchOptions: { signal: controller.signal },
  })
})
