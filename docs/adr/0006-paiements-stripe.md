# ADR-0006 : Utiliser Stripe pour les paiements

**Statut :** Accepté

## Contexte

La plateforme doit gérer de l'argent dans deux situations :

1. **Les frais d'inscription** : un vendeur ou un marchand paie la plateforme pour participer à une vente de garage ;
2. **Les achats en ligne** : un acheteur paie des items à l'avance, puis les récupère sur place. L'argent revient aux vendeurs, et un même panier peut contenir les items de plusieurs vendeurs.

Il faut aussi pouvoir rembourser, par exemple quand une vente de garage est annulée ou qu'une inscription est refusée.

Les contraintes sont les suivantes :

- je suis le seul à développer le projet, et ce, pendant une session universitaire ;
- les numéros de carte sont des données sensibles, soumises à la norme de sécurité PCI DSS : je ne veux ni les recevoir ni les conserver ;
- les vendeurs sont des particuliers : il faut vérifier leur identité et obtenir leurs coordonnées bancaires avant de leur verser de l'argent ;
- un vendeur ne doit pas être payé avant que l'acheteur ait récupéré ses items.

## Décision

J'ai choisi **Stripe** pour tous les paiements, avec deux de ses produits : **Checkout** pour encaisser et **Connect** pour payer les vendeurs.

### Encaisser avec Stripe Checkout

Checkout est une page de paiement hébergée par Stripe. L'API crée une session de paiement, puis l'utilisateur est redirigé vers cette page. Les données de carte ne passent jamais par mon serveur : la base conserve seulement des identifiants Stripe.

Le retour de l'utilisateur sur le site ne prouve pas qu'il a payé. C'est donc un **webhook**, une requête signée que Stripe envoie à l'API, qui confirme le paiement.

J'ai aussi considéré **un formulaire de carte intégré au site** (Stripe Elements). L'utilisateur ne quitterait pas le site, mais il y aurait plus de code à écrire et à sécuriser dans le frontend.

### Payer les vendeurs avec Stripe Connect

Chaque vendeur associe un compte Stripe à son profil. Stripe s'occupe du formulaire, de la vérification d'identité et du compte bancaire.

L'acheteur fait un seul paiement à la plateforme. Quand la récupération des items d'un vendeur est confirmée, par l'acheteur ou par un responsable, l'API verse sa part à ce vendeur. Stripe appelle ce modèle _separate charges and transfers_.

J'ai aussi considéré les **_destination charges_**, où l'argent est transféré au vendeur dès le paiement. C'est plus simple, mais chaque paiement a un seul destinataire : un panier avec trois vendeurs demanderait trois paiements. Le vendeur serait aussi payé avant la récupération.

### Autres solutions considérées

- **PayPal** : il est bien connu des acheteurs et offre aussi une solution pour les plateformes à plusieurs vendeurs. Par contre, la vision du projet prévoyait déjà Stripe, et PayPal n'apporte rien d'essentiel de plus pour mes besoins.
- **Paiement sur place seulement** : il n'y a rien à intégrer, mais cela retire l'achat en ligne, une fonctionnalité centrale du projet. Ce mode reste offert en complément : un vendeur peut enregistrer une vente faite sur place.

Bref, comme pour les ADR précédents, ce choix applique le principe **YAGNI** : Stripe fournit la page de paiement, les versements et les vérifications d'identité, que je n'ai pas à construire.

## Conséquences

### Positives

- **Aucune donnée de carte à protéger** : une fuite de ma base de données n'exposerait aucun numéro de carte.
- **Un seul paiement pour l'acheteur**, même si son panier contient les items de plusieurs vendeurs.
- **Acheteur mieux protégé** : l'argent est versé au vendeur seulement après la récupération. Avant, un remboursement n'exige pas de reprendre l'argent au vendeur.
- **Dépendance isolée** : un seul fichier, `stripe_gateway.py`, appelle Stripe. Les tests le remplacent par un faux, et la suite roule donc sans clé ni accès à Internet.

### Négatives

- **Frais à la charge de la plateforme** : Stripe prélève des frais sur chaque paiement et ne les rend pas lors d'un remboursement. Comme les frais de service et la commission sont à 0 % par défaut, **la plateforme perd de l'argent sur chaque achat en ligne**. Il faudra fixer `SERVICE_FEE_PERCENT` et `COMMISSION_PERCENT` avant la mise en production.
- **Pertes assumées par la plateforme** : si un vendeur déjà payé ne peut pas rembourser, c'est la plateforme qui absorbe la perte.
- **Récupération à confirmer** : si personne ne confirme la récupération, le vendeur n'est pas payé. Un responsable doit alors intervenir.
- **Webhooks à traiter avec soin** : Stripe peut envoyer le même événement plusieurs fois. Chaque événement est donc noté dans la table `StripeEvent` et traité une seule fois.
- **Étape de plus pour les vendeurs** : sans compte Stripe activé, ils ne peuvent pas vendre en ligne.
- **Dépendance à un fournisseur** : si Stripe est en panne, aucun paiement n'est possible. Changer de fournisseur demanderait de réécrire `stripe_gateway.py`, mais aussi de migrer les identifiants conservés et de refaire l'inscription des vendeurs.
- **Intégration pas encore essayée pour vrai** : les tests simulent les réponses de Stripe. Un essai complet avec un compte Stripe de test reste à faire avant la mise en production.

## Références

- _Stripe Checkout_ : https://docs.stripe.com/payments/checkout
- _Stripe Connect_ : https://docs.stripe.com/connect
- _Stripe : Separate charges and transfers_ : https://docs.stripe.com/connect/separate-charges-and-transfers
- _Stripe : Destination charges_ : https://docs.stripe.com/connect/destination-charges
- _Stripe : Webhooks_ : https://docs.stripe.com/webhooks
- _Stripe : Refunds_ : https://docs.stripe.com/refunds
- _Stripe : Integration security guide_ (PCI DSS) : https://docs.stripe.com/security/guide
- _PayPal : solution pour les plateformes_ : https://developer.paypal.com/platforms/overview
- Michael Nygard, _Decision record template_ : https://github.com/architecture-decision-record/architecture-decision-record/tree/main/locales/en-001/templates/decision-record-template-by-michael-nygard
