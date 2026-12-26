import type { EChartsOption } from 'echarts';
import { Check } from 'lucide-react';
import { useMemo, useState } from 'react';
import { jour, nombre, useApi, type Anomalies, type Config, type Experience, type JourAnalyse } from '../api';
import { Attente, Carte, ChoixActif, Curseur, Erreur, Tableau, Titre } from '../composants';
import { axeTemps, axeValeurs, bulle, Graphique, instant, useCouleurs, type Couleurs } from '../Graphique';

const MODELE = 'Modèle IA';
const REGLE = 'Règle simple';

/** Disque violet pour le modèle, anneau vert pour la règle : les deux se superposent. */
function marques(jours: JourAnalyse[], place: (j: JourAnalyse) => [number, number], c: Couleurs) {
  const serie = (name: string, garder: (j: JourAnalyse) => boolean, symbolSize: number, itemStyle: object, z: number) => ({
    name, type: 'scatter' as const, symbolSize, itemStyle, z,
    data: jours.filter(garder).map((j) => ({ value: place(j), name: j.date })),
  });
  return [
    serie(REGLE, (j) => j.signale_regle, 18, { color: 'transparent', borderColor: c.bas, borderWidth: 2.5 }, 5),
    serie(MODELE, (j) => j.signale_modele, 10, { color: c.haut, borderColor: c.surface, borderWidth: 1 }, 6),
  ];
}

const Oui = () => <Check size={16} className="ml-auto" aria-label="oui" />;
const Non = () => <span className="text-encre2">–</span>;
const taux = (trouvees: number, total: number) => `${trouvees} sur ${total}`;

export default function PageAnomalies(props: {
  config: Config;
  noms: string[];
  actif: string;
  changerActif: (a: string) => void;
  version: number;
}) {
  const { actif } = props;
  const c = useCouleurs();
  const [part, setPart] = useState(Math.min(15, Math.max(1, Math.round(props.config.part_anomalies))));
  const { donnees, erreur } = useApi<Anomalies>(
    `/api/anomalies?actif=${encodeURIComponent(actif)}&part=${part}`,
    props.version,
  );
  const { donnees: experience, erreur: echec } = useApi<Experience>('/api/experience');

  const options = useMemo<{ nuage: EChartsOption; courbe: EChartsOption } | null>(() => {
    if (!donnees?.suffisant) return null;
    const { jours } = donnees;
    const legende = { bottom: 0, itemWidth: 12, itemHeight: 12, textStyle: { color: c.encre2 }, data: [MODELE, REGLE] };
    const detail = (date: string) => {
      const j = jours.find((k) => k.date === date);
      if (!j) return '';
      return [
        `<b>${jour(j.date)}</b>`,
        `Variation : ${nombre(j.variation, 2, true)} %`,
        `Volume : ${nombre(j.volume_relatif)} fois l’habituel`,
        `Score du modèle : ${nombre(j.score_modele)}`,
        `Score de la règle : ${nombre(j.score_regle, 1)}`,
      ].join('<br>');
    };
    const parInstant = new Map(jours.map((j) => [instant(j.date), j.date]));
    return {
      nuage: {
        grid: { left: 48, right: 20, top: 34, bottom: 74 },
        legend: legende,
        tooltip: { ...bulle(c), trigger: 'item', formatter: (e) => detail((e as unknown as { name: string }).name) },
        xAxis: { ...axeValeurs(c, 'Variation du prix (%)'), scale: false, nameLocation: 'middle', nameGap: 28,
          nameTextStyle: { color: c.encre2 }, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false } },
        yAxis: { ...axeValeurs(c, 'Volume relatif (1 = habituel)'), scale: false, axisLine: { show: false, onZero: false }, axisTick: { show: false } },
        series: [
          { name: 'Jour', type: 'scatter', symbolSize: 7, color: c.prix, itemStyle: { opacity: 0.55 },
            data: jours.map((j) => ({ value: [j.variation, j.volume_relatif], name: j.date })) },
          ...marques(jours, (j) => [j.variation, j.volume_relatif], c),
        ],
      },
      courbe: {
        grid: { left: 48, right: 20, top: 34, bottom: 60 },
        legend: legende,
        tooltip: { ...bulle(c), formatter: (e) => detail(parInstant.get((e as unknown as { value: [number, number] }[])[0].value[0]) ?? '') },
        xAxis: axeTemps(c),
        yAxis: axeValeurs(c, 'Prix'),
        series: [
          { name: 'Prix', type: 'line', showSymbol: false, color: c.prix, lineStyle: { width: 1.5 },
            data: jours.map((j) => [instant(j.date), j.prix]) },
          ...marques(jours, (j) => [instant(j.date), j.prix], c),
        ],
      },
    };
  }, [donnees, c]);

  const signales = donnees?.jours.filter((j) => j.signale_modele || j.signale_regle) ?? [];
  return (
    <>
      <Titre
        titre="Anomalies : jours inhabituels"
        texte="Un modèle d’apprentissage automatique (Isolation Forest, scikit-learn) repère les jours qui se distinguent par leur variation et leur volume. Une règle statistique simple sert de comparaison."
      >
        <div className="flex flex-wrap items-end gap-6">
          <ChoixActif actifs={props.noms} actif={actif} changer={props.changerActif} />
          <Curseur nom="Part de jours signalés" valeur={part} changer={setPart} min={1} max={15} pas={1} />
        </div>
      </Titre>
      {erreur && <Erreur message={erreur} />}
      {!donnees && !erreur && <Attente />}
      {donnees && !donnees.suffisant && (
        <Erreur message={`Historique insuffisant : ${donnees.jours.length} jour(s) exploitable(s), il en faut ${donnees.minimum}. Le modèle n’est pas utilisé.`} />
      )}
      {donnees && options && (
        <>
          <p className="mb-5 max-w-3xl">
            Pour <strong className="font-semibold">{donnees.actif}</strong>, chaque méthode signale{' '}
            {donnees.nb_signales > 1 ? `les ${donnees.nb_signales} jours les plus inhabituels` : 'le jour le plus inhabituel'} sur {donnees.jours.length}.{' '}
            {donnees.nb_communs === 0 ? 'Elles n’ont aucun jour en commun.' : `Elles sont d’accord sur ${donnees.nb_communs}.`}
          </p>
          <div className="grid gap-4 xl:grid-cols-2">
            <Carte titre="Chaque point est un jour" aide="Plus un point est à l’écart du groupe, plus le jour est inhabituel.">
              <Graphique option={options.nuage} hauteur={360} description={`Variation et volume relatif de chaque jour pour ${donnees.actif}`} />
            </Carte>
            <Carte titre="Où se trouvent ces jours" aide="Les mêmes jours, replacés sur la courbe des prix.">
              <Graphique option={options.courbe} hauteur={360} description={`Jours inhabituels sur la courbe de prix de ${donnees.actif}`} />
            </Carte>
          </div>
          <Carte className="mt-4" titre="Jours signalés" aide="« Inhabituel » ne veut pas dire « faux », et n’annonce rien pour la suite.">
            <Tableau
              hauteur={360}
              entetes={['Date', 'Prix', 'Variation (%)', 'Volume relatif', MODELE, REGLE]}
              lignes={signales.map((j) => [
                jour(j.date), nombre(j.prix), nombre(j.variation, 2, true), nombre(j.volume_relatif),
                j.signale_modele ? <Oui /> : <Non />, j.signale_regle ? <Oui /> : <Non />,
              ])}
            />
          </Carte>
        </>
      )}
      <Carte
        className="mt-4"
        titre="Le modèle fait-il mieux que la règle simple ?"
        aide="Des anomalies sont cachées dans des séries simulées, puis on compte celles que chaque méthode retrouve."
      >
        {echec && <Erreur message={echec} />}
        {!experience && !echec && <p role="status" className="py-6 text-sm text-encre2">Expérience en cours, environ 15 secondes la première fois…</p>}
        {experience && (
          <>
            <Tableau
              entetes={['Anomalie cachée', MODELE, REGLE]}
              lignes={[
                ...experience.types.map((t) => [t.nom, taux(t.modele, t.total), taux(t.regle, t.total)]),
                [<strong className="font-semibold">Total</strong>, <strong className="font-semibold">{taux(experience.modele, experience.nb_cachees)}</strong>,
                  <strong className="font-semibold">{taux(experience.regle, experience.nb_cachees)}</strong>],
              ]}
            />
            <p className="mt-3 text-sm text-encre2">
              {experience.nb_series} séries testées. Chaque méthode signale autant de jours qu’il y a d’anomalies cachées, pour une comparaison équitable.
            </p>
          </>
        )}
      </Carte>
    </>
  );
}
