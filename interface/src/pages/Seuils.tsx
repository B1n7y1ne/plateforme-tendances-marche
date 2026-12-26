import type { EChartsOption } from 'echarts';
import { useMemo } from 'react';
import { jour, nombre, useApi, type Analyse, type Comparaison, type Config, type Signal } from '../api';
import { Attente, Carte, ChoixActif, Curseur, Erreur, Position, Tableau, Titre } from '../composants';
import { axeTemps, axeValeurs, bulle, Graphique, instant, useCouleurs } from '../Graphique';

function phraseConfirmes({ nb_bas, nb_confirmes }: Comparaison) {
  if (nb_confirmes === 0) return nb_bas === 1 ? 'Il n’est pas confirmé' : 'Aucun n’est confirmé';
  if (nb_confirmes === nb_bas) return nb_bas === 1 ? 'Il est confirmé' : 'Tous sont confirmés';
  return nb_confirmes === 1 ? 'Un seul est confirmé' : `Parmi eux, ${nb_confirmes} sont confirmés`;
}

export default function PageSeuils(props: {
  config: Config;
  noms: string[];
  actif: string;
  changerActif: (a: string) => void;
  seuils: { a: number; b: number };
  changer: (s: { a: number; b: number }) => void;
  version: number;
}) {
  const { seuils, actif, config } = props;
  const c = useCouleurs();
  const { donnees: toutes, erreur } = useApi<Record<string, Comparaison>>(
    `/api/comparaison?seuil_a=${seuils.a}&seuil_b=${seuils.b}`,
    props.version,
  );
  const { donnees: analyse } = useApi<Analyse>(
    `/api/analyse?actif=${encodeURIComponent(actif)}&seuil=${seuils.a}`,
    props.version,
  );
  const comparaison = toutes?.[actif];

  const ecarts = useMemo<EChartsOption | null>(() => {
    if (!comparaison || !analyse || analyse.resume.actif !== actif) return null;
    const { seuil_bas: bas, seuil_haut: haut } = comparaison;
    const marques = (signaux: Signal[], nom: string, couleur: string, taille: number, plein: boolean) => ({
      name: nom,
      type: 'scatter' as const,
      z: plein ? 6 : 5,
      color: couleur,
      symbolSize: taille,
      itemStyle: plein
        ? { color: couleur, borderColor: c.surface, borderWidth: 1.5 }
        : { color: c.surface, borderColor: couleur, borderWidth: 2.5 },
      data: signaux.map((s) => ({
        value: [instant(s.date), s.ecart],
        symbol: 'triangle',
        symbolRotate: s.type === 'haussier' ? 0 : 180,
      })),
    });
    const ligne = (valeur: number, couleur: string) => ({ yAxis: valeur, lineStyle: { color: couleur, width: 1.25, type: 'solid' as const } });
    return {
      grid: { left: 48, right: 16, top: 34, bottom: 62 },
      legend: { bottom: 0, textStyle: { color: c.encre2 }, itemWidth: 12, itemHeight: 10,
        data: [`Signaux à ${nombre(bas, 1)} %`, `Signaux à ${nombre(haut, 1)} %`].map((name) => ({ name, icon: 'triangle' })) },
      tooltip: {
        ...bulle(c),
        formatter: (elements) => {
          const x = (elements as unknown as { value: [number, number] }[])[0].value[0];
          const p = analyse.points.find((q) => instant(q.date) === x);
          if (!p) return '';
          const lignes = [`<b>${jour(p.date)}</b>`, `Écart : ${nombre(p.ecart, 2, true)}${p.ecart === null ? '' : ' %'}`];
          for (const [liste, s] of [[comparaison.signaux_bas, bas], [comparaison.signaux_haut, haut]] as const) {
            const signal = liste.find((q) => q.date === p.date);
            if (signal) lignes.push(`Signal ${signal.type} à ${nombre(s, 1)} %`);
          }
          return lignes.join('<br>');
        },
      },
      xAxis: { ...axeTemps(c), axisLine: { onZero: false, lineStyle: { color: c.axe } } },
      yAxis: { ...axeValeurs(c, 'Écart (%)'), scale: false },
      series: [
        {
          name: 'Écart', type: 'line', showSymbol: false, color: c.encre2, lineStyle: { width: 1.5 },
          data: analyse.points.map((p) => [instant(p.date), p.ecart]),
          markLine: {
            symbol: 'none', silent: true, label: { show: false },
            data: [ligne(bas, c.bas), ligne(-bas, c.bas), ligne(haut, c.haut), ligne(-haut, c.haut)],
          },
        },
        marques(comparaison.signaux_haut, `Signaux à ${nombre(haut, 1)} %`, c.haut, 13, true),
        // Un seul jeu de marques si les deux seuils sont égaux.
        ...(bas === haut ? [] : [marques(comparaison.signaux_bas, `Signaux à ${nombre(bas, 1)} %`, c.bas, 19, false)]),
      ],
    };
  }, [comparaison, analyse, actif, c]);

  const barres = useMemo<EChartsOption | null>(() => {
    if (!toutes) return null;
    const noms = Object.keys(toutes);
    const { seuil_bas: bas, seuil_haut: haut } = toutes[noms[0]];
    const serie = (nom: string, cle: 'nb_bas' | 'nb_haut', couleur: string) => ({
      name: nom, type: 'bar' as const, color: couleur, barMaxWidth: 26, barGap: '10%',
      itemStyle: { borderRadius: [4, 4, 0, 0] },
      label: { show: noms.length <= 8, position: 'top' as const, color: c.encre },
      data: noms.map((n) => toutes[n][cle]),
    });
    return {
      grid: { left: 40, right: 12, top: 34, bottom: 62 },
      legend: { bottom: 0, textStyle: { color: c.encre2 }, itemWidth: 12, itemHeight: 10 },
      tooltip: { ...bulle(c), axisPointer: { type: 'shadow' } },
      xAxis: { type: 'category', data: noms, axisTick: { show: false }, axisLine: { lineStyle: { color: c.axe } },
        axisLabel: { color: c.encre2, width: 64, overflow: 'break', interval: noms.length <= 8 ? 0 : 'auto' } },
      yAxis: { ...axeValeurs(c, 'Signaux (nombre)'), scale: false, minInterval: 1 },
      series: [
        serie(`Seuil bas, ${nombre(bas, 1)} %`, 'nb_bas', c.bas),
        serie(`Seuil haut, ${nombre(haut, 1)} %`, 'nb_haut', c.haut),
      ],
    };
  }, [toutes, c]);

  const aEstBas = seuils.a <= seuils.b;
  return (
    <>
      <Titre titre="Comparaison de deux seuils" texte="Un signal n’est retenu que si l’écart entre les deux moyennes dépasse le seuil. Déplacez les curseurs pour voir l’effet.">
        <div className="flex flex-wrap items-end gap-6">
          <ChoixActif actifs={props.noms} actif={actif} changer={props.changerActif} />
          <Curseur nom="Premier seuil" valeur={seuils.a} couleur={aEstBas ? c.bas : c.haut} changer={(a) => props.changer({ ...seuils, a })} />
          <Curseur nom="Second seuil" valeur={seuils.b} couleur={aEstBas ? c.haut : c.bas} changer={(b) => props.changer({ ...seuils, b })} />
        </div>
      </Titre>
      {erreur && <Erreur message={erreur} />}
      {!toutes && !erreur && <Attente />}
      {comparaison && toutes && (
        <>
          <p className="mb-5 max-w-3xl">
            Pour <strong className="font-semibold">{actif}</strong>, {comparaison.nb_bas === 0 ? 'aucun signal n’apparaît' : `${comparaison.nb_bas} ${comparaison.nb_bas > 1 ? 'signaux apparaissent' : 'signal apparaît'}`}{' '}
            au seuil de {nombre(comparaison.seuil_bas, 1)} %.
            {comparaison.nb_bas > 0 && <> {phraseConfirmes(comparaison)} au seuil de {nombre(comparaison.seuil_haut, 1)} %</>}
            {comparaison.retard_moyen !== null && <>, avec {nombre(comparaison.retard_moyen, 1)} observation{comparaison.retard_moyen >= 2 ? 's' : ''} de retard en moyenne</>}
            {comparaison.nb_bas > 0 && '.'}
          </p>
          {analyse?.resume.serie_trop_courte && (
            <Erreur message={`Série trop courte : il faut ${config.moyenne_longue} relevés pour calculer l’écart entre les deux moyennes.`} />
          )}
          {ecarts && !analyse?.resume.serie_trop_courte && (
            <Carte titre="Écart entre les deux moyennes" aide="Les lignes horizontales marquent les deux seuils, à la hausse et à la baisse.">
              <Graphique option={ecarts} hauteur={360} description={`Écart entre les moyennes de ${actif} et signaux aux deux seuils`} />
            </Carte>
          )}
          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            {barres && (
              <Carte titre="Nombre de signaux par actif">
                <Graphique option={barres} hauteur={320} description="Nombre de signaux par actif sous chaque seuil" />
              </Carte>
            )}
            <Carte titre={`Devenir des signaux à ${nombre(comparaison.seuil_bas, 1)} %`} aide={`Confirmé : le seuil de ${nombre(comparaison.seuil_haut, 1)} % est franchi avant le signal suivant.`}>
              <Tableau
                hauteur={310}
                vide="Aucun signal au seuil bas."
                entetes={['Date', 'Signal', 'Seuil haut', 'Retard (obs.)']}
                gauche={[1, 2]}
                lignes={comparaison.details.map((d) => [
                  jour(d.date), <Position sens={d.type} />,
                  d.confirme ? `Confirmé le ${jour(d.date_confirmation!, true)}` : <span className="text-encre2">Non retenu</span>,
                  d.retard ?? '–',
                ])}
              />
            </Carte>
          </div>
          <Carte className="mt-4" titre="Bilan par actif" aide={`Un signal est dit bref s’il s’inverse en moins de ${config.signal_bref} observations.`}>
            <Tableau
              entetes={['Actif', 'Seuil bas', 'Seuil haut', 'Confirmés', 'Non retenus', 'Brefs (bas)', 'Brefs (haut)', 'Retard moyen']}
              lignes={Object.entries(toutes).map(([nom, k]) => [
                nom, k.nb_bas, k.nb_haut, k.nb_confirmes, k.nb_non_retenus, k.brefs_bas, k.brefs_haut, nombre(k.retard_moyen, 1),
              ])}
            />
          </Carte>
        </>
      )}
    </>
  );
}
