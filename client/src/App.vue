<template>
  <!-- Shell mode classes are driven by JS (matchMedia) so the layout, aria state and
       tooltips always agree: mode-wide / mode-medium / mode-narrow -->
  <div
    class="app-shell"
    :class="[`mode-${mode}`, { 'has-rail': hasRail, 'overlay-open': overlayOpen }]"
  >
    <aside
      id="app-sidebar"
      class="sidebar"
      :class="{ 'is-icon-only': iconOnly, 'is-open': overlayOpen }"
      :aria-label="t('nav.primaryNavigation')"
    >
      <div class="sidebar-brand">
        <span class="brand-mark" aria-hidden="true">{{ brandInitial }}</span>
        <div class="brand-text">
          <h1>{{ t('nav.companyName') }}</h1>
          <span class="subtitle">{{ t('nav.subtitle') }}</span>
        </div>
      </div>

      <nav class="sidebar-nav">
        <!-- aria-label keeps an accessible name when the text label is hidden (icon-only rail) -->
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="nav-item"
          :aria-label="t(item.labelKey)"
          :title="iconOnly ? t(item.labelKey) : null"
        >
          <svg
            class="nav-icon"
            viewBox="0 0 24 24"
            width="20"
            height="20"
            fill="none"
            stroke="currentColor"
            stroke-width="1.75"
            stroke-linecap="round"
            stroke-linejoin="round"
            aria-hidden="true"
          >
            <path v-for="d in item.icon" :key="d" :d="d" />
          </svg>
          <span class="nav-label">{{ t(item.labelKey) }}</span>
        </router-link>
      </nav>
    </aside>

    <!-- Backdrop for the mobile drawer and the medium-screen expanded rail (outside click closes) -->
    <div v-if="overlayOpen" class="sidebar-backdrop" aria-hidden="true" @click="closeOverlay"></div>

    <div class="shell-main">
      <header class="topbar">
        <button
          ref="toggleBtn"
          type="button"
          class="icon-btn sidebar-toggle"
          aria-controls="app-sidebar"
          :aria-expanded="toggleExpanded"
          :aria-label="t('nav.toggleNavigation')"
          @click="toggleSidebar"
        >
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor"
               stroke-width="1.75" stroke-linecap="round" aria-hidden="true">
            <path d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>
        <div class="topbar-spacer"></div>
        <LanguageSwitcher />
        <ProfileMenu
          @show-profile-details="showProfileDetails = true"
          @show-tasks="showTasks = true"
        />
      </header>
      <FilterBar />
      <main class="main-content">
        <router-view />
      </main>
    </div>

    <ProfileDetailsModal
      :is-open="showProfileDetails"
      @close="showProfileDetails = false"
    />

    <TasksModal
      :is-open="showTasks"
      :tasks="tasks"
      @close="showTasks = false"
      @add-task="addTask"
      @delete-task="deleteTask"
      @toggle-task="toggleTask"
    />
  </div>
</template>

<script>
import { ref, onMounted, onBeforeUnmount, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api'
import { useAuth } from './composables/useAuth'
import { useI18n } from './composables/useI18n'
import FilterBar from './components/FilterBar.vue'
import ProfileMenu from './components/ProfileMenu.vue'
import ProfileDetailsModal from './components/ProfileDetailsModal.vue'
import TasksModal from './components/TasksModal.vue'
import LanguageSwitcher from './components/LanguageSwitcher.vue'

// Sidebar nav, one entry per route. `icon` is a list of SVG path data (24px viewBox, stroked).
const navItems = [
  { to: '/', labelKey: 'nav.overview', icon: ['M3 3h7v9H3z', 'M14 3h7v5h-7z', 'M14 12h7v9h-7z', 'M3 16h7v5H3z'] },
  { to: '/inventory', labelKey: 'nav.inventory', icon: ['M12 3l9 5v8l-9 5-9-5V8z', 'M3 8l9 5 9-5', 'M12 13v8'] },
  { to: '/orders', labelKey: 'nav.orders', icon: ['M9 3h6a1 1 0 011 1v2H8V4a1 1 0 011-1z', 'M8 5H6a2 2 0 00-2 2v13a2 2 0 002 2h12a2 2 0 002-2V7a2 2 0 00-2-2h-2', 'M9 12h6', 'M9 16h6'] },
  { to: '/spending', labelKey: 'nav.finance', icon: ['M12 2v20', 'M17 6H9.5a3.5 3.5 0 000 7h5a3.5 3.5 0 010 7H6'] },
  { to: '/demand', labelKey: 'nav.demandForecast', icon: ['M3 17l6-6 4 4 8-8', 'M15 7h6v6'] },
  { to: '/restocking', labelKey: 'nav.restocking', icon: ['M21 12a9 9 0 01-15.5 6.2L3 16', 'M3 21v-5h5', 'M3 12a9 9 0 0115.5-6.2L21 8', 'M21 3v5h-5'] },
  { to: '/reports', labelKey: 'nav.reports', icon: ['M14 3H7a2 2 0 00-2 2v14a2 2 0 002 2h10a2 2 0 002-2V8z', 'M14 3v5h5', 'M9 13h6', 'M9 17h6'] }
]

const COLLAPSED_KEY = 'sidebar-collapsed'

export default {
  name: 'App',
  components: {
    FilterBar,
    ProfileMenu,
    ProfileDetailsModal,
    TasksModal,
    LanguageSwitcher
  },
  setup() {
    const { currentUser } = useAuth()
    const { t } = useI18n()
    const route = useRoute()
    const showProfileDetails = ref(false)
    const showTasks = ref(false)
    const apiTasks = ref([])

    // ---- Sidebar state -------------------------------------------------
    // Breakpoints: >=1200 wide (expanded, user may collapse), 768-1199 medium
    // (always icon rail, can expand as an overlay), <768 narrow (off-canvas drawer).
    const mqWide = window.matchMedia('(min-width: 1200px)')
    const mqMedium = window.matchMedia('(min-width: 768px)')
    const computeMode = () => (mqWide.matches ? 'wide' : mqMedium.matches ? 'medium' : 'narrow')
    const mode = ref(computeMode())

    // Persisted preference. It is only read/written on wide screens, so a saved
    // "expanded" value can never override the automatic rail on medium screens.
    const readCollapsed = () => {
      try {
        return localStorage.getItem(COLLAPSED_KEY) === 'true'
      } catch (e) {
        return false
      }
    }
    const collapsed = ref(readCollapsed())
    // Medium: rail temporarily expanded over the content. Narrow: drawer open.
    const overlayOpen = ref(false)
    const toggleBtn = ref(null)

    // Rail (72px grid column) is used on medium always, and on wide when collapsed
    const hasRail = computed(() => mode.value === 'medium' || (mode.value === 'wide' && collapsed.value))
    // Labels hidden: rail that is not currently expanded as an overlay
    const iconOnly = computed(() => {
      if (mode.value === 'wide') return collapsed.value
      if (mode.value === 'medium') return !overlayOpen.value
      return false
    })
    const toggleExpanded = computed(() => (mode.value === 'wide' ? !collapsed.value : overlayOpen.value))

    const toggleSidebar = () => {
      if (mode.value === 'wide') {
        collapsed.value = !collapsed.value
        try {
          localStorage.setItem(COLLAPSED_KEY, String(collapsed.value))
        } catch (e) {
          // storage unavailable: preference just won't persist
        }
      } else {
        overlayOpen.value = !overlayOpen.value
      }
    }
    const closeOverlay = () => {
      overlayOpen.value = false
    }

    const onMediaChange = () => {
      mode.value = computeMode()
      overlayOpen.value = false // never carry an open overlay across breakpoints
    }
    const onKeydown = (e) => {
      if (e.key === 'Escape' && overlayOpen.value) {
        overlayOpen.value = false
        if (toggleBtn.value) toggleBtn.value.focus() // return focus to where it was opened
      }
    }
    watch(() => route.path, closeOverlay)

    onMounted(() => {
      mqWide.addEventListener('change', onMediaChange)
      mqMedium.addEventListener('change', onMediaChange)
      window.addEventListener('keydown', onKeydown)
    })
    onBeforeUnmount(() => {
      mqWide.removeEventListener('change', onMediaChange)
      mqMedium.removeEventListener('change', onMediaChange)
      window.removeEventListener('keydown', onKeydown)
    })

    const brandInitial = computed(() => t('nav.companyName').charAt(0))

    // Merge mock tasks from currentUser with API tasks
    const tasks = computed(() => {
      return [...currentUser.value.tasks, ...apiTasks.value]
    })

    const loadTasks = async () => {
      try {
        apiTasks.value = await api.getTasks()
      } catch (err) {
        console.error('Failed to load tasks:', err)
      }
    }

    const addTask = async (taskData) => {
      try {
        const newTask = await api.createTask(taskData)
        // Add new task to the beginning of the array
        apiTasks.value.unshift(newTask)
      } catch (err) {
        console.error('Failed to add task:', err)
      }
    }

    const deleteTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const isMockTask = currentUser.value.tasks.some(t => t.id === taskId)

        if (isMockTask) {
          // Remove from mock tasks
          const index = currentUser.value.tasks.findIndex(t => t.id === taskId)
          if (index !== -1) {
            currentUser.value.tasks.splice(index, 1)
          }
        } else {
          // Remove from API tasks
          await api.deleteTask(taskId)
          apiTasks.value = apiTasks.value.filter(t => t.id !== taskId)
        }
      } catch (err) {
        console.error('Failed to delete task:', err)
      }
    }

    const toggleTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const mockTask = currentUser.value.tasks.find(t => t.id === taskId)

        if (mockTask) {
          // Toggle mock task status
          mockTask.status = mockTask.status === 'pending' ? 'completed' : 'pending'
        } else {
          // Toggle API task
          const updatedTask = await api.toggleTask(taskId)
          const index = apiTasks.value.findIndex(t => t.id === taskId)
          if (index !== -1) {
            apiTasks.value[index] = updatedTask
          }
        }
      } catch (err) {
        console.error('Failed to toggle task:', err)
      }
    }

    onMounted(loadTasks)

    return {
      t,
      navItems,
      mode,
      hasRail,
      iconOnly,
      overlayOpen,
      toggleExpanded,
      toggleSidebar,
      closeOverlay,
      toggleBtn,
      brandInitial,
      showProfileDetails,
      showTasks,
      tasks,
      addTask,
      deleteTask,
      toggleTask
    }
  }
}
</script>

<style>
/* ===== Design tokens (unscoped so every component can use them) ===== */
:root {
  /* Color: slate neutrals + blue accent. Status colors keep their pre-redesign values. */
  --color-bg: #f8fafc;
  --color-surface: #ffffff;
  --color-border: #e2e8f0;
  --color-border-strong: #cbd5e1;
  --color-text: #0f172a;
  --color-text-muted: #64748b;
  --color-accent: #2563eb;
  --color-accent-hover: #1d4ed8;
  --color-accent-soft: #eff6ff;
  --color-success: #059669;
  --color-warning: #ea580c;
  --color-danger: #dc2626;

  /* Spacing: 4px base */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --space-7: 48px;

  /* Shape and depth */
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.06);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, 0.08);

  /* Type */
  --font-sans: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Noto Sans JP', sans-serif;
  --text-xs: 12px;
  --text-sm: 14px;
  --text-md: 16px;
  --text-lg: 20px;
  --text-xl: 24px;

  /* Layout */
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --topbar-height: 64px;
  --content-max: 1600px;
  --control-height: 36px;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: var(--font-sans);
  background: var(--color-bg);
  color: var(--color-text);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* Visible keyboard focus everywhere */
:focus-visible {
  outline: 2px solid var(--color-accent);
  outline-offset: 2px;
}

input[type='range'],
input[type='checkbox'],
input[type='radio'] {
  accent-color: var(--color-accent);
}

/* ===== App shell ===== */
.app-shell {
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  min-height: 100vh;
  background: var(--color-bg);
  transition: grid-template-columns 0.2s ease;
}

/* Rail: wide + collapsed, or medium. Medium's overlay expands the sidebar itself
   (not this column) so content is not pushed. */
.app-shell.has-rail {
  grid-template-columns: var(--sidebar-width-collapsed) minmax(0, 1fr);
}

.app-shell.mode-narrow {
  grid-template-columns: minmax(0, 1fr);
}

.sidebar {
  position: sticky;
  top: 0;
  align-self: start;
  height: 100vh;
  width: var(--sidebar-width);
  z-index: 40;
  display: flex;
  flex-direction: column;
  gap: var(--space-4);
  background: var(--color-surface);
  border-right: 1px solid var(--color-border);
  padding: var(--space-4);
  /* overflow stays visible; only the nav list scrolls, so nothing is clipped */
  transition: width 0.2s ease, transform 0.2s ease, visibility 0.2s;
}

.sidebar.is-icon-only {
  width: var(--sidebar-width-collapsed);
}

/* Medium: rail expanded as an overlay on top of the content */
.mode-medium .sidebar.is-open {
  box-shadow: var(--shadow-md);
}

/* Narrow: off-canvas drawer. visibility:hidden keeps closed-drawer links out of the tab order. */
.mode-narrow .sidebar {
  position: fixed;
  top: 0;
  left: 0;
  bottom: 0;
  height: auto;
  width: var(--sidebar-width);
  z-index: 60;
  transform: translateX(-100%);
  visibility: hidden;
}

.mode-narrow .sidebar.is-open {
  transform: translateX(0);
  visibility: visible;
  box-shadow: var(--shadow-md);
}

.sidebar-backdrop {
  position: fixed;
  inset: 0;
  z-index: 35;
  background: rgba(15, 23, 42, 0.5);
}

/* Medium overlay: lighter scrim, the rail itself is the focus */
.mode-medium .sidebar-backdrop {
  background: rgba(15, 23, 42, 0.2);
}

.mode-narrow .sidebar-backdrop {
  z-index: 55;
}

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  min-height: var(--space-6);
  overflow: hidden;
}

.brand-mark {
  flex-shrink: 0;
  width: var(--space-6);
  height: var(--space-6);
  border-radius: var(--radius-md);
  background: var(--color-accent);
  color: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: var(--text-md);
}

.brand-text {
  min-width: 0;
}

.sidebar-brand h1 {
  font-size: var(--text-md);
  font-weight: 700;
  color: var(--color-text);
  letter-spacing: -0.025em;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.subtitle {
  display: block;
  font-size: var(--text-xs);
  color: var(--color-text-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
  flex: 1;
  overflow-y: auto;
  overflow-x: hidden;
  /* room for the focus ring, which would otherwise be clipped by overflow */
  margin: calc(var(--space-1) * -1);
  padding: var(--space-1);
}

.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 40px;
  padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: var(--color-text-muted);
  text-decoration: none;
  font-size: var(--text-sm);
  font-weight: 500;
  white-space: nowrap;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.nav-item:hover {
  background: var(--color-bg);
  color: var(--color-text);
}

/* Exact-active only: with prefix matching "/" would be active on every page */
.nav-item.router-link-exact-active {
  background: var(--color-accent-soft);
  color: var(--color-accent);
  font-weight: 600;
}

.nav-icon {
  flex-shrink: 0;
}

.nav-label {
  overflow: hidden;
  text-overflow: ellipsis;
}

/* Icon-only rail: hide text, center icons */
.sidebar.is-icon-only .brand-text,
.sidebar.is-icon-only .nav-label {
  display: none;
}

.sidebar.is-icon-only .sidebar-brand {
  justify-content: center;
}

.sidebar.is-icon-only .nav-item {
  justify-content: center;
  padding: 0;
}

.shell-main {
  min-width: 0; /* stops wide tables from blowing out the grid */
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  /* above FilterBar (20) so profile/language dropdowns overlay it */
  z-index: 30;
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 0 var(--space-5);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}

.topbar-spacer {
  flex: 1;
}

.icon-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: var(--control-height);
  height: var(--control-height);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text-muted);
  cursor: pointer;
  transition: background-color 0.15s ease, color 0.15s ease;
}

.icon-btn:hover {
  background: var(--color-bg);
  color: var(--color-text);
}

.main-content {
  flex: 1;
  width: 100%;
  max-width: var(--content-max);
  margin: 0 auto;
  padding: var(--space-5);
}

@media (max-width: 767px) {
  .topbar {
    padding: 0 var(--space-4);
  }

  .main-content {
    padding: var(--space-4);
  }

  /* keep the top bar from overflowing on phones */
  .topbar .profile-name,
  .topbar .language-label {
    display: none;
  }
}

/* ===== Shared patterns ===== */
.page-header {
  margin-bottom: var(--space-5);
}

.page-header h2 {
  font-size: var(--text-xl);
  font-weight: 600;
  color: var(--color-text);
  margin-bottom: var(--space-1);
  letter-spacing: -0.025em;
}

.page-header p {
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--space-5);
  margin-bottom: var(--space-5);
}

.stat-card {
  background: var(--color-surface);
  padding: var(--space-5);
  border-radius: var(--radius-lg);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-sm);
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.stat-card:hover {
  border-color: var(--color-border-strong);
  box-shadow: var(--shadow-md);
}

.stat-label {
  color: var(--color-text-muted);
  font-size: var(--text-xs);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  margin-bottom: var(--space-2);
}

.stat-value {
  font-size: var(--text-xl);
  font-weight: 600;
  color: var(--color-text);
  letter-spacing: -0.025em;
  font-variant-numeric: tabular-nums;
}

.stat-card.warning .stat-value {
  color: var(--color-warning);
}

.stat-card.success .stat-value {
  color: var(--color-success);
}

.stat-card.danger .stat-value {
  color: var(--color-danger);
}

.stat-card.info .stat-value {
  color: var(--color-accent);
}

.card {
  background: var(--color-surface);
  border-radius: var(--radius-lg);
  padding: var(--space-5);
  border: 1px solid var(--color-border);
  box-shadow: var(--shadow-sm);
  margin-bottom: var(--space-5);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: var(--space-4);
  margin-bottom: var(--space-4);
  padding-bottom: var(--space-4);
  border-bottom: 1px solid var(--color-border);
}

.card-title {
  font-size: var(--text-md);
  font-weight: 600;
  color: var(--color-text);
  letter-spacing: -0.025em;
}

/* Tables scroll inside their container, never the page */
.table-container {
  overflow-x: auto;
}

table {
  width: 100%;
  border-collapse: collapse;
}

thead {
  background: var(--color-bg);
  border-top: 1px solid var(--color-border);
  border-bottom: 1px solid var(--color-border);
}

th {
  text-align: left;
  padding: var(--space-3) var(--space-4);
  font-weight: 600;
  color: var(--color-text-muted);
  font-size: var(--text-xs);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

td {
  padding: var(--space-3) var(--space-4);
  border-top: 1px solid var(--color-border);
  color: var(--color-text);
  font-size: var(--text-sm);
  font-variant-numeric: tabular-nums;
}

tbody tr {
  transition: background-color 0.15s ease;
}

tbody tr:hover {
  background: var(--color-bg);
}

.badge {
  display: inline-block;
  padding: var(--space-1) var(--space-3);
  border-radius: 999px;
  font-size: var(--text-xs);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.025em;
}

.badge.success {
  background: #d1fae5;
  color: #065f46;
}

.badge.warning {
  background: #fed7aa;
  color: #92400e;
}

.badge.danger {
  background: #fecaca;
  color: #991b1b;
}

.badge.info {
  background: #dbeafe;
  color: #1e40af;
}

.badge.increasing {
  background: #d1fae5;
  color: #065f46;
}

.badge.decreasing {
  background: #fecaca;
  color: #991b1b;
}

.badge.stable {
  background: #e0e7ff;
  color: #3730a3;
}

.badge.high {
  background: #fecaca;
  color: #991b1b;
}

.badge.medium {
  background: #fed7aa;
  color: #92400e;
}

.badge.low {
  background: #dbeafe;
  color: #1e40af;
}

/* Shared button primitives (opt-in classes; views keep their own button classes) */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-2);
  height: var(--control-height);
  padding: 0 var(--space-4);
  border: 1px solid var(--color-border-strong);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  color: var(--color-text);
  font-family: inherit;
  font-size: var(--text-sm);
  font-weight: 500;
  cursor: pointer;
  transition: background-color 0.15s ease, border-color 0.15s ease;
}

.btn:hover:not(:disabled) {
  background: var(--color-bg);
}

.btn-primary {
  background: var(--color-accent);
  border-color: var(--color-accent);
  color: #ffffff;
}

.btn-primary:hover:not(:disabled) {
  background: var(--color-accent-hover);
}

.btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.loading {
  text-align: center;
  padding: var(--space-7);
  color: var(--color-text-muted);
  font-size: var(--text-sm);
}

.error {
  background: #fef2f2;
  border: 1px solid #fecaca;
  color: #991b1b;
  padding: var(--space-4);
  border-radius: var(--radius-md);
  margin: var(--space-4) 0;
  font-size: var(--text-sm);
}
</style>
