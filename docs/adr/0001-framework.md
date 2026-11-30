# Les frameworks Javascript

## REACT

Comme mentionné dans le premier jalon, je désirai utiliser **React** pour le projet, sans vraiment savoir pourquoi. Mais suite à la lecture du module 3, je peux confirmer mon choix :

### 1. Approche déclarative

C'est **REACT** qui s'occupe des transitions entre chaque états. C'est a dire que nous nous occuppons de décrire la situation et que le navigateur s'occuppe du résultat.

### 2. DOM virtuel

Au lieu de modifier le DOM morceau par morceau, avec l'approche déclarative et une fonction, quand un état est modifié, une description est retournée sur ce à quoi l'application devrait ressembler. React compare le résultat avec l'ancien et le nouvel état et apporte exclusivement les modifications au DOM, soit le DOM virtuel.

Je trouve ce concept intéressant pour la mise à jour des états et du contenu.

### 3. Le composant

Les composants sont des éléments commun en programmation, oui.

Mais avec **REACT** plutôt que les composants soient des "objets avec de l'héritage et des méthodes" : ils sont des fonctions pures. De ce fait, les modèles mentaux utilisés habituellement avec des objets doivent être repensés. Effectivement, cela a un prix, mais les bénéfices sont présents : composants plus faciles à construire, à tester et à comprendre.

### 4. JSX

**REACT** avec les composants amène **JSX**. **JSX** offre la possibilité d'écrire du HTML dans du Javascript.
