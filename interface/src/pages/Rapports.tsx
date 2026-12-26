import { Download, FileCog } from 'lucide-react';
import { useState } from 'react';
import { appeler, nombre, useApi, type Fichier, type Rapports } from '../api';
import { Bouton, Carte, Erreur, Titre } from '../composants';

const DESCRIPTIONS: Record<string, string> = {
  'rapport_tendances.pdf': 'Rapport complet illustré',
  'alerte_email.eml': 'E-mail d’alerte à relire et à envoyer',
  'journal_alertes.json': 'Journal des alertes déjà enregistrées',
  'analyse_detaillee.csv': 'Variations, moyennes et écarts, jour par jour',
  'historique_signaux.csv': 'Signaux sous les deux seuils',
  'comparaison_seuils.csv': 'Bilan des deux seuils par actif',
  'jours_inhabituels.csv': 'Jours inhabituels repérés par IA',
  'lignes_rejetees.csv': 'Lignes écartées et motifs',
  'trous.csv': 'Jours sans relevé',
};

const adresse = (f: Fichier) => `/api/rapports/${encodeURIComponent(f.nom)}?v=${f.modifie}`;

export default function PageRapports({ seuils, source }: { seuils: { a: number; b: number }; source: string }) {
  const [resultat, setResultat] = useState<Rapports | null>(null);
  const [echec, setEchec] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const { donnees, erreur } = useApi<Rapports>('/api/rapports');
  const rapports = resultat ?? donnees;

  const generer = async () => {
    setOccupe(true);
    setEchec(null);
    try {
      setResultat(
        await appeler<Rapports>('/api/rapports', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ seuil_a: seuils.a, seuil_b: seuils.b }),
        }),
      );
    } catch (e) {
      setEchec((e as Error).message);
    } finally {
      setOccupe(false);
    }
  };

  const documents = rapports?.fichiers.filter((f) => !f.nom.endsWith('.png')) ?? [];
  const images = rapports?.fichiers.filter((f) => f.nom.endsWith('.png')) ?? [];
  const nouvelles = resultat?.nouvelles?.length;
  return (
    <>
      <Titre
        titre="Rapports et alertes"
        texte={`Les fichiers sont créés à partir de ${source}, aux seuils de ${nombre(seuils.a, 1)} % et ${nombre(seuils.b, 1)} %.`}
      >
        <Bouton onClick={() => void generer()} inactif={occupe}>
          <FileCog size={16} aria-hidden /> {occupe ? 'Création en cours…' : 'Créer les rapports'}
        </Bouton>
      </Titre>
      {(echec || erreur) && <Erreur message={echec ?? erreur!} />}
      {nouvelles !== undefined && (
        <p role="status" className="mb-5">
          {nouvelles > 0
            ? `${nouvelles} ${nouvelles > 1 ? 'nouvelles alertes enregistrées' : 'nouvelle alerte enregistrée'} et e-mail préparé.`
            : 'Aucune nouvelle alerte : elles sont déjà toutes dans le journal.'}
        </p>
      )}
      <Carte titre="Fichiers" aide={rapports ? `Le journal contient ${rapports.nb_alertes} alerte${rapports.nb_alertes > 1 ? 's' : ''}.` : undefined}>
        {documents.length === 0 ? (
          <p className="py-8 text-center text-sm text-encre2">Aucun rapport pour l’instant. Utilisez le bouton Créer les rapports.</p>
        ) : (
          <ul>
            {documents.map((f) => (
              <li key={f.nom} className="border-b border-trait last:border-0">
                <a href={adresse(f)} download={f.nom} className="flex items-center gap-4 rounded-md py-3 hover:bg-creux">
                  <Download size={16} className="ml-1 shrink-0 text-encre2" aria-hidden />
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-medium">{DESCRIPTIONS[f.nom] ?? f.nom}</span>
                    <span className="block truncate text-sm text-encre2">{f.nom}</span>
                  </span>
                  <span className="pr-2 text-sm tabular-nums text-encre2">{nombre(Math.max(0.1, f.taille / 1024), 1)} Ko</span>
                </a>
              </li>
            ))}
          </ul>
        )}
      </Carte>
      {images.length > 0 && (
        <Carte className="mt-4" titre="Graphiques">
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {images.map((f) => (
              <a key={f.nom} href={adresse(f)} download={f.nom} className="overflow-hidden rounded-lg border border-trait bg-white hover:border-encre2">
                <img src={adresse(f)} alt={f.nom.replace(/^graphique_|\.png$/g, '').replaceAll('_', ' ')} className="aspect-[3/2] w-full object-contain" />
              </a>
            ))}
          </div>
        </Carte>
      )}
    </>
  );
}
