# MarketMind AI V2 — Version intégrée, livraison du 26 décembre 2026

## Portée de cette version

- Les branches Customer et Seller ne sont pas modifiées ; cette finalisation est portée par integration.
- Aucun modèle réentraîné, aucune donnée brute ni export privé ajouté à Git.
- La livraison finale Seller est référencée par `reports/day2/final_delivery.json`, distinct de l'audit historique. Le ZIP transmis a été lu et ses deux SHA-256 vérifiés. Sur cet environnement, 20 produits, 3 045 avis, 1 951 preuves, 71/71 extraits et 176/176 agrégats concordent. 70 extraits sur 71 apparaissent dans la liste d'approbation historique ; le dernier n'est pas déclaré approuvé sur cette seule base. Aucun extrait brut nouvellement publié.
- Onze tests unitaires de validation (7 intégrité Seller et 4 jugements A1 ; fixtures artificielles réservées aux tests) ont réussi. Ils ne remplacent pas les tests avec les corpus privés. Les tests HTTP historiques 14/14 et dashboard 4/4 ont été communiqués avant cette livraison ; le contrôle étendu suivant a été bloqué par l'ancienne empreinte. Le nouvel état devra être établi par le script local. Le build Vite n’a pas été exécuté dans cet environnement : les dépendances npm ne sont pas en cache. Les corpus et modèles privés sont également absents.
- Le notebook commun 03 contient désormais les parcours Customer, sans sorties d'illustration inventées. Le script de validation produit une copie effectivement exécutée, privée, dans data/processed/.
- La version n'est pas une validation de toutes les exigences scientifiques : A1 authentique et jugements indépendants restent nécessaires pour mesurer la recherche sur A. Un outil prépare les jugements et évalue le catalogue complet sans réentraînement. F06 affiche son indisponibilité : le modèle ESCI n'a identifié aucun vrai C au test et les données n'ont pas de preuve de co-achat.
- La vérification visuelle des références photo, des droits de réutilisation et le parcours React demeurent des étapes humaines. Les prix absents restent non renseignés. Aucune nouvelle autorisation ni métrique n'est supposée.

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
