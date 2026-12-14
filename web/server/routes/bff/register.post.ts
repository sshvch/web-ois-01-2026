type User = {
  id: number
  email: string
  full_name: string
  role: string
  clubs: unknown[]
}

export default defineEventHandler(async (event) => {
  const body = await readBody<{ email?: string, full_name?: string, password?: string }>(event)
  const credentials = {
    email: body?.email,
    full_name: body?.full_name,
    password: body?.password,
  }

  // 1. Создаём пользователя.
  const created = await callApi(event, '/api/auth/register', { method: 'POST', body: credentials })
  if (created.status !== 201) {
    setResponseStatus(event, created.status)
    return created.data ?? null
  }

  // 2. Сразу входим тем же паролем: cookie сессии уйдёт браузеру вместе с ответом.
  const login = await callApi<User>(event, '/api/auth/login', {
    method: 'POST',
    body: { email: credentials.email, password: credentials.password },
  })
  if (login.status !== 201) {
    setResponseStatus(event, 502)
    return { detail: 'Аккаунт создан, но войти сразу не удалось. Войдите вручную.' }
  }

  setResponseStatus(event, 201)
  return login.data
})
