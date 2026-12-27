import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          green: 'var(--color-primary)',
          'green-hover': 'var(--color-primary-hover)',
          'green-soft': 'var(--color-primary-soft)',
          amber: 'var(--color-accent)',
          'amber-hover': 'var(--color-accent-hover)',
          'amber-soft': 'var(--color-accent-soft)',
          ink: 'var(--color-ink)',
          'ink-muted': 'var(--color-ink-muted)',
          bg: 'var(--color-bg)',
          surface: 'var(--color-surface)',
          body: 'var(--color-text-body)',
          border: 'var(--color-border)',
          danger: 'var(--color-danger)',
          'danger-soft': 'var(--color-danger-soft)',
          info: 'var(--color-info)',
          'info-soft': 'var(--color-info-soft)',
        },
      },
      fontFamily: {
        display: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: 'var(--shadow-card)',
        'card-hover': 'var(--shadow-card-hover)',
        floating: 'var(--shadow-floating)',
      },
      borderRadius: {
        card: 'var(--radius-card)',
        control: 'var(--radius-control)',
        pill: 'var(--radius-pill)',
      },
    },
  },
  plugins: [],
};

export default config;
