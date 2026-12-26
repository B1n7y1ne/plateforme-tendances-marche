import type { EChartsOption } from 'echarts';
import { useMemo } from 'react';
import { jour, nombre, useApi, type Analyse, type Config, type Sens } from '../api';
import { Attente, Carte, Chiffre, ChoixActif, Curseur, Erreur, Position, Tableau, Titre, Variation } from '../composants';
import { axeTemps, axeValeurs, bulle, Graphique, instant, useCouleurs } from '../Graphique';

export default function PageActif(props: {
  config: Config;
  noms: string[];
  actif: string;
  changerActif: (a: string) => void;
  seuil: number;
  changerSeuil: (s: number) => void;
  version: number;
}) {
  const { config, actif, seuil } = props;
  const c = useCouleurs();
  const { donnees, erreur } = useApi<Analyse>(
    `/api/analyse?actif=${encodeURIComponent(actif)}&seuil=${seuil}`,
    props.version,
  );

  const option = useMemo<EChartsOption | null>(() => {
    if (!donnees) return null;
    const { points, signaux } = donnees;
    const parDate = new Map(points.map((p) => [instant(p.date), p]));
    const courbe = (cle: 'prix' | 'mm_courte' | 'mm_longue', nom: string, couleur: string, epaisseur: number) => ({
      name: nom,
      type: 'line' as const,
      showSymbol: false,
      color: couleur,
      lineStyle: { width: epaisseur },
      data: points.map((p) => [instant(p.date), p[cle]]),
    });
    const marques = (sens: Sens, nom: string, couleur: string) => ({
      name: nom,
      type: 'scatter' as const,
      symbol: 'triangle',
      symbolRotate: sens === 'haussier' ? 0 : 180,
      symbolSize: 14,
      z: 5,
      itemStyle: { color: couleur, borderColor: c.surface, borderWidth: 2 },
      data: signaux.filter((s) => s.type === sens).map((s) => [instant(s.date), s.mm_courte]),
    });
    // Mêmes bornes pour les deux graphiques : chaque barre reste sous son point.
    const demiJour = 43_200_000;
    const bornes = { containShape: false, min: instant(points[0].date) - demiJour, max: instant(points[points.length - 1].date) + demiJour };
    return {
      legend: { bottom: 42, icon: 'path://M0 0H12V3H0Z', itemWidth: 12, itemHeight: 10, textStyle: { color: c.encre2 },
        data: ['Prix', `Moyenne ${config.moyenne_courte}`, `Moyenne ${config.moyenne_longue}`,
          { name: 'Signal haussier', icon: 'triangle', itemStyle: {} },
          { name: 'Signal baissier', icon: 'path://M0 0L10 0L5 9Z' }] },
      grid: [
        { left: 56, right: 16, top: 34, height: 270 },
        { left: 56, right: 16, top: 362, height: 80 },
      ],
      tooltip: {
        ...bulle(c),
        formatter: (elements) => {
          const x = (elements as unknown as { value: [number, number] }[])[0].value[0];
          const p = parDate.get(x);
          if (!p) return '';
          const signal = signaux.find((s) => s.date === p.date);
          return [
            `<b>${jour(p.date)}</b>`,
            `Prix : ${nombre(p.prix)} (${nombre(p.variation, 2, true)}${p.variation === null ? '' : ' %'})`,
            `Moyenne ${config.moyenne_courte} : ${nombre(p.mm_courte)}`,
            `Moyenne ${config.moyenne_longue} : ${nombre(p.mm_longue)}`,
            `Écart : ${nombre(p.ecart, 2, true)}${p.ecart === null ? '' : ' %'}`,
            `Volume : ${nombre(p.volume, 0)}`,
            ...(signal ? [`<b>Signal ${signal.type}</b>`] : []),
          ].join('<br>');
        },
      },
      axisPointer: { link: [{ xAxisIndex: 'all' }] },
      xAxis: [
        { ...axeTemps(c), ...bornes, gridIndex: 0 },
        { ...axeTemps(c), ...bornes, gridIndex: 1, axisLabel: { show: false } },
      ],
      yAxis: [
        { ...axeValeurs(c, 'Prix'), gridIndex: 0 },
        { ...axeValeurs(c, 'Volume (unités)'), scale: false, gridIndex: 1, splitNumber: 2 },
      ],
      dataZoom: [
        { type: 'inside', xAxisIndex: [0, 1], zoomOnMouseWheel: 'ctrl' },
        { type: 'slider', xAxisIndex: [0, 1], height: 22, bottom: 8, borderColor: c.grille, brushSelect: false,
          fillerColor: `${c.vedette}26`, handleStyle: { color: c.surface, borderColor: c.vedette }, moveHandleStyle: { color: c.axe },
          dataBackground: { lineStyle: { color: c.axe }, areaStyle: { color: c.grille } },
          selectedDataBackground: { lineStyle: { color: c.vedette }, areaStyle: { color: c.vedette, opacity: 0.12 } },
          labelFormatter: (v: number) => new Date(v).toLocaleDateString('fr-FR'), textStyle: { color: c.encre2 } },
      ],
      series: [
        courbe('prix', 'Prix', c.prix, 1.25),
        courbe('mm_courte', `Moyenne ${config.moyenne_courte}`, c.courte, 2),
        courbe('mm_longue', `Moyenne ${config.moyenne_longue}`, c.longue, 2),
        marques('haussier', 'Signal haussier', c.hausse),
        marques('baissier', 'Signal baissier', c.baisse),
        { name: 'Volume', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, color: c.volume, barMaxWidth: 8,
          data: points.map((p) => [instant(p.date), p.volume]) },
      ],
    };
  }, [donnees, config, c]);

  const r = donnees?.resume;
  return (
    <>
      <Titre titre="Analyse d’un actif" texte="Prix, moyennes mobiles et changements de position de la moyenne courte par rapport à la longue.">
        <div className="flex flex-wrap items-end gap-6">
          <ChoixActif actifs={props.noms} actif={actif} changer={props.changerActif} />
          <Curseur nom="Seuil des signaux" valeur={seuil} changer={props.changerSeuil} />
        </div>
      </Titre>
      {erreur && <Erreur message={erreur} />}
      {!donnees && !erreur && <Attente />}
      {donnees && r && option && (
        <>
          <div className="mb-6 flex flex-wrap gap-x-12 gap-y-4">
            <Chiffre valeur={nombre(r.prix)} legende={`dernier prix, le ${jour(r.date)}`} />
            <Chiffre valeur={<Variation valeur={r.variation_totale} decimales={1} />} legende="sur la période" />
            <Chiffre valeur={`${nombre(r.minimum)} – ${nombre(r.maximum)}`} legende="minimum et maximum" />
            <Chiffre valeur={r.variations_notables} legende={`variations d’au moins ${nombre(config.variation_notable, 0)} %`} />
          </div>
          {r.serie_trop_courte && (
            <Erreur message={`Série trop courte : ${r.nb_releves} relevé(s) disponibles, il en faut ${config.moyenne_longue} pour calculer la moyenne longue. Aucun signal n’est produit.`} />
          )}
          <Carte titre={r.actif} aide="Glissez la barre du bas pour zoomer sur une période.">
            <Graphique option={option} hauteur={530} description={`Prix, moyennes mobiles et volumes de ${actif}`} />
          </Carte>
          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            <Carte titre={`Signaux (${donnees.signaux.length})`} aide="La durée est le nombre d’observations avant le signal suivant.">
              <Tableau
                hauteur={340}
                vide="Aucun changement de position à ce seuil."
                entetes={['Date', 'Signal', 'Prix', 'Écart (%)', 'Durée']}
                gauche={[1]}
                lignes={[...donnees.signaux].reverse().map((s) => [
                  jour(s.date), <Position sens={s.type} />, nombre(s.prix), nombre(s.ecart, 2, true),
                  s.duree === null ? 'en cours' : s.duree,
                ])}
              />
            </Carte>
            <Carte titre="Relevés et calculs" aide="« n. c. » signifie non calculable : historique insuffisant ou valeur précédente nulle.">
              <Tableau
                hauteur={340}
                entetes={['Date', 'Prix', 'Var. (%)', `Moy. ${config.moyenne_courte}`, `Moy. ${config.moyenne_longue}`, 'Volume']}
                lignes={[...donnees.points].reverse().map((p) => [
                  jour(p.date), nombre(p.prix), nombre(p.variation, 2, true), nombre(p.mm_courte), nombre(p.mm_longue), nombre(p.volume, 0),
                ])}
              />
            </Carte>
          </div>
        </>
      )}
    </>
  );
}
