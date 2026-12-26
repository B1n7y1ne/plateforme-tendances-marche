import { ArrowDown, ArrowUp, Minus, TriangleAlert } from 'lucide-react';
import type { CSSProperties, ReactNode } from 'react';
import { nombre, type Sens } from './api';

export function Titre({ titre, texte, children }: { titre: string; texte: string; children?: ReactNode }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-x-10 gap-y-6">
      <div className="min-w-0">
        <h1 className="affiche text-5xl sm:text-7xl">{titre}</h1>
        <p className="mt-3 max-w-2xl text-encre2">{texte}</p>
      </div>
      {children}
    </header>
  );
}

export function Carte(props: { titre?: string; aide?: string; droite?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-2xl bg-surface p-5 sm:p-6 ${props.className ?? ''}`}>
      {(props.titre || props.droite) && (
        <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="affiche text-2xl">{props.titre}</h2>
            {props.aide && <p className="mt-1.5 text-sm text-encre2">{props.aide}</p>}
          </div>
          {props.droite}
        </div>
      )}
      {props.children}
    </section>
  );
}

export function Chiffre({ valeur, legende }: { valeur: ReactNode; legende: string }) {
  return (
    <div>
      <div className="affiche text-5xl">{valeur}</div>
      <div className="mt-1.5 text-sm text-encre2">{legende}</div>
    </div>
  );
}

export function Variation({ valeur, decimales = 2 }: { valeur: number | null; decimales?: number }) {
  const couleur = !valeur ? 'text-encre2' : valeur > 0 ? 'text-hausse' : 'text-baisse';
  return (
    <span className={`tabular-nums ${couleur}`}>
      {nombre(valeur, decimales, true)}
      {valeur === null ? '' : ' %'}
    </span>
  );
}

export function Position({ sens, vide = 'Indéterminée' }: { sens: Sens | null; vide?: string }) {
  const Icone = sens === 'haussier' ? ArrowUp : sens === 'baissier' ? ArrowDown : Minus;
  const couleur = sens === 'haussier' ? 'text-hausse' : sens === 'baissier' ? 'text-baisse' : 'text-encre2';
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-sm">
      <Icone size={15} className={couleur} aria-hidden />
      {sens === 'haussier' ? 'Haussier' : sens === 'baissier' ? 'Baissier' : vide}
    </span>
  );
}

export function Curseur(props: { nom: string; valeur: number; changer: (v: number) => void; couleur?: string; min?: number; max?: number; pas?: number }) {
  return (
    <label className="block w-60">
      <span className="flex items-end justify-between text-sm">
        <span className="flex items-center gap-2">
          {props.couleur && <span className="size-2.5 rounded-full" style={{ background: props.couleur }} />}
          {props.nom}
        </span>
        <span className="affiche text-2xl">{nombre(props.valeur, props.pas === 1 ? 0 : 1)} %</span>
      </span>
      <input
        type="range"
        min={props.min ?? 0}
        max={props.max ?? 6}
        step={props.pas ?? 0.1}
        value={props.valeur}
        onChange={(e) => props.changer(Number(e.target.value))}
        className="mt-1 w-full"
        style={{ ...(props.couleur && { '--accent': props.couleur }), '--rempli': `${(100 * (props.valeur - (props.min ?? 0))) / ((props.max ?? 6) - (props.min ?? 0))}%` } as CSSProperties}
      />
    </label>
  );
}

export function ChoixActif(props: { actifs: string[]; actif: string; changer: (a: string) => void }) {
  return (
    <label className="text-sm">
      <span className="mb-1.5 block">Actif</span>
      <select
        value={props.actif}
        onChange={(e) => props.changer(e.target.value)}
        className="h-11 min-w-48 max-w-72 rounded-xl border-r-12 border-transparent bg-creux px-4 font-medium"
      >
        {props.actifs.map((a) => (
          <option key={a}>{a}</option>
        ))}
      </select>
    </label>
  );
}

export function Bouton(props: { onClick: () => void; children: ReactNode; discret?: boolean; inactif?: boolean }) {
  const style = props.discret
    ? 'bg-creux hover:bg-trait'
    : 'bg-vif text-vif-encre hover:brightness-110';
  return (
    <button
      type="button"
      onClick={props.onClick}
      disabled={props.inactif}
      className={`inline-flex h-11 items-center gap-2 whitespace-nowrap rounded-xl px-5 text-sm font-semibold transition active:scale-[0.97] disabled:opacity-50 ${style}`}
    >
      {props.children}
    </button>
  );
}

/** Tableau : la première colonne est alignée à gauche, comme celles listées dans `gauche`. */
export function Tableau(props: { entetes: string[]; lignes: ReactNode[][]; gauche?: number[]; hauteur?: number; vide?: string }) {
  const aGauche = (i: number) => i === 0 || props.gauche?.includes(i);
  if (props.lignes.length === 0) return <p className="py-4 text-sm text-encre2">{props.vide ?? 'Aucune ligne.'}</p>;
  return (
    <div className="overflow-auto" style={{ maxHeight: props.hauteur }} tabIndex={0}>
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-surface">
          <tr>
            {props.entetes.map((e, i) => (
              <th key={e} className={`border-b border-trait py-2 pr-4 text-encre2 last:pr-1 ${aGauche(i) ? 'text-left' : 'text-right'}`}>
                {e}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {props.lignes.map((ligne, r) => (
            <tr key={r} className="border-b border-trait last:border-0">
              {ligne.map((v, i) => (
                <td key={i} className={`py-2 pr-4 tabular-nums last:pr-1 ${aGauche(i) ? 'text-left' : 'text-right'}`}>
                  {v}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Attente() {
  return <p role="status" className="py-16 text-center text-sm text-encre2">Chargement…</p>;
}

export function Erreur({ message }: { message: string }) {
  return (
    <div role="alert" className="mb-4 flex items-start gap-2.5 rounded-xl bg-creux p-4 text-sm">
      <TriangleAlert size={17} className="mt-0.5 shrink-0 text-baisse" aria-hidden />
      <span>{message}</span>
    </div>
  );
}
