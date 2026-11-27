=====================================================
   Welcome to LedFx ✨ *Making music come alive!*
=====================================================
|Build Status| |License| |Build Status Docs| |Discord|
|Contributor Covenant|

.. image:: https://raw.githubusercontent.com/LedFx/LedFx/main/ledfx_assets/banner.png

Ce fork
-------
Version personnelle de `LedFx <https://github.com/LedFx/LedFx>`_ 2.2.0 (GPL-3.0, comme l'original).
Ajouts par rapport à l'original :

- **Catégorie d'effets « Custom »** (48 effets, ``ledfx/effects/``, aides dans
  ``ledfx/effects/utils/custom.py``) : Accordion, Additive Mix, Afterimage, Arpeggiator,
  Aurora, Beat Counter, Blacklight, Chopper, Chorus, Color Jump, Color Organ, Confetti,
  Dance Floor, Dither, Drum Pads, Eclipse, Fiber Optic, Fireflies, Freeze, Heartbeat,
  Interference, Jacob's Ladder, Kaleidoscope, Lens Flare, Lighthouse, Lightning, Magma,
  Overdrive, Palette Cycle, Palette Morph, Phone Paint, Piano Keys, Police Lights,
  Polyrhythm, Sandstorm, Section Strobe, Sidechain Pump, Sound Locator, Stutter, Swell,
  Synthwave Sun, TV Static, Tape Stop, Trance Gate, Tug of War, Vinyl Scratch, Wagon
  Wheel, Wobble.
- **Catégorie « Corsair »** (154 effets) pour le matériel Corsair relié par la passerelle
  iCUE, avec la vraie disposition de chaque LED
  (``ledfx/effects/utils/corsair_layouts.py``, lue dans iCUE) et une disposition de repli
  pour tout autre ruban. L'interface les range dans un **second menu, « Effets
  périphériques »**, sous le menu des effets habituels :

  - ventilateurs LL sur Lighting Node Pro : Fan Crossfire, Fan Drums, Fan Flare, Fan
    Flutter, Fan Gate, Fan Groove, Fan Kaleidoscope, Fan Lasers, Fan Liquid, Fan Moire, Fan
    Plasma, Fan Pulse, Fan Quake, Fan Shimmer, Fan Sidechain, Fan Siren, Fan Sparks, Fan
    Spokes, Fan Theremin, Fan Thermal ;
  - AIO H115i Platinum : Pump Collide, Pump Comets, Pump Drums, Pump Echo, Pump Flutter,
    Pump Fold, Pump Gate, Pump Groove, Pump Liquid, Pump Moire, Pump Overload, Pump Quake,
    Pump Shimmer, Pump Sidechain, Pump Split, Pump Spokes, Pump Storm, Pump Strobe, Pump
    Thermal, Pump Wipe (réglage ``top_led`` : la LED de l'anneau qui est en haut) ;
  - RAM Vengeance RGB Pro : RAM Bounce, RAM Center Pulse, RAM Crossfire, RAM Drum Kit, RAM
    Echo, RAM Fire, RAM Flare, RAM Flutter, RAM Fold, RAM Gate, RAM Lasers, RAM Liquid, RAM
    Meter, RAM Mirror Meter, RAM Overload, RAM Plasma, RAM Quake, RAM Shimmer, RAM
    Sidechain, RAM Strobe, RAM Theremin, RAM Thermal, RAM Wipe ;
  - clavier K95 RGB Platinum : Key Aurora, Key Bounce, Key Bouncing Logo, Key Breathe, Key
    Climb, Key Color Wheel, Key Crossfire, Key Drum Kit, Key Equalizer, Key Fire, Key
    Fireflies, Key Fireworks, Key Flare, Key Fountain, Key Gate, Key Glitch, Key Groove, Key
    Kaleidoscope, Key Lanes, Key Lasers, Key Lava Lamp, Key Level, Key Liquid, Key Marquee,
    Key Meteors, Key Moire, Key Notes, Key Ocean, Key Plasma, Key Pong, Key Quake, Key
    Radar, Key Radial EQ, Key Rain, Key Rainbow, Key Raindrops, Key Ripple, Key Rows, Key
    Scanner, Key Sidechain, Key Spectrogram, Key Spiral, Key Split, Key Spotlight, Key
    Starburst, Key Storm, Key Strobe, Key Theremin, Key Thermal, Key Timer, Key Tunnel, Key
    Twinkle, Key Warp, Key Wave, Key Wipe ;
  - tapis MM800 et souris M55 : Mat Alternate, Mat Drum Kit, Mat Echo, Mat Flare, Mat
    Flutter, Mat Fold, Mat Gate, Mat Liquid, Mat Overload, Mat Plasma, Mat Shimmer, Mat
    Shuttle, Mat Sidechain, Mat Siren, Mat Sparkle, Mat Spectrum, Mat Spin, Mat Split, Mat
    Storm, Mat Strobe, Mat Theremin, Mat Thermal, Mat Wipe, Mouse Meter, Mouse Mood, Mouse
    Pulse, Mouse Rainbow, Mouse Strobe ;
  - bureau entier, du clavier au PC en passant par la souris (groupe de tous les appareils)
    : Desk Comets, Desk Meter, Desk Ping Pong, Desk Pulse, Desk Rainbow, Desk Spectrum, Desk
    Sweep ;
  - Rig Wave pour les groupes de plusieurs appareils ;

  La **led du mur** (150 LED, appareil ``led-du-mur`` en DDP, ``WALL_LEDS``) court le long
  du mur **au-dessus du PC** : pour les effets Desk et Room elle occupe la même tranche de
  largeur que le PC (``DESK_SPANS``), tout en haut. ``WALL_REVERSED`` (dans
  ``ledfx/effects/utils/corsair.py``) inverse son sens si sa LED 0 est du côté opposé au
  clavier. Ce qui traverse les
  appareils les uns après les autres (Rig Wave, Snake, Loading, Pacman, l'étoile filante de
  Nebula...) **entre sur le mur par sa dernière LED**, au-dessus de la RAM, et file vers la
  LED 0 : ``WALL_ENTERED_AT_END`` (même fichier), à mettre à ``False`` pour l'autre sens. Dans le virtuel de **412 LED** (clavier, tapis/souris, ventilos, AIO, RAM, puis
  le mur) les effets Desk, Rig Wave et Room la traversent comme un appareil de plus ; elle
  suit les basses, comme les ventilos et la pompe. Le PC seul plus le mur ferait 262 LED,
  autant que le bureau entier : ce cas n'est pas reconnu. Tout autre ruban est traité comme
  un mur seul par les effets Room.

  **Les effets Room s'appliquent à toute la pièce** : en choisir un sur n'importe quel
  virtuel fait des appareils de la pièce (``ROOM_DEVICES`` dans ``ledfx/room.py``) le lance
  sur le virtuel « Bureau + led du mur », qui les contient tous (il est créé au démarrage
  s'il n'existe pas). Les virtuels qui comptent un autre appareil gardent l'effet là où il
  est choisi, comme les effets qui ne sont pas des effets Room.

  Pour que la page de l'appareil sur lequel on a choisi l'effet ne mente pas, la réponse du
  serveur (``POST /api/virtuals/<id>/effects``) ajoute ``virtual_id`` (le virtuel où il
  tourne) quand il diffère, et le bundle emmène alors la page sur ce virtuel (« Bureau + led
  du mur »), où réglages, préréglages et arrêt agissent sur l'effet. Les réglages, préréglages
  et arrêt envoyés à l'appareil (``Virtuals.effect_host``) vont de toute façon à la pièce
  tant que l'appareil n'a pas d'effet à lui, au lieu de répondre « Virtual … has no active
  effect ». Les réglages enregistrés de l'effet sont ceux de la pièce.

- **Catégorie « Room »** (38 effets) pour toute la pièce d'un coup, le bureau et la **led
  du mur** ensemble. L'interface les range dans un **troisième menu, « Effets Room »**,
  sous les deux autres. Chacun place les LED à leur vraie position (``Room`` dans
  ``ledfx/effects/utils/corsair.py``, ``RoomEffect`` dans ``ledfx/effects/utils/room.py``) :

  - Room Drop : quand les basses disparaissent le clavier scintille, la RAM bat de plus en
    plus vite et le mur se referme par les deux bouts ; quand elles reviennent tout blanchit
    et une onde part du PC vers le clavier et le mur ;
  - Room Build Drop : **montée, coupure, drop**. Quand les basses disparaissent et que le
    reste de la musique monte, la lumière **monte du bureau jusqu'au mur** (de plus en plus
    vive, de plus en plus loin dans le dégradé) et **strobe de plus en plus vite** à la fin
    (``strobe``) ; dans le **trou de silence juste avant le drop**, tout se coupe net, noir
    complet ; quand les basses reviennent la pièce **explose** en blanc et une onde part du PC.
    Le groove, la pause et les passages calmes restent doux entre les deux. Réglages :
    ``build_seconds`` (la durée d'une pause pour que la lumière arrive jusqu'au mur),
    ``sensitivity`` (entend les montées et les drops plus tôt) ; la **détection** est faite
    par ``Structure`` (``ledfx/effects/utils/structure.py``, voir « Pilote automatique ») ;
  - Room Autopilot : le **pilote automatique**. Il écoute ce que fait le morceau (**calme**,
    **groove**, **pause** quand les basses sortent, **montée** quand le reste de la musique
    monte, **coupure** dans le silence avant le drop, **drop**) et **change seul ce que la
    pièce montre, à la fin de la mesure**, à chaque changement du morceau : un effet par phase,
    un **nouveau dégradé** et un **nouveau découpage** (sections, sens, déplacement) à chaque
    changement (``new_gradient``, ``new_cut``), et un changement de temps en temps dans un long
    groove (``change_every`` mesures, 0 pour jamais). Le drop arrive **tout de suite**, avec
    un flash blanc, et le trou avant lui est noir (``blackout``). **Pour chaque phase on peut
    choisir un effet précis** (``calm_effect``, ``groove_effect``, ``pause_effect``,
    ``build_effect``, ``drop_effect`` : le nom d'un autre effet Room) **ou laisser « Auto »**,
    qui joue des effets adaptés tour à tour : de la douceur pour le calme (Chromatic,
    Swatches, Pointer, Beat Repeat, Spectrum Blocks), des vumètres pour la pause, des montées
    pour la montée (Build Drop en premier, Fuse, Loading, Staircase), des flashs nets pour le
    drop (Strobe Zones, Shards, Lasers, Glitch, Sections, Beacons) et tout le show pour le
    groove ; jamais deux fois le même d'affilée. ``fade`` : secondes pour passer d'un effet au
    suivant. ``sensitivity`` : à quel point il entend une pause, une montée, un drop. Les
    effets qu'il lance reprennent ce qu'il a déjà appris de la musique (``RoomEffect.adopt`` :
    battue, tempo, niveaux), donc ils sont tout de suite calés. ``speed`` et le dégradé sont
    transmis à l'effet joué. Tests : ``tests/test_room_autopilot.py``, ``tests/test_structure.py`` ;
  - Room Fireflies : des **lucioles** clignotent dans toute la pièce, chacune éclairant une zone
    (``fireflies``), chacune à son rythme et au hasard ; chaque temps entendu les remet un peu
    plus en phase (``pull``) jusqu'à ce que la pièce entière clignote ensemble sur le temps, et
    quand les temps s'arrêtent elles se désynchronisent. Plus la musique est forte, plus les
    flashs sont vifs ;
  - Room Race : une **course** sur toute la pièce, du clavier au bout du mur, avec trois coureurs,
    un par bande (basses, médiums, aigus) : plus leur partie de la musique est forte, plus ils
    vont vite, et chaque coup de leur bande leur donne un coup de fouet. Le premier arrivé inonde
    la pièce de sa couleur, puis tous repartent (``tail`` : longueur de la traînée) ;
  - Room Packets : des **paquets de données** voyagent le long de la chaîne d'appareils, du
    clavier jusqu'au mur : une grosse basse envoie un gros paquet lent, un coup des médiums un
    paquet moyen, un coup des aigus un petit paquet rapide, chacun de sa couleur ; chaque appareil
    flashe quand un paquet l'atteint et les câbles brillent faiblement (``length``, ``packets``) ;
  - Room Solar System : le PC est un **soleil** et des planètes (``planets``) tournent autour
    sur toute la pièce, chacune avec sa lune, plus lentes à mesure qu'elles s'éloignent ; chaque
    planète répond à une bande de la musique et enfle à chacun de ses coups, le soleil enfle avec
    chaque grosse caisse ;
  - Room Ballad : pour les **morceaux lents**, des flammes comme des briquets levés à un concert
    (``lights``), réparties sur toute la pièce, qui se balancent au rythme de la musique,
    vacillent, montent un peu à chaque grosse caisse et brûlent plus fort quand la musique est
    forte, sur une pièce qui luit faiblement en couleur chaude ;
  - Room Meteors : des météores traversent la pièce et s'écrasent sur le bureau, sous un
    ciel d'étoiles ;
  - Room Sequencer : un VJ automatique, un motif par mesure, calé sur le tempo tant que la
    musique joue, même quand les beats ne sont plus entendus (il ne reste jamais bloqué sur
    un motif), avec **un accent par bande** : anneau depuis le PC pour les basses, barre qui
    balaie la pièce pour les médiums, éclats pour les aigus ;
  - Room Sections : la pièce est découpée en sections qui **flashent vif et net** avec la
    musique, **dans une pièce noire** : à chaque coup, certaines sections s'allument d'un coup
    dans une couleur du dégradé, tiennent un instant puis sont coupées net, avec une courte
    pause sombre avant de pouvoir flasher à nouveau, les autres prenant leur tour (une sur
    deux, l'une après l'autre ou au hasard) ; un coup d'aigus déclenche un flash bref d'une
    couleur contrastée ailleurs. **Les sections changent de place** : toutes les quelques
    mesures leurs limites sautent ou glissent vers de nouvelles positions (sections de
    largeurs différentes), et le découpage peut changer de sens. Un flash en cours reste où il
    est né quand les sections bougent. Entre les flashs rien n'est allumé, sauf si on le
    demande : un dégradé fluide peut couler derrière (``flow``), ou prendre la place des flashs
    pendant une mesure (``fluid_every``). Réglages : ``sections`` (2 à 12), ``layout``
    (*Across* : tranches du clavier au PC, le mur coupé avec ; *Chain* : le long de la chaîne
    d'appareils, le mur en dernier ; *Devices* : appareils entiers, jamais coupés ; *Mixed* :
    l'un après l'autre, à chaque déplacement), ``move`` (*Never*, *Jump* : les limites sautent,
    *Slide* : elles glissent) et ``move_every`` (mesures entre deux déplacements),
    ``pattern`` (*Alternate*, *Chase*, *Random*), ``reacts_to`` (la partie de la musique qui
    déclenche les flashs : *Bass* (la grosse caisse et les notes graves), *Mids*, *Highs*, ou
    *All* par défaut : basses et médiums, les aigus ajoutant leurs flashs brefs),
    ``sensitivity`` (seuil de déclenchement),
    ``flash_length`` (durée d'un flash), ``fade`` (0 coupe net, 1 fond doucement), ``pause``
    (pause sombre après un flash), ``flow`` (0 par défaut : pièce noire entre les flashs),
    ``fluid_every`` (0 par défaut : jamais de mesure fluide), et les réglages communs :
    dégradé (les couleurs) et ``speed`` (qui règle aussi la vitesse des déplacements) ;

  **Variantes de Room Sections** : quinze effets bâtis sur le même moteur
  (``ledfx/effects/utils/sections.py`` : la pièce découpée en sections, qui peuvent bouger ;
  la musique écoutée par bandes, avec sensibilité et choix de la bande ; des flashs par LED,
  coupés net ou fondus, avec une pause sombre). Tous flashent net dans une pièce noire, et
  tous ont le dégradé, la vitesse, le découpage (``layout``) et, sauf mention, ``sections`` et
  le déplacement des sections (``move``, ``move_every``) :

  - Room Strobe Zones : tant que la musique est frappée, les zones **strobent** (``rate`` Hz,
    ``duty``), une zone sur deux allumée pendant que les autres sont éteintes (``groups``),
    couleur changée à chaque coup ; le strobe s'arrête ``hold`` secondes après le dernier coup ;
  - Room Panels : la pièce est un **mur de panneaux** (sections × ``rows`` rangées du bureau
    au mur) dont une part (``density``) flashe à chaque coup, chacun de sa couleur ;
  - Room Cascade : à chaque coup une **vague de flashs** parcourt les sections l'une après
    l'autre (``delay``), dans le sens ``way`` (*Forward*, *Backward*, *Alternate*, *Outward*,
    *Inward*) ;
  - Room Mirror Sections : sections **en miroir** : deux sections à la même distance du milieu
    flashent ensemble, de la même couleur (``way`` : *Out* du milieu vers les bords, *In*,
    *Pairs*) ;
  - Room Spectrum Blocks : les sections sont le **spectre** de la musique, graves à un bout,
    aigus à l'autre ; chacune s'allume net quand sa partie passe le ``threshold`` et reste
    ``hold`` secondes ;
  - Room Swatches : des **nuanciers** : chaque section est une couleur du dégradé, avec une
    ligne sombre entre voisines (``gap``) ; à chaque coup une part (``swap``) s'éteint un
    instant (``blink``) et revient d'une autre couleur ;
  - Room Duel : deux **équipes** de sections (*Halves* ou *Interleaved*) : les basses frappent
    l'une, les médiums et les aigus l'autre, chacune de sa couleur ;
  - Room Accordion : les limites des sections **balancent à chaque temps** (``swing``) : une
    section sur deux s'élargit pendant que ses voisines rétrécissent, et les larges flashent ;
  - Room Staircase : un **escalier** d'une mesure : une marche de plus à chaque temps, avec un
    éclair blanc, jusqu'à la pièce entière au dernier temps, puis tout est coupé (``climb`` :
    *Up*, *Down*, *Alternate*) ;
  - Room Shards : des **éclats** : à chaque coup quelques tranches étroites (``shards``,
    ``width``) à des places au hasard (``axis``), de couleurs différentes ;
  - Room Cutouts : le **négatif** : la pièce est éclairée (``lit``) et à chaque coup des
    sections sont **découpées en noir** dedans, ce qui dessine leurs limites ;
  - Room Level Blocks : un **vumètre** en sections : plus c'est fort, plus il y en a d'allumées
    (``grow`` : *Start*, *Center*, *End*), qui s'éteignent d'un cran à la fois (``fall``) ;
  - Room Subdivide : la pièce est **coupée de plus en plus fin**, une mesure par niveau : entière,
    en deux, quatre, huit (``levels``), les moitiés flashant à tour de rôle ;
  - Room Beacons : des **gyrophares** : deux jeux de sections de deux couleurs contrastées, l'un
    clignote ``blinks`` fois puis l'autre ;
  - Room Pointer : un **pointeur** sur l'équilibre de la musique : la section où se trouve son
    poids (graves à un bout, aigus à l'autre, sur la plage entendue récemment) s'allume
    (``spread`` voisines) et saute quand l'équilibre bouge.
  - Room Tunnel : un tunnel néon dont la bouche est le PC ;
  - Room Disco : quatre projecteurs et une boule à facettes ;
  - Room Bounce : des balles tombent du mur, rebondissent sur le bureau et laissent une
    traînée ;
  - Room Glitch : une grille cyber que la musique brise **différemment selon la bande** :
    les basses gèlent ou inondent un appareil entier (et déchirent la pièce), les médiums
    décalent les couleurs de stretches moyens, les aigus bruitent quelques LED isolées ;

  Et ceux du même style, calés sur le beat (une horloge de la base ``RoomEffect`` reste
  accrochée au tempo tant que la musique joue) qui jouent avec les appareils comme des
  blocs :

  - Room Marquee : des guirlandes d'ampoules de théâtre, les appareils voisins courant en sens
    inverse, tout s'inversant à chaque mesure ;
  - Room Loading : une barre de chargement du clavier au bout du mur en huit temps, puis des
    flashs arc-en-ciel ;
  - Room Lasers : un spectacle de lasers, trois éventails de faisceaux qui s'ouvrent, tournent
    et se croisent, coupés en rythme ;

  Enfin cinq effets du même style qui font **autre chose pour chaque fréquence**. La base
  ``RoomEffect`` détecte les frappes de chaque bande (``hits``, ``pulse``) et sait de quelle
  bande est chaque LED (``zone`` : les ventilos, la pompe et le mur sont les basses, la RAM
  les médiums, le clavier et le tapis les aigus). Dans chacun, les trois bandes jouent un rôle
  différent :

  - Room Mosaic : trois couches de tuiles de tailles différentes, une par bande ;
  - Room Chromatic : aberration chromatique, les basses décalent le rouge, les médiums le vert
    et les aigus le bleu ;
  - Room Shuffle : les basses échangent deux appareils, les médiums font tourner les couleurs
    dans l'un, les aigus échangent des LED ;
  - Room Fuse : une mèche qui brûle sur toute la pièce puis explose, les basses font battre
    l'étincelle, les médiums font crépiter les braises, les aigus projettent des étincelles ;
  - Room Beat Repeat : une boucle qui répète les dernières images, longue pour les basses,
    bégayante pour les aigus.

  Les 48 autres effets Room (Orchestra, Storm, Aurora, Plasma, Heartbeat...) ont été
  **retirés le 2026-11-26**, ainsi que **Room Ambilight** (la pièce qui suivait les couleurs de
  l'écran) le jour même : il pesait trop sur le PC. Une config qui les nomme encore (effet actif, réglages
  enregistrés, dernier effet) les oublie au démarrage (``RETIRED_ROOM_EFFECTS`` dans
  ``ledfx/room.py``, ``Virtuals.drop_retired_effects``) au lieu d'avertir à chaque lancement.
  Un effet remis doit sortir de cette liste, sinon il est de nouveau oublié.

  **Un curseur « Speed »** (0,2 à 4, 1 par défaut) règle la vitesse de chaque effet Room :
  tout le mouvement de l'effet va plus ou moins vite, y compris l'horloge accrochée au tempo
  (elle gagne ``speed`` temps pour chaque coup entendu et reste calée sur les coups), sans
  changer la façon dont l'effet écoute la musique. Le réglage est dans ``RoomEffect.Config``
  (``ledfx/effects/utils/room.py``) : les effets font ``class Config(RoomEffect.Config)`` et lisent
  le temps que ``draw(dt)`` leur donne, déjà à la vitesse demandée.

  **Sans musique, la pièce s'éteint**, comme les effets Corsair : tous les effets Room (la
  base ``RoomEffect``, méthodes ``hear()`` et ``glow()``) retombent en une seconde environ à
  une faible lueur (``QUIET_GLOW``, 5 %), et l'horloge accrochée au tempo ainsi que le temps
  propre de l'effet (``clock``) s'arrêtent : plus de flash, de balayage ni de motif qui
  tourne dans le vide. La musique compte dès que le volume, ou une bande, dépasse
  ``HEARD_FROM`` (ou qu'un beat ou une frappe est entendu) ; elle est prise en compte tout de
  suite et ne s'efface qu'en une seconde, donc une courte pause ne noircit pas la pièce.

- **Simulateur de la pièce** : un bouton rond en bas à droite de chaque page de l'interface
  ouvre un panneau qui dessine **la pièce telle qu'elle est** : chaque LED du clavier, du tapis,
  des ventilos, de la pompe, de la RAM et du mur **à sa vraie position** (celle qu'utilisent
  les effets Room), dans la couleur qu'elle affiche à l'instant, avec le nom de chaque
  appareil. Les aperçus de l'interface sont réduits à quelques dizaines de LED
  (``visualisation_maxlen``) : le simulateur a son propre flux, en pleine résolution. Côté
  serveur ``ledfx/api/room.py`` : ``GET /api/room`` donne la disposition (position, appareil
  et mur de chaque LED, effet joué) et, sur une connexion WebSocket, envoie 30 fois par seconde
  la dernière image du virtuel de la pièce (les octets RVB de chaque LED), seulement tant que
  le panneau est ouvert. Côté page ``ledfx_frontend/static/js/room-sim.v1.js`` (un script
  d'aide, comme ``effect-sync`` : le bundle n'est pas touché), déclaré dans ``index.html`` et
  le precache du service worker. Le bouton agrandit, réduit ou ferme le panneau, et la page
  se souvient s'il était ouvert. Tests : ``tests/test_room_simulator.py`` (le script est exécuté
  sous Node avec une page factice).
- **Arranger la pièce dans le simulateur** (le crayon du panneau) : on **glisse chaque appareil**
  (clavier, tapis, ventilos, AIO, RAM, mur) là où il est vraiment, et **tous les effets Room
  suivent** : ce sont eux qui prennent la place de chaque LED de la disposition. Chaque appareil a un
  décalage (droite, haut, en largeurs de bureau, borné à 1,0 et 0,6) gardé dans
  ``room_layout.json`` du dossier de config et rechargé au démarrage (``ledfx/room.py``,
  ``load_room_layout`` / ``save_room_layout``) ; ``PUT /api/room`` avec ``{"offsets": {"clavier": [dx,
  dy]}}`` les change (sans appareil nommé tout revient en place : bouton ↺). Les effets en route
  recalculent leurs places à l'image suivante, en gardant la musique qu'ils jouaient
  (``RoomEffect.sync_layout`` et ``layout_version``), et les effets Desk suivent aussi. En
  corrigeant cela : les effets en sections (``Up``) supposaient qu'aucun appareil n'est sous le
  bureau. Tests : ``tests/test_room_layout_editing.py``.
- **Interface en français** : ``ledfx_frontend/i18n.json`` (le fichier des textes : ``exact`` pour
  un texte entier, ``patterns`` pour ceux qui portent un nombre) et ``static/js/i18n.v1.js``, qui le
  lit et remplace l'anglais par le français dans les textes, les infobulles et les champs de la page,
  ceux déjà là et ceux que React dessine ensuite ; un bouton **FR / EN** en bas à droite revient à
  l'anglais (le choix est retenu). Le serveur sert le fichier sur ``/i18n.json`` et le relit à
  chaque chargement : modifier le fichier suffit. Environ 1 260 textes : les menus, les pages
  Appareils, Scènes, Paramètres, Visualiseur, les réglages des effets Room, Corsair et Custom et
  les descriptions des effets Room. ``ledfxI18n.missing()`` (console du navigateur) liste les
  textes affichés qui n'ont pas de traduction, à ajouter au fichier. Les noms des effets et des
  appareils restent tels quels. Tests : ``tests/test_i18n.py`` (le script est exécuté sous Node).
- **Dégradé changé sans relancer l'effet** (corrigé le 2026-11-27) : un dégradé modifié n'était pris
  en compte qu'en changeant d'effet puis en revenant, pour **tous les effets Room et Corsair** :
  LedFx ne prévient un effet d'un changement de réglage que par les méthodes de sa classe et de
  ses parents directs, donc un effet deux niveaux sous ``GradientEffect`` ne recevait jamais
  l'ordre d'oublier l'ancien dégradé. Le cache du dégradé retient maintenant de quel réglage il vient
  et se refait dès qu'il change (``GradientEffect._assert_gradient``). Tests :
  ``tests/test_gradient_update.py``.
- **Un dégradé pour tous les effets** : un effet qui n'en a pas (le feu, l'océan, les
  batteries... des effets périphériques et Custom, et quelques effets d'origine de LedFx)
  reçoit trois réglages, éteints par défaut (l'effet reste alors exactement tel qu'il était) :
  **Recolor** (l'interrupteur), **Gradient** (le sélecteur que les autres effets ont déjà) et
  **Recolor by** : *Brightness* (les parties sombres prennent le début du dégradé, les claires sa
  fin : un feu ou un océan devient n'importe quelle palette) ou *Hue* (chaque couleur de
  l'effet est remplacée par celle du dégradé à la même place sur la roue des couleurs : un
  arc-en-ciel ou des batteries gardent leur variété). Le noir reste noir et chaque LED garde sa
  luminosité. Les réglages sont ajoutés à la config de chaque effet quand le registre est lu
  (``Effect.registry``, ``ledfx/effects/recolor.py``), et l'image finale est recolorée dans
  ``Effect.get_pixels`` : aucun effet n'a à le savoir. Les effets de diagnostic (``Diagnostic``)
  n'en ont pas, les 15 effets Room avaient déjà leur dégradé (vérifié : aucune couleur n'en sort).
  L'outil « dégradé global » de LedFx (appliquer un dégradé à tous les effets en cours) active
  aussi **Recolor** sur ces effets, sinon le dégradé n'y serait pas visible.
  Tests : ``tests/test_recolor.py``.
- **Curseurs de l'interface** : les réglages d'un effet (curseurs, cases numériques) ne
  sautent plus quand on les déplace. Avant, chaque cran partait au serveur et chaque réponse,
  même périmée, remettait le formulaire sur l'ancienne valeur : avec un serveur un peu lent le
  curseur reculait sous la souris. ``ledfx_frontend/static/js/effect-sync.v1.js`` envoie les
  changements d'un virtuel **une requête à la fois** (seule la valeur la plus récente de
  chaque réglage, au plus toutes les 60 ms) et le bundle (``custom7``) n'écrase pas le
  formulaire avec la réponse du serveur tant que ses propres changements sont en route (et
  0,9 s après le dernier). Tests : ``tests/test_frontend_sliders.py`` (le script d'aide est
  exécuté sous Node).
- **Pinceau LED** : le téléphone sert de télécommande et peint sur un ruban en le visant
  (gyroscope recalé par la boussole), en l'inclinant (accéléromètre) ou au doigt. Page
  ``/phone``, canal WebSocket ``/api/phone``, effet ``phone_paint``. Les capteurs exigent
  HTTPS : ``tools/phone_cert.py`` crée une autorité locale limitée aux adresses privées et
  au nom du PC, puis le certificat du port sécurisé.
- **Effets cachés** : la catégorie Non-Reactive et quelques autres effets sont retirés du
  sélecteur (``HIDDEN_EFFECTS`` dans ``ledfx/api/schema.py``), sans être supprimés, car
  LedFx s'en sert en interne.
- **Passerelle iCUE** (``icue_bridge/``) : copie du projet LedFx to iCUE bridge, qui reçoit
  les flux UDP de LedFx et les applique aux périphériques Corsair par le SDK iCUE (iCUE lancé,
  SDK activé ; Python 3 avec ``cuesdk`` et ``psutil``, installés au premier lancement). Ses
  réglages sont dans ``icue_bridge/config.json``, son mode d'emploi dans ``icue_bridge/README.md``.
- **Lanceur Windows** ``lancer_ledfx.bat`` : config locale ``dev_config\`` (jamais publiée),
  port 18899, HTTPS du téléphone sur 18900 (au-dessus de 15000 pour échapper aux plages que
  Windows réserve). Il tourne **sans droits administrateur** : rien dans LedFx ni dans
  la passerelle n'en a besoin, et iCUE (vérifié le 2026-11-26) tourne lui aussi sans. La
  passerelle exige seulement les mêmes droits qu'iCUE : si iCUE est un jour réglé pour tourner
  en administrateur, mettre ``ADMIN=1`` en tête du fichier, qui se relance alors tout seul en
  administrateur (Windows demande confirmation). LedFx **et la passerelle iCUE tournent dans
  cette seule fenêtre** : ``tools/lancer.py`` démarre la passerelle cachée (son journal est
  ``icue_bridge/ledfx_icue_bridge.log``) et la rattache à un job Windows, qui l'arrête, elle
  et le processus dans lequel elle se relance quand iCUE se bloque, dès que LedFx s'arrête,
  même si la fenêtre est fermée. **L'interface web ne s'ouvre plus toute seule au démarrage**
  (``OPEN_BROWSER=0`` en tête du fichier, qui passe ``--no-browser`` au lanceur ; adresse :
  ``http://localhost:18899``) ; ``OPEN_BROWSER=1`` la rouvre dans le navigateur à chaque
  lancement. Relancer le script alors que LedFx tourne déjà ouvre l'interface, ce qu'on lui demande
  alors. Quand elle s'ouvre c'est par l'explorateur, donc avec les droits normaux pour le
  navigateur même en ``ADMIN=1``. ``START_BRIDGE=0`` en tête du fichier pour lancer LedFx
  seul.
- **Presets : un nouveau ne remplace plus un ancien** (corrigé le 2026-11-27). L'identifiant d'un
  preset est tiré de son nom en ne gardant que les lettres et les chiffres ASCII, donc des noms
  différents tombaient sur le même (« Été » et « été » étaient tous deux ``t``, un nom fait
  seulement d'accents ou de symboles était ``default``) et le dernier enregistré écrasait
  l'autre sans rien dire. Maintenant les accents sont retirés des lettres (« Été » donne ``ete``) et un
  nom qui tomberait sur l'identifiant d'un preset d'un autre nom prend un numéro (``ete-2``) :
  ``preset_id_for`` dans ``ledfx/api/virtual_presets.py``. Enregistrer deux fois exactement le
  même nom met toujours ce preset à jour. Tests : ``tests/test_preset_ids.py``.

Organisation du dépôt
---------------------
La racine ne garde que ``lancer_ledfx.bat`` (le lanceur) et ce qu'exigent les outils
(``pyproject.toml``, ``uv.lock``, ``.gitignore``, ``.gitattributes``, ``.vscode``) :

- ``ledfx/``, ``ledfx_frontend/``, ``ledfx_assets/``, ``loopback/`` : l'application ;
- ``icue_bridge/`` : la passerelle iCUE ; ``dev_config/`` : la config locale (jamais publiée) ;
- ``tests/`` : les tests ; ``tools/`` : les outils (certificat du téléphone, analyse de
  performance, référence de typage ``pyrefly_errors.json``…) ; ``openapi/`` : la spec de l'API ;
- ``docs/`` : la documentation d'LedFx ; ``docs/projet/`` : ce README, la licence et les auteurs.

What is LedFx?
----------------
LedFx makes your LEDs dance to audio!
What LedFx offers is the ability to take audio input, and instantaneously processes the audio into realtime light show to multiple LED strips/matrix.
No need to spend hours on end to program one song to program your LEDs, as LedFx will do this all for you!

LedFx real-time LED strip music visualization effect controller using is a network based devices (ESP8266/ESP32/Raspberry Pi 4) with support for advanced real-time audio effects! LedFx can control multiple devices and works great with cheap ESP8266/ESP32 nodes allowing for cost effective synchronized effects across your entire house!

Ledfx comes with a browser based front end for configuration, control and live visualisation on port 8888 by default.

| http://localhost:8888
| http://127.0.0.1:8888


Demos
-------

Visit and join our `Discord`_ where community members show off their projects. Check out the #projects or #show-and-tell channels.

📑 Quick start guide and documentation📖
------------------------------------------

Head over to `releases`_ to get the latest releases for Windows and Mac. For linux, use pip.

**Bleeding edge (Experimental)**

If you want the absolute bleeding edge and are not afraid of using the terminal, take a look at the detailed installation instructions here: `Installation documentation`_.

**Documentation**

Documentation for the latest release can be found here: `Stable documentation`_

Documentation built against this repository can be found here: `Latest documentation`_


😍 Show me how to make one!
-----------------------------

The below image describes a basic setup - LedFx running on PC, communicating with a WLED Device controlling an LED strip.

.. image:: https://raw.githubusercontent.com/LedFx/LedFx/main/docs/_static/topology.png

.. list-table::
   :widths: 75 75
   :header-rows: 1

   * - Component
     - Example
   * - Computer running LedFx
     - Windows 10, `LedFx.exe`_
   * - Browser to access the LedFx web interface
     - Chrome/Edge/Firefox/Safari

       http://127.0.0.1:8888
   * - Networked device controlling LED Strip
     - ESP8266 NODEMCU v3 running `WLED`_
   * - Addressable LED strip
     - DC5V WS2812B 5 meters 60LED/m IP67
   * - Power supply for LED Strip and ESP
     - 5V 10 amps LED Power Supply
   * - Something to connect the wires together!
     - Soldering iron/solder

#. **Build your networked LED Strip.**
      - For most, this is the difficult step. Don't worry! There's guides here and online, and plenty of people able to help on WLED and LedFx Discord.
      - Follow the `WLED guide to connect the LED strip and ESP together <https://kno.wled.ge/basics/getting-started/>`_.
      - `Flash WLED to the ESP device <https://kno.wled.ge/basics/install-binary/>`_.
      - Ensure all WLED devices are powered on, and connected to your Wi-Fi.
      - Test you can access the WLED web interface from your PC. If so, then you're good to go!

#. **Install LedFx.**
      - For PC and Mac, see our `releases`_, or see the `installation documentation`_ for more information.
      - For linux, you can use pip to install ledfx - however you may need to install some dependencies first. See the `installation documentation`_ for more information.

#. **Direct computer audio output to LedFx.**
      - By default on Windows LedFx will attempt to listen to your system audio.
      - More information for `Linux and macOS users here <https://ledfx.readthedocs.io/en/latest/settings/directing_audio.html>`_.
      - Play some music in the background.

#. **Start LedFx.**
      - With any desired launch options. See `Command Line Options <https://ledfx.readthedocs.io/en/latest/launch.html>`_.
      - Use --open-ui to open the web interface automatically in your default browser, or navigate to http://127.0.0.1:8888 directly.
      - Your WLED devices should appear in LedFx, automagically configured and ready to go! 🎆🔥
      - If not, on the bottom click Home,  -> ``Scan for WLED devices`` button, or click on the big plus sign and ``Add Device`` to add them manually.
      - If they're still not showing up, make sure they're powered on and properly connected to your WiFi.

#. **Start using effects!**
      - Click on the device, select an effect eg ``scroll`` under Classic
      - Your lights should now be reacting realtime to your music! Enjoy the show 🌈


🧑‍💻 Join the LedFx Community
------------------------------

Join the Discord server to discuss everything about LedFx!  |Discord|

To join, click on the Discord button below:

.. image:: https://discordapp.com/api/guilds/469985374052286474/widget.png?style=banner2
   :width: 30%
   :target: https://discord.com/invite/xyyHEquZKQ

Contributing
--------------
Pull requests are welcome. Once tested, contact LedFx developer community on Discord to discuss the next step.

Please read our `Contributing Guidelines <https://ledfx.readthedocs.io/en/latest/contributing.html>`_ for detailed information on contribution expectations, code quality requirements, and community standards.

We expect and require all contributors to read, understand and follow our `Code of Conduct <https://github.com/LedFx/LedFx/blob/main/CODE_OF_CONDUCT.md>`_.

Credits: `Contributors-&-About`_

License
---------
`GPL-3`_


.. _`GPL-3`: https://choosealicense.com/licenses/gpl-3.0/
.. _`LedFx.exe`: https://github.com/LedFx/LedFx/releases/latest
.. _`LedFx Guide`: https://ledfx.readthedocs.io/en/latest/index.html
.. _`WLED`: https://kno.wled.ge
.. _`releases`: https://github.com/LedFx/LedFx/releases/latest
.. _`Installation documentation`: https://ledfx.readthedocs.io/en/latest/installing.html
.. _`Stable documentation`: https://ledfx.readthedocs.io/en/stable/
.. _`Latest documentation`: https://ledfx.readthedocs.io/en/latest/
.. _`our website`: https://ledfx.app
.. _`Discord`: https://discord.gg/xyyHEquZKQ
.. _`Contributors-&-About`: https://ledfx.app/about/
.. _`How to: Enable Stereo Mix in Windows 10`: https://thegeekpage.com/stereo-mix/


.. |Build Status| image:: https://github.com/LedFx/LedFx/actions/workflows/ci.yml/badge.svg
   :target: https://github.com/LedFx/LedFx/actions/workflows/ci.yml
   :alt: Build Status
.. |Build Status Docs| image:: https://readthedocs.org/projects/ledfx/badge/?version=main
   :target: https://ledfx.readthedocs.io/
   :alt: Documentation Status
.. |License| image:: https://img.shields.io/badge/license-GPL3-blue.svg
   :alt: License
.. |Discord| image:: https://img.shields.io/badge/chat-on%20discord-7289da.svg
   :target: https://discord.gg/xyyHEquZKQ
   :alt: Discord
.. |Contributor Covenant| image:: https://img.shields.io/badge/Contributor%20Covenant-v2.0%20adopted-ff69b4.svg
   :target: CODE_OF_CONDUCT.md
