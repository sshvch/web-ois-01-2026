<script setup lang="ts">
import type { User } from '~/types/api'

const route = useRoute()
const user = useUser()

const fullName = ref('')
const email = ref('')
const password = ref('')
const errors = reactive({ full_name: '', email: '', password: '', general: '' })
const pending = ref(false)

const next = computed(() => {
  const value = String(route.query.next ?? '/')
  return value.startsWith('/') && !value.startsWith('//') && !value.startsWith('/\\') ? value : '/'
})

const loginLink = computed(() => ({
  path: '/login',
  query: route.query.next ? { next: String(route.query.next) } : {},
}))

function clearErrors() {
  errors.full_name = ''
  errors.email = ''
  errors.password = ''
  errors.general = ''
}

function showApiError(error: unknown) {
  const status = (error as { status?: number, statusCode?: number } | null)?.status
    ?? (error as { statusCode?: number } | null)?.statusCode
  const detail = (error as { data?: { detail?: unknown } } | null)?.data?.detail

  if (status === 409) {
    errors.email = 'Этот email уже зарегистрирован'
    return
  }

  if (Array.isArray(detail)) {
    for (const item of detail) {
      const field = String((item as { loc?: unknown[] }).loc?.at(-1) ?? '')
      if (field === 'email') errors.email = 'Проверьте адрес почты'
      else if (field === 'password') errors.password = 'Пароль — не короче 15 символов'
      else if (field === 'full_name') errors.full_name = 'Укажите имя'
      else errors.general = apiErrorMessage(error)
    }
    return
  }

  errors.general = apiErrorMessage(error)
}

async function submit() {
  clearErrors()
  pending.value = true
  try {
    user.value = await $fetch<User>('/bff/register', {
      method: 'POST',
      body: {
        full_name: fullName.value,
        email: email.value,
        password: password.value,
      },
    })
    await navigateTo(next.value)
  }
  catch (e) {
    showApiError(e)
  }
  finally {
    pending.value = false
  }
}

useSeoMeta({ title: 'Регистрация', robots: 'noindex' })
</script>

<template>
  <form class="form" @submit.prevent="submit">
    <h1>Регистрация</h1>

    <label class="field">
      <span>Имя</span>
      <input v-model.trim="fullName" type="text" autocomplete="name" required minlength="2" maxlength="200">
      <span v-if="errors.full_name" class="field__error" role="alert">{{ errors.full_name }}</span>
    </label>

    <label class="field">
      <span>Email</span>
      <input v-model.trim="email" type="email" autocomplete="email" required>
      <span v-if="errors.email" class="field__error" role="alert">{{ errors.email }}</span>
    </label>

    <label class="field">
      <span>Пароль</span>
      <input
        v-model="password"
        type="password"
        autocomplete="new-password"
        required
        minlength="15"
        maxlength="128"
      >
      <span class="form__hint">Не короче 15 символов</span>
      <span v-if="errors.password" class="field__error" role="alert">{{ errors.password }}</span>
    </label>

    <p v-if="errors.general" class="form__error" role="alert">{{ errors.general }}</p>

    <button class="button" :disabled="pending">{{ pending ? 'Регистрируем…' : 'Зарегистрироваться' }}</button>

    <p class="form__hint">
      Уже есть аккаунт?
      <NuxtLink :to="loginLink">Войти</NuxtLink>
    </p>
  </form>
</template>
