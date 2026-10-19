import type { ReactElement } from 'react';
import { afterEach, expect, it, vi } from 'vitest';

const rendered = vi.hoisted(() => vi.fn());
vi.mock('react-dom/client', () => ({ createRoot: () => ({ render: rendered }) }));
afterEach(() => { rendered.mockClear(); document.body.innerHTML = ''; document.head.querySelectorAll('meta[name="mapscout-modo-revisao"]').forEach(tag => tag.remove()); vi.unstubAllGlobals(); vi.unstubAllEnvs(); });

it.each([null, 'invalid', ''])('production bootstrap mounts only an error without requests for marker %s', async marker => {
  vi.resetModules(); vi.stubEnv('MODE', 'production');
  document.body.innerHTML = '<div id="root"></div>';
  if (marker !== null) {
    const meta = document.createElement('meta'); meta.name = 'mapscout-modo-revisao'; meta.content = marker; document.head.append(meta);
  }
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  await import('./main');
  expect(rendered).toHaveBeenCalledOnce();
  const tree = rendered.mock.calls[0][0] as ReactElement<{ role: string; children: string }>;
  expect(tree.type).toBe('p'); expect(tree.props.role).toBe('alert');
  expect(tree.props.children).toContain('Modo de revisao indisponivel');
  expect(fetch).not.toHaveBeenCalled();
});
