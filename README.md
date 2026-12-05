# 🌊 Cycle de Rankine OTEC à l'ammoniac : simulation DWSIM vs Python

Simulation d'un **cycle de Rankine à l'ammoniac (NH₃)** qui produit de l'électricité à partir de la différence de température entre l'**eau chaude de surface** et l'**eau froide des profondeurs** (principe OTEC, *Ocean Thermal Energy Conversion*).

Le projet comporte :

- une simulation du procédé dans **DWSIM** (package Peng-Robinson) ;
- un **modèle Python** (bibliothèque `thermo`) qui reproduit le même cycle ;
- une **application web** (FastAPI + React) pour simuler, visualiser et **comparer** les résultats Python et DWSIM ;
- un **fichier Excel** de comparaison des résultats.

> Projet réalisé dans le cadre du *DWSIM Flowsheeting Project* (FOSSEE), Département de Génie Chimique, Marwadi University, Rajkot, Gujarat.

---

## Sommaire

1. [Principe du procédé](#1-principe-du-procédé)
2. [Structure du dépôt](#2-structure-du-dépôt)
3. [Projet DWSIM](#3-projet-dwsim)
4. [Résultats de référence (DWSIM)](#4-résultats-de-référence-dwsim)
5. [Application web Python + React](#5-application-web-python--react)
6. [Modèle thermodynamique](#6-modèle-thermodynamique)
7. [Fichier Excel de comparaison](#7-fichier-excel-de-comparaison)
8. [Remarques et limites](#8-remarques-et-limites)
9. [Auteurs](#9-auteurs)
10. [Références](#10-références)

---

## 1. Principe du procédé

L'ammoniac circule dans une **boucle fermée** :

```
1 ──► Turbine X-1 ──► 2 ──► Condenseur HX-3 ──► 3 ──► Pompe PUMP-1 ──► 4 ──► Évaporateur HX-2 ──► 1A ──► Recycle R-1 ──► 1
                 │                    ▲                          │                      ▲
              travail E1        eau profonde (5 °C)          travail E4          eau de surface (25 °C)
```

| Équipement | Rôle |
|---|---|
| **X-1** (turbine) | Détend la vapeur de NH₃ de 8,43 à 6,05 atm et produit du travail (E1) |
| **HX-3** (condenseur) | Condense le NH₃ grâce à l'eau profonde froide |
| **PUMP-1** (pompe) | Remonte la pression du NH₃ liquide à 8,43 atm (E4) |
| **HX-2** (évaporateur) | Évapore le NH₃ grâce à l'eau chaude de surface |
| **R-1** (recycle) | Referme la boucle (1A → 1) |

---

## 2. Structure du dépôt

```
.
├── README.md
├── requirements.txt          # dépendances Python
├── server.py                 # API FastAPI + service du frontend
├── otec_model.py             # modèle thermodynamique (thermo, Peng-Robinson)
├── app.py                    # (optionnel) ancienne version Streamlit
├── static/                   # frontend React (sans build)
│   ├── index.html
│   ├── styles.css
│   └── app.jsx
├── dwsim/
│   └── OTEC_Rankine_NH3.dwxmz        # projet DWSIM
├── data/
│   └── Resultats_DWSIM_vs_Python.xlsx  # comparaison Excel
└── docs/
    ├── Abstract_2.pdf                # document de référence du projet
    └── flowsheet.png                 # capture du flowsheet DWSIM
```

> Adaptez les noms de fichiers ci-dessus à ceux de votre dépôt.

---

## 3. Projet DWSIM

📁 Fichier : [`dwsim/OTEC_Rankine_NH3.dwxmz`](dwsim/OTEC_Rankine_NH3.dwxmz)

![Flowsheet DWSIM](docs/flowsheet.png)

### Ouvrir le projet

1. Installez [DWSIM](https://dwsim.org) (gratuit, open source).
2. Téléchargez le fichier `.dwxmz` (bouton **Download raw file** sur GitHub).
3. Dans DWSIM : **File → Open** et sélectionnez le fichier.
4. Lancez le calcul avec **Solve Flowsheet** (F5).

### Paramètres de la simulation

| Élément | Valeur |
|---|---|
| Composés | Ammoniac, eau |
| Package thermodynamique | Peng-Robinson |
| Débit NH₃ | 1000 g/s |
| NH₃ en sortie évaporateur (Stream 1) | 20 °C, vapeur saturée, ≈ 8,434 atm |
| NH₃ en sortie condenseur (Stream 3) | ≈ 10 °C, liquide saturé, ≈ 6,051 atm |
| Turbine X-1 | Pression de sortie 6,05127 atm, rendement 100 % |
| Pompe PUMP-1 | Pression de sortie 8,43441 atm, rendement ≈ 75 % |
| Eau de surface | 25 °C, 1 atm, 180 771 g/s |
| Eau profonde | 5 °C, 1 atm, 35 356,4 g/s |
| Recycle R-1 | Stream 1A → Stream 1 |

---

## 4. Résultats de référence 

### Courants d'ammoniac

| Propriété | Unité | Stream 4 | Stream 3 | Stream 2 | Stream 1A | Stream 1 |
|---|---|---|---|---|---|---|
| Température | °C | 10,077 | 9,99996 | 9,99996 | 20 | 20 |
| Pression | atm | 8,43441 | 6,05127 | 6,05127 | 8,43441 | 8,43441 |
| Débit massique | g/s | 1000 | 1000 | 1000 | 1000 | 1000 |
| Fraction vapeur | - | 0,0000 | 0,0000 | 0,9847 | 1,0000 | 1,0000 |

### Courants d'eau

| Propriété | Unité | Surface (sortie) | Surface (entrée) | Profonde (sortie) | Profonde (entrée) |
|---|---|---|---|---|---|
| Température | °C | 23,4342 | 25 | 7,04328 | 5 |
| Pression | atm | 1 | 1 | 1 | 1 |
| Débit massique | g/s | 180 771 | 180 771 | 35 356,4 | 35 356,4 |
| Fraction vapeur | - | 0,0000 | 0,0000 | 0,1901 | 0,1724 |

### Puissances

| Flux d'énergie | Valeur |
|---|---|
| E1 (turbine) | 27 695,64 kcal/h (≈ 32,2 kW) |
| E4 (pompe) | 444,33 kcal/h (≈ 0,52 kW) |

---

## 5. Application web Python + React

L'application recalcule le cycle en direct et le compare aux résultats DWSIM.

### Architecture

```
Navigateur (React + Chart.js)  ⇄  API FastAPI (server.py)  ⇄  otec_model.py (thermo)
```

### Fonctionnalités

- **Paramètres** : débit, températures, rendements turbine et pompe, mode *Dimensionnement* ou *Vérification*.
- **Vue d'ensemble** : schéma du procédé avec valeurs en direct, approches de température.
- **Résultats** : tableaux des courants NH₃ et eau, puissances.
- **Comparaison DWSIM** : écarts Python − DWSIM (absolus et %), statut par ligne, **export CSV**.
- **Diagrammes** : T–s, P–h, profils de température des échangeurs.
- **Sensibilité** : travail net et rendement en fonction des paramètres.
- **Avertissements** : débit d'eau insuffisant, pincement violé.

### Installation

Prérequis : **Python 3.10 ou plus**.

```bash
git clone https://github.com/VOTRE_COMPTE/NOM_DU_DEPOT.git
cd NOM_DU_DEPOT

# (recommandé) environnement virtuel
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Linux / macOS

pip install -r requirements.txt
```

### Lancement

```bash
uvicorn server:app --reload
```

Ouvrez ensuite **http://127.0.0.1:8000** dans le navigateur.

> Une connexion Internet est nécessaire côté navigateur : React, Chart.js, Babel et la police Inter sont chargés par CDN. Aucun `npm` ni build n'est requis.

### API

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/api/simulate` | Résout le cycle et renvoie courants, puissances, comparaison DWSIM et données des diagrammes |
| `POST` | `/api/sensitivity` | Balayage d'un paramètre (`T_evap`, `T_cond`, `eta_t`, `eta_p`) |
| `GET` | `/docs` | Documentation interactive Swagger |

### Bibliothèques

| Bibliothèque | Usage |
|---|---|
| `thermo` | Équation d'état Peng-Robinson, flashs (T-VF, P-VF, P-S, P-H) |
| `numpy`, `scipy` | Calcul numérique |
| `fastapi`, `uvicorn` | API web |
| `pandas`, `matplotlib` | Version Streamlit optionnelle (`app.py`) |
| React, Chart.js | Interface et graphiques (CDN) |

---

## 6. Modèle thermodynamique

- **Équation d'état** : Peng-Robinson pour l'ammoniac (corps pur).
- **Stream 1** : vapeur saturée à T = 20 °C, ce qui donne P₁.
- **Stream 3** : liquide saturé à T = 10 °C, ce qui donne P₂.
- **Turbine** : détente de P₁ à P₂ ; `h₂ = h₁ − η_t · (h₁ − h₂s)` avec `h₂s` à entropie constante.
- **Pompe** : compression de P₂ à P₁ ; `h₄ = h₃ + (h₄s − h₃) / η_p`.
- **Évaporateur et condenseur** : bilans d'énergie sur l'eau (liquide, Cp issu de `thermo`).
- **Rendement thermique** : `η = (W_turbine − W_pompe) / Q_évaporateur`.

Deux modes de calcul pour les échangeurs :

| Mode | Données | Résultat |
|---|---|---|
| **Dimensionnement** | Températures de sortie d'eau | Débits d'eau |
| **Vérification** | Débits d'eau | Températures de sortie, avec détection d'un débit insuffisant |

---

## 7. Fichier Excel de comparaison

📊 Fichier : [`data/Resultats_DWSIM_vs_Python.xlsx`](data/Resultats_DWSIM_vs_Python.xlsx)

Il rassemble, pour chaque grandeur (T, P, fraction de vapeur, débits, travaux E1 et E4), la valeur DWSIM, la valeur Python, l'écart absolu et l'écart relatif.

Pour le régénérer : onglet **Comparaison DWSIM** de l'application → **Exporter CSV** → ouvrir dans Excel et enregistrer en `.xlsx`.

---

## 8. Remarques et limites

- **Eau profonde et fraction de vapeur** : dans le tableau DWSIM, l'eau profonde entre avec une fraction de vapeur de 0,17 alors qu'elle devrait être liquide à 5 °C et 1 atm. C'est un artefact de Peng-Robinson appliqué à l'eau. Cette « vaporisation » fictive absorbe de l'énergie et explique le faible débit (35 356 g/s). Avec de l'eau liquide, il faut un débit nettement plus grand (de l'ordre de 140 000 g/s) pour condenser tout le NH₃. Le modèle Python en mode *Dimensionnement* donne donc un débit d'eau profonde différent de celui du document.
- **Enthalpies et entropies** : les états de référence diffèrent entre `thermo` et DWSIM. Seules les **différences** (travaux, chaleurs) sont comparables.
- **Eau** : le modèle Python traite l'eau comme un liquide incompressible. Pour des courants d'eau plus propres dans DWSIM, utilisez le package *Steam Tables (IAPWS-IF97)*.
- **Rendement** : le rendement thermique d'un cycle OTEC est faible (quelques %), à cause du petit écart de température.

---

## 9. Auteurs

- **Bellisima D. Chatumba**
- **Emmanuel Mtatiro**

Département de Génie Chimique, Marwadi University, Rajkot, Gujarat, Inde.

---

## 10. Références

- Borgnakke, C., Sonntag, R. E. (1998). *Fundamentals of Thermodynamics* (7ᵉ éd.). John Wiley & Sons.
- [DWSIM, simulateur de procédés open source](https://dwsim.org)
- [FOSSEE, DWSIM Flowsheeting Project](https://dwsim.fossee.in)
- Bibliothèque [`thermo`](https://github.com/CalebBell/thermo) (Caleb Bell)
- [FastAPI](https://fastapi.tiangolo.com), [React](https://react.dev), [Chart.js](https://www.chartjs.org)

---

## Licence

À préciser (par exemple MIT). Ajoutez un fichier `LICENSE` à la racine du dépôt.