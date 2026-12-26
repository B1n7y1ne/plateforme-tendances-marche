import type { EChartsOption } from 'echarts';
import { Pause, Play, RotateCcw } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { jour, nombre, type Config, type Point, type Signal } from '../api';
import { Bouton, Carte, Erreur, Position, Titre, Variation } from '../composants';
import { axeTemps, axeValeurs, bulle, Graphique, instant, useCouleurs } from '../Graphique';

type Alerte = Signal & { actif: string };
type Message =
  | { type: 'debut'; actifs: string[]; total: number }
  | { type: 'jour'; rang: number; date: string; releves: Record<string, Point>; nouveaux: Alerte[] }
  | { type: 'fin' }
  | { type: 'erreur'; message: string };

const VITESSES = [2, 5, 15, 40];

function PetitGraphe({ nom, points, alertes }: { nom: string; points: Point[]; alertes: Alerte[] }) {
  const c = useCouleurs();
  const option = useMemo<EChartsOption>(() => {
    const ligne = (cle: 'prix' | 'mm_courte' | 'mm_longue', couleur: string, width: number, name: string) => ({
      name, type: 'line' as const, showSymbol: false, color: couleur, lineStyle: { width },
      data: points.map((p) => [instant(p.date), p[cle]]),
    });
    return {
      grid: { left: 44, right: 8, top: 28, bottom: 24 },
      tooltip: { ...bulle(c), valueFormatter: (v) => nombre(v as number | null) },
      xAxis: axeTemps(c),
      yAxis: { ...axeValeurs(c, 'Prix'), splitNumber: 3 },
      series: [
        ligne('prix', c.prix, 1, 'Prix'),
        ligne('mm_courte', c.courte, 2, 'Moyenne courte'),
        ligne('mm_longue', c.longue, 2, 'Moyenne longue'),
        {
          name: 'Signal', type: 'scatter', z: 5, tooltip: { show: false },
          data: alertes.map((a) => ({
            value: [instant(a.date), a.mm_courte], symbol: 'triangle', symbolSize: 12,
            symbolRotate: a.type === 'haussier' ? 0 : 180,
            itemStyle: { color: a.type === 'haussier' ? c.hausse : c.baisse, borderColor: c.surface, borderWidth: 1.5 },
          })),
        },
      ],
    };
  }, [points, alertes, c]);
  const dernier = points[points.length - 1];
  return (
    <Carte
      titre={nom}
      droite={dernier && <span className="text-sm tabular-nums">{nombre(dernier.prix)} <Variation valeur={dernier.variation} /></span>}
    >
      <Graphique option={option} hauteur={170} anime={false} description={`Prix de ${nom} pendant la simulation`} />
    </Carte>
  );
}

export default function PageSimulation({ config, seuil }: { config: Config; seuil: number }) {
  const c = useCouleurs();
  const prise = useRef<WebSocket | null>(null);
  const [etat, setEtat] = useState<'pret' | 'marche' | 'pause' | 'fini'>('pret');
  const [vitesse, setVitesse] = useState(5);
  const [total, setTotal] = useState(0);
  const [rang, setRang] = useState(0);
  const [date, setDate] = useState('');
  const [series, setSeries] = useState<Record<string, Point[]>>({});
  const [alertes, setAlertes] = useState<Alerte[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => () => prise.current?.close(), []);

  const envoyer = (ordre: object) => {
    if (prise.current?.readyState === WebSocket.OPEN) prise.current.send(JSON.stringify(ordre));
  };

  const demarrer = () => {
    prise.current?.close();
    setErreur(null);
    setRang(0);
    setAlertes([]);
    setSeries({});
    const protocole = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${protocole}://${location.host}/ws/simulation?seuil=${seuil}`);
    prise.current = ws;
    let termine = false;
    ws.onopen = () => {
      ws.send(JSON.stringify({ action: 'vitesse', valeur: vitesse }));
      setEtat('marche');
    };
    ws.onmessage = (evenement) => {
      if (prise.current !== ws) return; // message d'une simulation déjà remplacée
      const m = JSON.parse(evenement.data) as Message;
      if (m.type === 'debut') {
        setTotal(m.total);
        setSeries(Object.fromEntries(m.actifs.map((a) => [a, []])));
      } else if (m.type === 'jour') {
        setRang(m.rang);
        setDate(m.date);
        setSeries((s) => Object.fromEntries(Object.entries(s).map(([a, pts]) => [a, m.releves[a] ? [...pts, m.releves[a]] : pts])));
        if (m.nouveaux.length) setAlertes((liste) => [...m.nouveaux, ...liste]);
      } else {
        termine = true;
        setEtat(m.type === 'fin' ? 'fini' : 'pret');
        if (m.type === 'erreur') setErreur(m.message);
      }
    };
    ws.onclose = () => {
      if (prise.current === ws && !termine) {
        setErreur('La connexion au serveur a été interrompue.');
        setEtat('pret');
      }
    };
  };

  const basculer = () => {
    envoyer({ action: etat === 'marche' ? 'pause' : 'reprendre' });
    setEtat(etat === 'marche' ? 'pause' : 'marche');
  };

  const enCours = etat === 'marche' || etat === 'pause';
  return (
    <>
      <Titre
        titre="Simulation en direct"
        texte={`L’historique défile jour par jour, au seuil de ${nombre(seuil, 1)} %. Chaque calcul n’utilise que les relevés déjà arrivés.`}
      >
        <div className="flex flex-wrap items-end gap-4">
          <div className="text-sm">
            <span className="mb-1.5 block" id="vitesse">Jours par seconde</span>
            <div role="group" aria-labelledby="vitesse" className="flex h-11 rounded-xl bg-creux p-1">
              {VITESSES.map((v) => (
                <button
                  key={v}
                  type="button"
                  aria-pressed={v === vitesse}
                  onClick={() => { setVitesse(v); envoyer({ action: 'vitesse', valeur: v }); }}
                  className={`rounded-lg px-3.5 tabular-nums ${v === vitesse ? 'bg-surface font-semibold' : 'text-encre2 hover:text-encre'}`}
                >
                  {v}
                </button>
              ))}
            </div>
          </div>
          {enCours && (
            <Bouton onClick={basculer}>
              {etat === 'marche' ? <Pause size={16} aria-hidden /> : <Play size={16} aria-hidden />}
              {etat === 'marche' ? 'Pause' : 'Reprendre'}
            </Bouton>
          )}
          <Bouton onClick={demarrer} discret={enCours}>
            {etat === 'pret' ? <Play size={16} aria-hidden /> : <RotateCcw size={16} aria-hidden />}
            {etat === 'pret' ? 'Démarrer' : 'Recommencer'}
          </Bouton>
        </div>
      </Titre>
      {erreur && <Erreur message={erreur} />}

      {rang === 0 ? (
        <Carte>
          <p className="py-16 text-center text-sm text-encre2">
            Appuyez sur Démarrer : les prix se tracent et les alertes apparaissent le jour où elles se déclenchent.
          </p>
        </Carte>
      ) : (
        <>
          <div className="mb-4">
            <div className="mb-3 flex items-end justify-between gap-4 text-sm">
              <span className="affiche text-6xl tabular-nums sm:text-8xl">{jour(date)}</span>
              <span className="tabular-nums text-encre2">{etat === 'fini' ? 'Terminé, ' : ''}jour {rang} sur {total}</span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-creux">
              <div className="h-full rounded-full bg-accent" style={{ width: `${(rang / total) * 100}%` }} />
            </div>
          </div>
          <div className="mb-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-encre2">
            {([['Prix', c.prix], [`Moyenne ${config.moyenne_courte}`, c.courte], [`Moyenne ${config.moyenne_longue}`, c.longue]] as const).map(([nom, couleur]) => (
              <span key={nom} className="flex items-center gap-2">
                <span className="h-1 w-4 rounded-full" style={{ background: couleur }} />{nom}
              </span>
            ))}
          </div>
          <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_19rem]">
            <div className="grid gap-4 md:grid-cols-2">
              {Object.entries(series).map(([nom, points]) => (
                <PetitGraphe key={nom} nom={nom} points={points} alertes={alertes.filter((a) => a.actif === nom)} />
              ))}
            </div>
            <Carte titre={`Alertes (${alertes.length})`} className="xl:sticky xl:top-20">
              <ul className="max-h-[32rem] overflow-auto" aria-live="polite">
                {alertes.map((a) => (
                  <li key={`${a.actif}-${a.date}`} className="border-b border-trait py-2.5 last:border-0">
                    <div className="flex justify-between gap-2 text-sm font-medium">
                      <span className="truncate">{a.actif}</span>
                      <span className="font-normal tabular-nums text-encre2">{jour(a.date, true)}</span>
                    </div>
                    <div className="mt-0.5 flex justify-between gap-2 text-sm">
                      <Position sens={a.type} />
                      <span className="tabular-nums text-encre2">écart {nombre(a.ecart, 2, true)} %</span>
                    </div>
                  </li>
                ))}
              </ul>
              {alertes.length === 0 && <p className="text-sm text-encre2">Aucun changement de position pour l’instant.</p>}
            </Carte>
          </div>
        </>
      )}
    </>
  );
}
