import React, { useState } from 'react';
import { Lock, Phone, ShieldCheck, User as UserIcon } from 'lucide-react';
import { useAuth } from '../../lib/auth';
import { useI18n } from '../../i18n';
import { useToast } from '../../lib/toast';
import { api, ApiError } from '../../lib/api';
import { Button, Modal } from '../ui';

type AuthMode = 'login' | 'register' | 'otp';

export const AuthModal: React.FC = () => {
  const { authModalOpen, closeAuthModal, login, register, verifyOtp } = useAuth();
  const { t } = useI18n();
  const { showToast } = useToast();

  const [mode, setMode] = useState<AuthMode>('login');
  const [phone, setPhone] = useState('+998');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [otpRequested, setOtpRequested] = useState(false);
  const [devCodeHint, setDevCodeHint] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const resetForm = () => {
    setError(null);
    setOtpRequested(false);
    setDevCodeHint(null);
  };

  const handleRequestOtp = async () => {
    setError(null);
    setLoading(true);
    try {
      const res = await api.requestOtp(phone.replace(/\s+/g, ''));
      setOtpRequested(true);
      if (res.dev_code) {
        setDevCodeHint(res.dev_code);
        setOtpCode(res.dev_code);
      }
      showToast(t.auth.otpSent, 'info');
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.errorGeneric);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    const cleanPhone = phone.replace(/\s+/g, '');

    try {
      if (mode === 'login') {
        await login(cleanPhone, password);
      } else if (mode === 'register') {
        await register(cleanPhone, password, fullName.trim());
      } else {
        if (!otpRequested) {
          await handleRequestOtp();
          return;
        }
        await verifyOtp(cleanPhone, otpCode.trim(), fullName.trim() || undefined);
      }
      showToast(t.auth.loggedIn, 'success');
      closeAuthModal();
      setPassword('');
      setOtpCode('');
      setOtpRequested(false);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.errorGeneric);
    } finally {
      setLoading(false);
    }
  };

  const title =
    mode === 'register'
      ? t.auth.registerTitle
      : mode === 'otp'
        ? t.auth.otpTitle
        : t.auth.loginTitle;

  return (
    <Modal open={authModalOpen} onClose={closeAuthModal} size="sm" title={title}>
      <div className="mb-4 grid grid-cols-2 gap-1.5 rounded-xl bg-brand-surface p-1 border border-brand-border">
        <button
          type="button"
          onClick={() => {
            resetForm();
            setMode('login');
          }}
          className={`min-h-[40px] rounded-lg text-xs font-bold transition-colors ${
            mode !== 'otp' ? 'bg-white text-brand-ink shadow-sm' : 'text-slate-500 hover:text-brand-ink'
          }`}
        >
          {t.auth.tabPassword}
        </button>
        <button
          type="button"
          onClick={() => {
            resetForm();
            setMode('otp');
          }}
          className={`min-h-[40px] rounded-lg text-xs font-bold transition-colors ${
            mode === 'otp' ? 'bg-white text-brand-ink shadow-sm' : 'text-slate-500 hover:text-brand-ink'
          }`}
        >
          {t.auth.tabOtp}
        </button>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3.5">
        <div>
          <label htmlFor="auth-phone" className="mb-1 block text-xs font-semibold text-brand-body">
            {t.auth.phoneLabel}
          </label>
          <div className="relative">
            <Phone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              id="auth-phone"
              type="tel"
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+998901234567"
              className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white pl-10 pr-3.5 text-sm text-brand-ink tabular-nums focus:border-brand-green focus:outline-none"
            />
          </div>
        </div>

        {(mode === 'register' || (mode === 'otp' && otpRequested)) && (
          <div>
            <label htmlFor="auth-name" className="mb-1 block text-xs font-semibold text-brand-body">
              {t.auth.fullNameLabel}
            </label>
            <div className="relative">
              <UserIcon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                id="auth-name"
                type="text"
                required={mode === 'register'}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Sardor Karimov"
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white pl-10 pr-3.5 text-sm text-brand-ink focus:border-brand-green focus:outline-none"
              />
            </div>
          </div>
        )}

        {mode !== 'otp' && (
          <div>
            <label htmlFor="auth-password" className="mb-1 block text-xs font-semibold text-brand-body">
              {t.auth.passwordLabel}
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                id="auth-password"
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white pl-10 pr-3.5 text-sm text-brand-ink focus:border-brand-green focus:outline-none"
              />
            </div>
          </div>
        )}

        {mode === 'otp' && otpRequested && (
          <div>
            <label htmlFor="auth-otp" className="mb-1 block text-xs font-semibold text-brand-body">
              {t.auth.otpLabel}
            </label>
            <div className="relative">
              <ShieldCheck className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-brand-green" />
              <input
                id="auth-otp"
                type="text"
                required
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value)}
                placeholder="123456"
                className="min-h-[44px] w-full rounded-xl border border-brand-border bg-white pl-10 pr-3.5 text-sm font-bold tracking-[0.25em] text-brand-ink tabular-nums focus:border-brand-green focus:outline-none"
              />
            </div>
            {devCodeHint && (
              <p className="mt-1.5 text-xs font-medium text-emerald-700">
                MVP test kod: <span className="font-mono font-bold">{devCodeHint}</span>
              </p>
            )}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-xl border border-red-200 bg-brand-danger-soft px-3 py-2 text-xs font-medium text-red-800"
          >
            {error}
          </div>
        )}

        <Button type="submit" fullWidth isLoading={loading} size="lg">
          {mode === 'login'
            ? t.auth.loginBtn
            : mode === 'register'
              ? t.auth.registerBtn
              : otpRequested
                ? t.auth.verifyOtpBtn
                : t.auth.requestOtpBtn}
        </Button>

        {mode !== 'otp' && (
          <button
            type="button"
            onClick={() => {
              resetForm();
              setMode(mode === 'login' ? 'register' : 'login');
            }}
            className="min-h-[44px] w-full text-center text-xs font-semibold text-brand-green-hover hover:underline"
          >
            {mode === 'login' ? t.auth.switchToRegister : t.auth.switchToLogin}
          </button>
        )}
      </form>
    </Modal>
  );
};
