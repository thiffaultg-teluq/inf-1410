# inf-1410

Projet de session pour le cours d'initiation au génie logiciel (INF1410)

## Vision client

### Qui est l'utilisateur?

#### Vendeur

J’ai de beaux produits à vendre, mais, malheureusement, j’habite dans un quartier peu fréquenté. J’ai installé une pancarte « Vente de garage » au coin de ma rue et publié sur plusieurs groupes Facebook de ventes de garage. Mais chaque année, c’est le même problème : peu de gens viennent acheter mes produits. Ce n’est pas un problème de qualité ou de diversité, mais bien de visibilité.

#### Acheteur

Le samedi matin, avec les cours de gymnastique des deux plus jeunes, le cours de natation du plus vieux, les siestes, etc. Je n’ai pas le temps d’aller parcourir l’ensemble des ventes de garage en espérant tomber sur la perle rare. Cependant, j’ai toujours apprécié l’exercice, mais ma nouvelle réalité ne me le permet plus.

### Quel problème l’application résout

1. La solution me permettra d'afficher mon domicile sur une carte au même titre que des personnes habitant au centre-ville. De ce fait, j'aurai la même visibilité qu’eux. De plus, avec l’aide de mots-clefs, mes objets à vendre pourront être accessibles à tous.
2. Avec une application dite centrale, cela me permettra de focaliser à un seul endroit. Effectivement, je n’aurai pas à mettre les objets dans sept groupes Facebook, dans l’espoir de rejoindre le plus grand nombre de personnes. Par le fait même, mes réseaux sociaux seront plus propres, moins de pollutions inutiles avec toutes les publications que ces groupes amènent.
3. En tant qu’acheteur, la solution me permettra également de retourner toutes les ventes de garages ayant des objets pouvant m’intéresser, connaître le nombre de ventes de garages dans mon quartier, dans un rayon de marche, etc.
4. En tant qu’acheteur, je pourrai acheter et payer en ligne les objets qui m’intéressent, même s’ils proviennent de vendeurs différents, puis simplement passer les récupérer. Je n’aurai plus à me lever aux aurores en espérant que la perle rare n’ait pas déjà trouvé preneur.

Bref, la plateforme offrira un gain de temps considérable autant pour les acheteurs que pour les vendeurs

### Quelle est la solution envisagée?

La solution envisagée est une plateforme qui me permettra de lister mes objets mis en vente, de les catégoriser et d'afficher mon lieu de résidence sur une carte interactive. Je pourrai entrer en contact direct avec les acheteurs pour communiquer sur l’état des produits. Si je suis un acheteur, je pourrai voir des restaurants de la région participants sur la carte.

À la distinction de site déjà existant, la plateforme visera des événements précis de chaque ville. Donc, je pourrai m’inscrire aux fins de semaine de ma ville/région.

En tant que vendeur, je devrai m’inscrire et payer la transaction via stripe. Le montant ne sera pas exorbitant, mais il est là pour éviter tout vol d’identités/ résidence.

En tant qu’acheteur, je pourrai ajouter à un panier des objets de plusieurs vendeurs et payer le tout en une seule transaction via Stripe. Les objets achetés seront aussitôt réservés à mon nom, puis je les récupérerai directement à la vente de garage de chaque vendeur.

En tant que vendeur, je pourrai choisir quels objets sont offerts en ligne. Pour recevoir l’argent de mes ventes, je devrai associer un compte Stripe à mon profil. La plateforme me versera ma part, moins une commission, une fois que l’acheteur aura récupéré son objet. Si l’objet n’est pas récupéré ou ne correspond pas à sa description, l’acheteur pourra être remboursé.

Autant l’acheteur que le vendeur auront accès à l’historique de leurs achats et de leurs ventes.

Le nom de domaine a été réservé : ventesdegarage.com!
