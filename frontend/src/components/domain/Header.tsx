import React, { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { Menu, Shield, ShoppingCart, Store, User, X } from 'lucide-react';
import { useI18n } from '../../i18n';
import { useCart } from '../../lib/cart';
import { useAuth } from '../../lib/auth';
import { LanguageSwitcher } from './LanguageSwitcher';

export const Header: React.FC = () => {
  const { t } = useI18n();
  const { itemsCount, openCart } = useCart();
  const { user, isAuthenticated, isStaff, openAuthModal } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { to: '/', label: t.nav.home, end: true },
    { to: '/catalog', label: t.nav.catalog },
    { to: '/promos', label: t.nav.promos },
  ];

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    [
      'inline-flex min-h-[44px] items-center rounded-xl px-3.5 text-sm font-semibold transition-colors',
      isActive
        ? 'bg-brand-green-soft text-brand-green-hover'
        : 'text-brand-body hover:bg-slate-100 hover:text-brand-ink',
    ].join(' ');

  return (
    <header className="sticky top-0 z-40 border-b border-brand-border bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-3 px-4 sm:px-6 lg:px-8">
        {/* Brand */}
        <Link
          to="/"
          className="flex min-h-[44px] items-center gap-2.5 shrink-0 focus:outline-none"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-green text-white shadow-sm">
            <Store className="h-5 w-5" />
          </span>
          <span className="hidden flex-col leading-none sm:flex">
            <span className="font-display text-base font-extrabold text-brand-ink">
              {t.brand.name}
            </span>
            <span className="mt-0.5 text-[11px] font-medium text-brand-body">
              {t.brand.tagline}
            </span>
          </span>
          <span className="font-display text-base font-extrabold text-brand-ink sm:hidden">
            Yelkadosh
          </span>
        </Link>

        {/* Desktop nav */}
        <nav className="hidden items-center gap-1 md:flex" aria-label={t.nav.mainMenu}>
          {navItems.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.end} className={linkClass}>
              {item.label}
            </NavLink>
          ))}
          {isStaff && (
            <>
              <NavLink to="/pos" className={linkClass}>
                {t.pos.title}
              </NavLink>
              <NavLink to="/admin" className={linkClass}>
                <Shield className="mr-1.5 h-4 w-4 text-brand-amber" />
                {t.nav.admin}
              </NavLink>
            </>
          )}
        </nav>

        {/* Right actions */}
        <div className="flex items-center gap-2">
          <div className="hidden sm:block">
            <LanguageSwitcher />
          </div>

          {isAuthenticated ? (
            <Link
              to="/profile"
              className="touch-target inline-flex items-center gap-2 rounded-xl border border-brand-border bg-white px-3 text-sm font-semibold text-brand-ink transition-colors hover:bg-brand-surface"
            >
              <User className="h-4 w-4 text-brand-green" />
              <span className="hidden max-w-[110px] truncate lg:inline">
                {user?.full_name || t.nav.profile}
              </span>
            </Link>
          ) : (
            <button
              type="button"
              onClick={openAuthModal}
              className="touch-target hidden items-center gap-1.5 rounded-xl border border-brand-border bg-white px-3.5 text-sm font-semibold text-brand-ink transition-colors hover:bg-brand-surface sm:inline-flex"
            >
              <User className="h-4 w-4 text-brand-green" />
              <span>{t.nav.login}</span>
            </button>
          )}

          <button
            type="button"
            onClick={openCart}
            aria-label={t.nav.cart}
            className="relative inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-brand-ink px-3.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-slate-800"
          >
            <ShoppingCart className="h-4 w-4" />
            <span className="hidden sm:inline">{t.nav.cart}</span>
            {itemsCount > 0 && (
              <span className="inline-flex min-w-[22px] items-center justify-center rounded-full bg-brand-amber px-1.5 py-0.5 text-[11px] font-extrabold text-brand-ink tabular-nums">
                {itemsCount}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label={t.nav.openMenu}
            className="touch-target inline-flex items-center justify-center rounded-xl border border-brand-border text-brand-ink hover:bg-slate-100 md:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile menu */}
      {mobileOpen && (
        <div className="border-t border-brand-border bg-white px-4 pb-4 pt-3 md:hidden">
          <div className="flex flex-col gap-1">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={linkClass}
              >
                {item.label}
              </NavLink>
            ))}
            <NavLink to="/profile" onClick={() => setMobileOpen(false)} className={linkClass}>
              {t.nav.profile}
            </NavLink>
            {isStaff && (
              <NavLink to="/admin" onClick={() => setMobileOpen(false)} className={linkClass}>
                {t.nav.admin}
              </NavLink>
            )}
            <NavLink to="/design-system" onClick={() => setMobileOpen(false)} className={linkClass}>
              {t.nav.designSystem}
            </NavLink>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-brand-border pt-3">
            <LanguageSwitcher />
            {!isAuthenticated && (
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false);
                  openAuthModal();
                }}
                className="min-h-[44px] rounded-xl bg-brand-green px-4 text-sm font-semibold text-white"
              >
                {t.nav.login}
              </button>
            )}
          </div>
        </div>
      )}
    </header>
  );
};
