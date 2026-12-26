# MarketMind AI V2 — Version intégrée, livraison du 26 décembre 2026

## Portée de cette version

- Les branches Customer et Seller ne sont pas modifiées ; cette finalisation est portée par integration.
- Aucun modèle réentraîné, aucune donnée brute ni export privé ajouté à Git.
- La livraison finale Seller est référencée par `reports/day2/final_delivery.json`, distinct de l'audit historique. Le ZIP transmis a été lu et ses deux SHA-256 vérifiés. Sur cet environnement, 20 produits, 3 045 avis, 1 951 preuves, 71/71 extraits et 176/176 agrégats concordent. 70 extraits sur 71 apparaissent dans la liste d'approbation historique ; le dernier n'est pas déclaré approuvé sur cette seule base. Aucun extrait brut nouvellement publié.
- Onze tests unitaires de validation (7 intégrité Seller et 4 jugements A1 ; fixtures artificielles réservées aux tests) ont réussi. Ils ne remplacent pas les tests avec les corpus privés. Les tests HTTP historiques 14/14 et dashboard 4/4 ont été communiqués avant cette livraison ; le contrôle étendu suivant a été bloqué par l'ancienne empreinte. Ces contrôles ont ensuite été exécutés sur le poste de Hafssa avec les corpus et modèles privés ; les résultats sont consignés ci-dessous. Le premier environnement de préparation ne disposait pas des modèles privés ni des dépendances npm en cache.
- Le notebook commun 03 contient désormais les parcours Customer, sans sorties d'illustration inventées. Le script de validation produit une copie effectivement exécutée, privée, dans data/processed/.
- La version n'est pas une validation de toutes les exigences scientifiques : A1 authentique et jugements indépendants restent nécessaires pour mesurer la recherche sur A. Un outil prépare les jugements et évalue le catalogue complet sans réentraînement. F06 affiche son indisponibilité : le modèle ESCI n'a identifié aucun vrai C au test et les données n'ont pas de preuve de co-achat.
- La vérification visuelle des références photo, des droits de réutilisation et le parcours React demeurent des étapes humaines. Les prix absents restent non renseignés. Aucune nouvelle autorisation ni métrique n'est supposée.

## Résultats de la validation automatique locale — 26 décembre 2026

Journal d'exécution communiqué par Hafssa depuis son environnement Windows après la procédure de finalisation, à la suite du commit de code `fe69e3d` sur `integration`. Le SHA exact du HEAD local n'est pas inclus dans le journal transmis ; le bilan JSON local permet de le retrouver. Les mesures ci-dessous sont les sorties réelles communiquées, non des résultats simulés.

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

**Conclusion : validation automatique technique réussie.** Cette réussite ne certifie pas la pertinence scientifique sur A1, ne valide pas un cross-selling positif F06 et ne remplace pas le parcours interactif (F04 notamment) ni la vérification visuelle des photos. Les labels prédits pendant les tests de recherche ne constituent pas des jugements indépendants. Les limites scientifiques restent explicites.

## Exécution finale sur le poste du binôme

Arrêter les anciens serveurs (Ctrl+C), activer le venv existant, se placer à la racine de MarketMind-AI. Copier le ZIP final reçu de Seller à la racine (ou conserver son nom dans Downloads). Puis :

```powershell
git pull --ff-only origin integration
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

Ne déclarer la validation fonctionnelle finale qu'après réussite réelle. Fusion vers main uniquement après accord du binôme.
