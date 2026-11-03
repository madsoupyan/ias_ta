import { createApp } from 'vue'
import App from './App.vue'
import router from './router.js'
import './utils/theme.js'
import {
  configureAuthNavigation,
  restoreSession,
} from './utils/authStore.js'

async function bootstrap() {
  configureAuthNavigation(() => router.replace({ name: 'Login' }))
  await restoreSession()

  const app = createApp(App)

  app.use(router)
  await router.isReady()
  app.mount('#app')
}

bootstrap()
