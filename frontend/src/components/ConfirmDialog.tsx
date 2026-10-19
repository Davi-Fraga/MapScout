import { useEffect, useId, useRef, type ReactNode } from 'react';
import { X, ShieldBan } from 'lucide-react';

export function ConfirmDialog({ open, title, children, pending, onCancel, onConfirm, confirmLabel = 'Confirmar bloqueio', pendingLabel = 'Registrando...', cancelLabel = 'Cancelar bloqueio', confirmIcon = <ShieldBan size={16} />, disabled = false, danger = true }: {
  open: boolean; title: string; children: ReactNode; pending: boolean;
  onCancel: () => void; onConfirm: () => void;
  confirmLabel?: string; pendingLabel?: string; cancelLabel?: string;
  confirmIcon?: ReactNode; disabled?: boolean; danger?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const element = dialog.current!;
    if (!open) return;
    const previous = document.activeElement as HTMLElement | null;
    element.showModal();
    return () => { element.close(); previous?.focus(); };
  }, [open]);
  return <dialog ref={dialog} className="confirm-dialog" aria-labelledby={titleId} onCancel={(event) => {
    event.preventDefault(); if (!pending) onCancel();
  }}>
    <div className="section-heading"><h2 id={titleId}>{title}</h2><button className="icon-button" type="button" aria-label={cancelLabel} title={cancelLabel} disabled={pending} onClick={onCancel}><X size={18} /></button></div>
    {children}
    <div className="confirm-actions"><button className="button" type="button" disabled={pending} onClick={onCancel}>Cancelar</button><button className={`button ${danger ? 'danger-button' : 'primary'}`} type="button" disabled={pending || disabled} onClick={onConfirm}>{confirmIcon}{pending ? pendingLabel : confirmLabel}</button></div>
  </dialog>;
}
