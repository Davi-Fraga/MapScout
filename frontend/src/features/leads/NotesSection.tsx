import { useState } from 'react';
import { LoaderCircle, Plus } from 'lucide-react';
import { ApiError } from '../../api/client';
import { ErrorState, Loading } from '../../components/Feedback';
import { useAddNote, useNotes, type Note } from '../../queries';
import { noteMaxLength } from '../../types/note-constraints';

function NoteItem({ note }: { note: Note }) {
  const date = /(?:Z|[+-]\d\d:\d\d)$/.test(note.criado_em) ? note.criado_em : `${note.criado_em}Z`;
  return <li><div className="note-meta"><strong>{note.autor || 'Autor não registrado'}</strong><time dateTime={date}>{new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(date))} UTC</time></div><p className="note-text">{note.texto}</p></li>;
}

export function NotesSection({ id }: { id: string }) {
  const notes = useNotes(id);
  const mutation = useAddNote(id);
  const [text, setText] = useState('');
  const [uncertain, setUncertain] = useState(false);
  const error = mutation.error;
  const errorMessage = error instanceof ApiError ? ({
    403: 'Adição recusada pela proteção de origem.', 404: 'Lead não encontrado.',
    422: 'Texto inválido. Revise a nota antes de enviar.',
  } as Record<number, string>)[error.status] || 'Não foi possível confirmar a adição. Verifique o histórico antes de reenviar.' : error ? 'Não foi possível confirmar a adição. Verifique o histórico antes de reenviar.' : '';
  return <section className="audit-section notes-section"><h2>Notas</h2>
    {notes.isPending ? <Loading /> : notes.error ? <ErrorState error={notes.error} retry={() => void notes.refetch()} /> : notes.data.items.length
      ? <ol className="note-history">{notes.data.items.map((note) => <NoteItem key={note.id} note={note} />)}</ol>
      : <p className="notes-empty">Nenhuma nota registrada.</p>}
    <form className="note-form" aria-label="Adicionar nota" aria-busy={mutation.isPending} onSubmit={(event) => {
      event.preventDefault();
      if (!text.trim() || uncertain || mutation.isPending) return;
      mutation.mutate({ texto: text }, {
        onSuccess: () => { setText(''); setUncertain(false); },
        onError: (failure) => { setUncertain(!(failure instanceof ApiError) || failure.status === 0 || failure.status >= 500); },
      });
    }}>
      <label htmlFor={`note-${id}`}>Nova nota</label>
      <textarea id={`note-${id}`} value={text} maxLength={noteMaxLength} rows={3} disabled={mutation.isPending} onChange={(event) => { setText(event.target.value); if (!uncertain) mutation.reset(); }} />
      <div className="note-actions"><span className="muted">{text.length} / {noteMaxLength}</span><button className="button" type="submit" disabled={!text.trim() || mutation.isPending || uncertain || notes.isPending || !!notes.error}>{mutation.isPending ? <LoaderCircle className="animate-spin" size={16} /> : <Plus size={16} />}{mutation.isPending ? 'Salvando nota...' : error ? 'Tentar novamente' : 'Adicionar nota'}</button></div>
      {mutation.isSuccess ? <p className="status-feedback" role="status">Nota adicionada.</p> : null}
      {errorMessage ? <p className="status-feedback status-error" role="alert">{errorMessage}</p> : null}
      {uncertain ? <button className="button" type="button" disabled={notes.isFetching} onClick={async () => {
        const result = await notes.refetch();
        if (result.isSuccess) { setUncertain(false); mutation.reset(); }
      }}>Verificar histórico antes de reenviar</button> : null}
    </form>
  </section>;
}
