# Les frameworks Javascript

## React

Comme mentionné dans le premier jalon, je désirai utiliser **React** pour le projet, sans vraiment savoir pourquoi. Mais suite à la lecture du module 3, je peux confirmer mon choix :

### 1. Approche déclarative

C'est **React** qui s'occupe des transitions entre chaque états. C'est a dire que nous nous occuppons de décrire la situation et que le navigateur s'occuppe du résultat.

---

### 2. DOM virtuel

Au lieu de modifier le DOM morceau par morceau, avec l'approche déclarative et une fonction, quand un état est modifié, une description est retournée sur ce à quoi l'application devrait ressembler. React compare le résultat avec l'ancien et le nouvel état et apporte exclusivement les modifications au DOM, soit le DOM virtuel.

Ce concept est à mon avis une bonne chose avec l'utilisation de la carte interactive qui sera le point névralgique de l'application. Puisque celle-ci aura plusieurs options de filtres et avec l'approche déclarative et le DOM virtuel : je n'aurai pas à toutes les gérer via le DOM toutes les modifications entrainées. Je devrai décrire l'état de l'interface et React s'occuppera du reste.

---

### 3. Le composant

Les composants sont des éléments commun en programmation, oui.

Mais avec **React** plutôt que les composants soient des "objets avec de l'héritage et des méthodes" : ils sont des fonctions pures. De ce fait, les modèles mentaux utilisés habituellement avec des objets doivent être repensés. Effectivement, cela a un prix, mais les bénéfices sont présents : composants plus faciles à construire, à tester et à comprendre.

J'ai hâte d'utiliser les fonctions pures, de revoir mes modèles et ainsi de remettre en question mes connaissances acquises.
De plus, avec le projet des ventes de garages, les composants seront grandement utilisés, qu'on parle des fiches de présentation des vendeurs, des items, des cartes etc. Ainsi, peu importe le contexte, je n'aurai pas besoin de dupliquer le code.

---

### 4. JSX

**React** avec les composants amène **JSX**.

**JSX** offre la possibilité d'écrire du HTML à même JavaScript. Pour modifier l'état (setColor) d'une fonction, l'utilisation d'un _hook_ (useState) est de mise.

Exemple d'utilisation :

```jsx
import { useState } from 'react';
import { createRoot } from 'react-dom/client';

function FavoriteColor() {
  const [color, setColor] = useState('red');

  return (
    <>
      <h1>My favorite color is {color}!</h1>
      <button type="button" onClick={() => setColor('blue')}>
        Blue
      </button>
    </>
  );
}
```

[W3schools - React useState Hook](https://www.w3schools.com/react/react_usestate.asp)

La syntaxe qui se rapproche du HTML permet une stucture des composants facilitant la lecture et de facto la compréhension.
Aussi, le fait que React statut que la séparation pertinente soit entre les _responsabiliés_. Ce qui veut dire que les composants prennent en charge leur résultat et règles de fonctionnement.
Cette reconnaissance est tout à fait logique et en fait une avantage incontestable.
