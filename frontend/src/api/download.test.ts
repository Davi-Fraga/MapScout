import { afterEach, expect, it, vi } from 'vitest';
import { downloadExport } from './download';

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });
it('download usa Blob local e nome fixo, remove elemento e revoga URL', () => {
  vi.useFakeTimers();
  const create = vi.fn().mockReturnValue('blob:arquivo-local');
  const revoke = vi.fn();
  vi.stubGlobal('URL', { createObjectURL: create, revokeObjectURL: revoke });
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    expect(this.download).toBe('leads_mapscout.csv');
    expect(this.getAttribute('href')).toBe('blob:arquivo-local');
    expect(document.body.contains(this)).toBe(true);
  });
  const blob = new Blob(['Nome;Cidade']);
  downloadExport(blob, 'csv');
  expect(create).toHaveBeenCalledWith(blob);
  expect(click).toHaveBeenCalledOnce();
  expect(document.querySelector('[download]')).toBeNull();
  expect(revoke).not.toHaveBeenCalled();
  vi.advanceTimersByTime(1000);
  expect(revoke).toHaveBeenCalledWith('blob:arquivo-local');
});
