import { useEffect } from 'react';

function setMetaContent(selector: string, attr: 'name' | 'property', key: string, content: string): void {
  let el = document.head.querySelector<HTMLMetaElement>(selector);
  if (!el) {
    el = document.createElement('meta');
    el.setAttribute(attr, key);
    document.head.appendChild(el);
  }
  el.setAttribute('content', content);
}

/** Per-route document title + meta description (and matching OG tags) for the SPA. */
export function usePageMeta(title: string, description?: string): void {
  useEffect(() => {
    document.title = title;
    if (description) {
      setMetaContent('meta[name="description"]', 'name', 'description', description);
      setMetaContent('meta[property="og:description"]', 'property', 'og:description', description);
      setMetaContent('meta[name="twitter:description"]', 'name', 'twitter:description', description);
    }
    setMetaContent('meta[property="og:title"]', 'property', 'og:title', title);
    setMetaContent('meta[name="twitter:title"]', 'name', 'twitter:title', title);
  }, [title, description]);
}
