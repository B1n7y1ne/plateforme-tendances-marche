import { RotateCcw, Upload } from 'lucide-react';
import { useRef, useState } from 'react';
import { appeler, jour, nombre, useApi, type Qualite } from '../api';
import { Attente, Bouton, Carte, Chiffre, Erreur, Tableau, Titre } from '../composants';

export default function PageDonnees({ version, change }: { version: number; change: () => void }) {
  const { donnees: q, erreur } = useApi<Qualite>('/api/qualite', version);
  const [echec, setEchec] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);
  const champ = useRef<HTMLInputElement>(null);

  const executer = async (url: string, corps?: File) => {
    setOccupe(true);
    setEchec(null);
    try {
      await appeler<Qualite>(url, { method: 'POST', body: corps });
      change();
    } catch (e) {
      setEchec((e as Error).message);
    } finally {
      setOccupe(false);
      if (champ.current) champ.current.value = ''; // permet de rechoisir le même fichier
    }
  };

  return (
    <>
      <Titre titre="Qualité des données" texte="Chaque ligne est contrôlée. Une ligne invalide est écartée avec son motif, et un jour sans relevé n’est jamais inventé.">
        <div className="flex flex-wrap gap-3">
          <input
            ref={champ}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            aria-label="Fichier CSV"
            onChange={(e) => {
              const fichier = e.target.files?.[0];
              if (fichier) void executer(`/api/import?nom=${encodeURIComponent(fichier.name)}`, fichier);
            }}
          />
          <Bouton discret inactif={occupe} onClick={() => void executer('/api/demo')}>
            <RotateCcw size={16} aria-hidden /> Données de démo
          </Bouton>
          <Bouton inactif={occupe} onClick={() => champ.current?.click()}>
            <Upload size={16} aria-hidden /> Importer un CSV
          </Bouton>
        </div>
      </Titre>
      {(echec || erreur) && <Erreur message={echec ? `Import refusé, les données précédentes sont conservées. ${echec}` : erreur!} />}
      {!q && !erreur && <Attente />}
      {q && (
        <>
          <div className="mb-6 flex flex-wrap gap-x-12 gap-y-4">
            <Chiffre valeur={nombre(q.nb_lignes, 0)} legende={`lignes lues dans ${q.source}`} />
            <Chiffre valeur={nombre(q.nb_valides, 0)} legende="relevés valides" />
            <Chiffre valeur={q.rejets.length} legende="lignes rejetées" />
            <Chiffre valeur={q.trous.reduce((s, t) => s + t.jours, 0)} legende="jours sans relevé" />
          </div>
          <Carte titre="Lignes rejetées">
            <Tableau
              hauteur={380}
              vide="Aucune ligne rejetée."
              entetes={['Ligne', 'Contenu', 'Motif']}
              gauche={[1, 2]}
              lignes={q.rejets.map((r) => [r.ligne, <code className="text-xs">{r.contenu}</code>, r.motif])}
            />
          </Carte>
          <div className="mt-4 grid items-start gap-4 lg:grid-cols-2">
            <Carte titre="Jours sans relevé" aide="Une ligne rejetée laisse aussi un jour sans relevé.">
              <Tableau
                hauteur={380}
                vide="Aucun trou dans les séries."
                entetes={['Actif', 'Du', 'Au', 'Jours']}
                lignes={q.trous.map((t) => [t.actif, jour(t.debut), jour(t.fin), t.jours])}
              />
            </Carte>
            <Carte titre="Relevés valides par actif">
              <Tableau hauteur={380} entetes={['Actif', 'Relevés']} lignes={Object.entries(q.par_actif)} />
            </Carte>
          </div>
          <Carte className="mt-4" titre="Format attendu">
            <pre className="overflow-x-auto rounded-lg bg-creux p-4 text-xs leading-relaxed">{'date,actif,prix,volume\n2026-08-01,Aurora Énergie,82.40,5120'}</pre>
            <p className="mt-3 text-sm text-encre2">Le séparateur peut être une virgule ou un point-virgule, avec 5 Mo au maximum.</p>
          </Carte>
        </>
      )}
    </>
  );
}
