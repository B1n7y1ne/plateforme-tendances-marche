import { useEffect, useState } from 'react';

export type Sens = 'haussier' | 'baissier';

export interface Point {
  date: string;
  prix: number;
  volume: number;
  variation: number | null;
  variation_volume: number | null;
  mm_courte: number | null;
  mm_longue: number | null;
  ecart: number | null;
}

export interface Signal {
  indice: number;
  date: string;
  type: Sens;
  prix: number;
  ecart: number;
  mm_courte: number;
  seuil: number;
  duree: number | null;
}

export interface Resume {
  actif: string;
  nb_releves: number;
  date: string;
  prix: number;
  variation: number | null;
  variation_totale: number | null;
  minimum: number;
  maximum: number;
  volume_moyen: number;
  position: Sens | null;
  serie_trop_courte: boolean;
  nb_signaux: number;
  dernier_signal: Signal | null;
  variations_notables: number;
}

export interface Config {
  moyenne_courte: number;
  moyenne_longue: number;
  seuil_a: number;
  seuil_b: number;
  variation_notable: number;
  signal_bref: number;
  part_anomalies: number;
}

export interface Marche {
  source: string;
  demo: boolean;
  nb_valides: number;
  nb_rejets: number;
  config: Config;
  actifs: (Resume & { dates: string[]; serie: number[] })[];
}

export interface Analyse {
  resume: Resume;
  points: Point[];
  signaux: Signal[];
}

export interface Comparaison {
  seuil_bas: number;
  seuil_haut: number;
  signaux_bas: Signal[];
  signaux_haut: Signal[];
  nb_bas: number;
  nb_haut: number;
  brefs_bas: number;
  brefs_haut: number;
  nb_confirmes: number;
  nb_non_retenus: number;
  retard_moyen: number | null;
  details: {
    date: string;
    type: Sens;
    duree: number | null;
    confirme: boolean;
    date_confirmation: string | null;
    retard: number | null;
  }[];
}

export interface Qualite {
  source: string;
  nb_lignes: number;
  nb_valides: number;
  par_actif: Record<string, number>;
  rejets: { ligne: number; actif: string; contenu: string; motif: string }[];
  trous: { actif: string; debut: string; fin: string; jours: number }[];
}

export interface JourAnalyse {
  date: string;
  prix: number;
  variation: number;
  volume_relatif: number;
  score_modele: number;
  score_regle: number;
  signale_modele: boolean;
  signale_regle: boolean;
}

export interface Anomalies {
  actif: string;
  suffisant: boolean;
  minimum: number;
  jours: JourAnalyse[];
  nb_signales: number;
  nb_communs: number;
}

export interface Experience {
  nb_series: number;
  nb_cachees: number;
  modele: number;
  regle: number;
  types: { nom: string; total: number; modele: number; regle: number }[];
}

export interface Fichier {
  nom: string;
  taille: number;
  modifie: number;
}

export interface Rapports {
  fichiers: Fichier[];
  nb_alertes: number;
  nouvelles?: unknown[];
}

/** Appelle l'API et transforme toute erreur en message lisible. */
export async function appeler<T>(url: string, options?: RequestInit): Promise<T> {
  let reponse: Response;
  try {
    reponse = await fetch(url, options);
  } catch (erreur) {
    if (erreur instanceof DOMException && erreur.name === 'AbortError') throw erreur;
    throw new Error('Le serveur ne répond pas. Relancez « python main.py web ».');
  }
  if (!reponse.ok) {
    const corps = await reponse.json().catch(() => null);
    throw new Error(
      typeof corps?.detail === 'string' ? corps.detail : `La demande a échoué (${reponse.status}).`,
    );
  }
  return reponse.json();
}

/**
 * Charge une adresse et la recharge quand elle change. Un court délai évite
 * d'envoyer une demande à chaque pixel parcouru par un curseur.
 */
export function useApi<T>(url: string | null, version = 0) {
  const [donnees, setDonnees] = useState<T | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  useEffect(() => {
    if (!url) return;
    const annulation = new AbortController();
    const minuterie = setTimeout(async () => {
      try {
        setDonnees(await appeler<T>(url, { signal: annulation.signal }));
        setErreur(null);
      } catch (e) {
        if (!annulation.signal.aborted) setErreur((e as Error).message);
      }
    }, 60);
    return () => {
      clearTimeout(minuterie);
      annulation.abort();
    };
  }, [url, version]);
  return { donnees, erreur };
}

export function nombre(valeur: number | null | undefined, decimales = 2, signe = false): string {
  if (valeur === null || valeur === undefined) return 'n. c.';
  return new Intl.NumberFormat('fr-FR', {
    minimumFractionDigits: decimales,
    maximumFractionDigits: decimales,
    signDisplay: signe ? 'exceptZero' : 'auto',
  }).format(valeur);
}

export function jour(date: string, court = false): string {
  const [a, m, j] = date.split('-');
  return court ? `${j}/${m}` : `${j}/${m}/${a}`;
}
