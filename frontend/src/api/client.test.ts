import { afterEach, describe, expect, it, vi } from 'vitest';
import { api, ApiError } from './client';

afterEach(() => vi.unstubAllGlobals());
describe('API client', () => {
  it('usa cookie same-origin e nao expoe token', async () => {
    const fetchMock = vi.fn().mockResolvedValue(new Response('{"usuario":"admin"}'));
    vi.stubGlobal('fetch', fetchMock);
    expect(await api('/sessao')).toEqual({ usuario: 'admin' });
    expect(fetchMock.mock.calls[0][1].credentials).toBe('same-origin');
    expect(fetchMock.mock.calls[0][1].headers).not.toHaveProperty('Authorization');
  });
  it('preserva 401 para invalidar sessao', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('{"detail":"Expirada"}', { status: 401 })));
    await expect(api('/leads')).rejects.toMatchObject({ status: 401, message: 'Expirada' });
  });
  it('trata validacao, rede e resposta vazia', async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response('{"detail":[]}', { status: 422 }))
      .mockRejectedValueOnce(new TypeError('network'))
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal('fetch', fetchMock);
    await expect(api('/leads')).rejects.toMatchObject({ status: 422 });
    await expect(api('/leads')).rejects.toBeInstanceOf(ApiError);
    expect(await api('/logout', { method: 'POST' })).toBeUndefined();
  });
});
