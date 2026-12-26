import { BarChart, LineChart, ScatterChart } from 'echarts/charts';
import {
  AriaComponent,
  AxisPointerComponent,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
} from 'echarts/components';
import * as echarts from 'echarts/core';
import { CanvasRenderer } from 'echarts/renderers';
import type { EChartsOption } from 'echarts';
import { createContext, useContext, useEffect, useRef } from 'react';

echarts.use([
  BarChart, LineChart, ScatterChart, AriaComponent, AxisPointerComponent, DataZoomComponent,
  GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent,
  CanvasRenderer,
]);

const CLAIR = {
  surface: '#f8fbf8', encre: '#0b2a23', encre2: '#4b655c', grille: '#dbe5dd', axe: '#a9bdb1', vedette: '#0c6b55', fond: '#e6eee7',
  prix: '#7d918a', courte: '#257de0', longue: '#f47230', bas: '#00b894', haut: '#6a4ce2',
  hausse: '#008a17', baisse: '#dc3c3d', volume: '#9cc4b3',
  series: ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2', '#ec4647'],
};
const SOMBRE: typeof CLAIR = {
  surface: '#0f2a24', encre: '#eef5ef', encre2: '#9bb5ab', grille: '#1f3f37', axe: '#3a5c52', vedette: '#ffc83d', fond: '#071c18',
  prix: '#8fa79e', courte: '#338ced', longue: '#e76624', bas: '#00a888', haut: '#9887ef',
  hausse: '#0aac23', baisse: '#eb6263', volume: '#2f6b5c',
  series: ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'],
};
export type Couleurs = typeof CLAIR;

export const ThemeSombre = createContext(false);
export const useCouleurs = (): Couleurs => (useContext(ThemeSombre) ? SOMBRE : CLAIR);

const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.'];

/** Date au format AAAA-MM-JJ, lue en heure locale pour ne jamais décaler d'un jour. */
export const instant = (date: string) => new Date(`${date}T00:00:00`).getTime();

export function axeTemps(c: Couleurs) {
  return {
    type: 'time' as const,
    axisLine: { lineStyle: { color: c.axe } },
    axisTick: { show: false },
    splitLine: { show: false },
    axisLabel: {
      color: c.encre2,
      hideOverlap: true,
      formatter: (valeur: number) => {
        const d = new Date(valeur);
        return d.getDate() === 1 ? MOIS[d.getMonth()] : `${d.getDate()} ${MOIS[d.getMonth()]}`;
      },
    },
  };
}

export function axeValeurs(c: Couleurs, unite: string) {
  return {
    type: 'value' as const,
    scale: true,
    name: unite,
    nameTextStyle: { color: c.encre2, align: 'left' as const, padding: [0, 0, 4, -36] },
    axisLabel: { color: c.encre2, formatter: (v: number) => v.toLocaleString('fr-FR') },
    splitLine: { lineStyle: { color: c.grille } },
  };
}

export function bulle(c: Couleurs) {
  return {
    trigger: 'axis' as const,
    backgroundColor: c.surface,
    borderColor: c.grille,
    textStyle: { color: c.encre, fontSize: 12 },
    axisPointer: { type: 'line' as const, lineStyle: { color: c.axe, type: 'solid' as const } },
    confine: true,
  };
}

/** Les noms viennent des fichiers importés : on neutralise tout HTML dans les bulles. */
export const proteger = (texte: string) =>
  texte.replace(/[&<>"]/g, (s) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[s]!);

export function Graphique(props: {
  option: EChartsOption;
  hauteur: number;
  description: string;
  anime?: boolean;
}) {
  const { option, hauteur, description, anime = true } = props;
  const zone = useRef<HTMLDivElement>(null);
  const graphe = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    const instance = echarts.init(zone.current!);
    graphe.current = instance;
    const observateur = new ResizeObserver(() => instance.resize());
    observateur.observe(zone.current!);
    return () => {
      observateur.disconnect();
      instance.dispose();
    };
  }, []);

  useEffect(() => {
    const reduit = matchMedia('(prefers-reduced-motion: reduce)').matches;
    graphe.current?.setOption(
      {
        animation: anime && !reduit,
        animationDuration: 500,
        animationDurationUpdate: 250,
        textStyle: { fontFamily: "'Geist Variable', system-ui, sans-serif" },
        ...option,
      },
      { replaceMerge: ['series'] },
    );
  }, [option, anime]);

  return <div ref={zone} role="img" aria-label={description} style={{ height: hauteur }} />;
}
