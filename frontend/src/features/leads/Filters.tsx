import { Search, X } from 'lucide-react';
import { presenceLabels, statusLabels } from './labels';
import { statusOptions } from '../../types/status-options';

export function Filters({ params, cities, apply }: { params: URLSearchParams; cities: string[]; apply: (values: URLSearchParams) => void }) {
  return <form className="filters" key={params.toString()} onSubmit={(event) => {
    event.preventDefault();
    const next = new URLSearchParams();
    new FormData(event.currentTarget).forEach((value, key) => { if (typeof value === 'string' && value) next.set(key, value); });
    apply(next);
  }}>
    <label className="search-field">Empresa<div className="input-icon"><Search size={16} /><input name="busca" maxLength={200} defaultValue={params.get('busca') || ''} placeholder="Nome ou endereço" /></div></label>
    <label>Cidade<select name="cidade" defaultValue={params.get('cidade') || ''} onChange={(e) => e.currentTarget.form?.requestSubmit()}><option value="">Todas as cidades</option>{params.get('cidade') && !cities.includes(params.get('cidade')!) ? <option>{params.get('cidade')}</option> : null}{cities.map((city) => <option key={city}>{city}</option>)}</select></label>
    <label>Presença<select name="nivel" defaultValue={params.get('nivel') || ''} onChange={(e) => e.currentTarget.form?.requestSubmit()}><option value="">Todos os diagnósticos</option>{presenceLabels.map((label, index) => <option key={index} value={index}>{label}</option>)}</select></label>
    <label>Status<select name="status_lead" defaultValue={params.get('status_lead') || ''} onChange={(e) => e.currentTarget.form?.requestSubmit()}><option value="">Todos os status</option>{statusOptions.map((value) => <option key={value} value={value}>{statusLabels[value]}</option>)}</select></label>
    <label>Score minimo<select name="min_score" defaultValue={params.get('min_score') || ''} onChange={(e) => e.currentTarget.form?.requestSubmit()}><option value="">Qualquer score</option>{params.get('min_score') && ![50, 80, 100].includes(Number(params.get('min_score'))) ? <option value={params.get('min_score')!}>{params.get('min_score')}+</option> : null}{[50, 80, 100].map((value) => <option key={value} value={value}>{value}+</option>)}</select></label>
    <div className="filter-actions"><button className="button primary icon-button" aria-label="Aplicar filtros" title="Aplicar filtros"><Search size={17} /></button><button type="button" className="button icon-button" onClick={() => apply(new URLSearchParams())} aria-label="Limpar filtros" title="Limpar filtros"><X size={17} /></button></div>
  </form>;
}
