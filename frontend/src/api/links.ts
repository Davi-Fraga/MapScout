export function safeWebUrl(value: string | null): string | undefined {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : undefined;
  } catch { return undefined; }
}

export function safeWhatsAppUrl(value: string | null): string | undefined {
  const href = safeWebUrl(value);
  if (!href) return undefined;
  const url = new URL(href);
  return url.protocol === 'https:' && url.hostname === 'wa.me' && !url.port && /^\/[0-9]+$/.test(url.pathname) ? href : undefined;
}
