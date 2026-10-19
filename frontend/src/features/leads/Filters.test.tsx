import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Filters } from './Filters';

afterEach(cleanup);
it('mantem filtros e redefine pagina ao aplicar', async () => {
  const apply = vi.fn();
  render(<Filters params={new URLSearchParams('busca=Alfa&pagina=3')} cities={['Campinas']} apply={apply} />);
  await userEvent.selectOptions(screen.getByLabelText('Cidade'), 'Campinas');
  const params: URLSearchParams = apply.mock.calls[0][0];
  expect(params.get('cidade')).toBe('Campinas');
  expect(params.get('busca')).toBe('Alfa');
  expect(params.has('pagina')).toBe(false);
  await userEvent.click(screen.getByRole('button', { name: 'Limpar filtros' }));
  expect(apply.mock.lastCall?.[0].toString()).toBe('');
});

it('mostra e preserva filtros validos da URL fora dos presets ou cidades atuais', async () => {
  const apply = vi.fn();
  render(<Filters params={new URLSearchParams('cidade=Outra&min_score=42')} cities={['Campinas']} apply={apply} />);
  expect((screen.getByLabelText('Cidade') as HTMLSelectElement).value).toBe('Outra');
  expect((screen.getByLabelText('Score minimo') as HTMLSelectElement).value).toBe('42');
  await userEvent.click(screen.getByRole('button', { name: 'Aplicar filtros' }));
  expect(apply.mock.calls[0][0].get('cidade')).toBe('Outra');
  expect(apply.mock.calls[0][0].get('min_score')).toBe('42');
});
