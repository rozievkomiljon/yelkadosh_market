import React from 'react';
import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/react';
import { usePageMeta } from '../lib/seo';

const MetaProbe: React.FC<{ title: string; description?: string }> = ({ title, description }) => {
  usePageMeta(title, description);
  return <div>probe</div>;
};

describe('usePageMeta (per-route SEO)', () => {
  it('sets document title and meta description, and mirrors OG/Twitter tags', () => {
    render(
      <MetaProbe
        title="Katalog — Yelkadosh Market"
        description="Jonli qoldiq va haqiqiy narxlar."
      />,
    );

    expect(document.title).toBe('Katalog — Yelkadosh Market');
    expect(document.querySelector('meta[name="description"]')).toHaveAttribute(
      'content',
      'Jonli qoldiq va haqiqiy narxlar.',
    );
    expect(document.querySelector('meta[property="og:title"]')).toHaveAttribute(
      'content',
      'Katalog — Yelkadosh Market',
    );
    expect(document.querySelector('meta[name="twitter:title"]')).toHaveAttribute(
      'content',
      'Katalog — Yelkadosh Market',
    );
    expect(document.querySelector('meta[property="og:description"]')).toHaveAttribute(
      'content',
      'Jonli qoldiq va haqiqiy narxlar.',
    );
  });

  it('updates title on rerender without duplicating meta tags', () => {
    const { rerender } = render(<MetaProbe title="Bosh sahifa — Yelkadosh Market" description="A" />);
    rerender(<MetaProbe title="Aksiyalar — Yelkadosh Market" description="B" />);

    expect(document.title).toBe('Aksiyalar — Yelkadosh Market');
    expect(document.querySelectorAll('meta[name="description"]')).toHaveLength(1);
    expect(document.querySelector('meta[name="description"]')).toHaveAttribute('content', 'B');
  });
});
