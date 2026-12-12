import { useEffect, useMemo, useState } from 'react'
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  CalendarDays,
  CreditCard,
  LayoutDashboard,
  Package,
  ReceiptText,
  Settings,
  ShoppingBag,
  Users,
  Wallet,
  Building2,
  RefreshCw,
  X,
  ChevronRight,
} from 'lucide-react'
import {
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import './App.css'

type Page =
  | 'dashboard'
  | 'sales'
  | 'categories'
  | 'payments'
  | 'checks'
  | 'organizations'
  | 'settings'

type DailySale = {
  report_date: string
  org_id?: number
  revenue: number
  checks_count: number
  average_check: number
  unique_customers: number
}

type CategorySale = {
  report_date: string
  org_id?: number
  item_type: number
  items_count: number
  revenue: number
}

type PaymentSale = {
  report_date: string
  org_id?: number
  payment_type: string
  revenue: number
}

type Organization = {
  org_id: number
  org_name: string
  legal_form: string
}

type Check = {
  check_id: number
  created_at: string
  check_sum: number
  user_id: number
  org_id: number
  org_name?: string
  invoice_id: number
  payment_type: string
}

type CheckItem = {
  item_id: number
  item_name: string
  item_price: number
  item_type: number
  item_quantity: number
  item_sum: number
}

type CheckDetails = Check & {
  items: CheckItem[]
}

const categoryNames: Record<number, string> = {
  1: 'Продукты',
  2: 'Хозтовары',
  3: 'Прочее',
}

const categoryColors: Record<number, string> = {
  1: '#6366f1',
  2: '#14b8a6',
  3: '#f59e0b',
}

const paymentNames: Record<string, string> = {
  CARD: 'Карта',
  CASH: 'Наличные',
}

const paymentColors: Record<string, string> = {
  CARD: '#6366f1',
  CASH: '#14b8a6',
}

const money = (value: number) =>
  new Intl.NumberFormat('ru-RU', {
    style: 'currency',
    currency: 'RUB',
    maximumFractionDigits: 2,
  }).format(Number(value) || 0)

const numberFormat = (value: number) =>
  new Intl.NumberFormat('ru-RU', {
    maximumFractionDigits: 3,
  }).format(Number(value) || 0)

const formatShortDate = (date: string) => {
  const [, month, day] = date.split('-')
  return `${day}.${month}`
}

const formatFullDate = (date: string) => {
  const [year, month, day] = date.split('-')
  return `${day}.${month}.${year}`
}

const formatDateTime = (date: string) =>
  new Date(date).toLocaleString('ru-RU')

const pageTitles: Record<Page, string> = {
  dashboard: 'Главная панель',
  sales: 'Продажи',
  categories: 'Категории товаров',
  payments: 'Способы оплаты',
  checks: 'Чеки',
  organizations: 'Организации',
  settings: 'Настройки',
}

function App() {
  const [page, setPage] = useState<Page>('dashboard')
  const [sales, setSales] = useState<DailySale[]>([])
  const [categories, setCategories] = useState<CategorySale[]>([])
  const [payments, setPayments] = useState<PaymentSale[]>([])
  const [organizations, setOrganizations] = useState<Organization[]>([])
  const [selectedOrg, setSelectedOrg] = useState('')
  const [checks, setChecks] = useState<Check[]>([])
  const [selectedCheck, setSelectedCheck] = useState<CheckDetails | null>(null)
  const [loading, setLoading] = useState(true)
  const [checksLoading, setChecksLoading] = useState(false)
  const [error, setError] = useState('')
  const [checksError, setChecksError] = useState('')

  const orgQuery = selectedOrg
    ? `?org_id=${encodeURIComponent(selectedOrg)}`
    : ''

  useEffect(() => {
    let cancelled = false

    async function loadOrganizations() {
      try {
        const response = await fetch('/api/organizations/')
        if (!response.ok) {
          throw new Error('Не удалось загрузить организации.')
        }
        const data = await response.json()
        if (!cancelled) setOrganizations(data)
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : 'Ошибка загрузки организаций.')
        }
      }
    }

    loadOrganizations()

    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false

    async function loadAnalytics() {
      try {
        setLoading(true)
        setError('')

        const [salesResponse, categoriesResponse, paymentsResponse] =
          await Promise.all([
            fetch(`/analytics/daily-sales${orgQuery}`),
            fetch(`/analytics/categories${orgQuery}`),
            fetch(`/analytics/payments${orgQuery}`),
          ])

        if (!salesResponse.ok || !categoriesResponse.ok || !paymentsResponse.ok) {
          throw new Error('Не удалось получить аналитические данные от сервера.')
        }

        const [salesData, categoriesData, paymentsData] = await Promise.all([
          salesResponse.json(),
          categoriesResponse.json(),
          paymentsResponse.json(),
        ])

        if (!cancelled) {
          setSales(salesData)
          setCategories(categoriesData)
          setPayments(paymentsData)
        }
      } catch (err) {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : 'Произошла ошибка при загрузке данных.',
          )
        }
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    loadAnalytics()

    return () => {
      cancelled = true
    }
  }, [orgQuery])

  useEffect(() => {
    if (page !== 'checks') return

    let cancelled = false

    async function loadChecks() {
      try {
        setChecksLoading(true)
        setChecksError('')

        const response = await fetch(`/api/checks/${orgQuery}`)
        if (!response.ok) {
          throw new Error('Не удалось загрузить список чеков.')
        }

        const result = await response.json()
        if (!cancelled) setChecks(result.data ?? [])
      } catch (err) {
        if (!cancelled) {
          setChecksError(
            err instanceof Error ? err.message : 'Ошибка загрузки чеков.',
          )
        }
      } finally {
        if (!cancelled) setChecksLoading(false)
      }
    }

    loadChecks()

    return () => {
      cancelled = true
    }
  }, [page, orgQuery])

  async function openCheck(checkId: number) {
    try {
      setChecksError('')
      const response = await fetch(`/api/checks/${checkId}`)

      if (!response.ok) {
        throw new Error('Не удалось получить подробности чека.')
      }

      const data = await response.json()
      setSelectedCheck(data)
    } catch (err) {
      setChecksError(
        err instanceof Error ? err.message : 'Ошибка получения чека.',
      )
    }
  }

  const analytics = useMemo(() => {
    const totalRevenue = sales.reduce(
      (sum, item) => sum + Number(item.revenue),
      0,
    )
    const totalChecks = sales.reduce(
      (sum, item) => sum + Number(item.checks_count),
      0,
    )
    const averageCheck = totalChecks > 0 ? totalRevenue / totalChecks : 0

    const sortedSales = [...sales].sort((a, b) =>
      a.report_date.localeCompare(b.report_date),
    )

    const latestDate =
      sortedSales.length > 0
        ? sortedSales[sortedSales.length - 1].report_date
        : ''

    const latestSale = sortedSales.find(
      (item) => item.report_date === latestDate,
    )

    const latestCategories = categories
      .filter((item) => item.report_date === latestDate)
      .map((item) => ({
        name: categoryNames[item.item_type] ?? `Тип ${item.item_type}`,
        value: Number(item.revenue),
        items: Number(item.items_count),
        color: categoryColors[item.item_type] ?? '#94a3b8',
      }))

    const latestPayments = payments
      .filter((item) => item.report_date === latestDate)
      .map((item) => ({
        name: paymentNames[item.payment_type] ?? item.payment_type,
        value: Number(item.revenue),
        color: paymentColors[item.payment_type] ?? '#94a3b8',
      }))

    const latestItemsCount = latestCategories.reduce(
      (sum, item) => sum + item.items,
      0,
    )

    const chartSales = sortedSales.map((item) => ({
      date: formatShortDate(item.report_date),
      revenue: Number(item.revenue),
      checks: Number(item.checks_count),
    }))

    return {
      totalRevenue,
      totalChecks,
      averageCheck,
      latestDate,
      latestSale,
      latestCategories,
      latestPayments,
      latestItemsCount,
      chartSales,
      sortedSales,
    }
  }, [sales, categories, payments])

  const periodLabel =
    analytics.sortedSales.length > 0
      ? `${formatShortDate(analytics.sortedSales[0].report_date)} — ${formatShortDate(
          analytics.sortedSales[analytics.sortedSales.length - 1].report_date,
        )}`
      : 'Нет данных'

  const latestDateLabel = analytics.latestDate
    ? formatFullDate(analytics.latestDate)
    : 'Нет данных'

  const selectedOrgName = selectedOrg
    ? organizations.find((org) => String(org.org_id) === selectedOrg)?.org_name ??
      'Выбранная организация'
    : 'Все организации'

  function renderHeader(subtitle: string) {
    return (
      <header className="topbar">
        <div>
          <div className="breadcrumb">Аналитика / {pageTitles[page]}</div>
          <h1>{pageTitles[page]}</h1>
          <p className="page-subtitle">{subtitle}</p>
        </div>

        <div className="header-controls">
          <label className="organization-filter">
            <Building2 size={17} />
            <select
              value={selectedOrg}
              onChange={(event) => setSelectedOrg(event.target.value)}
              aria-label="Фильтр по организации"
            >
              <option value="">Все организации</option>
              {organizations.map((org) => (
                <option key={org.org_id} value={org.org_id}>
                  {org.org_name}
                </option>
              ))}
            </select>
          </label>

          <div className="date-label">
            <CalendarDays size={18} />
            {periodLabel}
          </div>
        </div>
      </header>
    )
  }

  function renderDashboard() {
    return (
      <>
        {renderHeader('Обзор показателей работы кассовой системы')}

        {error && (
          <div className="panel error-panel" role="alert">
            <strong>Не удалось загрузить данные.</strong>
            <p>{error}</p>
            <p>Проверь, что FastAPI и Vite запущены.</p>
          </div>
        )}

        <section className="metrics-grid">
          <article className="metric-card">
            <div className="metric-top">
              <span>Общая выручка</span>
              <div className="metric-icon purple"><Wallet size={21} /></div>
            </div>
            <strong className="metric-value">
              {loading ? 'Загрузка...' : money(analytics.totalRevenue)}
            </strong>
            <div className="metric-note positive">
              <ArrowUpRight size={16} /> За весь период
            </div>
          </article>

          <article className="metric-card">
            <div className="metric-top">
              <span>Количество чеков</span>
              <div className="metric-icon blue"><ReceiptText size={21} /></div>
            </div>
            <strong className="metric-value">
              {loading ? '...' : numberFormat(analytics.totalChecks)}
            </strong>
            <div className="metric-note">За весь период</div>
          </article>

          <article className="metric-card">
            <div className="metric-top">
              <span>Средний чек</span>
              <div className="metric-icon green"><ShoppingBag size={21} /></div>
            </div>
            <strong className="metric-value">
              {loading ? 'Загрузка...' : money(analytics.averageCheck)}
            </strong>
            <div className="metric-note">Среднее за период</div>
          </article>

          <article className="metric-card">
            <div className="metric-top">
              <span>Покупатели за последний день</span>
              <div className="metric-icon orange"><Users size={21} /></div>
            </div>
            <strong className="metric-value">
              {loading
                ? '...'
                : numberFormat(analytics.latestSale?.unique_customers ?? 0)}
            </strong>
            <div className="metric-note">Уникальные покупатели</div>
          </article>
        </section>

        <section className="content-grid">
          <article className="panel sales-panel">
            <div className="panel-heading">
              <div>
                <h2>Динамика выручки</h2>
                <p>Выручка по дням, руб.</p>
              </div>
              <span className="panel-icon"><Activity size={19} /></span>
            </div>
            <div className="chart-area">
              {loading ? (
                <p>Загрузка графика...</p>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={analytics.chartSales}>
                    <CartesianGrid strokeDasharray="4 4" vertical={false} stroke="#edf0f5" />
                    <XAxis dataKey="date" axisLine={false} tickLine={false} />
                    <YAxis
                      axisLine={false}
                      tickLine={false}
                      width={75}
                      tickFormatter={(value: number) => `${Math.round(value / 1000)} тыс.`}
                    />
                    <Tooltip formatter={(value) => money(Number(value))} />
                    <Line
                      type="monotone"
                      dataKey="revenue"
                      name="Выручка"
                      stroke="#6366f1"
                      strokeWidth={3}
                      dot={{ r: 4 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </article>

          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Продажи по категориям</h2>
                <p>Распределение выручки за {latestDateLabel}</p>
              </div>
              <span className="panel-icon"><Package size={19} /></span>
            </div>
            <div className="chart-area donut-area">
              {loading ? (
                <p>Загрузка категорий...</p>
              ) : analytics.latestCategories.length === 0 ? (
                <p>Нет данных по категориям за последний день.</p>
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={analytics.latestCategories}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={62}
                      outerRadius={92}
                      paddingAngle={4}
                    >
                      {analytics.latestCategories.map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip formatter={(value) => money(Number(value))} />
                    <Legend verticalAlign="bottom" height={35} />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </article>
        </section>

        <section className="bottom-grid">
          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Способы оплаты</h2>
                <p>Распределение выручки за {latestDateLabel}</p>
              </div>
              <span className="panel-icon"><CreditCard size={19} /></span>
            </div>
            <div className="payment-list">
              {loading ? (
                <p>Загрузка способов оплаты...</p>
              ) : analytics.latestPayments.length === 0 ? (
                <p>Нет данных об оплате за последний день.</p>
              ) : (
                analytics.latestPayments.map((payment) => (
                  <div className="payment-row" key={payment.name}>
                    <div className="payment-name">
                      <span className="payment-dot" style={{ background: payment.color }} />
                      {payment.name}
                    </div>
                    <strong>{money(payment.value)}</strong>
                  </div>
                ))
              )}
            </div>
            <div className="payment-total">
              <span>Всего за день</span>
              <strong>
                {loading
                  ? 'Загрузка...'
                  : money(analytics.latestPayments.reduce((sum, item) => sum + item.value, 0))}
              </strong>
            </div>
          </article>

          <article className="panel">
            <div className="panel-heading">
              <div>
                <h2>Последние показатели</h2>
                <p>Сводка за {latestDateLabel}</p>
              </div>
              <span className="panel-icon"><BarChart3 size={19} /></span>
            </div>
            <div className="summary-list">
              <div><span>Выручка</span><strong>{loading ? '...' : money(analytics.latestSale?.revenue ?? 0)}</strong></div>
              <div><span>Количество чеков</span><strong>{loading ? '...' : numberFormat(analytics.latestSale?.checks_count ?? 0)}</strong></div>
              <div><span>Средний чек</span><strong>{loading ? '...' : money(analytics.latestSale?.average_check ?? 0)}</strong></div>
              <div><span>Количество товаров</span><strong>{loading ? '...' : `${numberFormat(analytics.latestItemsCount)} шт.`}</strong></div>
            </div>
            <div className="summary-foot">
              <ArrowDownRight size={16} />
              Данные загружены из аналитической витрины
            </div>
          </article>
        </section>
      </>
    )
  }

  function renderSales() {
    return (
      <>
        {renderHeader(`Анализ выручки и количества чеков. ${selectedOrgName}`)}
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2>Динамика продаж</h2>
              <p>Ежедневная выручка, руб.</p>
            </div>
            <span className="panel-icon"><Wallet size={19} /></span>
          </div>
          <div className="large-chart">
            {loading ? <p>Загрузка...</p> : (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={analytics.chartSales}>
                  <CartesianGrid strokeDasharray="4 4" vertical={false} />
                  <XAxis dataKey="date" />
                  <YAxis />
                  <Tooltip formatter={(value) => money(Number(value))} />
                  <Legend />
                  <Line type="monotone" dataKey="revenue" name="Выручка" stroke="#6366f1" strokeWidth={3} />
                </LineChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>
        <section className="panel table-panel">
          <h2>Ежедневные продажи</h2>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Дата</th><th>Выручка</th><th>Количество чеков</th><th>Средний чек</th><th>Покупатели</th></tr></thead>
              <tbody>
                {analytics.sortedSales.map((item) => (
                  <tr key={`${item.report_date}-${item.org_id ?? 'all'}`}>
                    <td>{formatFullDate(item.report_date)}</td>
                    <td>{money(item.revenue)}</td>
                    <td>{numberFormat(item.checks_count)}</td>
                    <td>{money(item.average_check)}</td>
                    <td>{numberFormat(item.unique_customers)}</td>
                  </tr>
                ))}
                {!loading && analytics.sortedSales.length === 0 && <tr><td colSpan={5}>Нет данных</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </>
    )
  }

  function renderCategories() {
    const sorted = [...categories].sort((a, b) =>
      b.report_date.localeCompare(a.report_date) || a.item_type - b.item_type,
    )

    return (
      <>
        {renderHeader(`Продажи товаров по категориям. ${selectedOrgName}`)}
        <section className="metrics-grid category-metrics">
          {Object.entries(categoryNames).map(([id, name]) => {
            const rows = categories.filter((item) => item.item_type === Number(id))
            const revenue = rows.reduce((sum, item) => sum + Number(item.revenue), 0)
            return (
              <article className="metric-card" key={id}>
                <div className="metric-top"><span>{name}</span><div className="metric-icon purple"><Package size={20} /></div></div>
                <strong className="metric-value">{loading ? '...' : money(revenue)}</strong>
                <div className="metric-note">Выручка за весь период</div>
              </article>
            )
          })}
        </section>
        <section className="panel table-panel">
          <h2>Статистика по категориям</h2>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Дата</th><th>Категория</th><th>Количество товаров</th><th>Выручка</th></tr></thead>
              <tbody>
                {sorted.map((item, index) => (
                  <tr key={`${item.report_date}-${item.org_id ?? ''}-${item.item_type}-${index}`}>
                    <td>{formatFullDate(item.report_date)}</td>
                    <td>{categoryNames[item.item_type] ?? `Тип ${item.item_type}`}</td>
                    <td>{numberFormat(item.items_count)}</td>
                    <td>{money(item.revenue)}</td>
                  </tr>
                ))}
                {!loading && sorted.length === 0 && <tr><td colSpan={4}>Нет данных</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </>
    )
  }

  function renderPayments() {
    const total = payments.reduce((sum, item) => sum + Number(item.revenue), 0)
    const byType = Object.keys(paymentNames).map((type) => ({
      type,
      name: paymentNames[type],
      revenue: payments
        .filter((item) => item.payment_type === type)
        .reduce((sum, item) => sum + Number(item.revenue), 0),
    }))

    return (
      <>
        {renderHeader(`Статистика выручки по способам оплаты. ${selectedOrgName}`)}
        <section className="metrics-grid">
          {byType.map((item) => (
            <article className="metric-card" key={item.type}>
              <div className="metric-top"><span>{item.name}</span><div className="metric-icon purple"><CreditCard size={20} /></div></div>
              <strong className="metric-value">{loading ? '...' : money(item.revenue)}</strong>
              <div className="metric-note">{total > 0 ? `${(item.revenue / total * 100).toFixed(1)}% от общей выручки` : 'Нет данных'}</div>
            </article>
          ))}
        </section>
        <section className="panel table-panel">
          <h2>История платежей</h2>
          <div className="table-scroll">
            <table>
              <thead><tr><th>Дата</th><th>Способ оплаты</th><th>Выручка</th></tr></thead>
              <tbody>
                {payments.map((item, index) => (
                  <tr key={`${item.report_date}-${item.org_id ?? ''}-${item.payment_type}-${index}`}>
                    <td>{formatFullDate(item.report_date)}</td>
                    <td>{paymentNames[item.payment_type] ?? item.payment_type}</td>
                    <td>{money(item.revenue)}</td>
                  </tr>
                ))}
                {!loading && payments.length === 0 && <tr><td colSpan={3}>Нет данных</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </>
    )
  }

  function renderChecks() {
    return (
      <>
        {renderHeader(`Список кассовых чеков. ${selectedOrgName}`)}

        {checksError && <div className="panel error-panel">{checksError}</div>}

        <section className="panel table-panel">
          <div className="panel-heading">
            <div>
              <h2>Список чеков</h2>
              <p>Последние 20 чеков из базы данных</p>
            </div>
            <button className="secondary-button" onClick={() => setPage('checks')}>
              <RefreshCw size={15} /> Обновить
            </button>
          </div>
          {checksLoading ? <p className="empty-state">Загрузка чеков...</p> : (
            <div className="table-scroll">
              <table>
                <thead>
                  <tr><th>Номер чека</th><th>Дата</th><th>Организация</th><th>Сумма</th><th>Оплата</th><th></th></tr>
                </thead>
                <tbody>
                  {checks.map((check) => (
                    <tr key={check.check_id}>
                      <td>#{check.check_id}</td>
                      <td>{formatDateTime(check.created_at)}</td>
                      <td>{check.org_name ?? `Организация №${check.org_id}`}</td>
                      <td>{money(check.check_sum)}</td>
                      <td>{paymentNames[check.payment_type] ?? check.payment_type}</td>
                      <td>
                        <button className="text-button" onClick={() => openCheck(check.check_id)}>
                          Подробнее <ChevronRight size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {checks.length === 0 && <tr><td colSpan={6}>Чеки не найдены</td></tr>}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {selectedCheck && (
          <div className="modal-backdrop" onClick={() => setSelectedCheck(null)}>
            <section className="check-modal" onClick={(event) => event.stopPropagation()}>
              <div className="modal-heading">
                <div>
                  <h2>Чек №{selectedCheck.check_id}</h2>
                  <p>{formatDateTime(selectedCheck.created_at)}</p>
                </div>
                <button className="icon-button" onClick={() => setSelectedCheck(null)} aria-label="Закрыть">
                  <X size={20} />
                </button>
              </div>
              <div className="check-info-grid">
                <div><span>Организация</span><strong>{selectedCheck.org_name ?? selectedCheck.org_id}</strong></div>
                <div><span>Пользователь</span><strong>{selectedCheck.user_id}</strong></div>
                <div><span>Накладная</span><strong>{selectedCheck.invoice_id}</strong></div>
                <div><span>Оплата</span><strong>{paymentNames[selectedCheck.payment_type] ?? selectedCheck.payment_type}</strong></div>
              </div>
              <h3>Товары в чеке</h3>
              <div className="table-scroll">
                <table>
                  <thead><tr><th>Товар</th><th>Цена</th><th>Количество</th><th>Сумма</th></tr></thead>
                  <tbody>
                    {selectedCheck.items?.map((item) => (
                      <tr key={item.item_id}>
                        <td>{item.item_name}</td>
                        <td>{money(item.item_price)}</td>
                        <td>{numberFormat(item.item_quantity)}</td>
                        <td>{money(item.item_sum)}</td>
                      </tr>
                    ))}
                    {!selectedCheck.items?.length && <tr><td colSpan={4}>В этом чеке нет товаров</td></tr>}
                  </tbody>
                </table>
              </div>
              <div className="check-total"><span>Итого по чеку</span><strong>{money(selectedCheck.check_sum)}</strong></div>
            </section>
          </div>
        )}
      </>
    )
  }

  function renderOrganizations() {
    return (
      <>
        {renderHeader('Список организаций и переход к аналитике каждой из них')}
        <section className="panel table-panel">
          <div className="panel-heading">
            <div><h2>Организации</h2><p>Данные из API организаций</p></div>
            <span className="panel-icon"><Building2 size={19} /></span>
          </div>
          <div className="table-scroll">
            <table>
              <thead><tr><th>ID</th><th>Название организации</th><th>Организационно-правовая форма</th><th></th></tr></thead>
              <tbody>
                {organizations.map((org) => (
                  <tr key={org.org_id}>
                    <td>{org.org_id}</td>
                    <td>{org.org_name}</td>
                    <td>{org.legal_form}</td>
                    <td>
                      <button
                        className="text-button"
                        onClick={() => {
                          setSelectedOrg(String(org.org_id))
                          setPage('dashboard')
                        }}
                      >
                        Открыть аналитику <ChevronRight size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
                {organizations.length === 0 && <tr><td colSpan={4}>Организации не найдены</td></tr>}
              </tbody>
            </table>
          </div>
        </section>
      </>
    )
  }

  function renderSettings() {
    return (
      <>
        {renderHeader('Информация о подключении и выбранных параметрах')}
        <section className="panel settings-panel">
          <h2>Настройки аналитики</h2>
          <div className="settings-row">
            <span>Выбранная организация</span>
            <strong>{selectedOrgName}</strong>
          </div>
          <div className="settings-row">
            <span>API аналитики</span>
            <strong> /analytics </strong>
          </div>
          <div className="settings-row">
            <span>API чеков</span>
            <strong>/api/checks/</strong>
          </div>
          <div className="settings-row">
            <span>API организаций</span>
            <strong>/api/organizations/</strong>
          </div>
          <p className="settings-note">Выбор организации выполняется в верхней части страницы.</p>
        </section>
      </>
    )
  }

  const navItems: { id: Page; label: string; icon: typeof LayoutDashboard }[] = [
    { id: 'dashboard', label: 'Главная панель', icon: LayoutDashboard },
    { id: 'sales', label: 'Продажи', icon: Wallet },
    { id: 'categories', label: 'Категории товаров', icon: Package },
    { id: 'payments', label: 'Способы оплаты', icon: CreditCard },
    { id: 'checks', label: 'Чеки', icon: ReceiptText },
    { id: 'organizations', label: 'Организации', icon: Building2 },
  ]

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon"><BarChart3 size={23} /></div>
          <div>
            <strong>KKT-Analytics</strong>
            <span>Система аналитики</span>
          </div>
        </div>

        <div className="nav-caption">МЕНЮ</div>
        <nav className="navigation">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <button
                key={item.id}
                type="button"
                className={`nav-item ${page === item.id ? 'active' : ''}`}
                onClick={() => {
                  setPage(item.id)
                  setSelectedCheck(null)
                }}
              >
                <Icon size={19} /> {item.label}
              </button>
            )
          })}
        </nav>

        <div className="sidebar-bottom">
          <button
            type="button"
            className={`nav-item ${page === 'settings' ? 'active' : ''}`}
            onClick={() => setPage('settings')}
          >
            <Settings size={19} /> Настройки
          </button>
          <div className="system-status">
            <span className="status-dot" />
            <div>
              <strong>{loading ? 'Загрузка данных' : error ? 'Ошибка соединения' : 'Система активна'}</strong>
              <span>{loading ? 'Получение аналитики' : error ? 'Не удалось получить данные' : 'Данные получены из API'}</span>
            </div>
          </div>
        </div>
      </aside>

      <main className="main-content">
        {page === 'dashboard' && renderDashboard()}
        {page === 'sales' && renderSales()}
        {page === 'categories' && renderCategories()}
        {page === 'payments' && renderPayments()}
        {page === 'checks' && renderChecks()}
        {page === 'organizations' && renderOrganizations()}
        {page === 'settings' && renderSettings()}

        <footer className="footer">
          <span>KKT-Analytics © 2026</span>
          <span>
            <span className="status-dot" />
            {loading ? 'Загрузка данных' : error ? 'Нет соединения с API' : 'Интерфейс работает'}
          </span>
        </footer>
      </main>
    </div>
  )
}

export default App

