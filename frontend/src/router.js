import { createRouter, createWebHistory } from 'vue-router'
import LoginPage from './pages/LoginPage.vue'
import TrafficDashboardPage from './pages/TrafficDashboardPage.vue'
import AlertHistoryPage from './pages/AlertHistoryPage.vue'
import UsersPage from './pages/UsersPage.vue'
import { authState, isAuthenticated, restoreSession } from './utils/authStore.js'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: LoginPage,
    meta: { public: true, layout: 'auth', title: 'Sign in' },
  },
  {
    path: '/',
    name: 'TrafficDashboard',
    component: TrafficDashboardPage,
    meta: { requiresAuth: true, title: 'Traffic Dashboard' },
  },
  {
    path: '/alerts',
    name: 'AlertHistory',
    component: AlertHistoryPage,
    meta: { requiresAuth: true, title: 'Alert History' },
  },
  {
    path: '/users',
    name: 'Users',
    component: UsersPage,
    meta: { requiresAuth: true, roles: ['admin'], title: 'User Management' },
  },
  {
    path: '/:pathMatch(.*)*',
    redirect: '/',
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

function getSafeRedirect(value) {
  const redirect = String(value || '')

  return redirect.startsWith('/') && !redirect.startsWith('//') ? redirect : '/'
}

router.beforeEach(async (to) => {
  if (!authState.isInitialized) {
    await restoreSession()
  }

  if (to.meta.public) {
    if (to.name === 'Login' && isAuthenticated.value) {
      return getSafeRedirect(to.query.redirect)
    }

    return true
  }

  if (!isAuthenticated.value) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }

  if (Array.isArray(to.meta.roles) && !to.meta.roles.includes(authState.user?.role)) {
    return { name: 'TrafficDashboard' }
  }

  return true
})

export default router
