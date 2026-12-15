# ADR-0001 : Utiliser React pour l'interface utilisateur

**Statut :** Accepté

## Contexte

L'application de ventes de garage repose sur une **carte interactive**, qui en est le point central. L'utilisateur pourra y appliquer plusieurs filtres (région, date, catégorie d'items, etc.), et chaque filtre modifie ce qui est affiché.

L'interface affiche aussi les mêmes éléments à plusieurs endroits : fiches de vendeurs, fiches d'items, cartes de ventes de garage.

Contraintes :

- une seule personne développe le projet, pendant une session universitaire ;
- le serveur est un monolithe FastAPI qui expose une API REST ;
- l'interface doit rester facile à maintenir à mesure que les fonctionnalités s'ajoutent.

Le besoin est donc une interface où l'**état change souvent** et où les **éléments sont réutilisés**.

## Décision

**React est retenu** pour développer l'interface, pour les raisons suivantes.

1. **Approche déclarative** : Le développeur décrit à quoi l'interface doit ressembler pour un état donné, et React calcule lui-même les changements à faire. Avec les nombreux filtres de la carte, plus besoin de gérer chaque modification du DOM à la main.
2. **DOM virtuel** : Quand l'état change, React produit une nouvelle représentation de l'interface en mémoire et la compare à la précédente. Il applique ensuite seulement les différences au vrai DOM.
3. **Composants** : Un composant est une fonction qui reçoit des propriétés et retourne une description de l'interface. Idéalement, c'est une fonction pure. Les fiches de vendeurs, les fiches d'items et les cartes deviennent des composants réutilisables, sans code dupliqué.
4. **JSX** : Cette syntaxe proche du HTML rend la structure des composants facile à lire. React regroupe l'affichage et la logique d'un même élément dans un composant : il sépare le code par **responsabilité** plutôt que par technologie (HTML, CSS, JS).

## Conséquences

### Positives

- La logique des filtres de la carte se limite à décrire l'état de l'interface.
- Les composants réutilisables évitent la duplication.
- Les composants qui se comportent comme des fonctions pures sont plus faciles à tester et à comprendre.

### Négatives

- **Courbe d'apprentissage** : malgré le fait que React est plus simple que d'autres _frameworks_, il introduit des concepts qui peuvent être mélangeant. Donc, la courbe d'apprentissage en est directement affectée.
- **JSX** : Malgré ces avantages, il peut être difficile pour les développeurs de séparer la logique du design.
- **Mises à jour fréquentes** : C'est une bonne chose en soi, d'avoir des mises à jour. Mais elles peuvent demander de réécrire du code ou apporter des cassures.

## Références

- Why You Should (or Shouldn’t) Use React: Pros and Cons Explained : https://medium.com/@mk01284740033/why-you-should-or-shouldnt-use-react-pros-and-cons-explained-630f8a8f4809
- Christian Jauvin, _INF 1410 : Initiation au génie logiciel_, module 3, p. 288-289.
- Decision record template by Michael Nygard : https://github.com/architecture-decision-record/architecture-decision-record/tree/main/locales/en-001/templates/decision-record-template-by-michael-nygard
