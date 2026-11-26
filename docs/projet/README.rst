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

- **Catégorie « Room »** (16 effets) pour toute la pièce d'un coup, le bureau et la **led
  du mur** ensemble. L'interface les range dans un **troisième menu, « Effets Room »**,
  sous les deux autres. Chacun place les LED à leur vraie position (``Room`` dans
  ``ledfx/effects/utils/corsair.py``, ``RoomEffect`` dans ``ledfx/effects/utils/room.py``) :

  - Room Drop : quand les basses disparaissent le clavier scintille, la RAM bat de plus en
    plus vite et le mur se referme par les deux bouts ; quand elles reviennent tout blanchit
    et une onde part du PC vers le clavier et le mur ;
  - Room Meteors : des météores traversent la pièce et s'écrasent sur le bureau, sous un
    ciel d'étoiles ;
  - Room Sequencer : un VJ automatique, un motif par mesure, calé sur le tempo tant que la
    musique joue, même quand les beats ne sont plus entendus (il ne reste jamais bloqué sur
    un motif), avec **un accent par bande** : anneau depuis le PC pour les basses, barre qui
    balaie la pièce pour les médiums, éclats pour les aigus ;
  - Room Sections : la pièce est découpée en sections qui **flashent vif et net** avec la
    musique : à chaque coup, certaines sections s'allument d'un coup dans une couleur du
    dégradé, tiennent un instant puis sont coupées net, avec une courte pause sombre avant de
    pouvoir flasher à nouveau, les autres prenant leur tour (une sur deux, l'une après l'autre
    ou au hasard) ; un coup d'aigus déclenche un flash bref d'une couleur contrastée ailleurs.
    Entre les flashs un dégradé fluide peut couler derrière, et toutes les quelques mesures les
    flashs laissent la place à une mesure de dégradé fluide. Réglages : ``sections`` (2 à 12),
    ``layout`` (*Across* : tranches du clavier au PC, le mur coupé avec ; *Chain* : le long de
    la chaîne d'appareils, le mur en dernier ; *Devices* : appareils entiers, jamais coupés),
    ``pattern`` (*Alternate*, *Chase*, *Random*), ``sensitivity`` (seuil de déclenchement),
    ``flash_length`` (durée d'un flash), ``fade`` (0 coupe net, 1 fond doucement), ``pause``
    (pause sombre après un flash), ``flow`` (part de dégradé fluide derrière), ``fluid_every``
    (toutes les N mesures une mesure fluide, 0 jamais), et les réglages communs : dégradé
    (les couleurs) et ``speed`` ;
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
  **retirés le 2026-11-26**. Une config qui les nomme encore (effet actif, réglages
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
  même si la fenêtre est fermée. L'interface web s'ouvre par l'explorateur, donc avec les
  droits normaux pour le navigateur même en ``ADMIN=1``. ``START_BRIDGE=0`` en tête du fichier pour lancer LedFx
  seul.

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
