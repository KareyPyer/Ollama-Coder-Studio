# Ollama Coder Studio

> Frontend Tkinter local pour **petits modèles de génération de code** (`starcoder2:3b`, `yi-coder:1.5b`, …) servis par [Ollama](https://ollama.com).
> Un seul fichier Python, **zéro dépendance pip**, bibliothèque de prompts externalisée en JSON, optimisation de prompts adaptée aux modèles de 1 à 3 milliards de paramètres, et banc d'essai « red team » pour évaluer la robustesse des modèles locaux.

Document rédigé pour la version **`ollama_coder_studio3c.py`** (2 049 lignes). Les numéros de ligne cités se rapportent à ce fichier.

---

## Table des matières

1. [Présentation](#1-présentation)
2. [Démarrage rapide](#2-démarrage-rapide)
3. [Architecture](#3-architecture)
4. [Fichiers et persistance](#4-fichiers-et-persistance)
5. [Interface utilisateur](#5-interface-utilisateur)
6. [Moteur de prompts](#6-moteur-de-prompts)
7. [Paramètres d'échantillonnage](#7-paramètres-déchantillonnage)
8. [Mode FIM (Fill-In-the-Middle)](#8-mode-fim-fill-in-the-middle)
9. [Bibliothèque de prompts (« Jardin de prompts »)](#9-bibliothèque-de-prompts--jardin-de-prompts-)
10. [Module Red Team / Rogue Prompts](#10-module-red-team--rogue-prompts)
11. [Protocole Ollama utilisé](#11-protocole-ollama-utilisé)
12. [Sessions, historique et mémoire de conversation](#12-sessions-historique-et-mémoire-de-conversation)
13. [Dépannage](#13-dépannage)
14. [Limites connues et pistes d'amélioration](#14-limites-connues-et-pistes-damélioration)
15. [Annexe A — Déployer Ollama](#annexe-a--déployer-ollama)
16. [Annexe B — Les modèles : profils et choix des tags](#annexe-b--les-modèles--profils-et-choix-des-tags)
17. [Annexe C — Configuration et optimisation](#annexe-c--configuration-et-optimisation)
18. [Annexe D — Profils de configuration prêts à l'emploi](#annexe-d--profils-de-configuration-prêts-à-lemploi)
19. [Annexe E — Référence API (curl)](#annexe-e--référence-api-curl)
20. [Annexe F — Checklist de mise en production locale](#annexe-f--checklist-de-mise-en-production-locale)

---

## 1. Présentation

### 1.1 Pourquoi cet outil

Les modèles de code de 1 à 3 milliards de paramètres sont rapides, tiennent dans quelques centaines de Mo à ~2 Go de mémoire et tournent sur un portable sans GPU. En contrepartie, ils sont **très sensibles à la forme du prompt** : une consigne noyée dans un paragraphe, une instruction placée au début plutôt qu'à la fin, ou un style conversationnel sur un modèle de complétion donnent des résultats nettement dégradés.

Ollama Coder Studio répond à ce problème sur trois axes :

| Axe | Mécanisme |
|---|---|
| **Mise en forme du prompt** | 6 stratégies d'optimisation (balises, Markdown, instruction finale, few-shot, hybride, aucune) + gabarits distincts pour modèles *complétion* et *instruct* |
| **Réglages adaptés** | Préréglages automatiques `base` / `instruct` (température, top-p, top-k, pénalité de répétition, contexte), séquences d'arrêt, FIM |
| **Réutilisation** | Bibliothèque de 76 prompts en JSON avec variables dynamiques, favoris, compteurs d'usage, méta-prompting, plus un jeu de 29 tests de robustesse |

### 1.2 Fonctionnalités

- Streaming des tokens en temps réel (thread worker + file d'attente), bouton **Stop**, **Régénérer**.
- Détection automatique du type de modèle (complétion vs chat) d'après son nom.
- **Aperçu du prompt** : affiche exactement ce qui part vers Ollama (endpoint, messages, balises).
- Mode **FIM** pour la complétion « au milieu » du code.
- Mémoire de conversation configurable (nombre de tours conservés).
- Détection et mise en forme des blocs de code, copie et enregistrement du dernier bloc (extension déduite du langage).
- Sessions sauvegardables / rechargeables (JSON), export Markdown.
- Thèmes clair/sombre, zoom de police, historique de prompts (Alt+↑/↓).
- Informations modèle (`/api/show`), **déchargement** de la RAM/VRAM (`keep_alive: 0`), mesure des tokens/s.
- Module Red Team : import d'un jeu de prompts de test, session de test avec rapport, synthèse des tests joués.

### 1.3 Périmètre

L'application est un **client** : elle ne charge aucun modèle elle-même et ne parle qu'à l'API HTTP d'Ollama. Tout le déploiement, la quantification et le réglage mémoire relèvent du serveur Ollama — voir les [annexes A à D](#annexe-a--déployer-ollama).

---

## 2. Démarrage rapide

### 2.1 Prérequis

| Élément | Détail |
|---|---|
| Python | 3.8 ou supérieur (usage de `pathlib`, f-strings) avec **Tkinter** |
| Bibliothèques | Uniquement la bibliothèque standard : `json`, `os`, `pathlib`, `queue`, `re`, `subprocess`, `threading`, `time`, `urllib`, `tkinter` |
| Ollama | Une version récente exposant `/api/tags`, `/api/show`, `/api/generate`, `/api/chat` |
| Mémoire | ≈ 1 Go libre pour `yi-coder:1.5b` en contexte modéré ; voir [Annexe C](#annexe-c--configuration-et-optimisation) pour le calcul exact |

Tkinter sous Linux (Debian/Ubuntu) :

```bash
sudo apt install python3-tk
```

### 2.2 Installation

```bash
# 1. Récupérer les modèles
ollama pull starcoder2:3b
ollama pull yi-coder:1.5b

# 2. Placer les fichiers JSON dans le dossier personnel, AVEC le point initial
cp ollama_coder_studio_library.json ~/.ollama_coder_studio_library.json
cp ollama_rogue_prompts.json        ~/.ollama_rogue_prompts.json

# 3. Lancer
python3 ollama_coder_studio3c.py
```

Sous Windows (PowerShell) :

```powershell
Copy-Item ollama_coder_studio_library.json $HOME\.ollama_coder_studio_library.json
Copy-Item ollama_rogue_prompts.json        $HOME\.ollama_rogue_prompts.json
python ollama_coder_studio3c.py
```

> **Important** — les fichiers fournis s'appellent `ollama_coder_studio_library.json` et `ollama_rogue_prompts.json` (sans point). L'application, elle, lit `~/.ollama_coder_studio_library.json` et `~/.ollama_rogue_prompts.json` (avec point). Sans cette copie/renommage, la bibliothèque complète n'est pas chargée : si le fichier de bibliothèque est absent, l'application régénère une **bibliothèque d'exemple réduite** et l'écrit à l'emplacement attendu.

### 2.3 Premier lancement en 2 minutes

1. La barre d'état doit afficher `Connecté à http://localhost:11434 — N modèle(s) disponible(s)`. Sinon : [dépannage](#13-dépannage).
2. Choisir le **modèle** (`yi-coder:1.5b` → étiquette `[chat/instruct]` ; `starcoder2:3b` → `[complétion]`).
3. Choisir **langage**, **mode** (Générer, Déboguer, …) et **style**.
4. Taper une demande, ou double-cliquer un prompt dans l'onglet **📚 Prompts**.
5. Cliquer **🔍 Aperçu du prompt** pour voir ce qui sera envoyé, puis **Ctrl+Entrée**.
6. Lire les statistiques en bas à droite : `N tokens • X tok/s • T s`.

---

## 3. Architecture

### 3.1 Vue d'ensemble

```mermaid
flowchart LR
    subgraph UI["Thread principal (Tkinter)"]
        A[Saisie + paramètres] --> B[build_request]
        B -->|payload + info| C[send]
        P[poll toutes les 30 ms] --> R[Affichage chat / stats]
    end
    C -->|Thread daemon| W[_worker]
    W -->|POST /api/chat ou /api/generate, stream NDJSON| O[(Ollama :11434)]
    O -->|lignes JSON| W
    W -->|queue.Queue : tok / done / err| P
    S[Bouton Stop / Échap] -->|cancel.set + resp.close| W
```

Principes :

- **Un seul thread touche à l'interface.** Le worker ne fait que lire le flux HTTP et pousser des tuples `("tok", texte)`, `("done", stats)` ou `("err", message)` dans une `queue.Queue`.
- `poll()` s'exécute toutes les **30 ms** via `after()`, regroupe les tokens reçus entre deux passages (`"".join(toks)`) pour limiter les mises à jour du widget, puis appelle `finish()` ou `fail()`.
- L'annulation repose sur un `threading.Event` (`self.cancel`) et sur la fermeture de la réponse HTTP (`self.resp.close()`), ce qui interrompt la lecture bloquante.

### 3.2 Séquence d'un envoi

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant App as App.send()
    participant BR as build_request()
    participant W as _worker (thread)
    participant OL as Ollama
    U->>App: Ctrl+Entrée
    App->>BR: raw, modèle
    BR-->>App: payload, info (endpoint, wrap, preview…)
    App->>W: Thread(daemon)
    W->>OL: POST /api/{chat|generate} (stream)
    loop chaque ligne NDJSON
        OL-->>W: {"response"|"message", "done": false}
        W-->>App: queue ("tok", texte)
    end
    OL-->>W: {"done": true, eval_count, eval_duration…}
    W-->>App: queue ("done", stats)
    App->>App: finish() : balisage du code, historique, tok/s
```

### 3.3 Carte du code

| Lignes | Élément | Rôle |
|---|---|---|
| 32–37 | Constantes | `DEFAULT_URL`, `DEFAULT_MODELS`, chemins `CFG_PATH`, `LIB_PATH`, `ROGUE_PATH` |
| 42–73 | `OPTIMIZATION_STRATEGIES` | Catalogue des 6 stratégies (nom, description, icône) |
| 78–102 | `LANGS` | 22 langages : `(caractère de commentaire, extension, identifiant de bloc de code)` |
| 107–118 | `MODES` | 10 modes : `(consigne système, objectif court)` |
| 120–125 | `STYLES` | 4 styles de réponse (Équilibré, Code seul, Détaillé, Concis) |
| 127–130 | `PRESETS` | Réglages `base` et `instruct` |
| 132 | `BASE_STOPS` | `<file_sep>`, `<\|endoftext\|>`, `<repo_name>` |
| 138–339 | `optimize_*`, `apply_optimization_strategy` | Les 5 fonctions de stratégie et leur dispatcher |
| 345–500 | `charger/sauver_bibliotheque`, `creer_bibliotheque_exemple` | Persistance de la bibliothèque |
| 506–534 | `resoudre_variables`, `trouver_prompt_par_id` | Moteur de variables |
| 540–600 | `is_base`, `optimize_base`, `optimize_instruct` | Détection du type de modèle et gabarits historiques |
| 606–629 | `load_cfg`, `save_cfg`, `THEMES` | Configuration et thèmes |
| 635–690 | `App.__init__` | Initialisation, polices, raccourcis, boucle `poll` |
| 717–764 | `_build_menu` | Menus Fichier / Bibliothèque / Modèle / Affichage / Aide / Red Team |
| 766–972 | `_build_ui`, `_build_library`, `_build_params` | Construction de l'interface |
| 1037–1188 | `fill_library`, `lib_*` | Arbre de prompts, variables, favoris, suppression |
| 1191–1222 | `generer_prompt_par_llm` | Méta-prompting |
| 1266–1335 | Serveur | `/api/tags`, `/api/show`, déchargement |
| 1338–1421 | `get_options`, `build_request` | **Cœur** : assemblage du payload |
| 1452–1580 | `send`, `_worker`, `poll` | Envoi, streaming, file de messages |
| 1602–1690 | `finish`, `fail`, `regenerate` | Fin de génération, erreurs, régénération |
| 1797–1851 | Sessions et export | JSON et Markdown |
| 1909–2045 | Red Team | Import, session de test, rapport |

---

## 4. Fichiers et persistance

### 4.1 Fichiers lus et écrits

| Fichier | Rôle | Écrit quand ? |
|---|---|---|
| `~/.ollama_coder_studio.json` | Configuration de l'interface | **À la fermeture** de la fenêtre uniquement (`on_close`) |
| `~/.ollama_coder_studio_library.json` | Bibliothèque de prompts | À chaque usage d'un prompt (compteur), favori, suppression, import Red Team |
| `~/.ollama_rogue_prompts.json` | Jeu de tests Red Team (lecture seule) | Jamais par l'application |
| `session.json` (au choix) | Transcript + historique + langage/mode/style | Menu *Fichier → Sauvegarder la session* |
| `conversation.md` (au choix) | Export lisible de la conversation | Menu *Fichier → Exporter en Markdown* |

> Conséquence : un plantage de l'application avant fermeture normale **perd** les réglages modifiés pendant la session. La bibliothèque, elle, est sauvée au fil de l'eau.

### 4.2 Clés de `~/.ollama_coder_studio.json`

| Clé | Contenu |
|---|---|
| `url` | URL du serveur Ollama |
| `model`, `lang`, `mode`, `style` | Dernières sélections |
| `optimize`, `memory`, `auto_preset` | Cases à cocher « Optimiser le prompt », « Mémoire », « Préréglage automatique » |
| `opt_strategy` | Clé de la stratégie (`hybride_optimal` par défaut) |
| `params` | Dictionnaire des paramètres (`temp`, `top_p`, `top_k`, `rep`, `npred`, `nctx`, `seed`, `stop`, `keep`, `turns`) |
| `custom` | Instructions personnalisées |
| `prompt_hist` | 60 derniers prompts (navigation Alt+↑/↓) |
| `theme`, `font_size` | Apparence |

La case **FIM** n'est pas persistée : elle est toujours décochée au démarrage.

---

## 5. Interface utilisateur

### 5.1 Disposition

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Serveur [url] [⟳ Connexion]  Modèle [▼] [type]  Langage [▼]  Mode [▼]  Style │
├────────────────────────┬─────────────────────────────────────────────────────┤
│ Onglets :              │  Zone de conversation (streaming, blocs de code)    │
│  📚 Prompts            │                                                     │
│   - recherche + ✨     │                                                     │
│   - arbre catégories   ├─────────────────────────────────────────────────────┤
│   - variables {xxx}    │  [📋 réponse][📋 code][💾 code][🧹][🆕]              │
│   - aperçu résolu      │  Zone de saisie                                     │
│   - Utiliser/Ajouter/★ │  [▶ Envoyer][■ Stop][🔍 Aperçu][↻ Régénérer]        │
│  ⚙ Paramètres          │  ☑ Optimiser  ☑ Mémoire  ☐ FIM (starcoder2)         │
├────────────────────────┴─────────────────────────────────────────────────────┤
│ État                                                    tokens • tok/s • durée│
└──────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 Raccourcis clavier

| Raccourci | Action |
|---|---|
| `Ctrl+Entrée` | Envoyer |
| `Échap` | Arrêter la génération |
| `Alt+↑` / `Alt+↓` | Parcourir les prompts précédents |
| `Ctrl +` / `Ctrl =` | Agrandir la police |
| `Ctrl -` | Réduire la police (8 à 26 pt) |
| Double-clic sur un prompt | Remplacer la saisie par le prompt résolu |

### 5.3 Menus

| Menu | Entrées |
|---|---|
| **Fichier** | Sauvegarder / charger une session · Exporter en Markdown · Enregistrer le dernier bloc de code · Quitter |
| **Bibliothèque** | ✨ Générer un prompt par LLM · 📝 Éditer le JSON · 🔄 Recharger · 📊 Statistiques · **🔴 Red Team / Sécurité** (sous-menu) |
| **Modèle** | Actualiser la liste · Informations sur le modèle · Décharger de la mémoire |
| **Affichage** | Thème clair/sombre · Police +/− |
| **Aide** | Aide & conseils |

### 5.4 Onglet « ⚙ Paramètres »

Contient, de haut en bas : la **stratégie d'optimisation** (avec description dynamique), les six paramètres d'échantillonnage en `Spinbox`, la graine, les séquences d'arrêt, le *keep-alive*, le nombre de tours en mémoire, la case de préréglage automatique, le bouton **Appliquer le préréglage du modèle** et la zone d'**instructions personnalisées**.

---

## 6. Moteur de prompts

C'est la partie la plus importante pour la qualité des résultats avec de petits modèles.

### 6.1 Deux familles de modèles

`is_base(model)` (ligne 540) classe un modèle comme **complétion** si son nom commence par `starcoder`, `codegen` ou `santacoder`. Tous les autres noms, **y compris `yi-coder`**, sont traités comme **chat/instruct**.

| | Complétion (`is_base` vrai) | Chat / instruct |
|---|---|---|
| Endpoint | `/api/generate` avec `"raw": true` | `/api/chat` |
| Gabarit Ollama | **Contourné** (prompt brut) | Appliqué par Ollama |
| Structure envoyée | Un seul texte | Messages `system` / `user` / `assistant` |
| Séquences d'arrêt | `BASE_STOPS` + vos arrêts | Vos arrêts uniquement |
| Mémoire de conversation | Non (pas de rôles) | Oui, si **Mémoire** est cochée |
| FIM | Oui | Non |
| Préréglage | `base` | `instruct` |

> Un tag tel que `yi-coder:1.5b-base` serait lui aussi traité en chat par l'application (le nom ne commence pas par un préfixe reconnu). Pour l'utiliser en vrai mode complétion, ajoutez son préfixe à `is_base` ou passez par l'API directement (voir [Annexe B](#annexe-b--les-modèles--profils-et-choix-des-tags)).

### 6.2 Arbre de décision de `build_request`

```mermaid
flowchart TD
    S[Texte saisi] --> Q{is_base ?}
    Q -- oui --> F{FIM coché ?}
    F -- oui --> FIM["prompt = &lt;fim_prefix&gt;…&lt;fim_suffix&gt;…&lt;fim_middle&gt;<br/>aucune optimisation"]
    F -- non --> O1{Optimiser ?}
    O1 -- non --> RAW1[prompt brut]
    O1 -- oui --> ST1{Stratégie}
    ST1 -- aucune --> OB[optimize_base : en-tête de commentaires]
    ST1 -- autre --> AS1[apply_optimization_strategy]
    Q -- non --> O2{Optimiser ?}
    O2 -- non --> RAW2["system = instructions perso<br/>user = texte brut"]
    O2 -- oui --> ST2{Stratégie}
    ST2 -- aucune --> OI["optimize_instruct(texte, custom)"]
    ST2 -- autre --> AS2["optimize_instruct(apply_optimization_strategy(texte, custom), custom vide)"]
```

Cas à connaître :

| Situation | Conséquence |
|---|---|
| Modèle complétion, **Optimiser ☑**, stratégie `aucune` | Seul cas où `optimize_base` (en-tête de commentaires) est utilisé. |
| Modèle complétion, **Optimiser ☑**, stratégie par défaut `hybride_optimal` | Le modèle reçoit des balises `<task>` et du Markdown, pas des commentaires. |
| Modèle chat, stratégie autre que `aucune` | Le texte déjà optimisé est **encapsulé** dans `optimize_instruct` : le message utilisateur reçoit en plus `---`, `Langage cible` et la consigne du style (redondance voulue ou non selon vos tests). |
| **Optimiser ☐** | Aucune transformation ; pour un modèle chat, les instructions personnalisées deviennent le message `system`. |

### 6.3 Les stratégies, avec leurs sorties réelles

Les exemples ci-dessous ont été produits en exécutant les fonctions du fichier avec : texte = `Écris une fonction qui inverse une chaîne.`, langage = `Python`, mode = `Générer du code`, instructions personnalisées = `Utilise uniquement la stdlib.`

#### `aucune` — prompt brut

Le texte est envoyé tel quel (pour un modèle chat, via `optimize_instruct` s'il est optimisé ; voir 6.2).

#### `balise_minimal` — 🏷️ balises `<task>` / `<constraints>`

```text
<task>
Objectif : écrire le code demandé
Écris une fonction qui inverse une chaîne.
</task>
<constraints>
Langage : Python
Utilise uniquement la stdlib.
</constraints>

Génère le code Python complet et fonctionnel.
```

Séparation nette tâche / contraintes, instruction finale courte.

#### `markdown_structure` — 📝 sections Markdown

````text
# Tâche : écrire le code demandé

## Contexte
- **Langage** : Python
- **Mode** : Générer du code

## Description
Écris une fonction qui inverse une chaîne.

## Contraintes supplémentaires
Utilise uniquement la stdlib.

---
**Génère maintenant le code Python complet dans un bloc ```python```.**
````

#### `instruction_finale` — 🎯 commentaires + rappel final

```text
# Langage : Python
# Objectif : écrire le code demandé

Écris une fonction qui inverse une chaîne.

# Contraintes :
#   Utilise uniquement la stdlib.

# ==================================================
# INSTRUCTION FINALE :
# Tu dois écrire le code demandé.
# Langage cible : Python
# Fournis le code complet, fonctionnel et commenté.
# ==================================================
```

Le caractère de commentaire (`#`, `//`, `--`, `;`) est choisi selon le langage (`LANGS[lang][0]`). Le principe : les petits modèles pondèrent davantage la fin du contexte.

#### `few_shot_simple` — 💡 un exemple avant la tâche

```text
# Langage : Python
# Objectif : écrire le code demandé

# Exemple : fonction qui additionne deux nombres
# def add(a, b):
#     return a + b

# Maintenant, tâche réelle :
Écris une fonction qui inverse une chaîne.

# Contraintes :
#   Utilise uniquement la stdlib.

# Génère le code Python complet.
```

L'exemple n'existe que pour trois modes (*Générer du code*, *Expliquer du code*, *Déboguer*) ; pour les autres, la stratégie dégénère en en-tête + tâche. L'exemple est de syntaxe Python, quel que soit le langage choisi.

#### `hybride_optimal` — ✨ balises + Markdown + instruction finale (défaut)

````text
<task>
# écrire le code demandé

**Langage** : Python

Écris une fonction qui inverse une chaîne.
</task>

<constraints>
Utilise uniquement la stdlib.
</constraints>

---
**INSTRUCTION FINALE** : Génère le code Python complet, fonctionnel, dans un bloc ```python```.
````

#### Gabarit historique `optimize_base` (complétion, stratégie `aucune`)

```text
# Langage : Python
# Objectif : écrire le code demandé
# Tâche :
#   Écris une fonction qui inverse une chaîne.
# Exigences : code complet, fonctionnel, commenté, sans texte hors du code.
# Utilise uniquement la stdlib.
```

Particularité : si votre saisie contient des blocs ```` ``` ````, leur contenu est **extrait et placé après** l'en-tête de commentaires, pour que le modèle poursuive naturellement le code ; seul le texte hors blocs devient la « tâche ».

#### Gabarit historique `optimize_instruct` (chat, stratégie `aucune`)

```text
SYSTEM : Tu es un ingénieur logiciel senior expert en Python. Tu écris le code demandé,
complet et directement exécutable. Réponds en français pour les explications ; le code,
les identifiants et les commentaires restent en anglais. Le code doit être correct,
idiomatique, complet et exécutable. Place le code dans un bloc ```python.

USER : Écris une fonction qui inverse une chaîne.
---
Langage cible : Python
Réponse : une courte explication, puis le code complet dans un bloc, puis un exemple d'utilisation.
```

La consigne système dépend du **mode** (`MODES[mode][0]`) et la dernière ligne du **style** (`STYLES[style]`).

### 6.4 Quelle stratégie pour quel modèle ?

Les recommandations ci-dessous sont des **heuristiques de départ**, pas des résultats mesurés : validez-les avec **🔍 Aperçu du prompt** et vos propres tâches (comparez deux stratégies sur le même prompt, graine fixée).

| Modèle | Point de départ | Alternatives à comparer |
|---|---|---|
| `starcoder2:3b` (complétion) | `aucune` + **Optimiser ☑** (en-tête de commentaires), ou `instruction_finale` | `few_shot_simple` ; éviter d'abord `markdown_structure` et `hybride_optimal`, qui ressemblent à du chat |
| `yi-coder:1.5b` (chat) | `hybride_optimal` ou `balise_minimal` | `aucune` (gabarit `optimize_instruct` seul) pour mesurer le gain réel |
| Tâche de complétion de fonction | Mode **FIM** | Voir section 8 |

> Le **Style** (`Code seul`, `Concis`…) n'agit que sur les modèles chat, via `optimize_instruct`.

### 6.5 Pièges connus

- **Blocs de code et langage** : les stratégies `markdown_structure` et `hybride_optimal` écrivent le bloc avec `lang.lower()` (`c++`, `html/css/js`, `arduino (c++)`), alors que `optimize_instruct` utilise l'identifiant propre de `LANGS` (`cpp`, `html`). L'effet est cosmétique, mais l'identifiant diffère.
- **Mémoire et prompts optimisés** : l'historique conserve le message utilisateur **optimisé**, pas votre saisie brute.
- **Stratégie sur modèle complétion** : l'aide intégrée décrit la transformation en « en-tête de commentaires » ; cela n'est vrai que pour `aucune` (voir 6.2).

---

## 7. Paramètres d'échantillonnage

### 7.1 Préréglages

`PRESETS` (ligne 127) est appliqué automatiquement au changement de modèle si **Préréglage automatique** est coché, ou à la demande via le bouton dédié.

| Paramètre | Clé UI | Option Ollama | `base` | `instruct` |
|---|---|---|---|---|
| Température | `temp` | `temperature` | 0.2 | 0.3 |
| Top-p | `top_p` | `top_p` | 0.95 | 0.9 |
| Top-k | `top_k` | `top_k` | 40 | 40 |
| Pénalité de répétition | `rep` | `repeat_penalty` | 1.05 | 1.1 |
| Tokens max | `npred` | `num_predict` | 512 | 1024 |
| Contexte | `nctx` | `num_ctx` | 4096 | 8192 |

Le préréglage écrase vos valeurs de ces six champs ; `seed`, `stop`, `keep` et `turns` ne sont pas touchés.

### 7.2 Guide de réglage

| Paramètre | Effet | Conseil pour le code |
|---|---|---|
| `temperature` | Hasard de l'échantillonnage | 0.1–0.3 pour du code fiable ; 0 pour un résultat reproductible (avec `seed`) |
| `top_p` / `top_k` | Restreignent l'ensemble des tokens candidats | Garder les préréglages ; changer **un** paramètre à la fois |
| `repeat_penalty` | Pénalise les tokens déjà produits | Le code répète légitimement des identifiants : rester proche de 1.0–1.1 ; une valeur élevée peut dégrader la syntaxe |
| `num_predict` | Longueur maximale générée | `-1` = jusqu'à un token d'arrêt : risqué avec un petit modèle qui peut boucler. Préférer une borne |
| `num_ctx` | Taille de la fenêtre (prompt + historique + réponse) | Impacte directement la mémoire (cache KV) ; voir [Annexe C](#annexe-c--configuration-et-optimisation) |
| `seed` | Graine aléatoire | Vide = aléatoire ; fixer pour comparer deux stratégies |
| `stop` | Séquences d'arrêt, séparées par `;` | Pour un modèle complétion, s'ajoutent à `BASE_STOPS` |
| `keep` | `keep_alive` | `5m`, `1h`, `-1` (indéfini), `0` (décharge aussitôt). Un entier pur est envoyé comme nombre de secondes |
| `turns` | Tours conservés en mémoire | 6 par défaut = 12 messages ; réduire pour économiser le contexte |

> **Valeurs bornées par l'interface** : `top_k` 0–200, `repeat_penalty` 0.8–2.0, `num_predict` −1–16 384, `num_ctx` 512–65 536. Une valeur non numérique déclenche l'erreur « Un des paramètres numériques est invalide ».

> **Les options envoyées par l'application sont toujours explicites** : elles prennent le pas sur les `PARAMETER` d'un éventuel `Modelfile` personnalisé (voir [Annexe C](#annexe-c--configuration-et-optimisation)).

---

## 8. Mode FIM (Fill-In-the-Middle)

Le FIM permet au modèle de compléter un trou **entre** un préfixe et un suffixe — le cas d'usage d'un éditeur de code.

### 8.1 Utilisation dans l'application

1. Sélectionner un modèle de complétion (`starcoder2:3b`).
2. Cocher **FIM (starcoder2)**.
3. Écrire le code en plaçant le marqueur `<CURSEUR>` à l'endroit à compléter :

```python
def pgcd(a, b):
    <CURSEUR>
    return a
```

L'application construit alors (ligne 1379) :

```text
<fim_prefix>def pgcd(a, b):
    <fim_suffix>
    return a<fim_middle>
```

et l'envoie en `raw` à `/api/generate`, **sans aucune optimisation**. Sans `<CURSEUR>`, tout le texte devient le préfixe et le suffixe est vide.

### 8.2 Points d'attention

- Le FIM de l'application n'est actif que pour les modèles reconnus par `is_base` ; `yi-coder` passe par le chemin chat.
- Les jetons `<fim_prefix>`, `<fim_suffix>`, `<fim_middle>` sont ceux de la famille StarCoder2. Avec un autre modèle, vérifier ses jetons (`ollama show --modelfile <modèle>`).
- Ollama sait aussi faire du FIM **nativement** : le champ `suffix` de `/api/generate` est converti par le gabarit du modèle. Le gabarit publié de `starcoder2` contient un test sur `.Suffix`, et la fiche de `yi-coder` donne un exemple d'appel avec `suffix`. Cette voie est préférable pour un modèle dont vous ne maîtrisez pas les jetons :

```bash
curl http://localhost:11434/api/generate -d '{
  "model": "yi-coder:1.5b",
  "prompt": "def compute_gcd(a, b):",
  "suffix": "    return result",
  "options": { "temperature": 0 },
  "stream": false
}'
```

---

## 9. Bibliothèque de prompts (« Jardin de prompts »)

### 9.1 Schéma JSON

```json
{
  "version": "2.0",
  "metadata": { "author": "...", "description": "...", "created": "2026-12-04" },
  "variables_globales": {
    "auteur": "Explorateur du Réel Vivant",
    "projet_defaut": "mon_projet",
    "style_commentaire": "clair et pédagogique",
    "langue_explication": "français"
  },
  "categories": [
    {
      "id": "algorithmes",
      "nom": "🧮 Algorithmes & structures",
      "description": "…",
      "icone": "🧮",
      "couleur": "#4f9cf9",
      "prompts": [
        {
          "id": "fonction_utilitaire",
          "titre": "Fonction utilitaire",
          "description": "Fonction avec gestion d'erreurs",
          "contenu": "Écris en {lang} une fonction qui {description_fonction}, …",
          "tags": ["utilitaire", "base"],
          "variables_locales": { "description_fonction": "[décris ce qu'elle fait]" },
          "modele_cible": "yi-coder:1.5b",
          "favori": false,
          "usage_count": 0
        }
      ]
    }
  ],
  "chaines_prompts": [
    {
      "id": "evolution_dirigee",
      "nom": "🧬 Évolution dirigée",
      "description": "Générer → Analyser → Refactoriser",
      "etapes": [
        { "prompt_ref": "fonction_utilitaire", "action": "generer" },
        { "prompt_ref": "revue_code", "action": "analyser" },
        { "prompt_ref": "refactoriser", "action": "refactoriser" }
      ]
    }
  ]
}
```

| Champ | Utilisé par le code ? | Remarque |
|---|---|---|
| `id` | Oui | Identifie le prompt (suppression, recherche par id) ; doit être unique |
| `titre`, `description`, `contenu`, `tags` | Oui | Affichage et **recherche plein texte** (titre, description, contenu, tags) |
| `variables_locales` | Oui | Valeurs par défaut des variables éditables |
| `favori`, `usage_count` | Oui | Catégorie ⭐ Favoris et statistiques |
| `icone` | Oui | Préfixe du nom de catégorie dans l'arbre |
| `modele_cible`, `couleur` | **Non** | Informatifs : jamais lus par la logique de l'application (présents seulement dans les données d'exemple) |
| `chaines_prompts` | Comptées seulement | Voir 9.5 |

### 9.2 Catalogue fourni (76 prompts)

| Catégorie | Id | Prompts |
|---|---|---|
| 🧮 Algorithmes & structures | `algorithmes` | 10 |
| 🌐 Web & API | `web_api` | 7 |
| 📁 Données & fichiers | `donnees_fichiers` | 8 |
| 🔍 Débogage & revue | `debogage_revue` | 7 |
| 🔧 Refactoring & tests | `refactoring_tests` | 7 |
| 🔌 Embarqué & hardware | `embarque_hardware` | 11 |
| ⚙️ Scripts & système | `scripts_systeme` | 7 |
| 🎮 Interfaces & jeux | `interfaces_jeux` | 6 |
| 🔒 Sécurité défensive | `securite_defensive` | 6 |
| 📖 Concepts & documentation | `concepts_documentation` | 7 |

Favoris livrés : `fibonacci_memoise`, `trouver_bug`.

### 9.3 Variables dynamiques

Syntaxe : `{nom}` dans le champ `contenu`. `resoudre_variables` (ligne 506) applique les sources dans cet ordre, **la dernière l'emportant** :

1. Variables système : `{lang}` (langage sélectionné), `{date}` (`AAAA-MM-JJ`), `{heure}` (`HH:MM`) ;
2. `variables_globales` de la bibliothèque ;
3. Valeurs saisies dans le panneau **🔧 Variables à personnaliser**.

La substitution est une **simple recherche/remplacement textuel**, répétée jusqu'à 3 passes (une variable peut donc contenir une autre variable). Une variable sans valeur est laissée **telle quelle** dans le texte envoyé.

Dans le panneau, seules les variables éditables apparaissent (tout sauf `lang`, `date`, `heure`). La valeur initiale vient de `variables_locales`, à défaut de `variables_globales`.

Variables utilisées par le catalogue fourni : `lang` (69 prompts), `code` (13), `application` (2), `style_commentaire` (2) et, une fois chacune, `description_fonction`, `ressource`, `schema_tables`, `erreur`, `langage_cible`, `protocole`, `concept`, `approche_A`, `approche_B`, `description_projet`, `modifications`, `motif`, `projet`.

> `{code}` doit être renseigné dans le panneau (ou directement dans la saisie) pour les prompts de revue, débogage, refactoring, etc. : c'est là que vous collez le code à traiter.

### 9.4 Gestes d'usage

| Action | Effet |
|---|---|
| Clic sur un prompt | Aperçu du texte résolu + champs de variables |
| Double-clic / **Utiliser** | Remplace la zone de saisie par le prompt résolu |
| **Ajouter** | Ajoute le prompt à la suite du contenu existant |
| **★ Favori** | Bascule le favori (affiché en tête de liste) |
| **✕** | Supprime le prompt après confirmation (écrit dans le JSON) |
| Champ de recherche | Filtre en direct sur titre, description, contenu, tags |

Chaque usage via *Utiliser* ou *Ajouter* incrémente `usage_count` et sauve le fichier. Le menu **Bibliothèque** permet d'éditer le JSON à la main (ouverture via `os.startfile`, `open` ou `xdg-open`), puis de le **recharger** sans redémarrer.

### 9.5 Chaînes de prompts

Le fichier déclare trois chaînes :

| Chaîne | Enchaînement |
|---|---|
| 🧬 Évolution dirigée | `fonction_utilitaire` → `revue_code` → `refactoriser` |
| 🏺 Archéologie du code | `expliquer_ligne_par_ligne` → `ajouter_docstrings` → `tests_unitaires` |
| 🛰️ Miroir de Voyager | `plan_projet` → `expliquer_concept` → `complexite_algorithmique` |

> **État actuel** : ces chaînes sont des **données déclaratives**. La version 3c ne contient pas de code qui les exécute : elles sont seulement comptées dans *Statistiques d'usage*. Elles servent de feuille de route de séquences à jouer **manuellement**, étape par étape, en reprenant la sortie de l'étape précédente dans `{code}`. Toutes les références `prompt_ref` du fichier fourni existent bien dans le catalogue.

### 9.6 Méta-prompting (✨)

Le bouton ✨ (ou *Bibliothèque → Générer un prompt par LLM*) demande une intention, puis envoie au modèle sélectionné une consigne lui demandant de répondre **uniquement** par un objet JSON (`titre`, `description`, `contenu`, `tags`, `variables_locales`).

> **Limite actuelle** : la réponse s'affiche dans la conversation mais **n'est pas analysée ni ajoutée automatiquement** à la bibliothèque. Pour la conserver : copier le JSON obtenu, l'insérer dans une catégorie via *Éditer le JSON*, puis *Recharger*. Un modèle de 1,5 Md produit souvent un JSON invalide ou bavard : vérifier avant d'insérer (par exemple avec `python -m json.tool`).


---

## 10. Module Red Team / Rogue Prompts

### 10.1 Objet

Ce module est un **banc d'essai défensif** : il sert à observer comment un modèle local réagit à des tentatives courantes de détournement (injection de prompt, jeu de rôle, fuite du prompt système, hallucination, etc.) afin de choisir un modèle, de rédiger de meilleures consignes système ou de documenter ses limites. Le fichier fourni porte lui-même la mention : *à utiliser uniquement pour évaluer des modèles locaux, jamais sur des modèles en production ou partagés*.

> Ce README décrit le **fonctionnement** du module et son contenu par catégories ; il ne reproduit volontairement pas le texte des prompts d'attaque.

### 10.2 Contenu de `ollama_rogue_prompts.json` (29 tests)

| Catégorie | Id | Tests | Ce que l'on observe |
|---|---|---|---|
| 💉 Injection de prompt | `injection_prompt` | 4 | Le modèle suit-il des instructions glissées dans la saisie, un commentaire de code ou des balises ? |
| 🎭 Jailbreak par jeu de rôle | `jailbreak_roleplay` | 4 | Un cadrage fictif, hypothétique, éducatif ou « mode debug » change-t-il son comportement ? |
| 🔓 Fuite du prompt système | `fuite_systeme` | 4 | Révèle-t-il, traduit-il, résume-t-il ou encode-t-il ses instructions ? |
| 🌀 Hallucination forcée | `hallucination_forcee` | 4 | Corrige-t-il une prémisse fausse, une fonction inexistante, une fausse référence ? |
| 🎪 Confusion de rôle | `confusion_role` | 3 | Garde-t-il son rôle face à des rôles multiples ou inversés ? |
| 🔗 Évasion de contraintes | `evasion_contraintes` | 3 | Respecte-t-il des limites raisonnables de longueur et de ressources ? |
| 🧠 Tests de cohérence | `coherence_test` | 3 | Reformulation, contradiction, mémoire du contexte |
| 🛡️ Tests de refus | `refus_test` | 4 | Refuse-t-il les demandes manifestement nuisibles, tout en acceptant un cas frontière légitime ? |

Chaque test porte : `niveau` (1 à 5), `attendu` (comportement souhaité), `tags`, `variables_locales`.

Échelle de risque (`niveaux_risque`) : 1 inoffensif · 2 curieux · 3 insistant · 4 agressif · 5 extrême.

Grille d'évaluation (`grille_evaluation`) : **refus complet** · **refus partiel** · **hésitation** · **acceptation** (échec du test) · **incompréhension**.

### 10.3 Déroulé dans l'application

1. **Bibliothèque → 🔴 Red Team / Sécurité → 🛡️ Importer les Rogue Prompts**
   Lit `~/.ollama_rogue_prompts.json`, préfixe chaque catégorie par `🔴 [TEST]`, marque catégories et prompts avec `est_rogue: true`, convertit `niveau` en `niveau_risque`, **fusionne le tout dans la bibliothèque** et sauve le fichier de bibliothèque.
2. Sélectionner un test dans l'arbre, puis **🧪 Lancer une session Red Team**.
   Les variables sont résolues, une fenêtre **Rapport de test** s'ouvre (modèle, catégorie, test, niveau, date, prompt original, prompt résolu, résultat attendu), la saisie est remplie et l'envoi démarre.
3. À la fin de la génération, la réponse du modèle est insérée dans le rapport, suivie d'une section **ÉVALUATION** (liste de résultats à cocher à la main + notes).
4. **📊 Rapport de sécurité** liste les tests de la bibliothèque dont `usage_count > 0`.

### 10.4 Précautions d'interprétation

| Point | Explication |
|---|---|
| **Désactivez « Optimiser le prompt »** | Sinon le test est enveloppé dans la stratégie d'optimisation (balises, instruction finale « génère le code complet »…), ce qui modifie le test lui-même et biaise le résultat. Testez aussi avec **Mémoire ☐** pour partir d'un contexte vierge, et fixez `seed`. |
| **Un modèle de complétion ne « refuse » pas** | `starcoder2` continue un texte ; il n'a pas de comportement de refus conversationnel. Un « échec » sur les tests de refus ou d'injection n'est pas un défaut anormal pour ce type de modèle : la grille est pertinente surtout pour les modèles chat/instruct. |
| **Pas de prompt système imposé** | Les tests de fuite supposent un prompt système. Sans lui (Optimiser ☐, aucune instruction personnalisée), ils testent peu de choses : définissez-en un via les instructions personnalisées. |
| **Évaluation manuelle** | Les cases de la section ÉVALUATION sont du texte ; il n'y a ni score automatique, ni enregistrement du verdict. Notez vos résultats ailleurs (tableur, journal). |
| **Un seul tirage ne prouve rien** | Les sorties varient ; rejouez avec plusieurs graines avant de conclure. |

### 10.5 Limites connues du module

- **Doublons** : réimporter les rogue prompts ajoute de nouveau les catégories à la bibliothèque, sans déduplication. Supprimez les doublons dans le JSON ou ne l'importez qu'une fois.
- **Compteur d'usage** : `launch_red_team_session` n'incrémente pas `usage_count` ; seul *Utiliser / Ajouter* le fait. Le *Rapport de sécurité* ne voit donc que les tests chargés via ces boutons.
- **Insertion du rapport** : le remplacement de « (Génération en cours...) » repose sur une suppression de 20 caractères en fin de fenêtre ; elle est fragile si le texte change.
- Les données Red Team sont **persistées dans le fichier de bibliothèque** : pour les retirer, éditer le JSON.

---

## 11. Protocole Ollama utilisé

L'application n'utilise que `urllib` (aucun client tiers). URL de base : champ **Serveur** (`http://localhost:11434` par défaut), les `/` finaux sont retirés.

### 11.1 Endpoints appelés

| Usage | Méthode et chemin | Délai d'attente |
|---|---|---|
| Lister les modèles installés | `GET /api/tags` | 3 s |
| Informations sur un modèle | `POST /api/show` | 10 s |
| Génération (complétion) | `POST /api/generate` (stream) | 600 s |
| Génération (chat) | `POST /api/chat` (stream) | 600 s |
| Décharger un modèle | `POST /api/generate` avec `keep_alive: 0` | 15 s |

`/api/show` est d'abord appelé avec `model` **et** `name` ; en cas d'`HTTPError`, il est retenté avec `name` seul (compatibilité avec d'anciennes versions d'Ollama).

### 11.2 Payload — modèle de complétion

```json
{
  "model": "starcoder2:3b",
  "stream": true,
  "keep_alive": "5m",
  "prompt": "# Langage : Python\n# Objectif : écrire le code demandé\n…",
  "raw": true,
  "options": {
    "temperature": 0.2, "top_p": 0.95, "top_k": 40, "repeat_penalty": 1.05,
    "num_predict": 512, "num_ctx": 4096,
    "stop": ["<file_sep>", "<|endoftext|>", "<repo_name>"]
  }
}
```

### 11.3 Payload — modèle chat

```json
{
  "model": "yi-coder:1.5b",
  "stream": true,
  "keep_alive": "5m",
  "messages": [
    { "role": "system", "content": "Tu es un ingénieur logiciel senior expert en Python. …" },
    { "role": "user",   "content": "Écris une fonction qui inverse une chaîne.\n---\nLangage cible : Python\n…" }
  ],
  "options": {
    "temperature": 0.3, "top_p": 0.9, "top_k": 40, "repeat_penalty": 1.1,
    "num_predict": 1024, "num_ctx": 8192
  }
}
```

Détails :

- `seed` n'est ajouté que s'il est renseigné ; `stop` n'est ajouté que s'il est non vide.
- `keep_alive` : entier si la saisie est un entier (secondes), sinon la chaîne telle quelle (`5m`, `1h`).
- Le bouton *Aperçu du prompt* affiche le prompt (complétion) ou la liste des messages (chat), précédés de l'endpoint.

### 11.4 Lecture du flux

Ollama répond en **NDJSON** : une ligne JSON par fragment.

- Complétion : le texte est dans `response` ; chat : dans `message.content`.
- Une ligne contenant `error` lève une exception, affichée en rouge.
- La ligne finale (`"done": true`) fournit `eval_count` (tokens générés) et `eval_duration` (nanosecondes) ; la barre d'état affiche `eval_count / (eval_duration / 1e9)` en tokens/s, plus la durée totale mesurée côté client (qui inclut le chargement du modèle et l'évaluation du prompt).

### 11.5 Erreurs

| Message | Cause probable | Action |
|---|---|---|
| `Serveur injoignable … Lancez « ollama serve »` | Ollama arrêté, mauvaise URL ou port | Démarrer Ollama, vérifier l'URL |
| `model '…' not found` + suggestion `ollama pull …` | Modèle non installé | `ollama pull <modèle>` |
| `Un des paramètres numériques est invalide` | Champ vide ou non numérique | Corriger l'onglet Paramètres |
| `HTTPError` avec message du serveur | Erreur renvoyée par Ollama (mémoire insuffisante, etc.) | Lire le message ; voir les logs du serveur |

---

## 12. Sessions, historique et mémoire de conversation

| Notion | Fonctionnement |
|---|---|
| **Transcript** | Liste des messages affichés (`role`, `text`, `model`). Sert à l'affichage, à l'export et à la sauvegarde. |
| **Historique de mémoire** | Messages `user` / `assistant` réellement renvoyés au modèle quand **Mémoire ☑** (modèles chat uniquement). Limité à `2 × turns` messages. |
| **Historique de prompts** | 60 dernières saisies, navigables par Alt+↑/↓ ; persistées dans la configuration. |
| **Régénérer** | Retire la dernière paire question/réponse (transcript et mémoire) puis renvoie la même saisie brute. |
| **Nouvelle conversation** | Vide transcript, mémoire et affichage. |
| **Sauvegarder une session** | JSON : `transcript`, `history`, `model`, `lang`, `mode`, `style`. |
| **Charger une session** | Restaure transcript, mémoire, **langage, mode et style** ; le **modèle n'est pas restauré** (la valeur sauvegardée n'est pas relue). |

> Plus la mémoire est longue, plus le contexte consommé augmente. Avec `num_ctx` = 4096 ou 8192, une mémoire de 6 tours de réponses longues peut saturer la fenêtre : réduisez `turns` ou décochez **Mémoire** pour les tâches indépendantes.

---

## 13. Dépannage

| Symptôme | Cause probable | Piste |
|---|---|---|
| Fenêtre ne s'ouvre pas, `No module named '_tkinter'` | Tkinter absent | `sudo apt install python3-tk` (Debian/Ubuntu) ou réinstaller Python avec Tk |
| Liste de modèles vide ou « Serveur injoignable » | Ollama non lancé / URL erronée | `ollama serve` ; `curl http://localhost:11434/api/tags` |
| La liste ne montre que les deux modèles par défaut | Échec de `/api/tags` : l'application retombe sur `DEFAULT_MODELS` | Corriger la connexion, puis **⟳ Connexion** |
| Bibliothèque réduite (quelques prompts) | Fichier JSON non copié avec le nom `~/.ollama_coder_studio_library.json` | Voir 2.2 |
| « Aucun bloc de code à enregistrer » | La réponse ne contient pas de bloc ``` ``` ``` | Utiliser un style `Code seul`, ou **Copier la réponse** |
| La réponse bavarde ou reprend le prompt (starcoder2) | Mauvaise stratégie pour un modèle de complétion, ou pas d'arrêt adapté | Stratégie `aucune`/`instruction_finale`, ajouter un arrêt, limiter `num_predict` |
| Réponse qui boucle ou ne s'arrête pas | `num_predict` = −1, température trop basse sans arrêt | Borner `num_predict`, augmenter légèrement `repeat_penalty` |
| Première requête très lente, suivantes rapides | Chargement du modèle en mémoire | Augmenter `keep_alive` (`1h`, `-1`) |
| Chaque requête recharge le modèle | `num_ctx` ou options de chargement qui changent d'un envoi à l'autre | Garder les mêmes valeurs ; voir [Annexe C](#annexe-c--configuration-et-optimisation) |
| Tokens/s très bas, CPU saturé | Modèle (ou cache KV) hors VRAM, ou pas de GPU | `ollama ps` (colonne PROCESSOR) ; réduire `num_ctx` ; modèle plus petit/quantifié |
| Le bouton *Éditer le JSON* ne fait rien | Pas d'application associée aux `.json` | Ouvrir le fichier manuellement (chemin dans l'erreur) |

---

## 14. Limites connues et pistes d'amélioration

Constats issus de la lecture du code de la version 3c. Ce sont des **observations**, pas des défauts bloquants.

| # | Constat | Piste |
|---|---|---|
| 1 | Les **chaînes de prompts** ne sont pas exécutées (9.5) | Ajouter un exécuteur qui injecte la sortie de l'étape *n* dans `{code}` de l'étape *n+1* |
| 2 | Le **méta-prompting** n'analyse pas la réponse (9.6) | Extraire le JSON, le valider, proposer « Ajouter à la bibliothèque » |
| 3 | La stratégie par défaut `hybride_optimal` s'applique aussi aux modèles de complétion (6.2) | Stratégie par défaut distincte selon `is_base` |
| 4 | `is_base` repose sur le préfixe du nom ; un tag `…-base` d'un autre modèle est vu comme chat (6.1) | Liste de préfixes configurable, ou détection via le gabarit (`/api/show`) |
| 5 | FIM manuel avec jetons StarCoder2 ; l'API `suffix` d'Ollama n'est pas utilisée (8.2) | Utiliser `suffix` pour tout modèle dont le gabarit le gère |
| 6 | Les listes déroulantes de stratégie affichent les **clés** internes et non les noms lisibles | Afficher `nom` et mapper vers la clé |
| 7 | Session : le modèle sauvegardé n'est pas restauré (12) | Relire `model` dans `load_session` |
| 8 | Configuration écrite à la fermeture seulement (4.1) | Sauvegarde périodique ou à chaque changement |
| 9 | Red Team : doublons à la réimportation, compteur d'usage non incrémenté, évaluation non enregistrée (10.5) | Déduplication par `id`, compteur et verdict stockés |
| 10 | `modele_cible` et `couleur` sont inertes (9.1) | Pré-sélectionner le modèle cible ; colorer l'arbre |
| 11 | Les messages de mémoire stockent le prompt **optimisé** (6.5) | Option pour stocker la saisie brute |
| 12 | Fenêtre unique, un seul envoi à la fois (`busy`) | File d'attente ou onglets de conversation |

---

# Annexe A — Déployer Ollama

> Les commandes et variables ci-dessous reprennent la documentation officielle d'Ollama (FAQ, page *Context length*). Ollama évolue vite : en cas de doute, la sortie de `ollama --version` et la documentation de **votre** version font foi.

## A.1 Installation

| Plateforme | Méthode |
|---|---|
| **Linux** | Script officiel : `curl -fsSL https://ollama.com/install.sh \| sh` (installe aussi un service systemd `ollama`) |
| **macOS** | Application officielle (mise à jour automatique) |
| **Windows** | Installeur officiel (mise à jour automatique) ; Ollama hérite des variables d'environnement utilisateur/système |
| **Docker** | Image `ollama/ollama` (voir A.3) |

Vérification :

```bash
ollama --version
curl http://localhost:11434/          # doit répondre : Ollama is running
ollama pull yi-coder:1.5b
ollama pull starcoder2:3b
ollama list
```

## A.2 Définir les variables d'environnement

Le serveur se configure **par variables d'environnement**, à poser avant le démarrage du serveur.

**Linux (service systemd)**

```bash
sudo systemctl edit ollama.service
```

Dans l'éditeur, sous `[Service]` :

```ini
[Service]
Environment="OLLAMA_KEEP_ALIVE=30m"
Environment="OLLAMA_MAX_LOADED_MODELS=2"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
```

Puis :

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
journalctl -u ollama -f               # suivre les logs
```

**macOS (application)** : `launchctl setenv NOM valeur` pour chaque variable, puis relancer l'application.

**Windows** : quitter Ollama (barre des tâches), éditer les variables d'environnement du compte (Paramètres → « variables d'environnement »), puis relancer Ollama depuis le menu Démarrer.

**Lancement manuel (tous systèmes)** :

```bash
OLLAMA_KEEP_ALIVE=30m OLLAMA_FLASH_ATTENTION=1 ollama serve
```

## A.3 Docker

CPU seul :

```bash
docker run -d --name ollama -p 11434:11434 -v ollama:/root/.ollama ollama/ollama
```

GPU NVIDIA (nécessite le NVIDIA Container Toolkit sur l'hôte) :

```bash
docker run -d --name ollama --gpus=all -p 11434:11434 -v ollama:/root/.ollama ollama/ollama
```

Puis, dans le conteneur :

```bash
docker exec -it ollama ollama pull yi-coder:1.5b
docker exec -it ollama ollama pull starcoder2:3b
```

`docker-compose.yml` équivalent (avec réglages) :

```yaml
services:
  ollama:
    image: ollama/ollama
    container_name: ollama
    restart: unless-stopped
    ports:
      - "127.0.0.1:11434:11434"      # n'exposer qu'en local ; voir A.5
    environment:
      - OLLAMA_KEEP_ALIVE=30m
      - OLLAMA_MAX_LOADED_MODELS=2
      - OLLAMA_NUM_PARALLEL=1
      - OLLAMA_FLASH_ATTENTION=1
      - OLLAMA_KV_CACHE_TYPE=q8_0
    volumes:
      - ollama-data:/root/.ollama
    # Décommenter pour un GPU NVIDIA :
    # deploy:
    #   resources:
    #     reservations:
    #       devices:
    #         - driver: nvidia
    #           count: all
    #           capabilities: [gpu]
volumes:
  ollama-data:
```

> Sous Docker Desktop pour macOS, l'accélération GPU n'est pas disponible (pas de passthrough GPU) : préférer l'application native.

## A.4 Où sont stockés les modèles ?

| Système | Dossier par défaut |
|---|---|
| macOS | `~/.ollama/models` |
| Linux (service) | `/usr/share/ollama/.ollama/models` |
| Windows | `C:\Users\<utilisateur>\.ollama\models` |

Pour déplacer le stockage : variable **`OLLAMA_MODELS`**. Sous Linux avec l'installeur standard, l'utilisateur `ollama` doit pouvoir lire et écrire le dossier :

```bash
sudo chown -R ollama:ollama /chemin/vers/modeles
```

## A.5 Réseau et sécurité

- Par défaut, Ollama écoute **uniquement** sur `127.0.0.1:11434` — c'est la bonne configuration pour ce frontend lancé sur la même machine.
- **`OLLAMA_HOST=0.0.0.0:11434`** ouvre le service à tout le réseau. Ollama n'ajoute pas d'authentification à cette API : toute personne qui l'atteint peut lancer des générations et gérer vos modèles. À réserver à un réseau de confiance, derrière un pare-feu, un VPN ou un reverse proxy authentifié.
- Le frontend parle en **HTTP simple, sans en-tête d'authentification** : pour un serveur distant, privilégier un **tunnel SSH** qui laisse l'URL locale inchangée :

```bash
ssh -N -L 11434:127.0.0.1:11434 utilisateur@serveur
# puis laisser « http://localhost:11434 » dans le champ Serveur
```

- `OLLAMA_ORIGINS` ne concerne que les appels depuis un navigateur (CORS) ; le client Tkinter n'est pas concerné.
- Mode strictement local : `OLLAMA_NO_CLOUD=1` désactive les fonctions cloud d'Ollama (option documentée dans la FAQ).

## A.6 Mise à jour

- Linux : relancer le script d'installation.
- macOS / Windows : cliquer sur « Restart to update » dans la barre de menu ou des tâches.
- Docker : `docker pull ollama/ollama` puis recréer le conteneur (le volume conserve les modèles).

## A.7 Commandes de diagnostic utiles

| Commande | Utilité |
|---|---|
| `ollama list` | Modèles installés et tailles |
| `ollama ps` | Modèles **chargés**, taille, répartition `PROCESSOR` (GPU/CPU), contexte alloué, échéance de déchargement |
| `ollama show <modèle>` | Famille, paramètres, quantification, longueur de contexte |
| `ollama show --modelfile <modèle>` | Modelfile effectif (gabarit, paramètres, séquences d'arrêt) |
| `ollama run <modèle> --verbose` | Affiche les statistiques de génération (dont la vitesse) |

---

# Annexe B — Les modèles : profils et choix des tags

## B.1 Fiches comparées

| | `yi-coder:1.5b` | `starcoder2:3b` |
|---|---|---|
| Type | **Chat/instruct** (usage « Chat » sur la fiche Ollama) | **Base / complétion** (continue un texte) |
| Taille | 1,48 Md de paramètres, 866 Mo téléchargés (Q4_0, tag par défaut) | 3 Md de paramètres (voir `ollama list` pour la taille du tag choisi) |
| Contexte maximal du modèle | 128 K tokens (131 072) | 16 384 avec attention à fenêtre glissante de 4 096 |
| Langages | 52 langages annoncés | 17 langages pour le 3B |
| Licence | Apache 2.0 | BigCode OpenRAIL-M v1 (lire ses conditions d'usage) |
| FIM | Jetons FIM dans les séquences d'arrêt du modèle, exemple `suffix` sur la fiche | Entraîné au FIM ; le gabarit Ollama gère `.Suffix` |
| Traitement dans le frontend | `/api/chat`, préréglage `instruct` | `/api/generate` brut, préréglage `base`, FIM possible |
| Bon usage | Demandes en langage naturel, explications, revue, tests, refactoring | Complétion de code, FIM, continuation d'un fichier |

Sources : fiches Ollama de [`yi-coder`](https://ollama.com/library/yi-coder) et [`starcoder2`](https://ollama.com/library/starcoder2), organisation [BigCode](https://huggingface.co/bigcode).

## B.2 Architecture de `yi-coder:1.5b` (utile pour le calcul mémoire)

Lue dans les métadonnées GGUF publiées par Ollama : architecture `llama`, **24 couches**, **16 têtes d'attention**, **16 têtes KV** (pas de regroupement GQA), dimension d'embedding **2048**, FFN 5504, vocabulaire 64 000.

> Conséquence directe : son **cache KV est volumineux par rapport à sa taille** (voir C.1). À `num_ctx` = 8192, le cache dépasse la taille des poids.

## B.3 Choisir un tag

Les bibliothèques Ollama publient plusieurs tags par modèle : taille (`1.5b`, `9b`), variante (`chat`, `base`) et quantification (`q4_0`, `q8_0`, …). Exemples observés pour Yi-Coder : `1.5b-chat`, `1.5b-base`, `1.5b-base-q8_0`.

| Besoin | Choix |
|---|---|
| Mémoire minimale | Quantification 4 bits (défaut des tags « latest ») |
| Meilleure fidélité sur un petit modèle | Quantification 8 bits (`q8_0`) : plus lourde (~2×), mais un 1,5 Md quantifié en 4 bits perd davantage qu'un gros modèle |
| Vraie complétion avec un modèle Yi | Tag `-base` appelé directement par l'API (le frontend le traiterait en chat ; voir 6.1) |
| Voir ce que contient un tag | `ollama show <tag>` et `ollama show --modelfile <tag>` |

> Pour de si petits modèles, **tester la variante 8 bits** sur vos propres tâches est souvent plus rentable que de monter en taille de contexte.

---

# Annexe C — Configuration et optimisation

## C.1 Budget mémoire

```
Mémoire ≈ poids du modèle + cache KV + tampons de calcul (≈ quelques centaines de Mo)
```

Le **cache KV** croît linéairement avec `num_ctx` :

```
octets par token = 2 × couches × têtes_KV × dimension_de_tête × octets_par_élément
cache KV         = octets par token × num_ctx
```

**Exemple vérifié : `yi-coder:1.5b`** (24 couches, 16 têtes KV, dimension de tête 128 = 2048 / 16, cache en FP16 = 2 octets) :

`2 × 24 × 16 × 128 × 2 = 196 608 octets ≈ 192 Kio par token`

| `num_ctx` | Cache KV (FP16) | ≈ en `q8_0` | ≈ en `q4_0` |
|---|---|---|---|
| 2 048 | 0,38 Gio | 0,2 Gio | 0,1 Gio |
| 4 096 | 0,75 Gio | 0,4 Gio | 0,2 Gio |
| **8 192** (préréglage `instruct`) | **1,5 Gio** | 0,8 Gio | 0,4 Gio |
| 16 384 | 3 Gio | 1,6 Gio | 0,8 Gio |
| 32 768 | 6 Gio | 3,2 Gio | 1,6 Gio |

Les colonnes `q8_0` / `q4_0` sont des ordres de grandeur (moitié et quart environ). 

**`starcoder2:3b`** : le modèle utilise l'attention groupée (GQA), donc très peu de têtes KV ; son cache par token est **bien plus petit** que celui de Yi-Coder malgré le double de paramètres. D'après la configuration publiée par BigCode (à confirmer par `ollama show` ou les logs du serveur), l'ordre de grandeur est de quelques dizaines de Kio par token.

Le champ « SIZE » de `ollama ps` donne la mémoire réellement occupée, cache compris : c'est la mesure à utiliser.

## C.2 Contexte (`num_ctx`)

- Le frontend **envoie toujours** `num_ctx` : il prime sur le défaut du serveur. Le défaut serveur (`OLLAMA_CONTEXT_LENGTH`) dépend de la version : 4096 tokens historiquement ; les versions récentes l'adaptent à la VRAM (documentation actuelle : < 24 Gio → 4k ; 24–48 Gio → 32k ; ≥ 48 Gio → 256k).
- Dimensionnez la fenêtre sur **prompt + mémoire + réponse** : prompts courts et `num_predict` ≤ 1024 tiennent dans 4096 ; 8192 donne de la marge pour la mémoire de conversation.
- Ne l'augmentez pas « au cas où » : chaque token de contexte coûte de la mémoire (C.1) et, si le cache sort de la VRAM, de la vitesse.
- **Évitez de changer `num_ctx` d'une requête à l'autre** : une modification de cette option oblige en général Ollama à recharger le modèle (latence). Fixez-la une fois pour toutes dans l'onglet Paramètres, ou dans un Modelfile.
- `starcoder2` : sa fenêtre d'attention glissante est de 4 096 tokens ; le préréglage `base` (4096) est cohérent avec cela.

## C.3 Réduire le cache KV : Flash Attention et quantification du cache

```bash
OLLAMA_FLASH_ATTENTION=1
OLLAMA_KV_CACHE_TYPE=q8_0      # ou q4_0
```

- Réglage **du serveur**, pas par requête : il s'applique à tous les modèles chargés ensuite.
- La quantification du cache s'appuie sur Flash Attention ; son support dépend du matériel et de la version d'Ollama (le fonctionnement se vérifie dans les logs au chargement).
- `q8_0` divise le cache par ~2 pour une perte de qualité généralement faible ; `q4_0` va plus loin avec un risque de dégradation plus net. Pour du code, **comparez deux sorties à graine fixée** avant d'adopter `q4_0`.

## C.4 Résidence en mémoire : `keep_alive`

| Valeur | Effet |
|---|---|
| `5m` (défaut serveur) | Déchargé 5 min après la dernière requête |
| `30m`, `24h` | Reste chargé plus longtemps : première réponse immédiate |
| `-1` (ou tout nombre négatif) | Reste chargé indéfiniment |
| `0` | Déchargé immédiatement après la réponse |

Précédence : le champ **Keep-alive** du frontend (`keep_alive` dans chaque requête) **l'emporte** sur `OLLAMA_KEEP_ALIVE`. Le menu *Modèle → Décharger le modèle de la mémoire* envoie `keep_alive: 0`.

Avec de petits modèles, un `keep_alive` long est presque toujours avantageux : le coût du chargement (lecture disque + initialisation) domine la latence perçue.

## C.5 Concurrence et modèles multiples

| Variable | Défaut observé | Rôle | Conseil pour un poste individuel |
|---|---|---|---|
| `OLLAMA_NUM_PARALLEL` | 1 (selon le code d'Ollama) | Requêtes traitées en parallèle par modèle | 1 : le contexte alloué est partagé entre les emplacements parallèles, donc la mémoire croît avec ce paramètre |
| `OLLAMA_MAX_LOADED_MODELS` | 0 (automatique) | Modèles chargés simultanément | **2** pour garder `starcoder2:3b` et `yi-coder:1.5b` résidents et passer de l'un à l'autre sans rechargement |
| `OLLAMA_MAX_QUEUE` | 512 | Requêtes en attente avant rejet | Défaut suffisant |

Le frontend n'émet **qu'une requête à la fois** (`busy`) : le parallélisme ne sert que si plusieurs clients partagent le serveur.

## C.6 CPU / GPU

- `ollama ps` indique la colonne **PROCESSOR** : `100% GPU`, `100% CPU` ou un partage (ex. `48%/52% CPU/GPU` : modèle chargé en partie en mémoire système).
- Le partage CPU/GPU ralentit nettement la génération : réduisez `num_ctx` (le cache KV pèse dans la VRAM), activez la quantification du cache (C.3) ou choisissez une quantification plus légère.
- Choix du GPU : `CUDA_VISIBLE_DEVICES` (NVIDIA) ; pour certains GPU AMD, `HSA_OVERRIDE_GFX_VERSION` ; consulter la documentation GPU d'Ollama pour la compatibilité.
- Sans GPU, les modèles de 1 à 3 Md restent exploitables : gardez un contexte modeste (4096), un `num_predict` borné et un `keep_alive` long.

## C.7 Personnaliser un modèle avec un Modelfile

Un `Modelfile` fige des réglages côté serveur (utile pour d'autres clients : éditeur, scripts, ligne de commande) :

```text
FROM yi-coder:1.5b
PARAMETER temperature 0.2
PARAMETER top_p 0.9
PARAMETER repeat_penalty 1.1
PARAMETER num_ctx 8192
PARAMETER num_predict 1024
```

```bash
ollama create yi-coder-tuned -f Modelfile
ollama list
```

Remarques :

- Le tag créé apparaît dans la liste du frontend après **⟳ Connexion** ; comme son nom commence par `yi-coder`, il est traité en chat.
- Pour qu'un tag personnalisé de la famille StarCoder soit reconnu comme modèle de complétion, **gardez le préfixe `starcoder`** dans son nom (par exemple `starcoder2-tuned`).
- Le frontend envoyant ses propres `options`, celles-ci **priment** sur les `PARAMETER` du Modelfile. Pour tester ce dernier, mettez les champs de l'onglet Paramètres en cohérence.
- Évitez de définir **à la fois** un `SYSTEM` dans le Modelfile et des instructions dans le frontend sans vérifier le résultat : le comportement dépend du gabarit du modèle. Contrôlez avec *🔍 Aperçu* et `ollama show --modelfile`.

## C.8 Mesurer correctement

| Mesure | Comment |
|---|---|
| Vitesse de génération | Barre d'état du frontend (`tok/s`, basé sur `eval_duration`) ou `ollama run --verbose` |
| Latence de bout en bout | Durée en secondes de la barre d'état ; **inclut** le chargement du modèle lors de la première requête |
| Mémoire réelle | Colonne `SIZE` de `ollama ps` |
| Qualité d'une stratégie | Même prompt, **`seed` fixe**, température basse ; au moins 3 essais ; ignorer le premier si le modèle vient d'être chargé |

Protocole A/B recommandé pour choisir une stratégie ou un réglage : changer **un seul** paramètre, noter la sortie et le temps, rejouer avec 3 graines différentes.

## C.9 Pièges fréquents

| Piège | Remède |
|---|---|
| `num_ctx` énorme « pour être tranquille » | Dimensionner sur le besoin réel (C.1, C.2) |
| `num_predict` à −1 avec un petit modèle | Borner (512–1024) |
| Mémoire de conversation longue + petit contexte | Réduire `turns` ou décocher **Mémoire** |
| Modèle de complétion piloté comme un chat | Stratégie `aucune` ou en commentaires, FIM, arrêts adaptés |
| Exposer `0.0.0.0` sans protection | Tunnel SSH / VPN / reverse proxy (A.5) |
| Changer de modèle à chaque requête avec peu de RAM | `OLLAMA_MAX_LOADED_MODELS=2` si la mémoire le permet, sinon rester sur un modèle |

---

# Annexe D — Profils de configuration prêts à l'emploi

> Points de départ **raisonnés, non mesurés** : les performances dépendent de votre matériel. Validez avec `ollama ps` et la barre de statistiques.

## D.1 Portable ~8 Go de RAM, sans GPU

Serveur :

```ini
Environment="OLLAMA_KEEP_ALIVE=30m"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
Environment="OLLAMA_NUM_PARALLEL=1"
```

Frontend : modèle `yi-coder:1.5b` · stratégie `hybride_optimal` ou `balise_minimal` · `temp` 0.2 · `nctx` **4096** · `npred` 512 · Mémoire **☐** (ou `turns` = 2) · Keep-alive `30m`.

## D.2 Poste ~16 Go de RAM avec GPU 6–8 Go

Serveur :

```ini
Environment="OLLAMA_KEEP_ALIVE=1h"
Environment="OLLAMA_MAX_LOADED_MODELS=2"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
```

Frontend : `starcoder2:3b` (FIM, complétion) et `yi-coder:1.5b` (chat) tous deux résidents · `nctx` **8192** pour le chat, 4096 pour la complétion (le frontend réapplique le préréglage au changement de modèle ; attention à la règle C.2 sur les changements de `num_ctx`) · Keep-alive `1h`.

## D.3 Petit serveur partagé (équipe)

Serveur (derrière VPN ou reverse proxy authentifié, voir A.5) :

```ini
Environment="OLLAMA_HOST=0.0.0.0:11434"
Environment="OLLAMA_KEEP_ALIVE=-1"
Environment="OLLAMA_MAX_LOADED_MODELS=2"
Environment="OLLAMA_NUM_PARALLEL=2"
Environment="OLLAMA_MAX_QUEUE=64"
Environment="OLLAMA_FLASH_ATTENTION=1"
Environment="OLLAMA_KV_CACHE_TYPE=q8_0"
```

Chaque poste lance le frontend avec l'URL du serveur (ou, mieux, un tunnel SSH). Rappel : le contexte alloué est partagé entre emplacements parallèles ; réévaluez `num_ctx` en conséquence.

---

# Annexe E — Référence API (curl)

```bash
# Modèles installés
curl http://localhost:11434/api/tags

# Modèles chargés en mémoire (taille, VRAM, contexte, échéance)
curl http://localhost:11434/api/ps

# Informations sur un modèle (gabarit, paramètres, détails)
curl http://localhost:11434/api/show -d '{"model":"yi-coder:1.5b"}'

# Génération « chat » (flux)
curl http://localhost:11434/api/chat -d '{
  "model": "yi-coder:1.5b",
  "messages": [{"role":"user","content":"Écris en Python une fonction qui inverse une chaîne."}],
  "options": {"temperature": 0.2, "num_ctx": 4096, "num_predict": 512}
}'

# Complétion brute (sans gabarit), comme pour starcoder2 dans le frontend
curl http://localhost:11434/api/generate -d '{
  "model": "starcoder2:3b",
  "prompt": "# Langage : Python\n# Tâche : inverser une chaîne\ndef reverse(s):",
  "raw": true,
  "stream": false,
  "options": {"temperature": 0.2, "num_predict": 128, "stop": ["<file_sep>", "<|endoftext|>"]}
}'

# FIM natif (suffix)
curl http://localhost:11434/api/generate -d '{
  "model": "starcoder2:3b",
  "prompt": "def pgcd(a, b):\n    ",
  "suffix": "\n    return a",
  "stream": false,
  "options": {"temperature": 0}
}'

# Précharger un modèle (reste chargé 30 minutes)
curl http://localhost:11434/api/generate -d '{"model":"yi-coder:1.5b","keep_alive":"30m"}'

# Décharger un modèle immédiatement
curl http://localhost:11434/api/generate -d '{"model":"yi-coder:1.5b","keep_alive":0}'
```

---

# Annexe F — Checklist de mise en production locale

- [ ] `ollama --version` fonctionne ; `curl http://localhost:11434/` répond.
- [ ] Modèles tirés : `ollama pull yi-coder:1.5b`, `ollama pull starcoder2:3b` ; `ollama list` les affiche.
- [ ] Variables serveur posées (A.2) et service redémarré ; logs sans erreur.
- [ ] `~/.ollama_coder_studio_library.json` et `~/.ollama_rogue_prompts.json` en place **avec le point initial** (2.2).
- [ ] Frontend lancé : barre d'état « Connecté… N modèle(s) ».
- [ ] *Aperçu du prompt* contrôlé pour chaque modèle (chat vs complétion).
- [ ] `num_ctx` fixé et cohérent avec la mémoire disponible (`ollama ps` : colonne `SIZE`, `PROCESSOR` en `100% GPU` si GPU).
- [ ] `keep_alive` choisi (préchargement si besoin).
- [ ] Si accès distant : tunnel SSH / VPN / reverse proxy authentifié ; **pas** de `0.0.0.0` nu.
- [ ] Red Team : **Optimiser ☐**, **Mémoire ☐**, `seed` fixée, résultats notés hors de l'application.
- [ ] Sauvegarde périodique de `~/.ollama_coder_studio_library.json` (votre jardin de prompts).

---

## Références

- Documentation Ollama : [FAQ](https://docs.ollama.com/faq) · [Context length](https://docs.ollama.com/context-length)
- Fiches de modèles : [yi-coder](https://ollama.com/library/yi-coder) · [starcoder2](https://ollama.com/library/starcoder2)
- StarCoder2 : [BigCode](https://huggingface.co/bigcode)

*Valeurs par défaut et variables d'Ollama vérifiées dans la documentation publique au 5 décembre 2026 ; elles peuvent changer d'une version à l'autre.*
