import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      name: 'landing',
      component: () => import('@/views/LandingView.vue'),
      meta: { title: 'Find where your payments break before your customers do' },
    },
    {
      path: '/design-system',
      name: 'design-system',
      component: () => import('@/views/DesignSystemView.vue'),
      meta: { title: 'Design system' },
    },
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { title: 'Sign in', guestOnly: true },
    },
    {
      path: '/signup',
      name: 'signup',
      component: () => import('@/views/SignupView.vue'),
      meta: { title: 'Create account', guestOnly: true },
    },
    {
      path: '/share/:token',
      name: 'shared-report',
      component: () => import('@/views/SharedReportView.vue'),
      meta: { title: 'Shared report' },
    },
    {
      path: '/app',
      component: () => import('@/layouts/AppShell.vue'),
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/DashboardHomeView.vue'),
          meta: { title: 'Dashboard', requiresAuth: true },
        },
        {
          path: 'runs',
          name: 'runs',
          component: () => import('@/views/RunsListView.vue'),
          meta: { title: 'Runs', requiresAuth: true },
        },
        {
          path: 'runs/new',
          name: 'run-new',
          component: () => import('@/views/RunSetupView.vue'),
          meta: { title: 'Run chaos', requiresAuth: true },
        },
        {
          path: 'runs/compare',
          name: 'run-compare',
          component: () => import('@/views/RunCompareView.vue'),
          meta: { title: 'Compare runs', requiresAuth: true },
        },
        {
          path: 'runs/:id',
          name: 'run-detail',
          component: () => import('@/views/RunDetailView.vue'),
          meta: { title: 'Run report', requiresAuth: true },
        },
        {
          path: 'projects',
          name: 'projects',
          component: () => import('@/views/ProjectsView.vue'),
          meta: { title: 'Projects', requiresAuth: true },
        },
        {
          path: 'projects/new',
          name: 'project-new',
          component: () => import('@/views/NewProjectWizardView.vue'),
          meta: { title: 'New project', requiresAuth: true },
        },
        {
          path: 'demo-shop',
          name: 'demo-shop',
          component: () => import('@/views/DemoShopView.vue'),
          meta: { title: 'Demo shop', requiresAuth: true },
        },
        {
          path: 'billing',
          name: 'billing',
          component: () => import('@/views/BillingView.vue'),
          meta: { title: 'Billing', requiresAuth: true },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/views/NotFoundView.vue'),
      meta: { title: 'Page not found' },
    },
  ],
  scrollBehavior(to) {
    if (to.hash) {
      return { el: to.hash, behavior: 'auto' }
    }
    return { top: 0 }
  },
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  if (to.meta.requiresAuth || to.meta.guestOnly) {
    await auth.init()
  }
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'login', query: { next: to.fullPath } }
  }
  if (to.meta.guestOnly && auth.isAuthenticated) {
    return { name: 'dashboard' }
  }
  return true
})

router.afterEach((to) => {
  const title = typeof to.meta.title === 'string' ? to.meta.title : 'PayParakh'
  document.title = title.includes('PayParakh') ? title : `${title} — PayParakh`
})

export default router
