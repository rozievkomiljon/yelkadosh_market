import React from 'react';
import { Link } from 'react-router-dom';
import { Clock, Instagram, MapPin, Phone, Send, Store } from 'lucide-react';
import { useI18n } from '../../i18n';

export const Footer: React.FC = () => {
  const { t } = useI18n();
  const address = import.meta.env.VITE_STORE_ADDRESS || t.brand.address;
  const hours = import.meta.env.VITE_STORE_HOURS || t.brand.hours;
  const phone = import.meta.env.VITE_STORE_PHONE || '+998 90 000 00 00';
  const instagram = import.meta.env.VITE_STORE_INSTAGRAM || t.brand.instagram;
  const botUsername = import.meta.env.VITE_BOT_USERNAME || 'yelkadosh_market_bot';

  return (
    <footer className="mt-16 border-t border-brand-border bg-white">
      <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-3">
          <div>
            <div className="flex items-center gap-2.5">
              <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-green text-white">
                <Store className="h-5 w-5" />
              </span>
              <div>
                <p className="font-display text-base font-extrabold text-brand-ink">
                  {t.brand.name}
                </p>
                <p className="text-xs text-brand-body">{instagram}</p>
              </div>
            </div>
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-brand-body">
              {t.footer.about}
            </p>
          </div>

          <div>
            <h3 className="font-display text-sm font-bold text-brand-ink">{t.footer.navTitle}</h3>
            <ul className="mt-3 space-y-2 text-sm text-brand-body">
              <li>
                <Link to="/catalog" className="hover:text-brand-green-hover transition-colors">
                  {t.nav.catalog}
                </Link>
              </li>
              <li>
                <Link to="/promos" className="hover:text-brand-green-hover transition-colors">
                  {t.nav.promos}
                </Link>
              </li>
              <li>
                <Link to="/profile" className="hover:text-brand-green-hover transition-colors">
                  {t.nav.profile}
                </Link>
              </li>
              <li>
                <Link to="/design-system" className="hover:text-brand-green-hover transition-colors">
                  {t.nav.designSystem}
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="font-display text-sm font-bold text-brand-ink">
              {t.footer.contactTitle}
            </h3>
            <ul className="mt-3 space-y-2.5 text-sm text-brand-body">
              <li className="flex items-center gap-2">
                <MapPin className="h-4 w-4 shrink-0 text-brand-green" />
                <span>{address}</span>
              </li>
              <li className="flex items-center gap-2">
                <Clock className="h-4 w-4 shrink-0 text-brand-green" />
                <span className="tabular-nums">{hours}</span>
              </li>
              <li className="flex items-center gap-2">
                <Phone className="h-4 w-4 shrink-0 text-brand-green" />
                <span className="tabular-nums">{phone}</span>
              </li>
              <li className="flex items-center gap-2">
                <Instagram className="h-4 w-4 shrink-0 text-brand-amber" />
                <a
                  href={`https://instagram.com/${instagram.replace(/^@/, '')}`}
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-brand-ink transition-colors"
                >
                  {instagram}
                </a>
              </li>
              <li className="flex items-center gap-2">
                <Send className="h-4 w-4 shrink-0 text-sky-600" />
                <a
                  href={`https://t.me/${botUsername.replace(/^@/, '')}`}
                  target="_blank"
                  rel="noreferrer"
                  className="hover:text-brand-ink transition-colors"
                >
                  @{botUsername.replace(/^@/, '')}
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-8 border-t border-brand-border pt-6 text-center text-xs text-slate-500">
          © {new Date().getFullYear()} {t.brand.name}. {t.footer.rights}
        </div>
      </div>
    </footer>
  );
};
