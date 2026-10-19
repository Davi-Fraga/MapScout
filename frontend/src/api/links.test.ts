import { expect, it } from 'vitest';
import { safeWebUrl } from './links';

it('aceita apenas URL web absoluta sem credenciais', () => {
  expect(safeWebUrl('https://empresa.example')).toBe('https://empresa.example/');
  for (const value of [null, '', '//example.com', '/local', 'javascript:alert(1)', 'data:text/html,unsafe', 'ftp://example.com', 'https://user:secret@example.com']) {
    expect(safeWebUrl(value)).toBeUndefined();
  }
});
