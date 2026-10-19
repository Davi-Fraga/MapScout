import { useId, useState } from 'react';
import { Copy, ExternalLink, RotateCcw } from 'lucide-react';
import { safeWhatsAppUrl } from '../../api/links';

export function ApproachDraft({ original, whatsappUrl, copy, onEdit }: { original: string; whatsappUrl: string | null; copy: (text: string) => Promise<void>; onEdit: () => void }) {
  const [text, setText] = useState(original);
  const warningId = useId();
  const safe = safeWhatsAppUrl(whatsappUrl);
  const valid = text.trim().length > 0;
  const href = safe && valid ? new URL(safe) : null;
  if (href) href.searchParams.set('text', text);
  return <div className="approach-text"><label className="draft-label">Rascunho WhatsApp<textarea value={text} rows={5} onChange={(event) => { setText(event.target.value); onEdit(); }} aria-describedby={warningId} /></label>
    <p id={warningId} className="muted">Edição local, não salva. Alterações humanas não são verificadas automaticamente pela ancoragem.</p>
    {!valid ? <p role="alert">Preencha o rascunho para copiar ou abrir o WhatsApp.</p> : null}
    <div className="approach-actions"><button className="button" disabled={!valid} onClick={() => void copy(text)}><Copy size={16} />Copiar WhatsApp</button>{href ? <a className="button" href={text === original ? safe : href.href} target="_blank" rel="noopener noreferrer"><ExternalLink size={16} />Abrir WhatsApp</a> : !safe ? <span className="muted">Telefone válido não disponível.</span> : null}<button className="button icon-button" disabled={text === original} title="Restaurar texto original" aria-label="Restaurar texto original" onClick={() => { setText(original); onEdit(); }}><RotateCcw size={16} /></button></div>
    <details><summary>Texto original gerado</summary><p>{original}</p></details>
  </div>;
}
