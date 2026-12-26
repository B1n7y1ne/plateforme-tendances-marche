import { Moon, Sun } from 'lucide-react';
import { useEffect, useState } from 'react';
import { flushSync } from 'react-dom';
import { jour, nombre, useApi, type Marche } from './api';
import { Attente, Erreur, Variation } from './composants';
import { ThemeSombre } from './Graphique';
import PageActif from './pages/Actif';
import PageAnomalies from './pages/Anomalies';
import PageDonnees from './pages/Donnees';
import PageMarche from './pages/Marche';
import PageRapports from './pages/Rapports';
import PageSeuils from './pages/Seuils';
import PageSimulation from './pages/Simulation';

const PAGES = [
  { cle: 'marche', nom: 'Marché' },
  { cle: 'actif', nom: 'Analyse' },
  { cle: 'seuils', nom: 'Seuils' },
  { cle: 'simulation', nom: 'Simulation' },
  { cle: 'anomalies', nom: 'Anomalies IA' },
  { cle: 'donnees', nom: 'Données' },
  { cle: 'rapports', nom: 'Rapports' },
];

const pageDemandee = () => {
  const cle = location.hash.slice(1);
  return PAGES.some((p) => p.cle === cle) ? cle : 'marche';
};

/** Bandeau décoratif : ces chiffres sont tous repris dans les pages. */
function Bandeau({ marche }: { marche: Marche }) {
  const actifs = marche.actifs.slice(0, 12);
  const copies = Math.max(2, Math.ceil(12 / actifs.length));
  return (
    <div className="overflow-hidden bg-creux text-sm" aria-hidden>
      <div className="bandeau flex w-max">
        {Array.from({ length: copies * 2 }, (_, k) =>
          actifs.map((a) => (
            <span key={`${k}-${a.actif}`} className="flex items-center gap-2.5 whitespace-nowrap px-6 py-2">
              <span className="font-semibold">{a.actif}</span>
              <span className="tabular-nums">{nombre(a.prix)}</span>
              <Variation valeur={a.variation} />
              {a.dernier_signal && (
                <span className="text-encre2">
                  {a.dernier_signal.type === 'haussier' ? '▲' : '▼'} {jour(a.dernier_signal.date, true)}
                </span>
              )}
            </span>
          )),
        )}
      </div>
    </div>
  );
}

export default function App() {
  const [page, setPage] = useState(pageDemandee);
  const [sombre, setSombre] = useState(() => document.documentElement.classList.contains('sombre'));
  const [seuils, setSeuils] = useState<{ a: number; b: number } | null>(null);
  const [actifChoisi, setActifChoisi] = useState('');
  const [version, setVersion] = useState(0); // augmente quand les données changent

  // Le premier appel sert à lire les seuils de config.json.
  const { donnees: marche, erreur } = useApi<Marche>(`/api/marche?seuil=${seuils?.a ?? 0.5}`, version);
  useEffect(() => {
    if (marche && !seuils) setSeuils({ a: marche.config.seuil_a, b: marche.config.seuil_b });
  }, [marche, seuils]);

  useEffect(() => {
    const suivre = () => {
      const changer = () => {
        flushSync(() => setPage(pageDemandee()));
        scrollTo(0, 0);
      };
      const calme = matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (document.startViewTransition && !calme) document.startViewTransition(changer);
      else changer();
    };
    addEventListener('hashchange', suivre);
    return () => removeEventListener('hashchange', suivre);
  }, []);

  // Sur mobile, le menu défile : on garde l'onglet actif visible.
  const prete = marche !== null;
  useEffect(() => {
    document.querySelector('nav [aria-current]')?.scrollIntoView({ inline: 'center', block: 'nearest' });
  }, [page, prete]);

  const changerTheme = () => {
    document.documentElement.classList.toggle('sombre', !sombre);
    localStorage.setItem('theme', sombre ? 'clair' : 'sombre');
    setSombre(!sombre);
  };

  const noms = marche?.actifs.map((a) => a.actif) ?? [];
  const actif = noms.includes(actifChoisi) ? actifChoisi : (noms[0] ?? '');
  const ouvrir = (nom: string) => {
    setActifChoisi(nom);
    location.hash = 'actif';
  };

  return (
    <ThemeSombre value={sombre}>
      <div className="flex min-h-dvh flex-col">
        {marche && <Bandeau marche={marche} />}
        <header className="sticky top-0 z-10 bg-fond/95 backdrop-blur-sm">
          <div className="mx-auto flex max-w-[100rem] items-center gap-x-8 px-4 sm:px-8 lg:px-12">
            <a href="#marche" className="affiche hidden shrink-0 text-2xl md:block">Tendances du marché</a>
            <nav className="flex flex-1 gap-6 overflow-x-auto lg:justify-end" aria-label="Pages">
              {PAGES.map(({ cle, nom }) => (
                <a
                  key={cle}
                  href={`#${cle}`}
                  aria-current={page === cle ? 'page' : undefined}
                  className={`whitespace-nowrap border-b-4 pb-3.5 pt-4.5 text-[0.9375rem] transition-colors ${
                    page === cle ? 'border-vif font-semibold' : 'border-transparent text-encre2 hover:text-encre'
                  }`}
                >
                  {nom}
                </a>
              ))}
            </nav>
            <button
              type="button"
              onClick={changerTheme}
              aria-label={sombre ? 'Passer en mode clair' : 'Passer en mode sombre'}
              className="grid size-10 shrink-0 place-items-center rounded-xl bg-creux hover:bg-trait"
            >
              {sombre ? <Sun size={18} aria-hidden /> : <Moon size={18} aria-hidden />}
            </button>
          </div>
        </header>

        <main
          className="mx-auto flex w-full min-w-0 max-w-[100rem] flex-1 flex-col px-4 pb-8 pt-8 sm:px-8 lg:px-12 lg:pt-10"
          style={{ viewTransitionName: 'contenu' }}
        >
          {erreur && <Erreur message={erreur} />}
          <div className="flex-1">
            {!marche && !erreur && <Attente />}
            {marche && seuils && (
              <>
                {page === 'marche' && (
                  <PageMarche marche={marche} seuil={seuils.a} changerSeuil={(a) => setSeuils({ ...seuils, a })}
                    actif={actif} choisir={setActifChoisi} ouvrir={ouvrir} />
                )}
                {page === 'actif' && (
                  <PageActif config={marche.config} noms={noms} actif={actif} changerActif={setActifChoisi}
                    seuil={seuils.a} changerSeuil={(a) => setSeuils({ ...seuils, a })} version={version} />
                )}
                {page === 'seuils' && (
                  <PageSeuils config={marche.config} noms={noms} actif={actif} changerActif={setActifChoisi}
                    seuils={seuils} changer={setSeuils} version={version} />
                )}
                {page === 'simulation' && <PageSimulation key={version} config={marche.config} seuil={seuils.a} />}
                {page === 'anomalies' && (
                  <PageAnomalies config={marche.config} noms={noms} actif={actif} changerActif={setActifChoisi} version={version} />
                )}
                {page === 'donnees' && <PageDonnees version={version} change={() => setVersion((v) => v + 1)} />}
                {page === 'rapports' && <PageRapports seuils={seuils} source={marche.source} />}
              </>
            )}
          </div>
          <footer className="mt-12 text-xs text-encre2">
            Analyse descriptive des tendances passées, sans prévision ni conseil d’investissement.
            {marche?.demo && ' Les données affichées sont des données de démonstration fictives.'}
          </footer>
        </main>
      </div>
    </ThemeSombre>
  );
}
