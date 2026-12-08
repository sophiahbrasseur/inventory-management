<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">{{ t('restocking.budget') }}</h3>
        <div class="budget-value">{{ formatMoney(budget) }}</div>
      </div>
      <input
        v-model.number="budget"
        type="range"
        class="budget-slider"
        :min="BUDGET_MIN"
        :max="BUDGET_MAX"
        :step="BUDGET_STEP"
        :aria-label="t('restocking.budget')"
      />
      <div class="slider-scale">
        <span>{{ formatMoney(BUDGET_MIN) }}</span>
        <span>{{ formatMoney(BUDGET_MAX) }}</span>
      </div>
    </div>

    <div v-if="orderMessage" class="success-banner">{{ orderMessage }}</div>
    <div v-if="orderError" class="error">{{ orderError }}</div>

    <div class="stats-grid">
      <div class="stat-card info">
        <div class="stat-label">{{ t('restocking.totalCost') }}</div>
        <div class="stat-value">{{ recommendation ? formatMoney(recommendation.total_cost) : '-' }}</div>
      </div>
      <div class="stat-card success">
        <div class="stat-label">{{ t('restocking.remainingBudget') }}</div>
        <div class="stat-value">{{ recommendation ? formatMoney(recommendation.remaining_budget) : '-' }}</div>
      </div>
      <div class="stat-card">
        <div class="stat-label">{{ t('restocking.itemCount') }}</div>
        <div class="stat-value">{{ items.length }}</div>
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">{{ t('restocking.recommendedItems') }}</h3>
        <button class="place-order-btn" :disabled="!canSubmit" @click="placeOrder">
          {{ submitting ? t('restocking.submitting') : t('restocking.placeOrder') }}
        </button>
      </div>

      <div v-if="error" class="error">{{ error }}</div>
      <div v-else-if="loading && !recommendation" class="loading">{{ t('common.loading') }}</div>
      <div v-else-if="items.length === 0 && !loading" class="empty">{{ t('restocking.noItems') }}</div>
      <div v-else class="table-container" :class="{ stale: loading }">
        <table>
          <thead>
            <tr>
              <th>{{ t('restocking.table.sku') }}</th>
              <th>{{ t('restocking.table.name') }}</th>
              <th>{{ t('restocking.table.trend') }}</th>
              <th class="num">{{ t('restocking.table.shortfall') }}</th>
              <th class="num">{{ t('restocking.table.quantity') }}</th>
              <th class="num">{{ t('restocking.table.unitCost') }}</th>
              <th class="num">{{ t('restocking.table.lineTotal') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in items" :key="item.sku">
              <td><strong>{{ item.sku }}</strong></td>
              <td>{{ translateProductName(item.name) }}</td>
              <td>
                <span :class="['badge', item.trend]">{{ trendLabel(item.trend) }}</span>
              </td>
              <td class="num">{{ item.shortfall.toLocaleString() }}</td>
              <td class="num">
                <strong>{{ item.quantity.toLocaleString() }}</strong>
                <!-- Last item in the greedy fill may only be partly funded -->
                <span v-if="item.quantity < item.shortfall" class="badge warning partial">
                  {{ t('restocking.partial') }}
                </span>
              </td>
              <td class="num">{{ formatMoney(item.unit_cost, 2) }}</td>
              <td class="num"><strong>{{ formatMoney(item.total_cost, 2) }}</strong></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_MIN = 0
const BUDGET_MAX = 500000
const BUDGET_STEP = 5000
const DEBOUNCE_MS = 300
const KNOWN_TRENDS = ['increasing', 'stable', 'decreasing']

const { t, currentCurrency, translateProductName } = useI18n()

const budget = ref(100000)
const recommendation = ref(null)
const loading = ref(false)
const error = ref(null)
const submitting = ref(false)
const orderMessage = ref(null)
const orderError = ref(null)

let debounceTimer = null
// Incremented per request; only the newest request may write results,
// so a slow older response can't overwrite a newer one.
let requestSeq = 0

const items = computed(() => recommendation.value?.items ?? [])

// Block ordering while a refresh is pending/in flight so the posted items
// always match the budget they were computed for.
const canSubmit = computed(() => items.value.length > 0 && !submitting.value && !loading.value)

// Budget values are USD; formatCurrency handles JPY conversion for display
const formatMoney = (amount, decimals = 0) => formatCurrencyWithDecimals(Number(amount) || 0, currentCurrency.value, decimals)

const trendLabel = (trend) => (KNOWN_TRENDS.includes(trend) ? t(`trends.${trend}`) : trend)

const loadRecommendations = async () => {
  const seq = ++requestSeq
  loading.value = true
  error.value = null
  try {
    const result = await api.getRestockRecommendations(budget.value)
    if (seq !== requestSeq) return
    recommendation.value = result
  } catch (err) {
    if (seq !== requestSeq) return
    recommendation.value = null
    error.value = t('restocking.loadFailed')
    console.error('Failed to load recommendations:', err)
  } finally {
    // Only the latest request controls the loading flag
    if (seq === requestSeq) loading.value = false
  }
}

watch(budget, () => {
  // Mark as loading immediately so Place Order is disabled during the debounce window
  loading.value = true
  orderMessage.value = null
  orderError.value = null
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(loadRecommendations, DEBOUNCE_MS)
})

const placeOrder = async () => {
  // Guard against double-clicks before the disabled state re-renders
  if (!canSubmit.value) return
  submitting.value = true
  orderMessage.value = null
  orderError.value = null
  try {
    // Use the budget the recommendation was computed for, not the live slider value
    const order = await api.createRestockOrder(
      recommendation.value.budget,
      items.value.map(({ sku, quantity }) => ({ sku, quantity }))
    )
    orderMessage.value = t('restocking.orderPlaced', {
      orderNumber: order.order_number,
      days: order.lead_time_days
    })
    await loadRecommendations()
  } catch (err) {
    orderError.value = err.response?.data?.detail
      ? `${t('restocking.orderFailed')}: ${formatDetail(err.response.data.detail)}`
      : t('restocking.orderFailed')
    console.error('Failed to place order:', err)
  } finally {
    submitting.value = false
  }
}

// FastAPI validation errors may be an array of objects rather than a string
const formatDetail = (detail) => {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return detail.map(d => d.msg || JSON.stringify(d)).join('; ')
  return JSON.stringify(detail)
}

onMounted(loadRecommendations)

onBeforeUnmount(() => {
  clearTimeout(debounceTimer)
  // Invalidate any in-flight request
  requestSeq++
})
</script>

<style scoped>
.budget-value {
  font-size: 2.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
}

.slider-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.813rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.place-order-btn {
  padding: 0.625rem 1.25rem;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 6px;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
  transition: background-color 0.2s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.num {
  text-align: right;
}

.partial {
  margin-left: 0.5rem;
}

.empty {
  text-align: center;
  padding: 2rem;
  color: #64748b;
  font-size: 0.938rem;
}

.stale {
  opacity: 0.6;
}

.success-banner {
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  color: #065f46;
  padding: 1rem;
  border-radius: 8px;
  margin-bottom: 1.25rem;
  font-size: 0.938rem;
}
</style>
