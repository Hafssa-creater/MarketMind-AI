# MarketMind AI V2 — Version intégrée, livraison du 26 décembre 2026

**Marwa TOHANI et Hafssa BOUCHBOUK** · ENSA Béni Mellal

## Version finale

Nous avons intégré les deux espaces sans réentraîner les modèles ni publier les corpus privés. Les branches Customer et Seller ont été conservées. Le ZIP final Seller contient les deux exports corrigés ; leurs empreintes sont dans `reports/day2/final_delivery.json`, séparément de l'audit du 20 décembre.

La vérification de cette livraison a confirmé les correspondances entre les 20 produits et les 3 045 avis : 1 951 lignes de preuves, 71 extraits et 176 groupes. Parmi les 71 extraits, 70 figurent dans la liste d'approbation précédente ; le dernier reste à confirmer. Les onze tests unitaires initiaux (sept intégrité Seller, quatre jugements A1) ont réussi avec des données de test.

Avant la livraison finale, 14 contrôles HTTP et quatre tests dashboard avaient réussi. Le contrôle étendu avait ensuite détecté une différence d'empreinte. Après remplacement des fichiers, les tests ont pu être relancés sur le PC de Hafssa.

## Résultats des tests du 26 décembre 2026

Les résultats ci-dessous proviennent de l'exécution locale sous Windows après le commit `fe69e3d` sur la branche integration. Le commit exact est enregistré dans le bilan local.

| Contrôle | Résultat observé |
|---|---|
| Tests pytest d'intégrité, jugements A1 et dashboard | 15/15 réussis (7,82 s) |
| Empreintes sources B1 et A/B2 | SHA-256 conformes pour les quatre fichiers |
| Livraison Seller finale | SHA-256 et jointures conformes : 20 produits, 3 045 avis |
| Preuves et agrégats Seller | 1 951 lignes de preuves, 1 369 avis distincts, 18 produits avec aspects, 71 extraits, 176 groupes |
| Contrôles HTTP Customer/Seller | 68/68 réussis, 3 045 avis rapprochés sur les 20 produits |
| Build React/Vite | Réussi en 6,06 s, 2 870 modules transformés |
| Notebook d'application commun | Exécution réussie : `data/processed/03_application_final.ipynb` |
| Statut final du script | `VALIDATION_AUTOMATIQUE_OK` |

Les 3 045 sentiments prédits sont répartis en 2 800 positifs, 120 neutres et 125 négatifs. Les codes 404 et 422 attendus lors des tests négatifs sont conformes. Les avertissements ZMQ/Windows et du noyau TCP n'ont pas empêché l'exécution du notebook ; le canal TCP non chiffré reste à limiter à l'environnement local de démonstration.

Le bilan machine est conservé localement dans `data/processed/final_validation.json`. Le notebook exécuté et les données restent privés : ne pas les publier dans Git.

**Bilan :** les tests automatiques ont réussi. Il reste à mesurer la pertinence sur de nouvelles requêtes A1, à vérifier le parcours React et les photos. F06 n'a pas pu être validée : aucun vrai complément (classe C) n'a été identifié par DistilBERT sur le test et le catalogue ne contient pas de données de co-achat.

## Exécution finale sur le poste du binôme

Arrêter les anciens serveurs (Ctrl+C), activer le venv existant, se placer à la racine de MarketMind-AI. Copier le ZIP final reçu de Seller à la racine (ou conserver son nom dans Downloads). Puis :

```powershell
git pull --ff-only origin main
python -u scripts/finalize_project.py
```

Si le ZIP a été enregistré ailleurs, fournir `--seller-zip "chemin_du_zip"`.
Le script vérifie les sources, installe les deux fichiers ensemble avec sauvegarde, lance les contrôles sur un serveur HTTP temporaire, exécute pytest, vérifie la compilation Vite puis exécute le notebook avec le noyau marketmind-ai. Il génère `data/processed/final_validation.json` et une copie privée exécutée du notebook. Une erreur arrête la procédure ; aucun test en échec n'est marqué réussi.

Après validation automatique, lancer les deux terminaux habituels et vérifier le parcours React :
1. Ouvrir le catalogue, passer aux pages suivantes, consulter une fiche produit.
2. Rechercher une requête de démonstration en anglais avec Hybrid et examiner les scores et labels prédits.
3. Ajouter deux favoris, recharger la page, ouvrir Favoris puis Pour vous ; retirer un favori.
4. Sélectionner deux ou trois produits, ouvrir et fermer le comparateur.
5. Vérifier les états F06 (indisponible) et F08 (Seller) ; les photos ambiguës sont à masquer ou vérifier localement.
6. Aller dans l'espace vendeur, filtrer par produit/sentiment/date, consulter les suggestions et exporter le CSV.
7. Vérifier le responsive et conserver des captures réelles pour le rapport.

La version intégrée est disponible sur `main`. Les vérifications visuelles restent à confirmer.
