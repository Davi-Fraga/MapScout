import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, render, screen } from '@testing-library/react';
import { OpportunityQuality } from './OpportunityQuality';
import { qualityFixture } from '../../test/quality-fixture';
import { normalizeDiscoveryParams } from '../../queries/opportunity-discovery';
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
it.each(['nao_abordar', 'verificar', 'qualificar', 'considerar_abordagem'] as const)('rótulo %s é consultivo e não executa ações', step => {
  const fetch = vi.fn(); vi.stubGlobal('fetch', fetch);
  render(<OpportunityQuality quality={{ ...qualityFixture, proximo_passo: step }} />);
  expect(screen.getByText(/Recomendação consultiva/)).toBeTruthy();
  expect(screen.getByText(/Consentimento e viabilidade desconhecidos/)).toBeTruthy();
  expect(fetch).not.toHaveBeenCalled();
});
it('motivos são texto, com referências e eventos declarados sem receita', () => {
  render(<OpportunityQuality quality={{ ...qualityFixture, disponibilidade_operacional: 'bloqueada', motivos: [{ codigo: 'blocklist', descricao: '<img onerror=alert(1)><script>erro</script>', referencias: [7] }], eventos: [{ id: 8, tipo: 'negocio_fechado', registrado_em: '2026-01-01T12:00:00' }] }} />);
  expect(screen.getByText(/Referências #7/)).toBeTruthy();
  expect(screen.getByText(/Negócio fechado \(declarado\)/)).toBeTruthy();
  expect(document.querySelector('script, img')).toBeNull();
});
it('normaliza somente filtros aprovados preservando contexto', () => {
  const params = normalizeDiscoveryParams(new URLSearchParams('proximo_passo=qualificar&disponibilidade_operacional=bloqueada&evento_declarado=negocio_fechado&cidade=Teste&pagina=2'));
  expect(params.get('proximo_passo')).toBe('qualificar'); expect(params.get('pagina')).toBe('2');
  expect(normalizeDiscoveryParams(new URLSearchParams('proximo_passo=executar&evento_declarado=pagamento&disponibilidade_operacional=consentido')).toString()).toBe('');
});
