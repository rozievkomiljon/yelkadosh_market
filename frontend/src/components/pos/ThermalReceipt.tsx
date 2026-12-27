import React from 'react';
import type { PosSale } from '../../types';
import { useI18n } from '../../i18n';
import { formatDateTimeUz, formatSom } from '../../lib/format';

interface ThermalReceiptProps {
  sale: PosSale;
  widthMm: 58 | 80;
}

export const ThermalReceipt: React.FC<ThermalReceiptProps> = ({ sale, widthMm }) => {
  const { locale, t, pick } = useI18n();
  const maxWidthClass = widthMm === 58 ? 'w-[58mm]' : 'w-[80mm]';

  return (
    <div
      data-testid="thermal-receipt"
      className={`thermal-receipt mx-auto ${maxWidthClass} rounded-lg border border-dashed border-slate-300 bg-white p-3 font-mono text-[11px] leading-snug text-black print:border-0 print:p-0 print:shadow-none`}
    >
      <div className="border-b border-dashed border-slate-400 pb-2 text-center">
        <p className="text-sm font-extrabold tracking-tight">YELKADOSH MARKET</p>
        <p className="text-[10px] text-slate-600">{import.meta.env.VITE_STORE_ADDRESS || 'Shahre Kord'}</p>
        <p className="text-[10px] text-slate-600">{import.meta.env.VITE_STORE_PHONE || '+998 90 000 00 00'}</p>
      </div>

      <div className="space-y-0.5 border-b border-dashed border-slate-400 py-2 text-[10px]">
        <div className="flex justify-between">
          <span>Chek:</span>
          <span className="font-bold">{sale.code}</span>
        </div>
        <div className="flex justify-between">
          <span>Sana:</span>
          <span className="tabular-nums">{formatDateTimeUz(sale.created_at, locale)}</span>
        </div>
        <div className="flex justify-between">
          <span>{t.pos.cashier}:</span>
          <span>{sale.cashier_name}</span>
        </div>
      </div>

      <div className="space-y-1.5 border-b border-dashed border-slate-400 py-2">
        {sale.items.map((item, idx) => (
          <div key={item.id ?? idx}>
            <p className="font-semibold">{pick(item.product_name_uz, item.product_name_ru)}</p>
            <div className="flex justify-between tabular-nums text-[10px]">
              <span>
                {item.quantity} × {formatSom(item.unit_price, locale)}
              </span>
              <span className="font-bold">{formatSom(item.line_total, locale)}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="space-y-1 border-b border-dashed border-slate-400 py-2 tabular-nums">
        <div className="flex justify-between">
          <span>{t.pos.subtotal}:</span>
          <span>{formatSom(sale.subtotal, locale)}</span>
        </div>
        {sale.discount_amount > 0 && (
          <div className="flex justify-between text-emerald-800">
            <span>
              {t.pos.discountAmount} ({Number(sale.discount_percent)}%):
            </span>
            <span>-{formatSom(sale.discount_amount, locale)}</span>
          </div>
        )}
        <div className="flex justify-between text-xs font-extrabold">
          <span>{t.pos.total}:</span>
          <span>{formatSom(sale.total, locale)}</span>
        </div>
      </div>

      <div className="space-y-0.5 py-2 text-[10px] tabular-nums">
        {sale.payments.map((p, idx) => (
          <div key={p.id ?? idx} className="flex justify-between uppercase">
            <span>{p.method}:</span>
            <span>{formatSom(p.amount, locale)}</span>
          </div>
        ))}
        {sale.change_amount > 0 && (
          <div className="flex justify-between font-bold">
            <span>{t.pos.change}:</span>
            <span>{formatSom(sale.change_amount, locale)}</span>
          </div>
        )}
      </div>

      <div className="border-t border-dashed border-slate-400 pt-2 text-center text-[10px]">
        <p>Xaridingiz uchun rahmat!</p>
        <p className="text-slate-500">@yelkadosh_market_</p>
      </div>
    </div>
  );
};
