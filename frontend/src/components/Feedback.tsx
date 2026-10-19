import { AlertCircle, LoaderCircle, SearchX, RotateCcw } from 'lucide-react';

export function Loading() {
  return <div className="feedback" role="status"><LoaderCircle className="animate-spin" size={22} /><span>Carregando dados...</span></div>;
}

export function ErrorState({ error, retry }: { error: Error; retry: () => void }) {
  return <div className="feedback error-state" role="alert"><AlertCircle size={24} />
    <div><strong>Consulta indisponivel</strong><p>{error.message}</p></div>
    <button className="button" onClick={retry}><RotateCcw size={16} /> Tentar novamente</button>
  </div>;
}

export function EmptyState() {
  return <div className="feedback"><SearchX size={26} /><div><strong>Nenhuma empresa encontrada</strong><p>Não ha leads para os filtros selecionados.</p></div></div>;
}
