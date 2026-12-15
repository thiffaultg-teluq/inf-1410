# ADR-0003 : Utiliser FastAPI pour l'API REST

**Statut :** Accepté

## Contexte

L'API REST (voir ADR-0002) sera développée en Python. J'ai besoin d'un _framework_ qui me permet de valider les données reçues et de documenter les schémas.

## Décision

J'ai choisi **FastAPI**, pour sa validation intégrée, sa documentation automatique et sa simplicité. Le prototype que j'ai réalisé m'a confirmé que le _framework_ est facile à prendre en main (voir l'annexe).

## Conséquences

### Positives

- Les modèles Pydantic permettent de valider les données et ce avant la logique applicative centrale.
- FastAPI produit automatiquement un schéma OpenAi en prenant en compte les routes, paramètres etc.
- Parfait pour les projets faits avec Python et utilisé comme API de traitement de données

### Négatives

- **Développement asynchrone** : le mélange de requêtes asynchrones et non asynchrones peut vite tourner en cauchemar. Effectivement, utiliser un mélange des deux, sans connaître le modèle d'exécution peut amener des problèmes de connexions et demander un débogage ardu.
- **Puissance de calcul importante** : Une stratégie doit être mise en place, pour la réalisation des calculs majeurs. Ces calculs demandent beaucoup de ressources et peuvent impacter la réactivité de l'API.
- **Structure du projet** : il est primordiale dès le début d'un projet de définir la structure du projet ; afin d'éviter des dépendnances illogiquess. Donc, essayer de gagner du temps en sautant des étapes, peut être une mauvaise idée.

## Annexe : prototype

J'ai réalisé un prototype des points d'accès `GET`, `POST` et `DELETE` sur `/garage_sales`, à partir de l'exemple du manuel.

![Capture d'écran d'un GET](assets/images/fast-api-get.png)

## Références

- Christian Jauvin, _INF 1410 : Initiation au génie logiciel_, module 3, p. 262-263.
- FastAPI Pros and Cons for API Development : https://www.planeks.net/pros-and-cons-of-fastapi/
- Michael Nygard, _Decision record template_ : https://github.com/architecture-decision-record/architecture-decision-record/tree/main/locales/en-001/templates/decision-record-template-by-michael-nygard
