<script setup lang="ts">
import { AlertCircle, LogIn, Scissors, ShieldCheck } from 'lucide-vue-next'
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { apiErrorMessage, safeAuthRedirect } from '@catalogo-bordados/shared'
import { authStore } from '@catalogo-runtime/services/authStore'

const route = useRoute()
const router = useRouter()
const username = ref('')
const password = ref('')
const submitting = ref(false)
const error = ref('')

async function submit(): Promise<void> {
  if (submitting.value) return

  error.value = ''
  submitting.value = true
  try {
    await authStore.login({
      username: username.value.trim(),
      password: password.value,
    })
    password.value = ''
    await router.replace(safeAuthRedirect(route.query.redirect))
  } catch (requestError) {
    password.value = ''
    error.value = apiErrorMessage(
      requestError,
      'Não foi possível entrar. Verifique a conexão e tente novamente.',
    )
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <main
    class="flex min-h-screen items-center justify-center bg-cream px-5 py-10"
  >
    <section
      class="w-full max-w-md rounded-3xl border border-line bg-white p-7 shadow-soft sm:p-9"
      aria-labelledby="login-title"
    >
      <div class="mb-8 flex items-center gap-4">
        <span class="rounded-2xl bg-[#F8E7E0] p-3 text-purple">
          <Scissors :size="27" aria-hidden="true" />
        </span>
        <div>
          <p class="text-sm font-semibold text-terracotta">
            Catálogo de Bordados
          </p>
          <h1 id="login-title" class="font-serif text-3xl text-purple">
            Acesso administrativo
          </h1>
        </div>
      </div>

      <p class="mb-7 text-sm leading-6 text-muted">
        Entre para organizar, importar e compartilhar suas matrizes com
        segurança.
      </p>

      <form class="space-y-5" :aria-busy="submitting" @submit.prevent="submit">
        <label class="block">
          <span class="mb-2 block text-sm font-semibold text-ink">Usuário</span>
          <input
            v-model="username"
            class="field"
            name="username"
            type="text"
            autocomplete="username"
            maxlength="120"
            required
            autofocus
            :disabled="submitting"
          />
        </label>

        <label class="block">
          <span class="mb-2 block text-sm font-semibold text-ink">Senha</span>
          <input
            v-model="password"
            class="field"
            name="password"
            type="password"
            autocomplete="current-password"
            maxlength="1024"
            required
            :disabled="submitting"
          />
        </label>

        <div
          v-if="error"
          class="flex gap-3 rounded-xl bg-red-50 p-3 text-sm text-red-700"
          role="alert"
          aria-live="polite"
        >
          <AlertCircle :size="19" class="mt-0.5 shrink-0" aria-hidden="true" />
          <span>{{ error }}</span>
        </div>

        <button class="primary-button w-full" type="submit" :disabled="submitting">
          <LogIn :size="19" aria-hidden="true" />
          {{ submitting ? 'Entrando…' : 'Entrar' }}
        </button>
      </form>

      <div
        class="mt-7 flex items-center gap-3 border-t border-line pt-5 text-xs leading-5 text-muted"
      >
        <ShieldCheck :size="21" class="shrink-0 text-sage" aria-hidden="true" />
        O catálogo usa a senha somente para validar o acesso e não a armazena.
      </div>
    </section>
  </main>
</template>
