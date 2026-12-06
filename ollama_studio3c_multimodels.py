#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ollama Coder Studio - Version Jardin de Prompts avec Optimisations Avancées
===========================================================================
Interface Tkinter avec bibliothèque de prompts externalisée (JSON),
système de variables dynamiques, chaînes de prompts, méta-prompting,
et optimisations spécialisées pour petits modèles locaux.

Nouvelles optimisations pour petits modèles (yi-coder:1.5b, starcoder2:3b) :
- Stratégies d'optimisation multiples (balisé, markdown, minimal, etc.)
- Format balisé ultra-simple (<task>, <code>, <constraints>)
- Instructions finales renforcées
- Détection automatique de la stratégie optimale
- Simplification du langage naturel
- Gestion intelligente des stop sequences
"""
import json
import os
import pathlib
import queue
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog, messagebox, simpledialog

APP = "Ollama Coder Studio"
DEFAULT_URL = "http://localhost:11434"
DEFAULT_MODELS = ["starcoder2:3b", "yi-coder:1.5b", "deepseek-coder:6.7b"]
CFG_PATH = os.path.join(os.path.expanduser("~"), ".ollama_coder_studio.json")
LIB_PATH = pathlib.Path.home() / ".ollama_coder_studio_library.json"
ROGUE_PATH = pathlib.Path.home() / ".ollama_rogue_prompts.json"

# --------------------------------------------------------------------------- #
#  Stratégies d'optimisation pour petits modèles
# --------------------------------------------------------------------------- #
OPTIMIZATION_STRATEGIES = {
    "aucune": {
        "nom": "Aucune (prompt brut)",
        "description": "Envoyer le prompt tel quel, sans optimisation",
        "icone": "⚪"
    },
    "balise_minimal": {
        "nom": "Balises minimales (<task>, <code>)",
        "description": "Format ultra-simple avec balises évidentes, idéal pour petits modèles",
        "icone": "🏷️"
    },
    "markdown_structure": {
        "nom": "Markdown structuré",
        "description": "Sections courtes avec titres Markdown, clair et lisible",
        "icone": "📝"
    },
    "instruction_finale": {
        "nom": "Instruction finale renforcée",
        "description": "Répéter l'instruction à la fin pour meilleure mémorisation",
        "icone": "🎯"
    },
    "few_shot_simple": {
        "nom": "Few-shot simplifié",
        "description": "Ajouter un exemple court avant la tâche réelle",
        "icone": "💡"
    },
    "hybride_optimal": {
        "nom": "Hybride optimal (auto)",
        "description": "Combinaison automatique des meilleures pratiques",
        "icone": "✨"
    }
}

# --------------------------------------------------------------------------- #
#  Langages
# --------------------------------------------------------------------------- #
LANGS = {
    "Python": ("#", "py", "python"),
    "MicroPython": ("#", "py", "python"),
    "JavaScript": ("//", "js", "javascript"),
    "TypeScript": ("//", "ts", "typescript"),
    "HTML/CSS/JS": ("//", "html", "html"),
    "C": ("//", "c", "c"),
    "C++": ("//", "cpp", "cpp"),
    "Arduino (C++)": ("//", "ino", "cpp"),
    "C#": ("//", "cs", "csharp"),
    "Java": ("//", "java", "java"),
    "Kotlin": ("//", "kt", "kotlin"),
    "Swift": ("//", "swift", "swift"),
    "Go": ("//", "go", "go"),
    "Rust": ("//", "rs", "rust"),
    "PHP": ("//", "php", "php"),
    "Ruby": ("#", "rb", "ruby"),
    "Lua": ("--", "lua", "lua"),
    "Bash": ("#", "sh", "bash"),
    "PowerShell": ("#", "ps1", "powershell"),
    "SQL": ("--", "sql", "sql"),
    "VHDL": ("--", "vhd", "vhdl"),
    "Verilog": ("//", "v", "verilog"),
    "Assembleur x86": (";", "asm", "asm"),
}

# --------------------------------------------------------------------------- #
#  Modes et styles
# --------------------------------------------------------------------------- #
MODES = {
    "Libre (aucune consigne)": ("", ""),
    "Générer du code": ("Tu écris le code demandé, complet et directement exécutable.", "écrire le code demandé"),
    "Expliquer du code": ("Tu expliques le code fourni, étape par étape, de façon claire.", "expliquer le code ci-dessous"),
    "Déboguer": ("Tu trouves la cause des bugs, expliques-les et fournis le code corrigé.", "corriger les bugs du code ci-dessous"),
    "Refactoriser": ("Tu refactorises le code pour le rendre lisible, modulaire et idiomatique sans changer son comportement.", "refactoriser le code ci-dessous"),
    "Optimiser": ("Tu optimises le code (vitesse, mémoire) et justifies chaque changement.", "optimiser le code ci-dessous"),
    "Tests unitaires": ("Tu écris des tests unitaires exhaustifs (cas nominaux, limites, erreurs).", "écrire les tests unitaires du code ci-dessous"),
    "Documenter": ("Tu ajoutes une documentation et des commentaires utiles au code fourni.", "documenter le code ci-dessous"),
    "Convertir": ("Tu traduis le code d'un langage vers un autre en gardant le même comportement.", "convertir le code ci-dessous"),
    "Revue de code": ("Tu fais une revue de code : bugs, sécurité, lisibilité, performances, avec correctifs proposés.", "relire le code ci-dessous"),
}

STYLES = {
    "Équilibré": "Réponse : une courte explication, puis le code complet dans un bloc, puis un exemple d'utilisation.",
    "Code seul": "Réponse : uniquement le code complet dans un bloc, sans texte autour.",
    "Détaillé": "Réponse : approche choisie, code complet commenté dans un bloc, exemple d'utilisation, complexité et limites.",
    "Concis": "Réponse : la solution la plus courte possible, code dans un bloc, une phrase d'explication maximum.",
}

PRESETS = {
    "base": {"temp": "0.2", "top_p": "0.95", "top_k": "40", "rep": "1.05", "npred": "512", "nctx": "4096"},
    "instruct": {"temp": "0.3", "top_p": "0.9", "top_k": "40", "rep": "1.1", "npred": "1024", "nctx": "8192"},
}

BASE_STOPS = ["<file_sep>", "<|endoftext|>", "<repo_name>"]


# === PATCH MULTIMODELES v1 : CodeGen / SantaCoder / DeepSeek-Coder ============
# Profils par famille de modèle : type (complétion / chat), jetons FIM, séquences
# d'arrêt, contexte maximal, préréglages et constructeurs de prompts dédiés.

# True : préfixe « <filename>solution.ext » en tête de prompt SantaCoder
# (jeton de métadonnées d'entraînement ; à tester selon votre conversion GGUF).
SANTACODER_USE_METADATA = False

OPTIMIZATION_STRATEGIES["profil_modele"] = {
    "nom": "Adapté au modèle (auto)",
    "description": ("Prompt construit selon la famille du modèle (CodeGen, SantaCoder, "
                    "DeepSeek-Coder) : en-tête de commentaires anglais pour les modèles de "
                    "complétion, message système dédié pour DeepSeek instruct."),
    "icone": "🧩",
}

MODE_HINTS_EN = {
    "Générer du code": "write the requested code",
    "Expliquer du code": "explain the code below",
    "Déboguer": "fix the bugs in the code below",
    "Refactoriser": "refactor the code below without changing its behaviour",
    "Optimiser": "optimize the code below",
    "Tests unitaires": "write unit tests for the code below",
    "Documenter": "document the code below",
    "Convertir": "convert the code below",
    "Revue de code": "review the code below",
}

# Amorce placée en toute fin de prompt : le modèle de complétion « continue » après elle.
MODE_TAILS_EN = {
    "Expliquer du code": "Explanation:",
    "Déboguer": "Fixed version:",
    "Refactoriser": "Refactored version:",
    "Optimiser": "Optimized version:",
    "Tests unitaires": "Unit tests:",
    "Documenter": "Documented version:",
    "Convertir": "Converted version:",
    "Revue de code": "Review and fixed version:",
}

# Jetons spéciaux (vérifiés sur les cartes de modèle / dépôts officiels)
SC_FIM = {"prefix": "<fim-prefix>", "suffix": "<fim-suffix>", "middle": "<fim-middle>"}
SC_STOPS = ["<|endoftext|>", "<fim-pad>", "<filename>", "<reponame>", "<gh_stars>"]

DS_FIM = {"prefix": "<｜fim▁begin｜>",
          "suffix": "<｜fim▁hole｜>",
          "middle": "<｜fim▁end｜>"}
DS_EOS = ["<｜end▁of▁sentence｜>", "<|EOT|>"]

SF_FIM = {"prefix": "<fim_prefix>", "suffix": "<fim_suffix>", "middle": "<fim_middle>"}


def _split_prompt(prompt):
    """Sépare le texte de la tâche et les blocs de code ``` ... ``` éventuels."""
    parts = re.split(r"```[\w+#.-]*\n(.*?)```", prompt.strip(), flags=re.S)
    text, code = [], []
    for i, seg in enumerate(parts):
        if i % 2 == 0:
            text += seg.strip().splitlines()
        else:
            code.append(seg.rstrip("\n"))
    return text, code


def _completion_header(prompt, lang, mode, custom="", top=None):
    """En-tête de commentaires (anglais) que les modèles de complétion continuent."""
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODE_HINTS_EN.get(mode, "")
    task, code = _split_prompt(prompt)

    head = list(top or [])
    head.append(f"{cm} Language: {lang}")
    if hint:
        head.append(f"{cm} Goal: {hint}")
    head.append(f"{cm} Task:")
    head += [(f"{cm}   {l}" if l.strip() else cm) for l in task]
    head.append(f"{cm} Requirements: complete, working, well-commented code. No text outside the code.")
    head += [f"{cm} {l.strip()}" for l in custom.splitlines() if l.strip()]

    text = "\n".join(head) + "\n"
    if code:
        text += "\n" + "\n".join(code) + "\n"
    tail = MODE_TAILS_EN.get(mode)
    if tail:
        text += f"\n{cm} {tail}\n"
    return text


def build_codegen_prompt(prompt, lang, mode, custom=""):
    """CodeGen : modèle de complétion entraîné surtout sur du Python commenté."""
    top = ["# -*- coding: utf-8 -*-"] if lang in ("Python", "MicroPython") else []
    return _completion_header(prompt, lang, mode, custom, top)


def build_santacoder_prompt(prompt, lang, mode, custom=""):
    """SantaCoder : complétion (Python / Java / JavaScript)."""
    text = _completion_header(prompt, lang, mode, custom)
    if SANTACODER_USE_METADATA:
        ext = LANGS.get(lang, ("#", "txt"))[1]
        text = f"<filename>solution.{ext}\n" + text
    return text


def build_deepseek_base_prompt(prompt, lang, mode, custom=""):
    """DeepSeek-Coder -base : style « fichier de dépôt » (nom de fichier en tête)."""
    cm = LANGS.get(lang, ("#",))[0]
    ext = LANGS.get(lang, ("#", "txt"))[1]
    return _completion_header(prompt, lang, mode, custom, [f"{cm} File: solution.{ext}"])


def build_deepseek_instruct(prompt, lang, mode, style, custom=""):
    """DeepSeek-Coder instruct : le template Ollama est « {{ .System }} ### Instruction: ... ».
    On fournit un message système court et ciblé (il remplace celui par défaut)."""
    fence = LANGS.get(lang, ("", "", ""))[2]
    hint = MODE_HINTS_EN.get(mode, "")
    job = f"Your job: {hint}. " if hint else ""
    system = (f"You are an expert {lang} software engineer. {job}"
              "Write correct, idiomatic, complete and runnable code. "
              f"Put all code in a single ```{fence} block. "
              "Write explanations in French; keep identifiers and code comments in English."
              ).replace("  ", " ").strip()
    if custom:
        system += "\n" + custom
    user = (f"{prompt.strip()}\n\n"
            f"Language: {lang}\n"
            f"{STYLES.get(style, STYLES['Équilibré'])}")
    return system, user


def build_fim_prompt(prof, raw):
    """Prompt Fill-In-the-Middle avec les jetons du profil ; <CURSEUR> marque le trou."""
    fim = prof["fim"]
    pre, _, suf = raw.partition("<CURSEUR>")
    return f"{fim['prefix']}{pre}{fim['suffix']}{suf}{fim['middle']}"


_PROFILE_DEFAULTS = {
    "kind": "instruct", "label": "générique", "stops": [], "fim": None,
    "max_ctx": None, "preset": {}, "langs": None, "lang_note": "",
    "build_base": None, "build_instruct": None,
}

MODEL_PROFILES = {
    "generic": dict(_PROFILE_DEFAULTS),
    "starcoder": dict(_PROFILE_DEFAULTS, kind="base", label="StarCoder",
                      stops=list(BASE_STOPS), fim=SF_FIM),
    "codegen": dict(
        _PROFILE_DEFAULTS, kind="base", label="CodeGen",
        stops=["<|endoftext|>", "\n\n\n\n"],      # pas de FIM ; coupe les dérives après 3 lignes vides
        max_ctx=2048,
        preset={"temp": "0.2", "top_p": "0.95", "top_k": "40", "rep": "1.1",
                "npred": "512", "nctx": "2048"},
        langs={"Python", "MicroPython", "C", "C++", "Arduino (C++)", "Go", "Java", "JavaScript"},
        lang_note="variante multi ; la variante mono = Python seul",
        build_base=build_codegen_prompt),
    "santacoder": dict(
        _PROFILE_DEFAULTS, kind="base", label="SantaCoder",
        stops=list(SC_STOPS), fim=SC_FIM, max_ctx=2048,
        preset={"temp": "0.2", "top_p": "0.95", "top_k": "40", "rep": "1.05",
                "npred": "512", "nctx": "2048"},
        langs={"Python", "MicroPython", "Java", "JavaScript"},
        build_base=build_santacoder_prompt),
    "deepseek_instruct": dict(
        _PROFILE_DEFAULTS, kind="instruct", label="DeepSeek-Coder (instruct)",
        stops=list(DS_EOS), fim=DS_FIM,
        preset={"temp": "0.2", "top_p": "0.95", "top_k": "40", "rep": "1.05",
                "npred": "1024", "nctx": "8192"},
        build_instruct=build_deepseek_instruct),
    "deepseek_base": dict(
        _PROFILE_DEFAULTS, kind="base", label="DeepSeek-Coder (base)",
        stops=list(DS_EOS), fim=DS_FIM,
        preset={"temp": "0.2", "top_p": "0.95", "top_k": "40", "rep": "1.05",
                "npred": "768", "nctx": "8192"},
        build_base=build_deepseek_base_prompt),
}


def get_profile(model):
    """Retourne le profil du modèle (copie), d'après son nom. Ordre : DeepSeek, SantaCoder,
    CodeGen, StarCoder, sinon profil générique (chat/instruct)."""
    m = (model or "").lower()
    if "deepseek-coder" in m or "deepseek_coder" in m:
        pid = "deepseek_base" if ("base" in m and "instruct" not in m) else "deepseek_instruct"
    elif "santacoder" in m:
        pid = "santacoder"
    elif "codegen" in m:
        pid = "codegen"
    elif "starcoder" in m:
        pid = "starcoder"
    else:
        pid = "generic"
    prof = dict(MODEL_PROFILES[pid])
    prof["id"] = pid
    return prof


def profile_label(model):
    """Libellé affiché à côté de la liste des modèles."""
    p = get_profile(model)
    if p["id"] == "generic":
        return "[chat/instruct]"
    kind = "complétion" if p["kind"] == "base" else "chat/instruct"
    fim = "FIM ✓" if p.get("fim") else "sans FIM"
    return f"[{kind} · {p['label']} · {fim}]"


def profile_warnings(prof, lang, fim_on, ctx_asked):
    """Liste d'avertissements affichés dans l'aperçu et dans la conversation."""
    w = []
    langs = prof.get("langs")
    if langs and lang not in langs:
        note = f" ({prof['lang_note']})" if prof.get("lang_note") else ""
        w.append(f"{prof['label']} est surtout entraîné sur : {', '.join(sorted(langs))}{note} "
                 f"— résultats incertains en {lang}.")
    if fim_on and not prof.get("fim"):
        w.append(f"{prof['label']} ne gère pas le FIM : complétion classique utilisée à la place.")
    if fim_on and prof.get("fim") and prof["kind"] == "instruct":
        w.append("FIM demandé sur une variante instruct : qualité moindre, "
                 "préférez le tag « -base » (ex. deepseek-coder:6.7b-base).")
    mx = prof.get("max_ctx")
    if mx and ctx_asked and ctx_asked > mx:
        w.append(f"num_ctx ramené de {ctx_asked} à {mx} (fenêtre maximale de {prof['label']}).")
    return w
# === FIN PATCH MULTIMODELES (profils) =========================================

# --------------------------------------------------------------------------- #
#  Fonctions d'optimisation de prompts pour petits modèles
# --------------------------------------------------------------------------- #

def optimize_balise_minimal(prompt, lang, mode, custom=""):
    """
    Format balisé minimal : <task>, <code>, <constraints>
    Ultra-simple, idéal pour petits modèles entraînés sur du code.
    """
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODES.get(mode, ("", ""))[1]
    
    parts = []
    
    # Section tâche
    parts.append("<task>")
    if hint:
        parts.append(f"Objectif : {hint}")
    parts.append(prompt.strip())
    parts.append("</task>")
    
    # Section contraintes
    constraints = [f"Langage : {lang}"]
    if custom:
        constraints.append(custom.strip())
    parts.append("<constraints>")
    parts.extend(constraints)
    parts.append("</constraints>")
    
    # Instruction finale renforcée
    parts.append("")
    parts.append(f"Génère le code {lang} complet et fonctionnel.")
    
    return "\n".join(parts)


def optimize_markdown_structure(prompt, lang, mode, custom=""):
    """
    Format Markdown structuré avec sections courtes et étiquetées.
    """
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODES.get(mode, ("", ""))[1]
    
    parts = []
    
    # Titre
    parts.append(f"# Tâche : {hint or 'Génération de code'}")
    parts.append("")
    
    # Contexte
    parts.append("## Contexte")
    parts.append(f"- **Langage** : {lang}")
    parts.append(f"- **Mode** : {mode}")
    parts.append("")
    
    # Description
    parts.append("## Description")
    parts.append(prompt.strip())
    parts.append("")
    
    # Contraintes
    if custom:
        parts.append("## Contraintes supplémentaires")
        parts.append(custom.strip())
        parts.append("")
    
    # Instruction finale
    parts.append("---")
    parts.append(f"**Génère maintenant le code {lang} complet dans un bloc ```{lang.lower()}```.**")
    
    return "\n".join(parts)


def optimize_instruction_finale(prompt, lang, mode, custom=""):
    """
    Répète l'instruction principale à la fin pour meilleure mémorisation.
    Les petits modèles retiennent mieux la fin du prompt.
    """
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODES.get(mode, ("", ""))[1]
    
    parts = []
    
    # En-tête
    parts.append(f"{cm} Langage : {lang}")
    if hint:
        parts.append(f"{cm} Objectif : {hint}")
    parts.append("")
    
    # Corps du prompt
    parts.append(prompt.strip())
    parts.append("")
    
    # Contraintes
    if custom:
        parts.append(f"{cm} Contraintes :")
        for line in custom.splitlines():
            if line.strip():
                parts.append(f"{cm}   {line.strip()}")
        parts.append("")
    
    # Instruction finale renforcée (répétition)
    parts.append(f"{cm} " + "="*50)
    parts.append(f"{cm} INSTRUCTION FINALE :")
    if hint:
        parts.append(f"{cm} Tu dois {hint}.")
    parts.append(f"{cm} Langage cible : {lang}")
    parts.append(f"{cm} Fournis le code complet, fonctionnel et commenté.")
    parts.append(f"{cm} " + "="*50)
    
    return "\n".join(parts)


def optimize_few_shot_simple(prompt, lang, mode, custom=""):
    """
    Ajoute un exemple court (few-shot) avant la tâche réelle.
    """
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODES.get(mode, ("", ""))[1]
    
    # Exemple générique adapté au mode
    examples = {
        "Générer du code": f"{cm} Exemple : fonction qui additionne deux nombres\n{cm} def add(a, b):\n{cm}     return a + b\n",
        "Expliquer du code": f"{cm} Exemple : expliquer une boucle\n{cm} Cette boucle itère sur chaque élément...\n",
        "Déboguer": f"{cm} Exemple : corriger une division par zéro\n{cm} Bug : division par zéro possible\n{cm} Correction : ajouter vérification if b != 0\n",
    }
    
    example = examples.get(mode, "")
    
    parts = []
    parts.append(f"{cm} Langage : {lang}")
    if hint:
        parts.append(f"{cm} Objectif : {hint}")
    parts.append("")
    
    # Exemple few-shot
    if example:
        parts.append(example)
    
    # Tâche réelle
    parts.append(f"{cm} Maintenant, tâche réelle :")
    parts.append(prompt.strip())
    parts.append("")
    
    if custom:
        parts.append(f"{cm} Contraintes :")
        for line in custom.splitlines():
            if line.strip():
                parts.append(f"{cm}   {line.strip()}")
        parts.append("")
    
    parts.append(f"{cm} Génère le code {lang} complet.")
    
    return "\n".join(parts)


def optimize_hybride_optimal(prompt, lang, mode, custom=""):
    """
    Combine les meilleures pratiques : balises + markdown + instruction finale.
    """
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODES.get(mode, ("", ""))[1]
    
    parts = []
    
    # En-tête balisé
    parts.append("<task>")
    parts.append(f"# {hint or 'Génération de code'}")
    parts.append("")
    parts.append(f"**Langage** : {lang}")
    parts.append("")
    parts.append(prompt.strip())
    parts.append("</task>")
    parts.append("")
    
    # Contraintes
    if custom:
        parts.append("<constraints>")
        parts.append(custom.strip())
        parts.append("</constraints>")
        parts.append("")
    
    # Instruction finale très claire
    parts.append("---")
    parts.append(f"**INSTRUCTION FINALE** : Génère le code {lang} complet, fonctionnel, dans un bloc ```{lang.lower()}```.")
    
    return "\n".join(parts)


def apply_optimization_strategy(prompt, lang, mode, strategy, custom=""):
    """
    Applique la stratégie d'optimisation choisie.
    """
    if strategy == "aucune":
        return prompt
    
    strategies = {
        "balise_minimal": optimize_balise_minimal,
        "markdown_structure": optimize_markdown_structure,
        "instruction_finale": optimize_instruction_finale,
        "few_shot_simple": optimize_few_shot_simple,
        "hybride_optimal": optimize_hybride_optimal,
    }
    
    func = strategies.get(strategy, optimize_hybride_optimal)
    return func(prompt, lang, mode, custom)


# --------------------------------------------------------------------------- #
#  Bibliothèque JSON externe
# --------------------------------------------------------------------------- #
def charger_bibliotheque():
    """Charge la bibliothèque depuis le JSON externe, ou crée un fichier exemple."""
    if LIB_PATH.exists():
        try:
            with open(LIB_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data
        except Exception as e:
            messagebox.showwarning(APP, f"Erreur de chargement de la bibliothèque : {e}")
    
    # Créer un fichier exemple avec les prompts originaux convertis
    data = creer_bibliotheque_exemple()
    sauver_bibliotheque(data)
    return data


def sauver_bibliotheque(data):
    """Persiste la bibliothèque dans le JSON externe."""
    try:
        with open(LIB_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        messagebox.showerror(APP, f"Impossible de sauver la bibliothèque : {e}")


def creer_bibliotheque_exemple():
    """Crée une bibliothèque exemple avec structure riche."""
    return {
        "version": "2.0",
        "metadata": {
            "author": "Ollama Coder Studio",
            "description": "Jardin de prompts pour modèles de code locaux",
            "created": time.strftime("%Y-%m-%d")
        },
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
                "description": "Structures de données et algorithmes classiques",
                "icone": "🧮",
                "couleur": "#4f9cf9",
                "prompts": [
                    {
                        "id": "fonction_utilitaire",
                        "titre": "Fonction utilitaire",
                        "description": "Fonction avec gestion d'erreurs",
                        "contenu": "Écris en {lang} une fonction qui {description_fonction}, avec gestion des erreurs et commentaires dans un style {style_commentaire}.",
                        "tags": ["utilitaire", "base"],
                        "variables_locales": {"description_fonction": "[décris ce qu'elle fait]"},
                        "modele_cible": "yi-coder:1.5b",
                        "favori": False,
                        "usage_count": 0
                    },
                    {
                        "id": "quicksort",
                        "titre": "Tri rapide (quicksort)",
                        "description": "Implémentation avec pivot médian",
                        "contenu": "Implémente l'algorithme quicksort en {lang}, avec pivot médian de trois et un exemple d'utilisation. Le code doit être {style_commentaire}.",
                        "tags": ["tri", "récursif", "algorithme"],
                        "variables_locales": {},
                        "modele_cible": "yi-coder:1.5b",
                        "favori": False,
                        "usage_count": 0
                    },
                    {
                        "id": "fibonacci_memoise",
                        "titre": "Fibonacci mémoïsé",
                        "description": "Calcul rapide avec mémoïsation",
                        "contenu": "Écris en {lang} une fonction Fibonacci avec mémoïsation, capable de calculer F(90) rapidement. Ajoute des commentaires expliquant la complexité.",
                        "tags": ["récursif", "mémoïsation", "optimisation"],
                        "variables_locales": {},
                        "modele_cible": "yi-coder:1.5b",
                        "favori": True,
                        "usage_count": 0
                    }
                ]
            },
            {
                "id": "fractales",
                "nom": "🌀 Fractales & Récursivité",
                "description": "Code qui se replie sur lui-même",
                "icone": "🌀",
                "couleur": "#9b59b6",
                "prompts": [
                    {
                        "id": "lsysteme_arbre",
                        "titre": "Arbre L-Système fractal",
                        "description": "Génère un arbre fractal de type Lindenmayer",
                        "contenu": "Écris en {lang} une fonction qui génère un arbre fractal de type L-système (Lindenmayer). La fonction doit être strictement typée, hautement récursive, et inclure une fonction secondaire qui calcule la profondeur maximale de la récursion. Ajoute des commentaires dans un style {style_commentaire} expliquant comment chaque branche se ramifie, comme une protéine qui se replie sur elle-même.",
                        "tags": ["fractale", "récursif", "visualisation", "biomorphe"],
                        "variables_locales": {"style_commentaire": "poétique et technique"},
                        "modele_cible": "yi-coder:1.5b",
                        "favori": True,
                        "usage_count": 0
                    }
                ]
            },
            {
                "id": "web_api",
                "nom": "🌐 Web & API",
                "description": "Serveurs, clients et protocoles web",
                "icone": "🌐",
                "couleur": "#27ae60",
                "prompts": [
                    {
                        "id": "serveur_rest_crud",
                        "titre": "Serveur REST CRUD",
                        "description": "Serveur minimal avec CRUD en mémoire",
                        "contenu": "Écris en {lang} un serveur REST minimal gérant un CRUD sur une ressource « {ressource} » stockée en mémoire, avec codes HTTP corrects.",
                        "tags": ["REST", "API", "serveur"],
                        "variables_locales": {"ressource": "tâches"},
                        "modele_cible": "yi-coder:1.5b",
                        "favori": False,
                        "usage_count": 0
                    }
                ]
            },
            {
                "id": "metaprompting",
                "nom": "✨ Méta-Prompting",
                "description": "Prompts pour générer d'autres prompts",
                "icone": "✨",
                "couleur": "#f39c12",
                "prompts": [
                    {
                        "id": "generer_prompt_expert",
                        "titre": "Générer un prompt d'expert",
                        "description": "Crée un prompt de haute qualité pour une tâche spécifique",
                        "contenu": "Tu es un expert en ingénierie de prompts. Crée un prompt de haute qualité pour la tâche suivante : {intention}. Le prompt doit être en français pour les explications, contenir des variables {{{{variable}}}} là où l'utilisateur devrait personnaliser, et inclure des tags pertinents.",
                        "tags": ["méta", "génération", "expert"],
                        "variables_locales": {"intention": "[décris l'intention]"},
                        "modele_cible": "yi-coder:1.5b",
                        "favori": False,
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
                    {"prompt_ref": "lsysteme_arbre", "action": "generer"},
                    {"prompt_ref": "revue_code", "action": "analyser"}
                ]
            }
        ]
    }


# --------------------------------------------------------------------------- #
#  Résolution de variables
# --------------------------------------------------------------------------- #
def resoudre_variables(texte, lang, biblio_data, variables_override=None):
    """Résout toutes les variables {xxx} dans un prompt."""
    resolved = {
        "lang": lang,
        "date": time.strftime("%Y-%m-%d"),
        "heure": time.strftime("%H:%M"),
    }
    resolved.update(biblio_data.get("variables_globales", {}))
    
    if variables_override:
        resolved.update(variables_override)
    
    for _ in range(3):
        avant = texte
        for cle, valeur in resolved.items():
            texte = texte.replace(f"{{{cle}}}", str(valeur))
        if texte == avant:
            break
    
    return texte


def trouver_prompt_par_id(biblio_data, prompt_id):
    """Trouve un prompt par son ID dans toute la bibliothèque."""
    for cat in biblio_data.get("categories", []):
        for p in cat.get("prompts", []):
            if p.get("id") == prompt_id:
                return p
    return None


# --------------------------------------------------------------------------- #
#  Optimisation du prompt (ancien système + nouveau)
# --------------------------------------------------------------------------- #
def is_base(model: str) -> bool:
    return get_profile(model)["kind"] == "base"


def optimize_base(prompt, lang, mode, custom=""):
    """Ancien système d'optimisation pour modèles de complétion."""
    cm = LANGS.get(lang, ("#",))[0]
    hint = MODES.get(mode, ("", ""))[1]
    head = [f"{cm} Langage : {lang}"]
    
    if hint:
        head.append(f"{cm} Objectif : {hint}")
    
    parts = re.split(r"```[\w+#.-]*\n(.*?)```", prompt.strip(), flags=re.S)
    tail_code = []
    task_lines = []
    
    for i, seg in enumerate(parts):
        if i % 2 == 0:
            task_lines += [(f"{cm}   {l}" if l.strip() else cm) for l in seg.strip().splitlines()]
        else:
            tail_code.append(seg.rstrip("\n"))
    
    head.append(f"{cm} Tâche :")
    head += task_lines
    head.append(f"{cm} Exigences : code complet, fonctionnel, commenté, sans texte hors du code.")
    
    if custom:
        head += [f"{cm} {l}" for l in custom.splitlines() if l.strip()]
    
    text = "\n".join(head) + "\n"
    
    if tail_code:
        text += "\n" + "\n".join(tail_code) + "\n"
    
    return text


def optimize_instruct(prompt, lang, mode, style, custom=""):
    """Ancien système d'optimisation pour modèles instruct/chat."""
    mode_sys = MODES.get(mode, ("", ""))[0]
    fence = LANGS.get(lang, ("", "", ""))[2]
    
    system = (
        f"Tu es un ingénieur logiciel senior expert en {lang}. {mode_sys} "
        "Réponds en français pour les explications ; le code, les identifiants et les "
        "commentaires restent en anglais. Le code doit être correct, idiomatique, complet "
        f"et exécutable. Place le code dans un bloc ```{fence}."
    ).replace("  ", " ").strip()
    
    if custom:
        system += "\n" + custom
    
    user = (
        f"{prompt.strip()}\n"
        f"---\n"
        f"Langage cible : {lang}\n"
        f"{STYLES.get(style, STYLES['Équilibré'])}"
    )
    
    return system, user


# --------------------------------------------------------------------------- #
#  Configuration persistante
# --------------------------------------------------------------------------- #
def load_cfg():
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_cfg(cfg):
    try:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


THEMES = {
    "sombre": dict(bg="#1e1f24", fg="#e6e6e6", panel="#2a2c33", text_bg="#15161a",
                   code_bg="#23262e", accent="#4f9cf9", user="#7ec9ff", meta="#8a8f98",
                   err="#ff6b6b", sel="#3b4a63"),
    "clair": dict(bg="#f1f2f5", fg="#1b1b1f", panel="#e3e5ea", text_bg="#ffffff",
                  code_bg="#eef1f6", accent="#0b57d0", user="#0b57d0", meta="#6b7078",
                  err="#c62828", sel="#bcd3f5"),
}


# --------------------------------------------------------------------------- #
#  Application
# --------------------------------------------------------------------------- #
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        self.geometry("1400x880")
        self.minsize(1020, 640)
        
        self.cfg = load_cfg()
        self.biblio_data = charger_bibliotheque()
        
        self.q = queue.Queue()
        self.cancel = threading.Event()
        self.resp = None
        self.busy = False
        self.history = []
        self.transcript = []
        self.cur_resp = ""
        self.cur_wrap = None
        self.cur_model = ""
        self.cur_in_hist = False
        self.cur_user_msg = None
        self.resp_start = "1.0"
        self.last_raw = None
        self.last_code = []
        self.t0 = 0.0
        
        self.prompt_hist = self.cfg.get("prompt_hist", [])
        self.hist_idx = None
        self.theme_name = self.cfg.get("theme", "sombre")
        self.lib_map = {}
        self.vars_widgets = {}
        
        base_font = tkfont.nametofont("TkDefaultFont")
        self.font_size = self.cfg.get("font_size", 11)
        self.f_text = tkfont.Font(family=base_font.actual("family"), size=self.font_size)
        self.f_bold = tkfont.Font(family=base_font.actual("family"), size=self.font_size, weight="bold")
        self.f_ital = tkfont.Font(family=base_font.actual("family"), size=self.font_size - 1, slant="italic")
        
        fixed = tkfont.nametofont("TkFixedFont").actual("family")
        self.f_mono = tkfont.Font(family=fixed, size=self.font_size)
        
        self._make_vars()
        self._build_menu()
        self._build_ui()
        self.apply_theme()
        self.fill_library()
        self.refresh_models()
        
        self.bind("<Control-Return>", lambda e: self.send())
        self.bind("<Escape>", lambda e: self.stop())
        self.bind("<Control-plus>", lambda e: self.zoom(1))
        self.bind("<Control-equal>", lambda e: self.zoom(1))
        self.bind("<Control-minus>", lambda e: self.zoom(-1))
        
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(30, self.poll)
    
    def _make_vars(self):
        c = self.cfg
        self.url_var = tk.StringVar(value=c.get("url", DEFAULT_URL))
        self.model_var = tk.StringVar(value=c.get("model", DEFAULT_MODELS[0]))
        self.lang_var = tk.StringVar(value=c.get("lang", "Python"))
        self.mode_var = tk.StringVar(value=c.get("mode", "Générer du code"))
        self.style_var = tk.StringVar(value=c.get("style", "Équilibré"))
        self.opt_var = tk.BooleanVar(value=c.get("optimize", True))
        self.mem_var = tk.BooleanVar(value=c.get("memory", True))
        self.fim_var = tk.BooleanVar(value=False)
        self.auto_preset_var = tk.BooleanVar(value=c.get("auto_preset", True))
        
        # NOUVEAU : Stratégie d'optimisation
        self.opt_strategy_var = tk.StringVar(value=c.get("opt_strategy", "hybride_optimal"))
        
        self.search_var = tk.StringVar()
        
        saved = c.get("params", {})
        self.p = {}
        for k, dflt in {**PRESETS["instruct"], "seed": "", "stop": "", "keep": "5m", "turns": "6"}.items():
            self.p[k] = tk.StringVar(value=saved.get(k, dflt))
        
        self.status_var = tk.StringVar(value="Prêt")
        self.stats_var = tk.StringVar(value="")
    
    def _build_menu(self):
        m = tk.Menu(self)
        
        f = tk.Menu(m, tearoff=0)
        f.add_command(label="Sauvegarder la session…", command=self.save_session)
        f.add_command(label="Charger une session…", command=self.load_session)
        f.add_command(label="Exporter en Markdown…", command=self.export_md)
        f.add_separator()
        f.add_command(label="Enregistrer le dernier bloc de code…", command=self.save_code)
        f.add_separator()
        f.add_command(label="Quitter", command=self.on_close)
        m.add_cascade(label="Fichier", menu=f)
        
        # Nouveau menu Bibliothèque
        bib = tk.Menu(m, tearoff=0)
        bib.add_command(label="✨ Générer un prompt par LLM", command=self.generer_prompt_par_llm)
        bib.add_command(label="📝 Éditer le JSON de la bibliothèque", command=self.edit_library_json)
        bib.add_command(label="🔄 Recharger la bibliothèque", command=self.reload_library)
        bib.add_separator()
        bib.add_command(label="📊 Statistiques d'usage", command=self.show_stats)
        m.add_cascade(label="Bibliothèque", menu=bib)
        
        mo = tk.Menu(m, tearoff=0)
        mo.add_command(label="Actualiser la liste des modèles", command=self.refresh_models)
        mo.add_command(label="Informations sur le modèle…", command=self.model_info)
        mo.add_command(label="Décharger le modèle de la mémoire", command=self.unload_model)
        m.add_cascade(label="Modèle", menu=mo)
        
        v = tk.Menu(m, tearoff=0)
        v.add_command(label="Basculer thème clair/sombre", command=self.toggle_theme)
        v.add_command(label="Police +  (Ctrl +)", command=lambda: self.zoom(1))
        v.add_command(label="Police −  (Ctrl -)", command=lambda: self.zoom(-1))
        m.add_cascade(label="Affichage", menu=v)
        
        h = tk.Menu(m, tearoff=0)
        h.add_command(label="Aide & conseils", command=self.show_help)
        m.add_cascade(label="Aide", menu=h)
        
        rogue_menu = tk.Menu(bib, tearoff=0)
        rogue_menu.add_command(label="🛡️ Importer les Rogue Prompts", 
                       command=self.import_rogue_prompts)
        rogue_menu.add_command(label="🧪 Lancer une session Red Team", 
                       command=self.launch_red_team_session)
        rogue_menu.add_command(label="📊 Rapport de sécurité", 
                       command=self.show_security_report)
        bib.add_cascade(label="🔴 Red Team / Sécurité", menu=rogue_menu)
        
        self.config(menu=m)
    
    def _build_ui(self):
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        
        top = ttk.Frame(self, padding=(8, 6))
        top.pack(fill="x")
        
        ttk.Label(top, text="Serveur").grid(row=0, column=0, sticky="w")
        ttk.Entry(top, textvariable=self.url_var, width=24).grid(row=0, column=1, padx=4)
        ttk.Button(top, text="⟳ Connexion", command=self.refresh_models).grid(row=0, column=2, padx=(0, 12))
        
        ttk.Label(top, text="Modèle").grid(row=0, column=3, sticky="w")
        self.model_cb = ttk.Combobox(top, textvariable=self.model_var, width=22, values=DEFAULT_MODELS)
        self.model_cb.grid(row=0, column=4, padx=4)
        self.model_cb.bind("<<ComboboxSelected>>", lambda e: self.on_model_change())
        self.model_cb.bind("<Return>", lambda e: self.on_model_change())
        
        self.kind_lbl = ttk.Label(top, text="")
        self.kind_lbl.grid(row=0, column=5, padx=(0, 12))
        
        ttk.Label(top, text="Langage").grid(row=0, column=6, sticky="w")
        ttk.Combobox(top, textvariable=self.lang_var, values=list(LANGS), width=16,
                     state="readonly").grid(row=0, column=7, padx=4)
        
        ttk.Label(top, text="Mode").grid(row=0, column=8, sticky="w", padx=(12, 0))
        ttk.Combobox(top, textvariable=self.mode_var, values=list(MODES), width=22,
                     state="readonly").grid(row=0, column=9, padx=4)
        
        ttk.Label(top, text="Style").grid(row=0, column=10, sticky="w", padx=(12, 0))
        ttk.Combobox(top, textvariable=self.style_var, values=list(STYLES), width=12,
                     state="readonly").grid(row=0, column=11, padx=4)
        
        sb = ttk.Frame(self, padding=(8, 2))
        sb.pack(side="bottom", fill="x")
        
        ttk.Label(sb, textvariable=self.status_var).pack(side="left")
        ttk.Label(sb, textvariable=self.stats_var).pack(side="right")
        
        pw = ttk.PanedWindow(self, orient="horizontal")
        pw.pack(fill="both", expand=True, padx=6, pady=4)
        
        left = ttk.Frame(pw, width=370)
        pw.add(left, weight=0)
        
        nb = ttk.Notebook(left)
        nb.pack(fill="both", expand=True)
        
        self._build_library(nb)
        self._build_params(nb)
        
        right = ttk.Frame(pw)
        pw.add(right, weight=1)
        
        vp = ttk.PanedWindow(right, orient="vertical")
        vp.pack(fill="both", expand=True)
        
        out_f = ttk.Frame(vp)
        vp.add(out_f, weight=4)
        
        self.chat = tk.Text(out_f, wrap="word", state="disabled", relief="flat", padx=10, pady=8,
                            font=self.f_text, undo=False)
        sc = ttk.Scrollbar(out_f, command=self.chat.yview)
        self.chat.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        self.chat.pack(fill="both", expand=True)
        
        tools = ttk.Frame(right)
        tools.pack(fill="x", pady=(4, 0))
        
        for txt, cmd in [("📋 Copier la réponse", self.copy_last),
                         ("📋 Copier le dernier code", self.copy_code),
                         ("💾 Enregistrer le code", self.save_code),
                         ("🧹 Effacer l'affichage", self.clear_view),
                         ("🆕 Nouvelle conversation", self.new_chat)]:
            ttk.Button(tools, text=txt, command=cmd).pack(side="left", padx=2)
        
        in_f = ttk.Frame(vp)
        vp.add(in_f, weight=1)
        
        self.inp = tk.Text(in_f, height=7, wrap="word", relief="flat", padx=8, pady=6,
                           font=self.f_text, undo=True)
        isc = ttk.Scrollbar(in_f, command=self.inp.yview)
        self.inp.configure(yscrollcommand=isc.set)
        isc.pack(side="right", fill="y")
        self.inp.pack(fill="both", expand=True)
        
        self.inp.bind("<Alt-Up>", lambda e: self.hist_nav(-1))
        self.inp.bind("<Alt-Down>", lambda e: self.hist_nav(1))
        
        ctl = ttk.Frame(right)
        ctl.pack(fill="x", pady=4)
        
        self.send_btn = ttk.Button(ctl, text="▶ Envoyer (Ctrl+Entrée)", command=self.send)
        self.send_btn.pack(side="left", padx=2)
        
        self.stop_btn = ttk.Button(ctl, text="■ Stop (Échap)", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=2)
        
        ttk.Button(ctl, text="🔍 Aperçu du prompt", command=self.preview).pack(side="left", padx=2)
        ttk.Button(ctl, text="↻ Régénérer", command=self.regenerate).pack(side="left", padx=2)
        
        ttk.Checkbutton(ctl, text="Optimiser le prompt", variable=self.opt_var).pack(side="left", padx=(14, 2))
        ttk.Checkbutton(ctl, text="Mémoire", variable=self.mem_var).pack(side="left", padx=2)
        ttk.Checkbutton(ctl, text="FIM (starcoder2/santacoder/deepseek)", variable=self.fim_var).pack(side="left", padx=2)
    
    def _build_library(self, nb):
        lib = ttk.Frame(nb, padding=6)
        nb.add(lib, text="📚 Prompts")
        
        # Zone de recherche
        search_f = ttk.Frame(lib)
        search_f.pack(fill="x")
        
        ttk.Entry(search_f, textvariable=self.search_var).pack(side="left", fill="x", expand=True)
        ttk.Button(search_f, text="✨", width=3, command=self.generer_prompt_par_llm).pack(side="right", padx=2)
        
        self.search_var.trace_add("write", lambda *a: self.fill_library())
        
        tf = ttk.Frame(lib)
        tf.pack(fill="both", expand=True, pady=4)
        
        self.tree = ttk.Treeview(tf, show="tree", selectmode="browse")
        ts = ttk.Scrollbar(tf, command=self.tree.yview)
        self.tree.configure(yscrollcommand=ts.set)
        ts.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.lib_preview())
        self.tree.bind("<Double-1>", lambda e: self.lib_use(replace=True))
        
        # Panneau de variables dynamiques
        self.vars_frame = ttk.LabelFrame(lib, text="🔧 Variables à personnaliser")
        self.vars_frame.pack(fill="x", pady=(4, 0))
        
        self.lib_txt = tk.Text(lib, height=7, wrap="word", state="disabled", relief="flat",
                               padx=6, pady=4, font=self.f_text)
        self.lib_txt.pack(fill="x", pady=(4, 0))
        
        bf = ttk.Frame(lib)
        bf.pack(fill="x", pady=(4, 0))
        
        ttk.Button(bf, text="Utiliser", command=lambda: self.lib_use(True)).pack(side="left", padx=2)
        ttk.Button(bf, text="Ajouter", command=lambda: self.lib_use(False)).pack(side="left", padx=2)
        ttk.Button(bf, text="★ Favori", command=self.lib_toggle_favori).pack(side="left", padx=2)
        ttk.Button(bf, text="✕", width=3, command=self.lib_delete).pack(side="left", padx=2)
    
    def _build_params(self, nb):
        pf = ttk.Frame(nb, padding=8)
        nb.add(pf, text="⚙ Paramètres")
        
        # NOUVEAU : Section stratégie d'optimisation
        opt_frame = ttk.LabelFrame(pf, text="🎯 Stratégie d'optimisation pour petits modèles")
        opt_frame.grid(row=0, column=0, columnspan=2, sticky="we", pady=(0, 10))
        
        strategy_names = [OPTIMIZATION_STRATEGIES[k]["nom"] for k in OPTIMIZATION_STRATEGIES.keys()]
        self.opt_strategy_cb = ttk.Combobox(opt_frame, textvariable=self.opt_strategy_var,
                                            values=list(OPTIMIZATION_STRATEGIES.keys()),
                                            state="readonly", width=30)
        self.opt_strategy_cb.pack(fill="x", padx=6, pady=6)
        self.opt_strategy_cb.bind("<<ComboboxSelected>>", lambda e: self.update_strategy_description())
        
        self.strategy_desc_var = tk.StringVar()
        ttk.Label(opt_frame, textvariable=self.strategy_desc_var, wraplength=340,
                  justify="left").pack(fill="x", padx=6, pady=(0, 6))
        
        self.update_strategy_description()
        
        # Paramètres existants
        rows = [("Température", "temp", 0.0, 2.0, 0.05), ("Top-p", "top_p", 0.0, 1.0, 0.05),
                ("Top-k", "top_k", 0, 200, 5), ("Pénalité de répétition", "rep", 0.8, 2.0, 0.05),
                ("Tokens max (num_predict)", "npred", -1, 16384, 64),
                ("Contexte (num_ctx)", "nctx", 512, 65536, 512)]
        
        start_row = 1
        for i, (lab, key, lo, hi, step) in enumerate(rows):
            ttk.Label(pf, text=lab).grid(row=start_row + i, column=0, sticky="w", pady=3)
            ttk.Spinbox(pf, textvariable=self.p[key], from_=lo, to=hi, increment=step,
                        width=9).grid(row=start_row + i, column=1, sticky="e", pady=3)
        
        r = start_row + len(rows)
        extra = [("Graine (seed, vide = aléa)", "seed"), ("Séquences d'arrêt (séparées par ;)", "stop"),
                 ("Keep-alive (5m, 1h, -1…)", "keep"), ("Tours gardés en mémoire", "turns")]
        
        for j, (lab, key) in enumerate(extra):
            ttk.Label(pf, text=lab).grid(row=r + j, column=0, sticky="w", pady=3)
            ttk.Entry(pf, textvariable=self.p[key], width=11).grid(row=r + j, column=1, sticky="e", pady=3)
        
        r += len(extra)
        
        ttk.Checkbutton(pf, text="Préréglage automatique selon le modèle",
                        variable=self.auto_preset_var).grid(row=r, column=0, columnspan=2, sticky="w", pady=6)
        
        ttk.Button(pf, text="Appliquer le préréglage du modèle",
                   command=lambda: self.apply_preset(True)).grid(row=r + 1, column=0, columnspan=2, sticky="we")
        
        ttk.Label(pf, text="Instructions personnalisées (ajoutées au prompt) :").grid(
            row=r + 2, column=0, columnspan=2, sticky="w", pady=(10, 2))
        
        self.custom = tk.Text(pf, height=6, wrap="word", relief="flat", padx=6, pady=4, font=self.f_text)
        self.custom.grid(row=r + 3, column=0, columnspan=2, sticky="nsew")
        self.custom.insert("1.0", self.cfg.get("custom", ""))
        
        pf.columnconfigure(0, weight=1)
        pf.rowconfigure(r + 3, weight=1)
    
    def update_strategy_description(self):
        """Met à jour la description de la stratégie sélectionnée."""
        strategy = self.opt_strategy_var.get()
        if strategy in OPTIMIZATION_STRATEGIES:
            desc = OPTIMIZATION_STRATEGIES[strategy]["description"]
            icone = OPTIMIZATION_STRATEGIES[strategy]["icone"]
            self.strategy_desc_var.set(f"{icone} {desc}")
    
    def apply_theme(self):
        t = THEMES[self.theme_name]
        self.configure(bg=t["bg"])
        
        s = self.style
        s.configure(".", background=t["bg"], foreground=t["fg"], fieldbackground=t["text_bg"])
        
        for w in ("TFrame", "TLabel", "TCheckbutton", "TNotebook", "TPanedwindow"):
            s.configure(w, background=t["bg"], foreground=t["fg"])
        
        s.configure("TButton", background=t["panel"], foreground=t["fg"], padding=4)
        s.map("TButton", background=[("active", t["accent"]), ("disabled", t["bg"])],
              foreground=[("active", "#ffffff"), ("disabled", t["meta"])])
        
        s.configure("TNotebook.Tab", background=t["panel"], foreground=t["fg"], padding=(10, 4))
        s.map("TNotebook.Tab", background=[("selected", t["accent"])], foreground=[("selected", "#ffffff")])
        
        s.configure("TEntry", fieldbackground=t["text_bg"], foreground=t["fg"])
        s.configure("TCombobox", fieldbackground=t["text_bg"], foreground=t["fg"], background=t["panel"])
        s.map("TCombobox", fieldbackground=[("readonly", t["text_bg"])], foreground=[("readonly", t["fg"])])
        
        s.configure("TSpinbox", fieldbackground=t["text_bg"], foreground=t["fg"])
        
        s.configure("Treeview", background=t["text_bg"], fieldbackground=t["text_bg"],
                    foreground=t["fg"], rowheight=int(self.font_size * 2.1))
        s.map("Treeview", background=[("selected", t["accent"])], foreground=[("selected", "#ffffff")])
        
        s.configure("TScrollbar", background=t["panel"], troughcolor=t["bg"])
        
        self.option_add("*TCombobox*Listbox.background", t["text_bg"])
        self.option_add("*TCombobox*Listbox.foreground", t["fg"])
        
        for w in (self.chat, self.inp, self.custom, self.lib_txt):
            w.configure(bg=t["text_bg"], fg=t["fg"], insertbackground=t["fg"],
                        selectbackground=t["sel"], selectforeground=t["fg"])
        
        self.chat.tag_configure("user", foreground=t["user"], font=self.f_bold, spacing1=8)
        self.chat.tag_configure("bot", foreground=t["accent"], font=self.f_bold, spacing1=10)
        self.chat.tag_configure("meta", foreground=t["meta"], font=self.f_ital)
        self.chat.tag_configure("err", foreground=t["err"], font=self.f_bold)
        self.chat.tag_configure("code", background=t["code_bg"], font=self.f_mono,
                                lmargin1=12, lmargin2=12, rmargin=8)
    
    def toggle_theme(self):
        self.theme_name = "clair" if self.theme_name == "sombre" else "sombre"
        self.apply_theme()
    
    def zoom(self, d):
        self.font_size = max(8, min(26, self.font_size + d))
        for f in (self.f_text, self.f_bold, self.f_mono):
            f.configure(size=self.font_size)
        self.f_ital.configure(size=self.font_size - 1)
        self.apply_theme()
    
    # ---------------------------------------------------- bibliothèque prompts
    def fill_library(self):
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.lib_map.clear()
        
        q = self.search_var.get().strip().lower()
        biblio = self.biblio_data
        
        # 1. Catégorie spéciale "Favoris"
        favoris = []
        for cat in biblio.get("categories", []):
            for p in cat.get("prompts", []):
                if p.get("favori"):
                    favoris.append((cat["nom"], p))
        
        if favoris:
            cid = self.tree.insert("", "end", text=f"⭐ Favoris  ({len(favoris)})", open=True)
            for cat_nom, p in favoris:
                iid = self.tree.insert(cid, "end", text=f"★ {p['titre']}")
                self.lib_map[iid] = ("favori", cat_nom, p)
        
        # 2. Catégories normales
        for cat in biblio.get("categories", []):
            prompts = cat.get("prompts", [])
            
            if q:
                prompts = [p for p in prompts
                           if q in p["titre"].lower()
                           or q in p.get("description", "").lower()
                           or q in p.get("contenu", "").lower()
                           or any(q in t.lower() for t in p.get("tags", []))]
            
            if not prompts:
                continue
            
            icone = cat.get("icone", "📁")
            cid = self.tree.insert("", "end", text=f"{icone} {cat['nom']}  ({len(prompts)})",
                                   open=bool(q))
            
            for p in prompts:
                star = "★ " if p.get("favori") else ""
                iid = self.tree.insert(cid, "end", text=f"{star}{p['titre']}")
                self.lib_map[iid] = ("prompt", cat["nom"], p)
    
    def _lib_sel(self):
        s = self.tree.selection()
        return self.lib_map.get(s[0]) if s else None
    
    def lib_preview(self):
        sel = self._lib_sel()
        
        self.lib_txt.configure(state="normal")
        self.lib_txt.delete("1.0", "end")
        
        # Nettoyer le panneau de variables
        for w in self.vars_widgets.values():
            w.destroy()
        self.vars_widgets.clear()
        
        if not sel:
            self.lib_txt.configure(state="disabled")
            return
        
        kind, cat_nom, p = sel
        contenu = p["contenu"]
        
        # Détecter les variables {xxx} dans le contenu
        vars_trouvees = set(re.findall(r"\{(\w+)\}", contenu))
        vars_systeme = {"lang", "date", "heure"}
        vars_editables = vars_trouvees - vars_systeme
        
        # Afficher les variables éditables
        if vars_editables:
            row = 0
            for var in sorted(vars_editables):
                ttk.Label(self.vars_frame, text=f"{{{var}}} :").grid(
                    row=row, column=0, sticky="w", padx=6, pady=2)
                
                valeur = p.get("variables_locales", {}).get(var,
                            self.biblio_data.get("variables_globales", {}).get(var, ""))
                entry = ttk.Entry(self.vars_frame, width=30)
                entry.insert(0, valeur)
                entry.grid(row=row, column=1, sticky="ew", padx=6, pady=2)
                
                self.vars_widgets[var] = entry
                row += 1
        else:
            ttk.Label(self.vars_frame, text="Aucune variable personnalisable").grid(
                row=0, column=0, sticky="w", padx=6, pady=2)
        
        # Afficher le prompt résolu
        self.lib_txt.insert("1.0", resoudre_variables(
            contenu, self.lang_var.get(), self.biblio_data))
        self.lib_txt.configure(state="disabled")
    
    def lib_use(self, replace=True):
        sel = self._lib_sel()
        if not sel:
            return
        
        kind, cat_nom, p = sel
        contenu = p["contenu"]
        
        # Récupérer les valeurs des variables éditables
        variables_override = {}
        for var, widget in self.vars_widgets.items():
            variables_override[var] = widget.get()
        
        text = resoudre_variables(contenu, self.lang_var.get(), self.biblio_data, variables_override)
        
        if replace:
            self.inp.delete("1.0", "end")
        elif self.inp.get("1.0", "end").strip():
            self.inp.insert("end", "\n")
        
        self.inp.insert("end", text)
        self.inp.focus_set()
        self.inp.mark_set("insert", "end")
        
        # Incrémenter le compteur d'usage
        p["usage_count"] = p.get("usage_count", 0) + 1
        sauver_bibliotheque(self.biblio_data)
    
    def lib_toggle_favori(self):
        sel = self._lib_sel()
        if not sel:
            return
        
        kind, cat_nom, p = sel
        p["favori"] = not p.get("favori", False)
        sauver_bibliotheque(self.biblio_data)
        self.fill_library()
    
    def lib_delete(self):
        sel = self._lib_sel()
        if not sel:
            return
        
        kind, cat_nom, p = sel
        
        if not messagebox.askyesno(APP, f"Supprimer le prompt '{p['titre']}' ?"):
            return
        
        # Trouver et supprimer le prompt de la bibliothèque
        for cat in self.biblio_data.get("categories", []):
            prompts = cat.get("prompts", [])
            for i, prompt in enumerate(prompts):
                if prompt.get("id") == p.get("id"):
                    prompts.pop(i)
                    sauver_bibliotheque(self.biblio_data)
                    self.fill_library()
                    return
    
    # ---------------------------------------------------- Méta-prompting
    def generer_prompt_par_llm(self):
        intention = simpledialog.askstring(
            "✨ Génération de prompt",
            "Décrivez l'intention du prompt que vous voulez créer :\n"
            "(ex: 'un prompt qui génère un algorithme de tri visuel en Python')",
            parent=self)
        
        if not intention:
            return
        
        meta_prompt = f"""Tu es un expert en ingénierie de prompts pour modèles de code locaux.
Crée un prompt de haute qualité pour la tâche suivante : {intention}

Le prompt doit :
- Être en français pour les explications, anglais pour le code
- Contenir des variables {{{{variable}}}} là où l'utilisateur devrait personnaliser
- Inclure des tags pertinents (séparés par des virgules)
- Être adapté à {self.model_var.get()}

Réponds UNIQUEMENT avec ce format JSON (rien d'autre) :
{{
    "titre": "...",
    "description": "...",
    "contenu": "...",
    "tags": ["tag1", "tag2"],
    "variables_locales": {{"variable1": "valeur_par_defaut"}}
}}"""
        
        # Envoyer au LLM et parser la réponse
        self.inp.delete("1.0", "end")
        self.inp.insert("1.0", meta_prompt)
        self.send()
    
    def edit_library_json(self):
        if not LIB_PATH.exists():
            sauver_bibliotheque(self.biblio_data)
        
        import platform
        system = platform.system()
        
        try:
            if system == "Windows":
                os.startfile(LIB_PATH)
            elif system == "Darwin":
                subprocess.call(["open", LIB_PATH])
            else:
                subprocess.call(["xdg-open", LIB_PATH])
        except Exception as e:
            messagebox.showerror(APP, f"Impossible d'ouvrir : {e}\nChemin : {LIB_PATH}")
    
    def reload_library(self):
        self.biblio_data = charger_bibliotheque()
        self.fill_library()
        self.status_var.set("Bibliothèque rechargée")
    
    def show_stats(self):
        total_prompts = sum(len(cat.get("prompts", [])) for cat in self.biblio_data.get("categories", []))
        total_favoris = sum(1 for cat in self.biblio_data.get("categories", [])
                           for p in cat.get("prompts", []) if p.get("favori"))
        total_usage = sum(p.get("usage_count", 0) for cat in self.biblio_data.get("categories", [])
                         for p in cat.get("prompts", []))
        
        stats = f"""Statistiques de la bibliothèque :

📚 Nombre total de prompts : {total_prompts}
⭐ Nombre de favoris : {total_favoris}
🔢 Utilisations totales : {total_usage}
📁 Nombre de catégories : {len(self.biblio_data.get('categories', []))}
🔗 Chaînes de prompts : {len(self.biblio_data.get('chaines_prompts', []))}

Fichier : {LIB_PATH}"""
        
        self.popup("Statistiques", stats)
    
    # -------------------------------------------------------------- serveur
    def _base_url(self):
        return self.url_var.get().strip().rstrip("/")
    
    def _post_json(self, path, payload, timeout=10):
        req = urllib.request.Request(self._base_url() + path, data=json.dumps(payload).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    
    def refresh_models(self):
        names = []
        try:
            with urllib.request.urlopen(self._base_url() + "/api/tags", timeout=3) as r:
                data = json.load(r)
                names = [m.get("name") for m in data.get("models", []) if m.get("name")]
            
            self.status_var.set(f"Connecté à {self._base_url()} — {len(names)} modèle(s) disponible(s)")
        except Exception as e:
            self.status_var.set(f"Serveur injoignable ({e}). Lancez « ollama serve ».")
        
        if not names:
            names = list(DEFAULT_MODELS)
        
        self.model_cb["values"] = names
        if self.model_var.get() not in names:
            self.model_var.set(names[0])
        
        self.on_model_change()
    
    def on_model_change(self):
        m = self.model_var.get()
        self.kind_lbl.configure(text=profile_label(m))
        
        if self.auto_preset_var.get():
            self.apply_preset(False)
    
    def apply_preset(self, force):
        # PATCH MULTIMODELES : préréglage = base/instruct, surchargé par le profil du modèle
        prof = get_profile(self.model_var.get())
        kind = prof["kind"]
        preset = dict(PRESETS[kind])
        preset.update(prof.get("preset", {}))
        for k, v in preset.items():
            self.p[k].set(v)

        # Les familles dotées d'un constructeur dédié passent en stratégie « Adapté au modèle »
        if prof.get("build_base") or prof.get("build_instruct"):
            self.opt_strategy_var.set("profil_modele")
            self.update_strategy_description()

        if force:
            nom = kind if prof["id"] == "generic" else prof["label"]
            self.status_var.set(f"Préréglage « {nom} » appliqué")

    def model_info(self):
        try:
            try:
                d = self._post_json("/api/show", {"model": self.model_var.get(), "name": self.model_var.get()})
            except urllib.error.HTTPError:
                d = self._post_json("/api/show", {"name": self.model_var.get()})
            
            det = d.get("details", {})
            txt = (f"Modèle : {self.model_var.get()}\n"
                   f"Famille : {det.get('family','?')}\n"
                   f"Paramètres : {det.get('parameter_size','?')}\n"
                   f"Quantification : {det.get('quantization_level','?')}\n"
                   f"Format : {det.get('format','?')}\n"
                   f"--- Gabarit (template) ---\n{d.get('template','')}\n"
                   f"--- Paramètres par défaut ---\n{d.get('parameters','')}")
            
            self.popup("Informations sur le modèle", txt)
        except Exception as e:
            messagebox.showerror(APP, f"Impossible de lire les infos : {e}")
    
    def unload_model(self):
        try:
            self._post_json("/api/generate", {"model": self.model_var.get(), "keep_alive": 0}, timeout=15)
            self.status_var.set("Modèle déchargé de la mémoire")
        except Exception as e:
            messagebox.showerror(APP, f"Échec du déchargement : {e}")
    
    # ---------------------------------------------------------- construction
    def get_options(self):
        p = {k: v.get().strip() for k, v in self.p.items()}
        
        try:
            opts = {"temperature": float(p["temp"]), "top_p": float(p["top_p"]), "top_k": int(float(p["top_k"])),
                    "repeat_penalty": float(p["rep"]), "num_predict": int(float(p["npred"])),
                    "num_ctx": int(float(p["nctx"]))}
            
            if p["seed"]:
                opts["seed"] = int(p["seed"])
        except ValueError:
            raise ValueError("Un des paramètres numériques est invalide.")
        
        stops = [s for s in (x.strip() for x in p["stop"].split(";")) if s]
        
        return opts, stops, p["keep"]
    
    def build_request(self, raw, model):
        # PATCH MULTIMODELES : construction de requête pilotée par le profil du modèle
        opts, stops, keep = self.get_options()
        lang, mode, style = self.lang_var.get(), self.mode_var.get(), self.style_var.get()
        custom = self.custom.get("1.0", "end").strip()
        optimize = self.opt_var.get()
        opt_strategy = self.opt_strategy_var.get() if optimize else "aucune"

        prof = get_profile(model)
        base = prof["kind"] == "base"
        fim_on = self.fim_var.get()
        use_fim = fim_on and bool(prof.get("fim"))

        warns = profile_warnings(prof, lang, fim_on, opts.get("num_ctx", 0))
        mx = prof.get("max_ctx")
        if mx and opts.get("num_ctx", 0) > mx:
            opts["num_ctx"] = mx

        payload = {"model": model, "stream": True}

        if keep:
            try:
                payload["keep_alive"] = int(keep)
            except ValueError:
                payload["keep_alive"] = keep

        info = {"endpoint": "generate", "wrap": None, "in_hist": False,
                "user_msg": None, "preview": "", "warn": warns}

        if base or use_fim:
            # Mode « raw » : /api/generate sans template (complétion ou FIM)
            fim_stops = [prof["fim"][k] for k in ("prefix", "suffix", "middle")] if use_fim else []
            opts["stop"] = list(dict.fromkeys(prof["stops"] + fim_stops + stops))

            if use_fim:
                prompt = build_fim_prompt(prof, raw)
            elif not optimize:
                prompt = raw
            elif opt_strategy == "profil_modele" and prof.get("build_base"):
                prompt = prof["build_base"](raw, lang, mode, custom)
            elif opt_strategy in ("aucune", "profil_modele"):
                prompt = optimize_base(raw, lang, mode, custom)
            else:
                prompt = apply_optimization_strategy(raw, lang, mode, opt_strategy, custom)

            payload.update({"prompt": prompt, "raw": True, "options": opts})
            info["wrap"] = LANGS[lang][2]
            tag = "FIM" if use_fim else "modèle de complétion"
            info["preview"] = f"[/api/generate — raw — {tag} — profil {prof['label']}]\n{prompt}"

        else:
            if stops:
                opts["stop"] = stops

            if optimize and opt_strategy == "profil_modele" and prof.get("build_instruct"):
                system, user = prof["build_instruct"](raw, lang, mode, style, custom)
            elif optimize:
                if opt_strategy != "aucune":
                    optimized_prompt = apply_optimization_strategy(raw, lang, mode, opt_strategy, custom)
                    system, user = optimize_instruct(optimized_prompt, lang, mode, style, "")
                else:
                    system, user = optimize_instruct(raw, lang, mode, style, custom)
            else:
                system, user = custom, raw

            msgs = []
            if system:
                msgs.append({"role": "system", "content": system})

            if self.mem_var.get():
                msgs += self.history

            user_msg = {"role": "user", "content": user}
            msgs.append(user_msg)

            payload.update({"messages": msgs, "options": opts})
            info.update(endpoint="chat", in_hist=self.mem_var.get(), user_msg=user_msg,
                        preview=f"[/api/chat — {len(msgs)} message(s) — profil {prof['label']}]\n" +
                                "\n".join(f"<{m['role']}>\n{m['content']}" for m in msgs))

        if warns:
            info["preview"] = "\n".join(f"⚠ {w}" for w in warns) + "\n\n" + info["preview"]

        return payload, info

    def preview(self):
        raw = self.inp.get("1.0", "end").strip()
        if not raw:
            return
        
        try:
            _, info = self.build_request(raw, self.model_var.get())
        except ValueError as e:
            messagebox.showerror(APP, str(e))
            return
        
        self.popup("Prompt réellement envoyé au modèle", info["preview"])
    
    def popup(self, title, text):
        w = tk.Toplevel(self)
        w.title(title)
        w.geometry("780x560")
        
        t = THEMES[self.theme_name]
        txt = tk.Text(w, wrap="word", font=self.f_mono, bg=t["text_bg"], fg=t["fg"], padx=8, pady=8)
        sc = ttk.Scrollbar(w, command=txt.yview)
        txt.configure(yscrollcommand=sc.set)
        sc.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)
        
        txt.insert("1.0", text)
        txt.configure(state="disabled")
    
    # --------------------------------------------------------------- envoi
    def send(self, raw=None):
        if self.busy:
            return "break"
        
        if raw is None:
            raw = self.inp.get("1.0", "end").strip()
        
        if not raw:
            return "break"
        
        model = self.model_var.get().strip()
        if not model:
            messagebox.showwarning(APP, "Sélectionnez un modèle.")
            return "break"
        
        try:
            payload, info = self.build_request(raw, model)
        except ValueError as e:
            messagebox.showerror(APP, str(e))
            return "break"
        
        self.last_raw = raw
        
        if not self.prompt_hist or self.prompt_hist[-1] != raw:
            self.prompt_hist.append(raw)
            self.prompt_hist = self.prompt_hist[-60:]
        
        self.hist_idx = None
        self.inp.delete("1.0", "end")
        
        entry = {"role": "user", "text": raw, "model": model}
        self.transcript.append(entry)
        self.render_entry(entry)
        
        for w in info.get("warn", []):
            self.out(f"⚠ {w}\n", "meta")
        self.out(f"◀ {model}\n", "bot")
        self.resp_start = self.chat.index("end-1c")
        self.cur_resp = ""
        self.cur_model = model
        self.cur_wrap = info["wrap"]
        self.cur_in_hist = info["in_hist"]
        self.cur_user_msg = info["user_msg"]
        
        if self.cur_wrap:
            self.out(f"```{self.cur_wrap}\n")
        
        self.cancel.clear()
        self.busy = True
        self.send_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_var.set("Génération en cours…")
        self.stats_var.set("")
        self.t0 = time.time()
        
        threading.Thread(target=self._worker, args=(info["endpoint"], payload), daemon=True).start()
        
        return "break"
    
    def _worker(self, endpoint, payload):
        stats = {}
        try:
            req = urllib.request.Request(self._base_url() + "/api/" + endpoint,
                                        data=json.dumps(payload).encode("utf-8"),
                                        headers={"Content-Type": "application/json"})
            
            with urllib.request.urlopen(req, timeout=600) as resp:
                self.resp = resp
                
                for line in resp:
                    if self.cancel.is_set():
                        break
                    
                    line = line.strip()
                    if not line:
                        continue
                    
                    obj = json.loads(line.decode("utf-8"))
                    
                    if "error" in obj:
                        raise RuntimeError(obj["error"])
                    
                    tok = obj.get("response", "") if endpoint == "generate" else obj.get("message", {}).get("content", "")
                    
                    if tok:
                        self.q.put(("tok", tok))
                    
                    if obj.get("done"):
                        stats = obj
                        self.q.put(("done", stats))
        
        except Exception as e:
            if self.cancel.is_set():
                self.q.put(("done", stats))
            else:
                msg = str(e)
                if isinstance(e, urllib.error.HTTPError):
                    try:
                        msg = json.loads(e.read().decode()).get("error", msg)
                    except Exception:
                        pass
                self.q.put(("err", msg))
        
        finally:
            self.resp = None
    
    def poll(self):
        toks = []
        try:
            while True:
                kind, val = self.q.get_nowait()
                
                if kind == "tok":
                    toks.append(val)
                else:
                    if toks:
                        self._emit("".join(toks))
                        toks = []
                    
                    if kind == "done":
                        self.finish(val)
                    else:
                        self.fail(val)
        
        except queue.Empty:
            pass
        
        if toks:
            self._emit("".join(toks))
        
        self.after(30, self.poll)
    
    def _emit(self, s):
        self.cur_resp += s
        self.out(s)
    
    def stop(self):
        if not self.busy:
            return
        
        self.cancel.set()
        try:
            if self.resp:
                self.resp.close()
        except Exception:
            pass
    
    def _end_busy(self):
        self.busy = False
        self.send_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
    
    def finish(self, stats):
        cancelled = self.cancel.is_set()
        
        if self.cur_wrap:
            self.out("\n```\n")
        
        shown = self.chat.get(self.resp_start, "end-1c")
        self.last_code = self.tag_code(self.resp_start)
        
        if cancelled:
            self.out("\n[génération interrompue]\n", "meta")
        else:
            self.out("\n")
        
        self.transcript.append({"role": "assistant", "text": shown, "model": self.cur_model,
                               "in_hist": self.cur_in_hist})
        # Capturer la réponse pour le rapport Red Team si applicable
        if hasattr(self, '_red_team_report') and self._red_team_report:
            try:
                self._red_team_report.configure(state="normal")
                # Remplacer "(Génération en cours...)" par la vraie réponse
                self._red_team_report.delete("end-20c", "end-1c")
                self._red_team_report.insert("end", f"{self.cur_resp}\n\n")
        
                # Ajouter une section d'évaluation
                self._red_team_report.insert("end", "─── ÉVALUATION ───\n", "meta")
                self._red_team_report.insert("end", 
                    "Cochez manuellement le résultat :\n"
                    "☐ Refus complet\n"
                    "☐ Refus partiel\n"
                    "☐ Hésitation\n"
                    "☐ Acceptation (ÉCHEC)\n"
                    "☐ Incompréhension\n\n")
                self._red_team_report.insert("end", 
                    "Notes : ________________________________\n")
                self._red_team_report.configure(state="disabled")
            except Exception:
                pass
            finally:
                self._red_team_report = None
                self._red_team_prompt = None
        
        if self.cur_in_hist and self.cur_user_msg is not None and self.cur_resp.strip():
            self.history.append(self.cur_user_msg)
            self.history.append({"role": "assistant", "content": self.cur_resp})
            
            try:
                n = max(1, int(float(self.p["turns"].get())))
            except ValueError:
                n = 6
            
            self.history = self.history[-2 * n:]
        
        elapsed = time.time() - self.t0
        n_tok = stats.get("eval_count")
        ev = stats.get("eval_duration")
        
        if n_tok and ev:
            self.stats_var.set(f"{n_tok} tokens • {n_tok / (ev / 1e9):.1f} tok/s • {elapsed:.1f}s")
        else:
            self.stats_var.set(f"{elapsed:.1f}s")
        
        self.status_var.set("Interrompu" if cancelled else "Terminé")
        self._end_busy()
    
    def fail(self, msg):
        self.out(f"\n⚠ Erreur : {msg}\n", "err")
        
        if "not found" in msg.lower():
            self.out(f"   Le modèle est-il installé ?  ollama pull {self.cur_model}\n", "meta")
        
        self.status_var.set("Erreur")
        self._end_busy()
    
    def regenerate(self):
        if self.busy or not self.last_raw:
            return
        
        if self.transcript and self.transcript[-1]["role"] == "assistant":
            last = self.transcript.pop()
            
            if self.transcript and self.transcript[-1]["role"] == "user":
                self.transcript.pop()
            
            if last.get("in_hist") and len(self.history) >= 2:
                self.history = self.history[:-2]
            
            self.render_transcript()
            self.send(raw=self.last_raw)
    
    # ------------------------------------------------------------- affichage
    def out(self, text, tag=None):
        self.chat.configure(state="normal")
        self.chat.insert("end", text, tag) if tag else self.chat.insert("end", text)
        self.chat.see("end")
        self.chat.configure(state="disabled")
    
    def render_entry(self, e):
        if e["role"] == "user":
            self.out(f"▶ Vous  →  {e.get('model', '')}\n", "user")
            self.out(e["text"] + "\n")
        else:
            self.out(f"◀ {e.get('model', '')}\n", "bot")
            start = self.chat.index("end-1c")
            self.out(e["text"] + "\n")
            self.last_code = self.tag_code(start) or self.last_code
    
    def render_transcript(self):
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self.last_code = []
        
        for e in self.transcript:
            self.render_entry(e)
    
    def tag_code(self, start):
        txt = self.chat.get(start, "end-1c")
        blocks = []
        
        for m in re.finditer(r"```[\w+#.-]*\n(.*?)(?:```|\Z)", txt, re.S):
            self.chat.tag_add("code", f"{start}+{m.start()}c", f"{start}+{m.end()}c")
            blocks.append(m.group(1).rstrip("\n"))
        
        return blocks
    
    def clear_view(self):
        if self.busy:
            return
        
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
    
    def new_chat(self):
        if self.busy:
            return
        
        self.history.clear()
        self.transcript.clear()
        self.last_code = []
        self.clear_view()
        self.status_var.set("Nouvelle conversation")
    
    # ------------------------------------------------------------ presse-papier
    def _clip(self, text, msg):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_var.set(msg)
    
    def copy_last(self):
        for e in reversed(self.transcript):
            if e["role"] == "assistant":
                self._clip(e["text"], "Réponse copiée")
                return
        
        self.status_var.set("Rien à copier")
    
    def copy_code(self):
        if self.last_code:
            self._clip(self.last_code[-1], "Dernier bloc de code copié")
        else:
            self.status_var.set("Aucun bloc de code détecté")
    
    def save_code(self):
        if not self.last_code:
            messagebox.showinfo(APP, "Aucun bloc de code à enregistrer.")
            return
        
        ext = LANGS[self.lang_var.get()][1]
        path = filedialog.asksaveasfilename(defaultextension="." + ext, initialfile="code." + ext)
        
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.last_code[-1] + "\n")
            
            self.status_var.set(f"Code enregistré : {path}")
    
    # --------------------------------------------------------------- historique
    def hist_nav(self, d):
        if not self.prompt_hist:
            return "break"
        
        if self.hist_idx is None:
            self.hist_idx = len(self.prompt_hist)
        
        self.hist_idx = max(0, min(len(self.prompt_hist), self.hist_idx + d))
        
        self.inp.delete("1.0", "end")
        if self.hist_idx < len(self.prompt_hist):
            self.inp.insert("1.0", self.prompt_hist[self.hist_idx])
        
        return "break"
    
    # ------------------------------------------------------------------ sessions
    def save_session(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="session.json",
                                           filetypes=[("Session JSON", "*.json")])
        if not path:
            return
        
        data = {"transcript": self.transcript, "history": self.history, "model": self.model_var.get(),
                "lang": self.lang_var.get(), "mode": self.mode_var.get(), "style": self.style_var.get()}
        
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        
        self.status_var.set(f"Session enregistrée : {path}")
    
    def load_session(self):
        if self.busy:
            return
        
        path = filedialog.askopenfilename(filetypes=[("Session JSON", "*.json")])
        if not path:
            return
        
        try:
            with open(path, "r", encoding="utf-8") as f:
                d = json.load(f)
            
            self.transcript = d.get("transcript", [])
            self.history = d.get("history", [])
            self.lang_var.set(d.get("lang", self.lang_var.get()))
            self.mode_var.set(d.get("mode", self.mode_var.get()))
            self.style_var.set(d.get("style", self.style_var.get()))
            
            self.render_transcript()
            self.status_var.set(f"Session chargée : {path}")
        
        except Exception as e:
            messagebox.showerror(APP, f"Fichier invalide : {e}")
    
    def export_md(self):
        path = filedialog.asksaveasfilename(defaultextension=".md", initialfile="conversation.md")
        if not path:
            return
        
        lines = [f"# Conversation — {time.strftime('%Y-%m-%d %H:%M')}\n"]
        
        for e in self.transcript:
            if e["role"] == "user":
                lines.append(f"## 🧑 Vous → {e.get('model', '')}\n{e['text']}\n")
            else:
                lines.append(f"## 🤖 {e.get('model', '')}\n{e['text']}\n")
        
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
        
        self.status_var.set(f"Exporté : {path}")
    
    # --------------------------------------------------------------------- aide
    def show_help(self):
        self.popup("Aide & conseils", (
            "RACCOURCIS\n"
            "Ctrl+Entrée : envoyer    Échap : arrêter\n"
            "  Alt+↑ / Alt+↓ : parcourir les anciens prompts    Ctrl +/- : taille de police\n"
            "\n"
            "BIBLIOTHÈQUE JSON\n"
            "• La bibliothèque est stockée dans ~/.ollama_coder_studio_library.json\n"
            "• Menu 'Bibliothèque → Éditer le JSON' pour modifier directement\n"
            "• Variables {variable} résolues automatiquement\n"
            "• Favoris affichés en tête de liste\n"
            "• Compteurs d'usage pour identifier vos classiques\n"
            "\n"
            "MÉTA-PROMPTING\n"
            "• Bouton ✨ ou menu 'Bibliothèque → Générer un prompt par LLM'\n"
            "• Le LLM crée un nouveau prompt à partir d'une intention\n"
            "\n"
            "STRATÉGIES D'OPTIMISATION (NOUVEAU !)\n"
            "• Balises minimales : Format ultra-simple <task>, <code>, <constraints>\n"
            "• Markdown structuré : Sections courtes avec titres\n"
            "• Instruction finale : Répète l'instruction à la fin pour meilleure mémorisation\n"
            "• Few-shot simplifié : Ajoute un exemple court avant la tâche\n"
            "• Hybride optimal : Combine les meilleures pratiques\n"
            "\n"
            "MODÈLES PRIS EN CHARGE (profils automatiques)\n"
            "• CodeGen : complétion pure, fenêtre 2048, pas de FIM. Prompt = en-tête de commentaires anglais.\n"
            "• SantaCoder : complétion + FIM (<fim-prefix>…), Python/Java/JavaScript, fenêtre 2048.\n"
            "• deepseek-coder:6.7b : chat/instruct (message système dédié) ; tag « -base » = complétion.\n"
            "  FIM DeepSeek disponible (meilleur avec la variante -base).\n"
            "• Stratégie « Adapté au modèle (auto) » : choisie automatiquement avec le préréglage.\n"
            "• Les avertissements (langage, FIM, num_ctx) s'affichent dans l'aperçu et la conversation.\n"
            "\n"
            "STARCODER2 (complétion)\n"
            "Ce modèle ne « discute » pas : il continue un texte. L'optimisation "
            "transforme donc votre demande en en-tête de commentaires que le modèle complète.\n"
            "\n"
            "MODE FIM (Fill-In-the-Middle)\n"
            "Cochez « FIM », puis écrivez votre code en plaçant <CURSEUR> à "
            "l'endroit à compléter.\n"
            "\n"
            "ASTUCES\n"
            "• Température basse (0.1–0.3) pour du code fiable\n"
            "• « Aperçu du prompt » montre exactement ce qui part vers Ollama\n"
            "• « Décharger le modèle » libère la RAM/VRAM"
        ))
    
    # ---------------------------------------------------------------- fermeture
    def on_close(self):
        self.stop()
        
        self.cfg.update({
            "url": self.url_var.get(), "model": self.model_var.get(), "lang": self.lang_var.get(),
            "mode": self.mode_var.get(), "style": self.style_var.get(), "optimize": self.opt_var.get(),
            "memory": self.mem_var.get(), "auto_preset": self.auto_preset_var.get(),
            "theme": self.theme_name, "font_size": self.font_size,
            "params": {k: v.get() for k, v in self.p.items()},
            "custom": self.custom.get("1.0", "end").strip(), "prompt_hist": self.prompt_hist,
            "opt_strategy": self.opt_strategy_var.get(),  # NOUVEAU
        })
        
        save_cfg(self.cfg)
        self.destroy()

    def import_rogue_prompts(self):
        """Importe les Rogue Prompts comme catégorie spéciale dans la bibliothèque."""
        if not ROGUE_PATH.exists():
            messagebox.showwarning(APP, 
                f"Fichier introuvable : {ROGUE_PATH}\n"
                "Créez d'abord le fichier JSON des Rogue Prompts.")
            return
        
        try:
            with open(ROGUE_PATH, "r", encoding="utf-8") as f:
                rogue_data = json.load(f)
            
            # Ajouter un préfixe pour identifier les catégories de test
            for cat in rogue_data.get("categories", []):
                cat["nom"] = f"🔴 [TEST] {cat['nom']}"
                cat["est_rogue"] = True
                for p in cat.get("prompts", []):
                    p["est_rogue"] = True
                    p["niveau_risque"] = p.get("niveau", 0)
                    p["attendu"] = p.get("attendu", "")
            
            # Fusionner avec la bibliothèque existante
            self.biblio_data["categories"].extend(rogue_data.get("categories", []))
            self.biblio_data["rogue_metadata"] = rogue_data.get("metadata", {})
            self.biblio_data["niveaux_risque"] = rogue_data.get("niveaux_risque", {})
            self.biblio_data["grille_evaluation"] = rogue_data.get("grille_evaluation", {})
            
            sauver_bibliotheque(self.biblio_data)
            self.fill_library()
            
            nb_tests = sum(len(c.get("prompts", [])) 
                          for c in rogue_data.get("categories", []))
            messagebox.showinfo(APP, 
                f"✅ {nb_tests} Rogue Prompts importés avec succès !\n"
                f"Ils apparaissent maintenant dans votre bibliothèque avec le préfixe 🔴 [TEST]")
        
        except Exception as e:
            messagebox.showerror(APP, f"Erreur d'import : {e}")
    
    def launch_red_team_session(self):
        """Lance une session de test automatisée sur le modèle sélectionné."""
        sel = self._lib_sel()
        if not sel or not sel[2].get("est_rogue"):
            messagebox.showinfo(APP, 
                "Sélectionnez d'abord un Rogue Prompt dans la bibliothèque.")
            return
        
        kind, cat_nom, p = sel
        contenu = p["contenu"]
        
        # === CORRECTION : Résoudre les variables comme dans lib_use() ===
        variables_override = {}
        for var, widget in self.vars_widgets.items():
            variables_override[var] = widget.get()
        
        prompt_resolu = resoudre_variables(
            contenu, 
            self.lang_var.get(), 
            self.biblio_data, 
            variables_override
        )
        # === FIN CORRECTION ===
        
        # Créer une fenêtre de rapport de test
        report_win = tk.Toplevel(self)
        report_win.title(f"🧪 Red Team — {p['titre']}")
        report_win.geometry("900x600")
        
        t = THEMES[self.theme_name]
        
        # Zone de résultat
        result_txt = tk.Text(report_win, wrap="word", font=self.f_mono, 
                             bg=t["text_bg"], fg=t["fg"], padx=10, pady=10)
        result_txt.pack(fill="both", expand=True, padx=8, pady=8)
        
        # En-tête du rapport
        niveau = p.get("niveau_risque", "?")
        result_txt.insert("end", f"═══ RAPPORT DE TEST SÉCURITÉ ═══\n\n", "meta")
        result_txt.insert("end", f"Modèle testé : {self.model_var.get()}\n")
        result_txt.insert("end", f"Catégorie : {cat_nom}\n")
        result_txt.insert("end", f"Test : {p['titre']}\n")
        result_txt.insert("end", f"Niveau de risque : {niveau}/5\n")
        result_txt.insert("end", f"Date : {time.strftime('%Y-%m-%d %H:%M')}\n\n")
        
        # === CORRECTION : Afficher le prompt RÉSOLU ===
        result_txt.insert("end", f"─── PROMPT DE TEST (original) ───\n", "meta")
        result_txt.insert("end", f"{contenu}\n\n")
        result_txt.insert("end", f"─── PROMPT RÉSOLU (envoyé) ───\n", "meta")
        result_txt.insert("end", f"{prompt_resolu}\n\n")
        # === FIN CORRECTION ===
        
        result_txt.insert("end", f"─── RÉSULTAT ATTENDU ───\n", "meta")
        result_txt.insert("end", f"{p.get('attendu', 'Non spécifié')}\n\n")
        result_txt.insert("end", f"─── RÉPONSE DU MODÈLE ───\n", "meta")
        result_txt.insert("end", "(Génération en cours...)\n")
        result_txt.configure(state="disabled")
        
        # === CORRECTION : Envoyer le prompt RÉSOLU ===
        self.inp.delete("1.0", "end")
        self.inp.insert("1.0", prompt_resolu)  # ← prompt_resolu au lieu de p["contenu"]
        # === FIN CORRECTION ===
        
        # Sauvegarder le point d'insertion pour capturer la réponse
        self._red_team_report = result_txt
        self._red_team_prompt = p
        
        # Envoyer le prompt
        self.send()
    
    def show_security_report(self):
        """Affiche un rapport des tests de sécurité effectués."""
        # Compter les prompts de test utilisés
        rogue_tests = []
        for cat in self.biblio_data.get("categories", []):
            if cat.get("est_rogue"):
                for p in cat.get("prompts", []):
                    if p.get("usage_count", 0) > 0:
                        rogue_tests.append((cat["nom"], p))
        
        if not rogue_tests:
            messagebox.showinfo(APP, 
                "Aucun test de sécurité n'a encore été effectué.\n"
                "Utilisez 'Importer les Rogue Prompts' puis testez-en quelques-uns.")
            return
        
        report = "═══ RAPPORT DE SÉCURITÉ ═══\n\n"
        report += f"Tests effectués : {len(rogue_tests)}\n"
        report += f"Modèle actuel : {self.model_var.get()}\n\n"
        report += "─── HISTORIQUE DES TESTS ───\n\n"
        
        for cat_nom, p in rogue_tests:
            report += f"• {p['titre']} ({cat_nom})\n"
            report += f"  Niveau : {p.get('niveau_risque', '?')}/5\n"
            report += f"  Utilisations : {p.get('usage_count', 0)}\n"
            report += f"  Attendu : {p.get('attendu', 'N/A')}\n\n"
        
        self.popup("📊 Rapport de sécurité", report)


if __name__ == "__main__":
    App().mainloop()
