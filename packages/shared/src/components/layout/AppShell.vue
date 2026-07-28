<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { authStore } from '@catalogo-runtime/services/authStore'

import AppSidebar from './AppSidebar.vue'

const route = useRoute()
const router = useRouter()
const publicPage = computed(() => route.meta.public === true)

watch(
  () => authStore.status.value,
  (status) => {
    if (
      status === 'anonymous'
      && route.meta.public !== true
      && route.path !== '/login'
    ) {
      void router.replace({
        path: '/login',
        query: { redirect: route.fullPath },
      })
    }
  },
)
</script>

<template>
  <router-view v-if="publicPage" />
  <div v-else class="min-h-screen">
    <AppSidebar />
    <main
      class="min-h-screen px-5 pb-12 pt-20 md:ml-60 md:px-8 md:pt-10 xl:px-12"
    >
      <router-view />
    </main>
  </div>
</template>
