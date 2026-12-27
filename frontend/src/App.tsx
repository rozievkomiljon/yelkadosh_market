import React, { Suspense, lazy } from 'react';
import { BrowserRouter, Route, Routes, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { I18nProvider } from './i18n';
import { ToastProvider } from './lib/toast';
import { AuthProvider } from './lib/auth';
import { CartProvider } from './lib/cart';
import { ToastContainer } from './components/ui';
import { AuthModal, CartDrawer, Footer, Header } from './components/domain';
import { StickyMobileCartBar } from './components/domain/StickyMobileCartBar';
import { HomePage } from './pages/HomePage';
import { CatalogPage } from './pages/CatalogPage';
import { ProductDetailPage } from './pages/ProductDetailPage';
import { PromosPage } from './pages/PromosPage';
import { OrderTrackingPage } from './pages/OrderTrackingPage';
import { ProfilePage } from './pages/ProfilePage';

// Lazy-load heavy operator routes so storefront shoppers don't download charts/POS bundles.
const AdminPage = lazy(() =>
  import('./pages/AdminPage').then((m) => ({ default: m.AdminPage })),
);
const PosPage = lazy(() =>
  import('./pages/PosPage').then((m) => ({ default: m.PosPage })),
);
const DesignSystemPage = lazy(() =>
  import('./pages/DesignSystemPage').then((m) => ({ default: m.DesignSystemPage })),
);

const RouteFallback: React.FC = () => (
  <div className="flex min-h-[40vh] items-center justify-center text-sm font-medium text-brand-body">
    ...
  </div>
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

const AppShell: React.FC = () => {
  const location = useLocation();
  const isPos = location.pathname.startsWith('/pos');

  if (isPos) {
    return (
      <>
        <Suspense fallback={<RouteFallback />}>
          <Routes>
            <Route path="/pos" element={<PosPage />} />
          </Routes>
        </Suspense>
        <AuthModal />
        <ToastContainer />
      </>
    );
  }

  return (
    <div className="flex min-h-screen flex-col bg-brand-surface text-brand-ink">
      <Header />
      <main className="flex-1">
        <Suspense fallback={<RouteFallback />}>
          <Routes>
            <Route path="/" element={<HomePage />} />
            <Route path="/catalog" element={<CatalogPage />} />
            <Route path="/products/:slug" element={<ProductDetailPage />} />
            <Route path="/promos" element={<PromosPage />} />
            <Route path="/orders/:code" element={<OrderTrackingPage />} />
            <Route path="/profile" element={<ProfilePage />} />
            <Route path="/admin" element={<AdminPage />} />
            <Route path="/design-system" element={<DesignSystemPage />} />
            <Route path="*" element={<HomePage />} />
          </Routes>
        </Suspense>
      </main>
      <Footer />
      <StickyMobileCartBar />
      <CartDrawer />
      <AuthModal />
      <ToastContainer />
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <ToastProvider>
          <AuthProvider>
            <CartProvider>
              <BrowserRouter>
                <AppShell />
              </BrowserRouter>
            </CartProvider>
          </AuthProvider>
        </ToastProvider>
      </I18nProvider>
    </QueryClientProvider>
  );
};

export default App;
