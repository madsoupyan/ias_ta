<template>
  <main class="login-page">
    <section class="login-card" aria-labelledby="login-heading">
      <div class="login-card__brand">
        <img class="login-card__logo" :src="iasLogo" alt="IAS logo" />
        <div>
          <p class="login-card__eyebrow">Integrated Automation System</p>
          <h1 id="login-heading">Sign in</h1>
        </div>
      </div>

      <p class="login-card__subtitle">
        Use your traffic analysis account to continue to the dashboard.
      </p>

      <form class="login-form" @submit.prevent="handleSubmit">
        <div class="login-form__field">
          <label for="login-username">Username</label>
          <input
            id="login-username"
            v-model.trim="username"
            name="username"
            type="text"
            autocomplete="username"
            autocapitalize="none"
            spellcheck="false"
            required
            autofocus
            :disabled="authState.isLoading"
          />
        </div>

        <div class="login-form__field">
          <label for="login-password">Password</label>
          <div class="login-form__password-control">
            <input
              id="login-password"
              v-model="password"
              name="password"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="current-password"
              required
              :disabled="authState.isLoading"
            />
            <button
              class="login-form__visibility-toggle"
              type="button"
              :aria-label="showPassword ? 'Hide password' : 'Show password'"
              :aria-pressed="showPassword"
              @click="showPassword = !showPassword"
            >
              <i :class="showPassword ? 'bi-eye-slash' : 'bi-eye'" aria-hidden="true" />
            </button>
          </div>
        </div>

        <p v-if="loginError" class="login-form__error" role="alert">
          {{ loginError }}
        </p>

        <button
          class="login-form__submit"
          type="submit"
          :disabled="authState.isLoading || !username || !password"
        >
          {{ authState.isLoading ? 'Signing in...' : 'Sign in' }}
        </button>
      </form>
    </section>
  </main>
</template>

<script setup>
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import iasLogo from '../assets/ias_logo.svg'
import { authState, login } from '../utils/authStore.js'
import { clearImageCache } from '../utils/imageCache.js'

const route = useRoute()
const router = useRouter()
const username = ref('')
const password = ref('')
const showPassword = ref(false)
const loginError = ref('')

function getSafeRedirect(value) {
  const redirect = String(value || '')

  return redirect.startsWith('/') && !redirect.startsWith('//') ? redirect : '/'
}

function getLoginErrorMessage(error) {
  if (error?.code === 'INVALID_CREDENTIALS' || error?.status === 401) {
    return 'Invalid username or password.'
  }

  if (error?.code === 'ACCOUNT_LOCKED') {
    return 'Too many failed attempts. The account is temporarily locked.'
  }

  if (error?.code === 'ACCOUNT_DISABLED') {
    return 'This account has been disabled.'
  }

  return 'Sign-in failed. Please try again.'
}

async function handleSubmit() {
  loginError.value = ''

  try {
    clearImageCache()
    await login(username.value, password.value)
    await router.replace(getSafeRedirect(route.query.redirect))
  } catch (error) {
    loginError.value = getLoginErrorMessage(error)
  } finally {
    password.value = ''
  }
}
</script>

<style scoped>
.login-page {
  width: 100%;
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--app-bg);
  background-image: radial-gradient(circle, var(--app-bg-dot) 1px, transparent 1px);
  background-size: 20px 20px;
}

.login-card {
  width: min(100%, 430px);
  padding: 32px;
  box-sizing: border-box;
  background: linear-gradient(145deg, var(--surface-overlay), var(--surface-overlay-alt));
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px var(--shadow);
}

.login-card__brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.login-card__logo {
  width: 56px;
  height: 56px;
  object-fit: contain;
}

.login-card__eyebrow {
  margin: 0 0 4px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.login-card h1 {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 30px;
  line-height: 1.1;
}

.login-card__subtitle {
  margin: 24px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  line-height: 1.5;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
  margin-top: 26px;
}

.login-form__field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.login-form__field label {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.login-form__field input {
  width: 100%;
  height: 42px;
  padding: 0 12px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
}

.login-form__field input:focus {
  outline: 2px solid var(--focus-ring);
  outline-offset: 1px;
  border-color: var(--accent);
}

.login-form__password-control {
  position: relative;
}

.login-form__password-control input {
  padding-right: 44px;
}

.login-form__visibility-toggle {
  position: absolute;
  top: 50%;
  right: 6px;
  transform: translateY(-50%);
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: 0;
  border-radius: 6px;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 15px;
}

.login-form__visibility-toggle:hover {
  background-color: var(--surface-hover);
  color: var(--text);
}

.login-form__error {
  margin: 0;
  padding: 10px 12px;
  background-color: var(--danger-bg-subtle);
  border: 1px solid var(--danger-border-indicator);
  border-radius: 7px;
  color: var(--danger-text-strong);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
}

.login-form__submit {
  height: 44px;
  background-color: var(--accent);
  border: 1px solid var(--accent);
  border-radius: 8px;
  color: var(--text-on-accent);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 14px;
  font-weight: 700;
}

.login-form__submit:hover:not(:disabled) {
  background-color: var(--accent-hover);
}

.login-form__submit:disabled {
  cursor: wait;
  opacity: 0.65;
}
</style>
