import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { LeadTable } from './LeadTable';
import { MemoryRouter } from 'react-router';
import type { Lead } from '../queries';

afterEach(cleanup);
const lead: Lead = { place_id: 'a', bloqueado: false, display_name: 'Empresa A', cidade: 'Campinas', formatted_address: null,
  website_uri: 'javascript:alert(1)', national_phone_number: null, rating: 4.8, user_rating_count: 12,
  presence_level: null, presence_evidence: null, status_lead: 'novo', score: 137.4,
  coletado_em: '2026-10-06T12:00:00', checado_em: '2026-10-06T12:00:00' };
describe('lista somente leitura', () => {
  it('marca bloqueado sem remover registro nem alterar score/status', () => {
    render(<MemoryRouter><LeadTable leads={[{ ...lead, bloqueado: true }]} /></MemoryRouter>);
    expect(screen.getByText('Bloqueado para exportação')).toBeTruthy();
    expect(screen.getByText('137,4')).toBeTruthy();
    expect(screen.getByRole('link', { name: lead.display_name })).toBeTruthy();
  });
  it('exibe score da API e distingue presenca desconhecida', () => {
    render(<MemoryRouter><LeadTable leads={[lead]} /></MemoryRouter>);
    expect(screen.getByText('137,4')).toBeTruthy();
    expect(screen.getByText('Não classificado')).toBeTruthy();
    expect(screen.getAllByRole('link')).toHaveLength(1);
    expect(screen.getByRole('link').getAttribute('href')).toBe('/leads/a');
    expect(screen.queryByRole('button')).toBeNull();
  });
  it('apresenta estado vazio', () => {
    render(<MemoryRouter><LeadTable leads={[]} /></MemoryRouter>);
    expect(screen.getByText('Nenhuma empresa encontrada')).toBeTruthy();
  });
});
