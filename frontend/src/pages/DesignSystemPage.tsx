import React, { useState } from 'react';
import { Bell, ShoppingCart, Zap } from 'lucide-react';
import type { OrderStatus, Product } from '../types';
import { useI18n } from '../i18n';
import { useToast } from '../lib/toast';
import { Badge, Button, Drawer, Modal, QrCard, StatusStepper } from '../components/ui';
import { ProductCard, QtyStepper } from '../components/domain';

const SAMPLE_PRODUCT: Product = {
  id: 9001,
  slug: 'qizil-olma-demo',
  name_uz: 'Qizil olma (Farg‘ona bog‘lari)',
  name_ru: 'Красные яблоки (Фергана)',
  category_slug: 'meva-sabzavot',
  category_name_uz: 'Meva va sabzavot',
  category_name_ru: 'Фрукты и овощи',
  price: 18000,
  final_price: 14000,
  original_price: 18000,
  discount_percent: 22,
  unit_label: '1 kg',
  stock: 4,
  is_flash_sale: true,
};

const COLOR_TOKENS = [
  { name: 'Primary Green', hex: '#16A34A', className: 'bg-brand-green' },
  { name: 'Green Hover', hex: '#15803D', className: 'bg-brand-green-hover' },
  { name: 'Green Soft', hex: '#F0FDF4', className: 'bg-brand-green-soft border border-emerald-200' },
  { name: 'Promo Amber', hex: '#F59E0B', className: 'bg-brand-amber' },
  { name: 'Amber Soft', hex: '#FFFBEB', className: 'bg-brand-amber-soft border border-amber-200' },
  { name: 'Dark Slate Ink', hex: '#0F172A', className: 'bg-brand-ink' },
  { name: 'Surface', hex: '#F8FAFC', className: 'bg-brand-surface border border-brand-border' },
  { name: 'Border', hex: '#E2E8F0', className: 'bg-brand-border' },
];

export const DesignSystemPage: React.FC = () => {
  const { t } = useI18n();
  const { showToast } = useToast();
  const [stepperQty, setStepperQty] = useState(2);
  const [orderStatus, setOrderStatus] = useState<OrderStatus>('ready');
  const [modalOpen, setModalOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  return (
    <div className="mx-auto max-w-7xl space-y-10 px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <h1 className="font-display text-3xl font-extrabold text-brand-ink">
          {t.designSystem.title}
        </h1>
        <p className="mt-1 text-sm text-brand-body">{t.designSystem.subtitle}</p>
      </div>

      {/* Color tokens */}
      <section className="rounded-2xl border border-brand-border bg-white p-6 shadow-card">
        <h2 className="mb-4 font-display text-lg font-bold text-brand-ink">Color Tokens</h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {COLOR_TOKENS.map((token) => (
            <div key={token.name} className="space-y-2">
              <div className={`h-16 w-full rounded-xl ${token.className}`} />
              <div>
                <p className="text-sm font-semibold text-brand-ink">{token.name}</p>
                <p className="font-mono text-xs text-slate-500">{token.hex}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Typography */}
      <section className="rounded-2xl border border-brand-border bg-white p-6 shadow-card space-y-4">
        <h2 className="font-display text-lg font-bold text-brand-ink">Typography Scale</h2>
        <p className="font-display text-4xl font-extrabold text-brand-ink">
          Plus Jakarta Sans — Display Heading
        </p>
        <p className="text-base text-brand-body">
          Inter Body Copy — Ishonchli va tezkor supermarket oldindan band qilish tizimi.
        </p>
        <p className="font-display text-2xl font-extrabold text-brand-green tabular-nums">
          Tabular Numerals: 14 000 so&apos;m · 48 000 so&apos;m · 1 250 000 so&apos;m
        </p>
      </section>

      {/* Badges & Buttons */}
      <section className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-2xl border border-brand-border bg-white p-6 shadow-card space-y-4">
          <h2 className="font-display text-lg font-bold text-brand-ink">Semantic Badges</h2>
          <div className="flex flex-wrap gap-2">
            <Badge variant="success">Mavjud</Badge>
            <Badge variant="warning">Kam qoldi</Badge>
            <Badge variant="danger">Tugagan</Badge>
            <Badge variant="dark" icon={<Zap className="h-3 w-3 text-brand-amber" />}>
              Tezkor sotuv
            </Badge>
            <Badge variant="discount">-25%</Badge>
            <Badge variant="info">Qabul qilindi</Badge>
          </div>
        </div>

        <div className="rounded-2xl border border-brand-border bg-white p-6 shadow-card space-y-4">
          <h2 className="font-display text-lg font-bold text-brand-ink">Buttons & Stepper</h2>
          <div className="flex flex-wrap gap-2.5">
            <Button leftIcon={<ShoppingCart className="h-4 w-4" />}>Primary</Button>
            <Button variant="amber">Amber CTA</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="dark">Dark Slate</Button>
            <Button variant="danger">Danger</Button>
          </div>
          <div className="pt-2">
            <QtyStepper value={stepperQty} max={10} onChange={setStepperQty} />
          </div>
        </div>
      </section>

      {/* StatusStepper */}
      <section className="rounded-2xl border border-brand-border bg-white p-6 shadow-card space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-lg font-bold text-brand-ink">StatusStepper</h2>
          <div className="flex flex-wrap gap-1.5">
            {(['received', 'preparing', 'ready', 'completed', 'cancelled'] as const).map((s) => (
              <Button
                key={s}
                size="sm"
                variant={orderStatus === s ? 'dark' : 'outline'}
                onClick={() => setOrderStatus(s)}
              >
                {s}
              </Button>
            ))}
          </div>
        </div>
        <StatusStepper status={orderStatus} cancelReason="Mijoz talabi bilan bekor qilindi" />
      </section>

      {/* ProductCard & QrCard */}
      <section className="grid grid-cols-1 gap-6 md:grid-cols-12">
        <div className="md:col-span-4">
          <ProductCard product={SAMPLE_PRODUCT} />
        </div>
        <div className="md:col-span-4">
          <QrCard
            value="YM-ORDER:YM-104"
            code="#YM-104"
            title="Olib ketish QR kodi"
            subtitle="Kassada xodimga ko‘rsating"
          />
        </div>
        <div className="rounded-2xl border border-brand-border bg-white p-6 shadow-card md:col-span-4 flex flex-col justify-center gap-3">
          <h2 className="font-display text-lg font-bold text-brand-ink">Overlays & Toasts</h2>
          <Button onClick={() => setModalOpen(true)}>Modal ochish</Button>
          <Button variant="outline" onClick={() => setDrawerOpen(true)}>
            Drawer ochish
          </Button>
          <Button
            variant="secondary"
            leftIcon={<Bell className="h-4 w-4" />}
            onClick={() => showToast('Yelkadosh Market toast namuna!', 'success')}
          >
            Toast ko‘rsatish
          </Button>
        </div>
      </section>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title="Modal namunasi"
        footer={
          <div className="flex justify-end">
            <Button onClick={() => setModalOpen(false)}>Yopish</Button>
          </div>
        }
      >
        <p className="text-sm text-brand-body">
          Bu Yelkadosh Market dizayn tizimidagi qayta foydalaniladigan Modal komponenti.
        </p>
      </Modal>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title="Drawer namunasi"
        subtitle="Slide-over panel"
      >
        <p className="text-sm text-brand-body">
          Mobil va desktop qurilmalar uchun moslashuvchan yon panel.
        </p>
      </Drawer>
    </div>
  );
};
