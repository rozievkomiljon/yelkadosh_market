import React from 'react';
import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { I18nProvider } from '../i18n';
import { Badge, QrCard, StatusStepper } from '../components/ui';
import { QtyStepper } from '../components/domain';

const renderWithI18n = (ui: React.ReactElement) => {
  return render(<I18nProvider>{ui}</I18nProvider>);
};

describe('Badge', () => {
  it('renders semantic label and classes', () => {
    render(<Badge variant="success">Mavjud</Badge>);
    const el = screen.getByText('Mavjud');
    expect(el).toBeInTheDocument();
  });

  it('renders dark flash sale badge', () => {
    render(<Badge variant="dark">Tezkor sotuv</Badge>);
    expect(screen.getByText('Tezkor sotuv')).toBeInTheDocument();
  });
});

describe('QtyStepper', () => {
  it('increments and decrements within bounds', () => {
    const onChange = vi.fn();
    render(<QtyStepper value={2} min={0} max={3} onChange={onChange} />);

    expect(screen.getByTestId('qty-value')).toHaveTextContent('2');

    fireEvent.click(screen.getByRole('button', { name: 'Increase quantity' }));
    expect(onChange).toHaveBeenCalledWith(3);

    fireEvent.click(screen.getByRole('button', { name: 'Decrease quantity' }));
    expect(onChange).toHaveBeenCalledWith(1);
  });

  it('disables increment button when max is reached', () => {
    const onChange = vi.fn();
    render(<QtyStepper value={5} min={0} max={5} onChange={onChange} />);
    expect(screen.getByRole('button', { name: 'Increase quantity' })).toBeDisabled();
  });
});

describe('StatusStepper', () => {
  it('highlights the current step in active flow', () => {
    renderWithI18n(<StatusStepper status="ready" />);
    expect(screen.getByText('Qabul qilindi')).toBeInTheDocument();
    expect(screen.getByText('Tayyorlanmoqda')).toBeInTheDocument();
    expect(screen.getByText('Olib ketishga tayyor')).toBeInTheDocument();
    expect(screen.getByText('Topshirildi')).toBeInTheDocument();

    const currentItem = screen.getByText('Olib ketishga tayyor').closest('li');
    expect(currentItem).toHaveAttribute('aria-current', 'step');
  });

  it('renders received as first active step', () => {
    renderWithI18n(<StatusStepper status="received" />);
    const firstItem = screen.getByText('Qabul qilindi').closest('li');
    expect(firstItem).toHaveAttribute('aria-current', 'step');
  });

  it('renders cancelled alert with reason', () => {
    renderWithI18n(<StatusStepper status="cancelled" cancelReason="Tovar tugadi" />);
    expect(screen.getByRole('alert')).toBeInTheDocument();
    expect(screen.getByText('Buyurtma bekor qilingan')).toBeInTheDocument();
    expect(screen.getByText(/Tovar tugadi/)).toBeInTheDocument();
  });
});

describe('QrCard', () => {
  it('renders order code, title, subtitle and QR SVG', () => {
    const { container } = render(
      <QrCard
        value="YM-ORDER:YM-104"
        code="#YM-104"
        title="Olib ketish QR kodi"
        subtitle="Kassada ko'rsating"
      />,
    );
    expect(screen.getByText('#YM-104')).toBeInTheDocument();
    expect(screen.getByText('Olib ketish QR kodi')).toBeInTheDocument();
    expect(screen.getByText("Kassada ko'rsating")).toBeInTheDocument();
    expect(container.querySelector('svg')).not.toBeNull();
  });
});
