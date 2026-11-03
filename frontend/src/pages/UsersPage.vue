<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { del, get, patch, post } from '../utils/apiClient.js'
import { authState } from '../utils/authStore.js'
import { formatDateTime, formatValue } from '../utils/format.js'

const users = ref([])
const isLoading = ref(true)
const loadError = ref('')

const currentUserId = computed(() => authState.user?.id)

const dialog = reactive({
  open: false,
  mode: 'create',
  userId: null,
  username: '',
  displayName: '',
  role: 'viewer',
  isActive: true,
  password: '',
  isSaving: false,
  formError: '',
})

const confirmDialog = reactive({
  open: false,
  userId: null,
  username: '',
  isSaving: false,
  error: '',
})

function roleLabel(role) {
  return role === 'admin' ? 'Administrator' : 'Viewer'
}

async function loadUsers() {
  isLoading.value = true
  loadError.value = ''

  try {
    const data = await get('/api/users')
    users.value = Array.isArray(data?.users) ? data.users : []
  } catch (error) {
    loadError.value = error?.message || 'Unable to load users.'
  } finally {
    isLoading.value = false
  }
}

function openCreateDialog() {
  Object.assign(dialog, {
    open: true,
    mode: 'create',
    userId: null,
    username: '',
    displayName: '',
    role: 'viewer',
    isActive: true,
    password: '',
    isSaving: false,
    formError: '',
  })
}

function openEditDialog(user) {
  Object.assign(dialog, {
    open: true,
    mode: 'edit',
    userId: user.id,
    username: user.username,
    displayName: user.display_name || '',
    role: user.role,
    isActive: user.is_active,
    password: '',
    isSaving: false,
    formError: '',
  })
}

function closeDialog() {
  if (dialog.isSaving) {
    return
  }

  dialog.open = false
}

async function saveUser() {
  if (dialog.isSaving) {
    return
  }

  dialog.isSaving = true
  dialog.formError = ''

  try {
    if (dialog.mode === 'create') {
      await post('/api/users', {
        username: dialog.username,
        display_name: dialog.displayName,
        role: dialog.role,
        password: dialog.password,
      })
    } else {
      const payload = {
        display_name: dialog.displayName,
        role: dialog.role,
        is_active: dialog.isActive,
      }

      if (dialog.password) {
        payload.password = dialog.password
      }

      await patch(`/api/users/${dialog.userId}`, payload)
    }

    dialog.open = false
    await loadUsers()
  } catch (error) {
    dialog.formError = error?.message || 'Unable to save the user.'
  } finally {
    dialog.isSaving = false
  }
}

function askDelete(user) {
  Object.assign(confirmDialog, {
    open: true,
    userId: user.id,
    username: user.username,
    isSaving: false,
    error: '',
  })
}

function closeConfirmDialog() {
  if (confirmDialog.isSaving) {
    return
  }

  confirmDialog.open = false
}

async function confirmDelete() {
  if (confirmDialog.isSaving) {
    return
  }

  confirmDialog.isSaving = true
  confirmDialog.error = ''

  try {
    await del(`/api/users/${confirmDialog.userId}`)
    confirmDialog.open = false
    await loadUsers()
  } catch (error) {
    confirmDialog.error = error?.message || 'Unable to delete the user.'
  } finally {
    confirmDialog.isSaving = false
  }
}

onMounted(() => {
  void loadUsers()
})
</script>

<template>
  <div class="users-page">
    <header class="users-hero">
      <div>
        <p class="users-hero__eyebrow">Access control</p>
        <h1>User Management</h1>
        <p class="users-hero__summary">
          Create accounts and assign roles for the traffic analysis dashboard.
        </p>
      </div>
      <button class="users-hero__action" type="button" @click="openCreateDialog">
        <i class="bi-person-plus" aria-hidden="true" />
        New user
      </button>
    </header>

    <div v-if="loadError" class="users-alert" role="alert">
      <i class="bi-exclamation-triangle" aria-hidden="true" />
      <span>{{ loadError }}</span>
      <button type="button" @click="loadUsers">Retry</button>
    </div>

    <section class="users-panel" aria-label="User accounts">
      <div class="users-table__wrapper">
        <table class="users-table">
          <thead>
            <tr>
              <th scope="col">Username</th>
              <th scope="col">Display name</th>
              <th scope="col">Role</th>
              <th scope="col">Status</th>
              <th scope="col">Last sign-in</th>
              <th scope="col" class="users-table__col-actions">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="isLoading">
              <td class="users-table__empty" colspan="6">
                <i class="bi-arrow-repeat users-table__spin" aria-hidden="true" />
                Loading users...
              </td>
            </tr>
            <tr v-else-if="!users.length">
              <td class="users-table__empty" colspan="6">
                <i class="bi-people" aria-hidden="true" />
                No user accounts found.
              </td>
            </tr>
            <tr v-for="user in users" v-else :key="user.id">
              <td class="users-table__username">
                {{ user.username }}
                <span v-if="user.id === currentUserId" class="users-table__self">you</span>
              </td>
              <td>{{ formatValue(user.display_name) }}</td>
              <td>
                <span class="users-table__chip" :class="user.role === 'admin' ? 'users-table__chip--admin' : 'users-table__chip--viewer'">
                  {{ roleLabel(user.role) }}
                </span>
              </td>
              <td>
                <span class="users-table__status" :class="user.is_active ? 'users-table__status--active' : 'users-table__status--disabled'">
                  {{ user.is_active ? 'Active' : 'Disabled' }}
                </span>
              </td>
              <td class="users-table__time">{{ formatDateTime(user.last_login_at) }}</td>
              <td>
                <div class="users-table__actions">
                  <button
                    type="button"
                    class="users-table__icon-button"
                    :aria-label="`Edit ${user.username}`"
                    title="Edit user"
                    @click="openEditDialog(user)"
                  >
                    <i class="bi-pencil" aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    class="users-table__icon-button users-table__icon-button--danger"
                    :aria-label="`Delete ${user.username}`"
                    :title="user.id === currentUserId ? 'You cannot delete your own account' : 'Delete user'"
                    :disabled="user.id === currentUserId"
                    @click="askDelete(user)"
                  >
                    <i class="bi-trash" aria-hidden="true" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- Create / edit dialog -->
    <Teleport to="body">
      <div v-if="dialog.open" class="dialog-overlay" @click.self="closeDialog">
        <section class="dialog" role="dialog" aria-modal="true" :aria-label="dialog.mode === 'create' ? 'Create user' : 'Edit user'">
          <header class="dialog__header">
            <div>
              <p class="dialog__eyebrow">{{ dialog.mode === 'create' ? 'New account' : 'Edit account' }}</p>
              <h2>{{ dialog.mode === 'create' ? 'Create user' : dialog.username }}</h2>
            </div>
            <button class="dialog__close" type="button" aria-label="Close dialog" @click="closeDialog">
              <i class="bi-x-lg" aria-hidden="true" />
            </button>
          </header>

          <form class="dialog__form" @submit.prevent="saveUser">
            <div class="dialog__field">
              <label for="user-username">Username</label>
              <input
                id="user-username"
                v-model.trim="dialog.username"
                type="text"
                autocomplete="off"
                autocapitalize="none"
                spellcheck="false"
                :disabled="dialog.mode === 'edit' || dialog.isSaving"
                required
              />
            </div>

            <div class="dialog__field">
              <label for="user-display-name">Display name</label>
              <input
                id="user-display-name"
                v-model.trim="dialog.displayName"
                type="text"
                autocomplete="off"
                :disabled="dialog.isSaving"
              />
            </div>

            <div class="dialog__row">
              <div class="dialog__field">
                <label for="user-role">Role</label>
                <select id="user-role" v-model="dialog.role" :disabled="dialog.isSaving">
                  <option value="admin">Administrator</option>
                  <option value="viewer">Viewer</option>
                </select>
              </div>

              <div v-if="dialog.mode === 'edit'" class="dialog__field dialog__field--check">
                <label for="user-active">Account active</label>
                <input
                  id="user-active"
                  v-model="dialog.isActive"
                  type="checkbox"
                  class="dialog__checkbox"
                  :disabled="dialog.isSaving"
                />
              </div>
            </div>

            <div class="dialog__field">
              <label for="user-password">
                {{ dialog.mode === 'create' ? 'Password' : 'New password (leave blank to keep current)' }}
              </label>
              <input
                id="user-password"
                v-model="dialog.password"
                type="password"
                autocomplete="new-password"
                :required="dialog.mode === 'create'"
                minlength="8"
                :disabled="dialog.isSaving"
              />
              <span class="dialog__hint">At least 8 characters.</span>
            </div>

            <p v-if="dialog.formError" class="dialog__error" role="alert">{{ dialog.formError }}</p>

            <footer class="dialog__footer">
              <button class="dialog__button" type="button" :disabled="dialog.isSaving" @click="closeDialog">
                Cancel
              </button>
              <button class="dialog__button dialog__button--primary" type="submit" :disabled="dialog.isSaving">
                {{ dialog.isSaving ? 'Saving...' : 'Save user' }}
              </button>
            </footer>
          </form>
        </section>
      </div>
    </Teleport>

    <!-- Delete confirmation dialog -->
    <Teleport to="body">
      <div v-if="confirmDialog.open" class="dialog-overlay" @click.self="closeConfirmDialog">
        <section class="dialog dialog--compact" role="dialog" aria-modal="true" aria-label="Delete user">
          <header class="dialog__header">
            <div>
              <p class="dialog__eyebrow dialog__eyebrow--danger">Destructive action</p>
              <h2>Delete {{ confirmDialog.username }}?</h2>
            </div>
            <button class="dialog__close" type="button" aria-label="Close dialog" @click="closeConfirmDialog">
              <i class="bi-x-lg" aria-hidden="true" />
            </button>
          </header>

          <p class="dialog__message">
            This permanently removes the account. The action cannot be undone.
          </p>

          <p v-if="confirmDialog.error" class="dialog__error" role="alert">{{ confirmDialog.error }}</p>

          <footer class="dialog__footer">
            <button class="dialog__button" type="button" :disabled="confirmDialog.isSaving" @click="closeConfirmDialog">
              Cancel
            </button>
            <button class="dialog__button dialog__button--danger" type="button" :disabled="confirmDialog.isSaving" @click="confirmDelete">
              {{ confirmDialog.isSaving ? 'Deleting...' : 'Delete user' }}
            </button>
          </footer>
        </section>
      </div>
    </Teleport>
  </div>
</template>

<style scoped>
.users-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
  width: 100%;
  padding: 20px;
  box-sizing: border-box;
  color: var(--text);
}

.users-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px 20px;
  padding: 18px 20px;
  box-sizing: border-box;
  background-color: var(--surface);
  background-image: linear-gradient(115deg, var(--accent-bg-faint), transparent 48%),
    repeating-linear-gradient(90deg, transparent 0, transparent 44px, var(--app-bg-grid) 45px, transparent 46px);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.users-hero__eyebrow {
  margin: 0 0 5px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.users-hero h1 {
  margin: 0;
  font-family: 'Space Grotesk', sans-serif;
  font-size: clamp(22px, 2vw, 28px);
  font-weight: 700;
  line-height: 1.15;
}

.users-hero__summary {
  max-width: 620px;
  margin: 6px 0 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  line-height: 1.4;
}

.users-hero__action {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background-color: var(--accent);
  border: 1px solid var(--accent);
  border-radius: 8px;
  color: var(--text-on-accent);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.users-hero__action:hover {
  background-color: var(--accent-hover);
}

.users-alert {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 14px;
  background-color: var(--danger-bg-subtle);
  border: 1px solid var(--danger-border-indicator);
  border-radius: 7px;
  color: var(--danger-text-strong);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
}

.users-alert button {
  margin-left: auto;
  padding: 0;
  background: transparent;
  border: 0;
  color: var(--danger-text);
  cursor: pointer;
  font: inherit;
  font-weight: 700;
  text-decoration: underline;
}

.users-panel {
  padding: 18px;
  background-color: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
}

.users-table__wrapper {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--border);
  border-radius: 8px;
}

.users-table {
  width: 100%;
  min-width: 720px;
  border-collapse: collapse;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.users-table th {
  padding: 10px 12px;
  background-color: var(--surface-raised);
  border-bottom: 1px solid var(--border-strong);
  color: var(--text-muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-align: left;
  text-transform: uppercase;
  white-space: nowrap;
}

.users-table td {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: middle;
}

.users-table tbody tr:last-child td {
  border-bottom: 0;
}

.users-table__username {
  color: var(--text);
  font-weight: 700;
}

.users-table__self {
  margin-left: 7px;
  padding: 2px 7px;
  background-color: var(--accent-bg);
  border-radius: 999px;
  color: var(--accent-text);
  font-size: 10px;
  font-weight: 700;
  text-transform: uppercase;
}

.users-table__chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11px;
  white-space: nowrap;
}

.users-table__chip--admin {
  background-color: var(--accent-bg);
  color: var(--accent-text);
}

.users-table__chip--viewer {
  background-color: var(--chip-neutral-bg);
  color: var(--text-soft);
}

.users-table__status {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  white-space: nowrap;
}

.users-table__status::before {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background-color: currentColor;
  content: '';
}

.users-table__status--active {
  color: var(--positive);
}

.users-table__status--disabled {
  color: var(--danger-indicator);
}

.users-table__time {
  color: var(--text-muted);
  white-space: nowrap;
}

.users-table__col-actions {
  width: 100px;
}

.users-table__actions {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.users-table__icon-button {
  width: 30px;
  height: 30px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 6px;
  color: var(--text);
  cursor: pointer;
  font-size: 13px;
}

.users-table__icon-button:hover:not(:disabled) {
  background-color: var(--surface-hover);
  border-color: var(--accent);
}

.users-table__icon-button--danger:hover:not(:disabled) {
  border-color: var(--danger-border-strong);
  color: var(--danger-text);
}

.users-table__icon-button:disabled {
  cursor: not-allowed;
  opacity: 0.4;
}

.users-table__empty {
  padding: 34px 12px;
  color: var(--text-muted);
  font-size: 12px;
  text-align: center;
}

.users-table__empty i {
  margin-right: 7px;
  color: var(--accent-text);
}

.users-table__spin {
  display: inline-block;
  animation: users-spin 900ms linear infinite;
}

.dialog-overlay {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--overlay);
  backdrop-filter: blur(3px);
}

.dialog {
  width: min(100%, 520px);
  max-height: calc(100vh - 48px);
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  background: linear-gradient(145deg, var(--surface-overlay), var(--surface-overlay-alt));
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: 0 24px 60px var(--shadow-strong);
}

.dialog--compact {
  width: min(100%, 430px);
}

.dialog__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  padding: 18px 20px;
  border-bottom: 1px solid var(--border);
}

.dialog__eyebrow {
  margin: 0 0 5px;
  color: var(--accent-text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.11em;
  text-transform: uppercase;
}

.dialog__eyebrow--danger {
  color: var(--danger-text);
}

.dialog__header h2 {
  margin: 0;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 20px;
  line-height: 1.15;
}

.dialog__close {
  width: 34px;
  height: 34px;
  flex: 0 0 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  cursor: pointer;
  font-size: 14px;
}

.dialog__close:hover {
  background-color: var(--surface-hover);
}

.dialog__form {
  display: flex;
  flex-direction: column;
  gap: 15px;
  padding: 18px 20px 20px;
}

.dialog__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
  flex: 1;
}

.dialog__field label {
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
  font-weight: 700;
}

.dialog__field input,
.dialog__field select {
  width: 100%;
  height: 40px;
  padding: 0 11px;
  box-sizing: border-box;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
}

.dialog__field input:focus,
.dialog__field select:focus {
  outline: 2px solid var(--focus-ring);
  outline-offset: 1px;
  border-color: var(--accent);
}

.dialog__field input:disabled,
.dialog__field select:disabled {
  opacity: 0.6;
}

.dialog__field--check {
  flex-direction: row;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 22px;
}

.dialog__checkbox {
  width: 18px !important;
  height: 18px !important;
  accent-color: var(--accent);
}

.dialog__hint {
  color: var(--text-subtle);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
}

.dialog__row {
  display: flex;
  gap: 14px;
}

.dialog__error {
  margin: 0;
  padding: 9px 11px;
  background-color: var(--danger-bg-subtle);
  border: 1px solid var(--danger-border-indicator);
  border-radius: 7px;
  color: var(--danger-text-strong);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12px;
}

.dialog__message {
  margin: 0;
  padding: 18px 20px 0;
  color: var(--text-muted);
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  line-height: 1.5;
}

.dialog__footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  padding: 4px 20px 20px;
}

.dialog__form .dialog__footer {
  padding: 4px 0 0;
}

.dialog__button {
  padding: 9px 15px;
  background-color: var(--surface-raised);
  border: 1px solid var(--border-strong);
  border-radius: 8px;
  color: var(--text);
  cursor: pointer;
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
}

.dialog__button:hover:not(:disabled) {
  background-color: var(--surface-hover);
}

.dialog__button:disabled {
  cursor: wait;
  opacity: 0.6;
}

.dialog__button--primary {
  background-color: var(--accent);
  border-color: var(--accent);
  color: var(--text-on-accent);
}

.dialog__button--primary:hover:not(:disabled) {
  background-color: var(--accent-hover);
}

.dialog__button--danger {
  background-color: var(--danger-deep);
  border-color: var(--danger-deep);
  color: #ffffff;
}

.dialog__button--danger:hover:not(:disabled) {
  background-color: var(--danger-deep-hover);
}

@keyframes users-spin {
  to { transform: rotate(360deg); }
}

@media (prefers-reduced-motion: reduce) {
  .users-table__spin {
    animation: none;
  }
}
</style>
