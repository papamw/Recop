# Recop

**Recop** transforme en texte, en temps réel, les paroles captées par le micro.

- 🖥️ **Application de bureau** (Windows, macOS, Linux) avec interface graphique Qt.
- ⚡ **Temps réel** : le texte s'affiche pendant que vous parlez (en gris italique), puis la phrase se fige une fois terminée.
- 🔒 **Hors ligne** : la reconnaissance vocale (Vosk) tourne sur la machine, aucun son n'est envoyé sur Internet.
- 💾 **Sauvegarde locale** dans un fichier texte formaté : `.txt` (en-tête + phrases horodatées), `.md` (Markdown) ou `.srt` (sous-titres).
- 🧩 **Brique réutilisable** : le moteur s'utilise sans interface, et le widget Qt s'intègre dans une autre application.

![Recop](docs/screenshot.png)

## Installation

Prérequis : Python 3.10 ou plus récent.

```bash
git clone https://github.com/papamw/Recop.git
cd Recop
pip install ".[gui]"
```

Sous Linux, installez aussi PortAudio : `sudo apt install libportaudio2`.

Pour obtenir un exécutable autonome (sans Python), voir [Créer un exécutable](#créer-un-exécutable).

## Utilisation

```bash
recop            # application de bureau
python -m recop  # équivalent
recop-cli --lang fr -o notes.txt   # mode console
```

1. Choisissez la langue et le micro, puis cliquez sur **Démarrer l'écoute** (raccourci `Ctrl+R`).
2. Parlez : le texte apparaît au fur et à mesure.
3. **Fichier → Enregistrer sous…** (`Ctrl+S`) : choisissez `.txt`, `.md` ou `.srt`.

Au premier lancement, le modèle de la langue (≈ 40 Mo) est téléchargé automatiquement dans `~/.cache/vosk`. Ensuite, tout fonctionne hors ligne.

### Ponctuation dictée

Vosk ne ponctue pas seul. Recop ajoute la majuscule et le point final de chaque phrase, et comprend les commandes dictées suivantes (désactivables dans **Affichage**) :

| Dites | Résultat |
| --- | --- |
| « virgule » | `,` |
| « point », « point final » | `.` |
| « point d'interrogation » / « point d'exclamation » | `?` / `!` |
| « deux points », « point virgule » | `:` / `;` |
| « points de suspension » | `…` |
| « à la ligne », « nouveau paragraphe » | retour à la ligne |

### Exemple de fichier `.txt`

```
Transcription Recop
===================
Date     : 05/12/2026 14:30
Durée    : 00:00:14
Langue   : fr
Phrases  : 3

------------------------------------------------------------

[00:00:00] Bonjour à tous, bienvenue à la réunion.
[00:00:05] Aujourd'hui nous parlons de la date de livraison du projet.
[00:00:12] Est-ce que tout le monde est prêt ?
```

### Meilleure précision

Le modèle téléchargé automatiquement est le petit modèle, rapide mais approximatif. Pour une meilleure qualité, téléchargez un grand modèle sur [alphacephei.com/vosk/models](https://alphacephei.com/vosk/models) (par exemple `vosk-model-fr-0.22`), décompressez-le, puis choisissez-le dans **Modèle → Choisir un dossier de modèle Vosk…**. Vous pouvez aussi utiliser la variable d'environnement `RECOP_MODEL_PATH`.

## Intégrer Recop dans une autre application

### Sans interface (n'importe quelle application Python)

```python
from recop import Transcriber

t = Transcriber(
    language="fr",
    on_partial=lambda texte: print("…", texte),     # phrase en cours
    on_segment=lambda seg: print(seg.text),        # phrase terminée
)
t.start()
...
t.stop()
t.transcript.save("notes.txt")
```

Les callbacks sont appelés depuis un thread de travail. Autres options :

- `device=` : choisir le micro (voir `recop.list_input_devices()`) ;
- `model_path=` : chemin d'un modèle Vosk ;
- `source=` : remplacer le micro par votre propre `AudioSource`. Vous pouvez aussi appeler `t.feed(pcm)` pour envoyer vous-même de l'audio PCM 16 bits mono à 16 kHz ;
- `backend=` : brancher un autre moteur de reconnaissance (Whisper, service cloud…) en implémentant `SpeechBackend`.

### Dans une application Qt

```python
from recop.gui import TranscriptionWidget

widget = TranscriptionWidget(language="fr")
widget.segmentAdded.connect(lambda seg: print(seg.text))
layout.addWidget(widget)
...
widget.save("notes.txt")
widget.shutdown()   # avant de quitter
```

Voir [`examples/`](examples/).

## Architecture

```
src/recop/
├── engine.py        Transcriber : orchestre audio → moteur → phrases (thread de travail)
├── audio.py         Sources audio (micro via sounddevice/PortAudio)
├── backends/        Moteurs de reconnaissance (Vosk ; interface SpeechBackend)
├── text_format.py   Majuscules, ponctuation dictée
├── transcript.py    Phrases horodatées + export .txt / .md / .srt
├── cli.py           Mode console
└── gui/             Interface Qt : widget réutilisable + fenêtre principale
```

## Développement

```bash
pip install -e ".[dev]"
pytest
```

Les tests n'ont besoin ni de micro ni de modèle : ils utilisent un faux moteur et une fausse source audio.

## Créer un exécutable

```bash
pip install ".[gui]" pyinstaller
pyinstaller --noconfirm --windowed --name Recop --collect-all vosk --collect-all sounddevice src/recop/__main__.py
```

L'application se trouve ensuite dans `dist/Recop/`. Le workflow GitHub Actions **Exécutables** construit les versions Windows, macOS et Linux. Il se lance depuis l'onglet *Actions* ou en poussant un tag `v*`.
