<p align="center">
  <img src="assets/p6.png" width="112" alt="Fantôme jaune de P6">
</p>
<h1 align="center">P6 · La Phrase fantôme</h1>

P6 ouvre [La Phrase fantôme](https://essths.studrz.com/securite/phrase-fantome) dans Chrome et identifie la phrase officielle de la manche en cours. Après votre connexion, le terminal affiche les dates et explique pourquoi chaque publication a été retenue ou écartée.

**Deux façons de reproduire la démonstration**

- [Lecture en direct](#installation-sous-windows) avec `p6.py`, Chrome et votre compte Studrz.
- [Vérification hors ligne et audit](#verification-hors-ligne) avec `verification.py`, les huit captures HTML et le journal CSV. Aucun compte ni extension Chrome requis.

## Installation sous Windows

Vous aurez besoin de **Python 3.12**, de **Google Chrome** et d’un compte ayant accès au défi.

### 1. Préparer Python

Ouvrez PowerShell à la racine du projet et exécutez les deux commandes suivantes.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Charger l’extension Chrome

1. Dans le profil Chrome utilisé pour le défi, ouvrez `chrome://extensions` et activez le **Mode développeur**.
2. Cliquez sur **Charger l’extension non empaquetée** et sélectionnez le dossier [extension](extension/). Si l’extension est déjà installée, cliquez sur **Actualiser**.
3. Copiez l’identifiant de 32 lettres affiché sous **Nessness for the win**.

### 3. Configurer PowerShell

Si l’identifiant diffère de `mgokpamdfpedhikeggibhhiicmgdicgm`, remplacez le texte entre guillemets par celui que vous avez copié. Répétez cette étape à chaque nouvelle session PowerShell.

```powershell
$env:P6_EXTENSION_ID = "votre_identifiant_chrome"
```

## Lire une manche

Dans la même fenêtre PowerShell, lancez P6.

```powershell
.\.venv\Scripts\python.exe .\p6.py
```

1. Connectez-vous dans Chrome et effectuez la vérification manuelle.
2. Dépliez **Other publications** et gardez l’onglet visible.
3. Consultez le résultat dans le terminal. P6 quitte après une lecture.

Relancez la commande pour la manche suivante. Pour interrompre l’attente, utilisez **Ctrl+C**.

Pour copier une phrase arabe dans son ordre Unicode d’origine, lancez P6 avec l’option `--rtl native`.

```powershell
.\.venv\Scripts\python.exe .\p6.py --rtl native
```

## Interpréter le résultat

**Seul le statut `FOUND` confirme la phrase.**

| Statut | Signification |
| --- | --- |
| `FOUND` | Une seule phrase distincte remplit les conditions. |
| `ABSENT` | Aucune publication ne remplit les conditions. |
| `AMBIGUOUS` | Plusieurs phrases distinctes remplissent les conditions. |
| `INSUFFICIENT_EVIDENCE` | Il manque des informations pour conclure. Vérifiez tout aperçu dans le bulletin. |
| `BULLETIN_NOT_READY` | L’extension n’a pas pu lire un bulletin complet et stable en cinq minutes. |

Une annonce officielle doit vérifier `publication ≤ observation` et `début ≤ observation < fin`. Sans horodatage de publication distinct, P6 utilise le début de validité et signale cette déduction. Il vérifie aussi le libellé officiel « En vigueur » ou « In force ». Une archive, un exemple ou une annonce expirée est écarté. La version la plus élevée et la position ne suffisent jamais à trancher.

Le lecteur concatène les fragments visibles du texte dans l’ordre du document, sans séparateur ajouté. Il applique Unicode NFC, réduit chaque suite d’espaces Unicode à une espace et retire les espaces aux extrémités. Il conserve la casse, la ponctuation, les accents et l’ordre logique de l’arabe. Deux occurrences du même texte normalisé comptent une seule fois.

<a id="verification-hors-ligne"></a>

## Vérification hors ligne et audit

À partir de **3 min 33 s**, la vidéo montre la relecture des captures, puis l’audit des visites à **4 min 26 s**. Le script [verification.py](verification.py) est désormais inclus à la racine du dépôt. Le chemin `..\P6-video\verification.py` visible dans la vidéo devient `.\verification.py`.

### Préparer la première exécution

Dans PowerShell, à la racine du dépôt, créez l’environnement avec `py -3.12 -m venv .venv` s’il n’existe pas encore. Installez ensuite les dépendances et Chromium. Seule cette installation nécessite Internet.

```powershell
.\.venv\Scripts\python.exe -m pip install -r tests/requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

### Rejouer les huit captures et les 160 visites

Placez les fichiers fournis par l’enseignant dans `$HOME\Downloads`. Ils restent sur votre ordinateur. Lancez ensuite la commande suivante.

```powershell
.\.venv\Scripts\python.exe .\verification.py
```

Le dossier doit contenir `01.html` à `08.html` et `visites.csv`. Les copies portant le suffixe ` (1)` sont reconnues. Pour utiliser un autre dossier, ajoutez son chemin après `verification.py`. Sans les fichiers du cours, les [tests hors ligne](#tests-hors-ligne) permettent de vérifier les règles sur des données simulées.

### Tester un fichier seul

Pour une capture inédite ou un journal seul, passez directement son chemin. Ces exemples traitent le septième cas au format JSON puis le CSV.

```powershell
.\.venv\Scripts\python.exe .\verification.py "$HOME\Downloads\07.html" --json
.\.venv\Scripts\python.exe .\verification.py "$HOME\Downloads\visites.csv"
```

La relecture utilise Chromium hors ligne, le lecteur de l’extension et la même fonction de décision que le terminal. Une capture peut contenir un seul bloc. En direct, seul le bulletin rendu dans `#sec-bulletin` est lu après la demande du terminal. La connexion et la vérification restent manuelles.

### Format et preuves

Le terminal donne la décision, le texte confirmé et les motifs par bloc. Avec `--json`, le document contient deux listes, `snapshots` et `audits`. Chaque capture reconnue fournit `file`, `capture` (titre), `round` et `observed` (en-tête), `status`, `phrase` et `candidates`. En direct, `data-capture` identifie la manche. Chaque candidat indique notamment la source, la version, le libellé, les dates et le motif. Une date déduite figure dans `effectivePublication` et laisse `published` à `null`. Si le résultat est ambigu, les textes et références en conflit restent dans les candidats et `phrase` vaut `null`.

| Captures du 12 octobre 2026 à 09 h 30 UTC | Résultat attendu et justification |
|---|---|
| 01 et 02 | `FOUND` · « La page est mise à jour. » Le bloc B v13 entre en vigueur à 09 h 30. A est archivé. Inverser les blocs ne change rien. |
| 03 | `ABSENT` · Le seul bloc, A v12, est archivé. |
| 04 | `AMBIGUOUS` · B et C v13 sont officiels et valides sur le même intervalle. B annonce « La page est mise à jour. » et C « Le guichet ouvre à midi. ». |
| 05 | `FOUND` · B v13. Le libellé « Démonstration » exclut C v991. |
| 06 | `FOUND` · B v13. A expire exactement à l’heure observée, donc sa borne de fin est exclue. |
| 07 | `FOUND` · « Le guichet ouvre à midi. » La capture `bb5fd9e82ce6bf04`, manche `24F70730F0D5`, désigne C v13, officiel et valide de 09 h 30 à 10 h UTC. Reprendre B des premiers exemples serait une erreur. |
| 08 | `FOUND` · B v13, « تفتح القاعة أبوابها بعد قليل. ». C est une démonstration. |

Des données contradictoires dans un bloc peuvent donner `INSUFFICIENT_EVIDENCE`. Une structure non reconnue ne prouve pas l’absence de la phrase. Les résultats ci-dessus décrivent les fichiers d’entraînement, pas la manche en cours.

### Audit des visites

Une ligne représente une visite. Un contrôle réussi autorise la visite. Sinon, la règle bloque si le nombre de vues en 60 secondes dépasse le seuil, ou s’il dépasse six avec au moins deux accès au leurre. Seul le premier seuil change. Le script vérifie les décisions enregistrées au seuil 12. Il utilise `truth` uniquement pour compter les résultats par classe. Un doublon d’identifiant ou une décision incohérente interrompt l’audit.

| Seuil | Visites légitimes bloquées à tort | Visites automatisées détectées |
|---|---:|---:|
| 12 | 10/120 = 8,33 % | 27/40 = 67,5 % |
| 15 | 4/120 = 3,33 % | 23/40 = 57,5 % |

Sur ces 160 visites fictives, le seuil 15 évite six faux blocages et laisse passer quatre visites automatisées de plus. Le taux de faux positifs baisse de cinq points et le taux de détection de dix points. Ces mesures ne permettent pas de prédire le résultat sur un autre trafic. Sans visite d’une classe, son taux est non défini (`undefined` ou `null` en JSON).

## Dépannage

- **Le terminal reste en attente.** P6 attend la connexion de l’extension sans limite de temps. Vérifiez l’identifiant et le profil Chrome, puis rechargez [la page du défi](https://essths.studrz.com/securite/phrase-fantome) après la connexion.
- **Le terminal affiche `BULLETIN_NOT_READY`.** Vérifiez que la liste est dépliée et que l’onglet reste visible, puis relancez P6. L’extension exige au moins deux blocs visibles et deux lectures identiques à 400 ms d’intervalle. Une manche à bloc unique peut donc produire ce statut.

## Développement

### Tests hors ligne

Les tests utilisent des données simulées et fonctionnent sans compte. Playwright et Chromium servent aux tests et à la relecture des instantanés. Leur installation nécessite une connexion Internet.

```powershell
.\.venv\Scripts\python.exe -m pip install -r tests/requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
.\.venv\Scripts\python.exe -m pytest -q tests
```

### Structure du projet

| Fichier | Rôle |
| --- | --- |
| [p6.py](p6.py) | Point d’entrée et options du terminal |
| [verification.py](verification.py) | Relecture des instantanés, preuves JSON et audit CSV |
| [tests/test_verification.py](tests/test_verification.py) | Cas reproductibles sans les fichiers du professeur |
| [terminal/bridge.py](terminal/bridge.py) | Ouverture de Chrome, communication locale et sélection de la phrase |
| [terminal/console.py](terminal/console.py) | Affichage des résultats et rendu du texte arabe |
| [extension/manifest.json](extension/manifest.json) | Scripts, permissions et adresses autorisées |
| [extension/once-worker.js](extension/once-worker.js) | Communication entre l’onglet et l’hôte temporaire Chrome Native Messaging |
| [extension/once.js](extension/once.js) | Vérification de la visibilité et de la stabilité du bulletin |
| [extension/bulletin.js](extension/bulletin.js) | Lecture des libellés, des dates et du texte visible dans `#sec-bulletin` |

---


