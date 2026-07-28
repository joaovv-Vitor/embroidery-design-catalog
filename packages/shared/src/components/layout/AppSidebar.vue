<script setup lang="ts">
import {
  GalleryHorizontalEnd,
  LibraryBig,
  LogOut,
  Menu,
  Scissors,
  ShieldCheck,
  Shapes,
  Trash2,
  Upload,
  UserRound,
  X,
} from 'lucide-vue-next'
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import { authStore } from '@catalogo-runtime/services/authStore'

const open = ref(false)
const loggingOut = ref(false)
const router = useRouter()
const items = [
  ['/', 'Catálogo', LibraryBig],
  ['/importar', 'Importar matrizes', Upload],
  ['/categorias', 'Categorias', Shapes],
  ['/vitrines', 'Vitrines compartilhadas', GalleryHorizontalEnd],
  ['/lixeira', 'Lixeira', Trash2],
] as const

async function logout(): Promise<void> {
  if (loggingOut.value) return

  loggingOut.value = true
  try {
    await authStore.logout()
  } catch {
    // A sessão local já foi removida mesmo que a API esteja indisponível.
  } finally {
    loggingOut.value = false
    await router.replace('/login')
  }
}
</script>

<template>
  <button
    class="fixed left-5 top-5 z-50 rounded-xl bg-white p-2 shadow md:hidden"
    aria-label="Abrir menu"
    @click="open = !open"
  >
    <X v-if="open" />
    <Menu v-else />
  </button>
  <aside
    :class="[
      'fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-line bg-cream px-5 py-8 transition-transform md:translate-x-0',
      open ? 'translate-x-0' : '-translate-x-full',
    ]"
  >
    <div class="mb-10 flex items-center gap-3 text-purple">
      <span class="rounded-xl bg-white p-2 shadow-sm">
        <Scissors :size="23" />
      </span>
      <span class="font-serif text-xl leading-5">Catálogo de<br />Bordados</span>
    </div>
    <nav class="space-y-2">
      <router-link
        v-for="[path, label, Icon] in items"
        :key="path"
        :to="path"
        class="flex items-center gap-3 rounded-xl px-4 py-3 text-sm font-medium text-muted transition hover:bg-white"
        active-class="!bg-[#F8E7E0] !text-purple"
        @click="open = false"
      >
        <component :is="Icon" :size="19" />
        {{ label }}
      </router-link>
    </nav>
    <div class="mt-auto mb-3 rounded-xl border border-line bg-white/60 p-3">
      <div class="mb-3 flex items-center gap-3 text-sm text-ink">
        <UserRound :size="20" class="shrink-0 text-purple" />
        <span class="min-w-0 truncate">
          {{ authStore.session.value?.username ?? 'Administradora' }}
        </span>
      </div>
      <button
        class="flex w-full items-center justify-center gap-2 rounded-lg border border-line px-3 py-2 text-xs font-semibold text-muted transition hover:bg-white hover:text-purple disabled:opacity-60"
        type="button"
        :disabled="loggingOut"
        @click="logout"
      >
        <LogOut :size="16" />
        {{ loggingOut ? 'Saindo…' : 'Sair' }}
      </button>
    </div>
    <div class="flex items-center gap-3 rounded-xl border border-line p-3 text-xs text-muted">
      <ShieldCheck :size="22" class="shrink-0 text-sage" />
      Acervo protegido por backup
    </div>
  </aside>
</template>
