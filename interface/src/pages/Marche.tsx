import { graphic } from 'echarts/core';
import type { EChartsOption } from 'echarts';
import { ArrowRight } from 'lucide-react';
import { useMemo } from 'react';
import { jour, nombre, type Marche } from '../api';
import { Bouton, Carte, Chiffre, Curseur, Position, Variation } from '../composants';
import { axeTemps, axeValeurs, bulle, Graphique, instant, proteger, useCouleurs } from '../Graphique';

/** Mini-courbe sans axe : elle montre seulement la forme de la série. */
function MiniCourbe({ serie }: { serie: number[] }) {
  if (serie.length < 2) return null;
  const min = Math.min(...serie);
  const etendue = Math.max(...serie) - min || 1;
  const trace = serie
    .map((v, i) => `${((i / (serie.length - 1)) * 200).toFixed(1)},${(44 - ((v - min) / etendue) * 40).toFixed(1)}`)
    .join(' ');
  return (
    <svg viewBox="0 0 200 48" preserveAspectRatio="none" className="h-12 w-full" aria-hidden>
      <polyline points={trace} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" strokeLinejoin="round" />
    </svg>
  );
}

export default function PageMarche(props: {
  marche: Marche;
  seuil: number;
  changerSeuil: (s: number) => void;
  actif: string;
  choisir: (actif: string) => void;
  ouvrir: (actif: string) => void;
}) {
  const { marche, seuil } = props;
  const c = useCouleurs();
  const dates = marche.actifs.flatMap((a) => a.dates).sort();
  const vedette = marche.actifs.find((a) => a.actif === props.actif) ?? marche.actifs[0];

  const grand = useMemo<EChartsOption>(
    () => ({
      grid: { left: 0, right: 0, top: 16, bottom: 28 },
      tooltip: { ...bulle(c), valueFormatter: (v) => nombre(v as number) },
      xAxis: { ...axeTemps(c), axisLabel: { ...axeTemps(c).axisLabel, alignMinLabel: 'left', alignMaxLabel: 'right', margin: 10 } },
      yAxis: {
        type: 'value',
        scale: true,
        splitNumber: 3,
        splitLine: { lineStyle: { color: c.grille } },
        axisLabel: { inside: true, align: 'left', verticalAlign: 'bottom', margin: 16, color: c.encre2, backgroundColor: c.fond, padding: [2, 5], borderRadius: 4, formatter: (v: number) => v.toLocaleString('fr-FR') },
        z: 3,
      },
      series: [
        {
          id: 'vedette',
          name: vedette.actif.slice(0, 40).replace(/[<>&]/g, ''),
          type: 'line',
          showSymbol: false,
          color: c.vedette,
          lineStyle: { width: 3.5, join: 'round' },
          areaStyle: {
            origin: 'start',
            color: new graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: `${c.vedette}59` },
              { offset: 1, color: `${c.vedette}00` },
            ]),
          },
          data: vedette.serie.map((v, k) => [instant(vedette.dates[k]), v]),
        },
      ],
    }),
    [vedette, c],
  );

  const compare = useMemo<EChartsOption>(() => {
    // Un prix de départ nul empêche le calcul en base 100.
    const traces = marche.actifs.filter((a) => a.serie[0] > 0).slice(0, 8);
    return {
      grid: { left: 44, right: 118, top: 34, bottom: 28 },
      tooltip: {
        ...bulle(c),
        formatter: (elements) => {
          const liste = elements as unknown as { seriesName: string; marker: string; value: [number, number] }[];
          const lignes = [...liste]
            .sort((a, b) => b.value[1] - a.value[1])
            .map((e) => `${e.marker}${proteger(e.seriesName)} <b>${nombre(e.value[1], 1)}</b>`);
          return `${new Date(liste[0].value[0]).toLocaleDateString('fr-FR')}<br>${lignes.join('<br>')}`;
        },
      },
      xAxis: axeTemps(c),
      yAxis: axeValeurs(c, 'Indice (base 100)'),
      series: traces.map((a, i) => ({
        name: a.actif,
        type: 'line',
        showSymbol: false,
        lineStyle: { width: 2.5 },
        color: c.series[i],
        data: a.serie.map((v, k) => [instant(a.dates[k]), (v / a.serie[0]) * 100]),
        endLabel: { show: true, formatter: a.actif.slice(0, 16), color: c.encre, fontSize: 12, distance: 8 },
        labelLayout: { moveOverlap: 'shiftY' },
        emphasis: { focus: 'series' },
      })),
    };
  }, [marche, c]);

  return (
    <>
      <section aria-label="Actif affiché">
        <div className="flex flex-wrap items-end justify-between gap-x-10 gap-y-5">
          <h1 className="affiche min-w-0 text-6xl [overflow-wrap:anywhere] sm:text-8xl xl:text-[9rem]">{vedette.actif}</h1>
          <div className="flex items-end gap-6 sm:pb-2">
            <div>
              <div className="affiche text-5xl sm:text-7xl">{nombre(vedette.prix)}</div>
              <div className="mt-2 flex items-center gap-4">
                <span className="font-semibold"><Variation valeur={vedette.variation} /></span>
                <Position sens={vedette.position} vide={vedette.serie_trop_courte ? 'Série trop courte' : 'Indéterminée'} />
              </div>
            </div>
            <Bouton onClick={() => props.ouvrir(vedette.actif)}>
              Analyser <ArrowRight size={17} aria-hidden />
            </Bouton>
          </div>
        </div>
        {/* Le graphique dépasse les marges pour occuper toute la largeur de l'écran. */}
        <div className="relative left-1/2 mt-4 w-screen -translate-x-1/2">
          <Graphique option={grand} hauteur={380} description={`Prix de ${vedette.actif}, du ${jour(vedette.dates[0])} au ${jour(vedette.date)}`} />
        </div>
      </section>

      <div className="mt-6 grid auto-cols-[minmax(12.5rem,1fr)] grid-flow-col gap-2 overflow-x-auto pb-2" role="group" aria-label="Choisir un actif">
        {marche.actifs.map((a) => {
          const choisi = a.actif === vedette.actif;
          return (
            <button
              key={a.actif}
              type="button"
              aria-pressed={choisi}
              onClick={() => props.choisir(a.actif)}
              className={`min-w-0 rounded-2xl p-5 text-left transition-colors ${choisi ? 'bg-vif text-vif-encre' : 'bg-surface hover:bg-creux'}`}
            >
              <div className="affiche truncate py-0.5 text-2xl">{a.actif}</div>
              <div className="mt-1 flex items-baseline justify-between gap-2 text-sm">
                <span className="font-semibold tabular-nums">{nombre(a.prix)}</span>
                {choisi ? <span className="tabular-nums">{nombre(a.variation, 2, true)}{a.variation === null ? '' : ' %'}</span> : <Variation valeur={a.variation} />}
              </div>
              <div className={`mt-4 ${choisi ? '' : 'text-encre2'}`}><MiniCourbe serie={a.serie} /></div>
              <div className={`mt-3 text-sm ${choisi ? '' : 'text-encre2'}`}>{a.nb_signaux} {a.nb_signaux > 1 ? 'signaux' : 'signal'}</div>
            </button>
          );
        })}
      </div>

      <div className="mt-14 flex flex-wrap items-end justify-between gap-x-12 gap-y-8">
        <Chiffre valeur={marche.actifs.length} legende="actifs suivis" />
        <Chiffre valeur={nombre(marche.nb_valides, 0)} legende="relevés valides" />
        <Chiffre valeur={marche.nb_rejets} legende="lignes rejetées" />
        <Chiffre valeur={marche.actifs.reduce((s, a) => s + a.nb_signaux, 0)} legende={`signaux au seuil de ${nombre(seuil, 1)}\u00a0%`} />
        <Curseur nom="Seuil des signaux" valeur={seuil} changer={props.changerSeuil} />
      </div>

      <Carte
        className="mt-10"
        titre="Évolutions comparées"
        aide={`Chaque actif part de 100 à son premier relevé. Du ${jour(dates[0])} au ${jour(dates[dates.length - 1])}, source : ${marche.source}${marche.demo ? ' (données de démonstration fictives)' : ''}.${marche.actifs.length > 8 ? ' Les 8 premiers actifs sont affichés.' : ''}`}
      >
        <Graphique option={compare} hauteur={400} description="Évolution des actifs en base 100" />
      </Carte>
    </>
  );
}
