"""Synthetische bronexport: nepstudenten met een samenhangend studieverloop.

Elke student volgt een echt verloop: inschrijving bij een opleiding (crebo uit de
crebo-koppeltabel), elk jaar doorstromen, uitvallen of een diploma halen, en na een
diploma soms verder op een hoger niveau. Instroom, doorstroom en uitstroom volgen
daardoor uit de inschrijvingen, net als bij echte data.

Draaien: ``uv run python -m markov_chain.synthetisch``
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from markov_chain.data_preparation import lees_crebotabel

DEMO_PAD = Path(__file__).resolve().parents[2] / "data" / "01-raw" / "demo" / "synthetisch.csv"

EERSTE_JAAR = 2015
LAATSTE_JAAR = 2024
# Simulatie begint eerder, zodat het eerste exportjaar ook ouderejaars bevat.
INLOOPJAREN = 6

COLLEGES = {
    "College Zorg en Welzijn": ("Cluster Zorg", ["Zorg, welzijn en sport"]),
    "College Economie": (
        "Cluster Economie",
        ["Handel", "Zakelijke dienstverlening en veiligheid"],
    ),
    "College ICT en Creatief": ("Cluster Creatief", ["Creatieve industrie en ICT"]),
    "College Gastvrijheid": ("Cluster Dienstverlening", ["Voedsel, groen en gastvrijheid"]),
    "College Techniek": ("Cluster Techniek", ["Techniek en gebouwde omgeving"]),
    "College Entree": ("Cluster Entree", ["Entree"]),
}
OPLEIDINGEN_PER_NIVEAU = 3

# Gemiddelde instroom per jaar per opleiding, per niveau.
INSTROOM = {1: 45, 2: 18, 3: 15, 4: 32}
INSTROOM_TREND = {1: 0.0, 2: -0.02, 3: 0.0, 4: 0.02}
NOMINALE_DUUR = {1: 1, 2: 2, 3: 3, 4: 3}
UITVAL_JAAR_1 = {1: 0.25, 2: 0.18, 3: 0.12, 4: 0.10}
UITVAL_LATER = {1: 0.15, 2: 0.10, 3: 0.07, 4: 0.05}
# Kans op een diploma in een jaar vanaf de nominale duur; anders een jaar vertraging.
DIPLOMA = 0.80
OPSTROOM = {1: 0.55, 2: 0.40, 3: 0.20, 4: 0.0}
WISSEL = 0.03
TERUGKEER = 0.05
# Uitval kort na de start valt voor 1 oktober: die inschrijving telt nergens mee.
VROEGE_UITVAL = 0.03
# Coronajaren: minder uitval in 2020, meer in 2021.
CORONA = {2020: 0.8, 2021: 1.2}
# Datums als dag-maand-jaar, zoals in een Nederlandse export.
DATUMNOTATIE = "%d-%m-%Y"

# Vaste kolomkeuze: een andere keuze verandert welke crebo's uniek zijn en dus de demodata.
TABELKOLOMMEN = [
    "crebo",
    "hoofdgroep",
    "subgroep",
    "niveau_beroep",
    "techniek_indicatie",
    "sectorkamer",
]


@dataclass
class Inschrijving:
    """Eén inschrijving van een student bij een opleiding."""

    student: int
    volgnummer: int
    crebo: int
    niveau: int
    college: str
    leerweg: str
    start: int
    jaar_in_opleiding: int = 1


def _opleidingen(crebo: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Kies per college en niveau een paar echte crebo's uit de koppeltabel."""
    tabel = crebo[TABELKOLOMMEN].drop_duplicates()
    tabel = tabel[~tabel.crebo.duplicated(keep=False)]
    tabel = tabel.assign(niveau=pd.to_numeric(tabel.niveau_beroep, errors="coerce"))
    tabel = tabel[tabel.niveau.isin([1, 2, 3, 4])].astype({"niveau": int})
    rijen = []
    for college, (cluster, sectorkamers) in COLLEGES.items():
        kandidaten = tabel[tabel.sectorkamer.isin(sectorkamers)]
        for niveau, groep in kandidaten.groupby("niveau"):
            keuze = groep.sample(min(OPLEIDINGEN_PER_NIVEAU, len(groep)), random_state=rng)
            for c in keuze.crebo:
                rijen.append(
                    {"crebo": int(c), "niveau": niveau, "college": college, "cluster": cluster}
                )
    return pd.DataFrame(rijen)


def _uitvaldatum(jaar: int, rng: np.random.Generator) -> date:
    """Vertrek tijdens studiejaar ``jaar``, na de peildatum van 1 oktober."""
    maand = int(rng.integers(10, 19))
    return date(jaar + (maand > 12), (maand - 1) % 12 + 1, int(rng.integers(1, 28)))


def genereer(seed: int = 42) -> pd.DataFrame:
    """Maak een synthetische bronexport, één regel per inschrijving per studiejaar."""
    rng = np.random.default_rng(seed)
    opleidingen = _opleidingen(lees_crebotabel(), rng)
    per_niveau = {n: g for n, g in opleidingen.groupby("niveau")}
    info = opleidingen.set_index("crebo").to_dict("index")
    geslacht: dict[int, str] = {}
    volgnummers: dict[int, int] = {}
    regels: list[dict] = []
    actief: list[Inschrijving] = []
    terugkeerders: defaultdict[int, list[int]] = defaultdict(list)
    volgende_id = 100001

    def nieuwe_inschrijving(student: int, crebo: int, jaar: int) -> Inschrijving:
        volgnummers[student] = volgnummers.get(student, 0) + 1
        o = info[crebo]
        return Inschrijving(
            student,
            volgnummers[student],
            int(crebo),
            int(o["niveau"]),
            o["college"],
            "BBL" if rng.random() < 0.2 else "BOL",
            jaar,
        )

    def regel(i: Inschrijving, jaar: int, einde: date | None, geslaagd: int) -> dict:
        return {
            "Studiejaar": f"{jaar}-{jaar + 1}",
            "Deelnemernummer": i.student,
            "Volgnummer": i.volgnummer,
            "begindatum": date(i.start, 8, 1).strftime(DATUMNOTATIE),
            "einddatum": einde.strftime(DATUMNOTATIE) if einde else "",
            "crebo": i.crebo,
            "niveau": f"Niveau{i.niveau}",
            "College": i.college,
            "Cluster": info[i.crebo]["cluster"],
            "Leerweg": i.leerweg,
            "Deelnemer_geslacht": geslacht[i.student],
            "geslaagd": geslaagd,
            "okt_uniek_verbintenis": 1,
        }

    for jaar in range(EERSTE_JAAR - INLOOPJAREN, LAATSTE_JAAR + 1):
        nieuw = []
        for student in terugkeerders.pop(jaar, []):
            nieuw.append(nieuwe_inschrijving(student, rng.choice(opleidingen.crebo), jaar))
        for niveau, groep in per_niveau.items():
            trend = 1 + INSTROOM_TREND[niveau] * (jaar - EERSTE_JAAR)
            for crebo in groep.crebo:
                for _ in range(rng.poisson(INSTROOM[niveau] * trend)):
                    geslacht[volgende_id] = "V" if rng.random() < 0.5 else "M"
                    nieuw.append(nieuwe_inschrijving(volgende_id, crebo, jaar))
                    volgende_id += 1
        for i in nieuw:
            if rng.random() < VROEGE_UITVAL:
                einde = date(jaar, 9, int(rng.integers(1, 30)))
                if jaar >= EERSTE_JAAR:
                    regels.append(regel(i, jaar, einde, 0))
            else:
                actief.append(i)

        volgend: list[Inschrijving] = []
        for i in actief:
            n = i.niveau
            uitval = (UITVAL_JAAR_1 if i.jaar_in_opleiding == 1 else UITVAL_LATER)[n]
            uitval *= CORONA.get(jaar, 1.0)
            kans = rng.random()
            einde, geslaagd, vervolg = None, 0, None
            if kans < uitval:
                einde = _uitvaldatum(jaar, rng)
                if rng.random() < TERUGKEER:
                    terugkeerders[jaar + 2].append(i.student)
            elif kans < uitval + WISSEL:
                einde = date(jaar + 1, 7, 31)
                crebos = per_niveau[n].crebo
                vervolg = rng.choice(crebos[crebos != i.crebo])
            elif i.jaar_in_opleiding >= NOMINALE_DUUR[n] and rng.random() < DIPLOMA:
                einde, geslaagd = date(jaar + 1, 7, 15), 1
                if n < 4 and rng.random() < OPSTROOM[n]:
                    hoger = per_niveau[n + 1]
                    zelfde = hoger[hoger.college.eq(i.college)]
                    vervolg = rng.choice((zelfde if len(zelfde) else hoger).crebo)
            if jaar >= EERSTE_JAAR:
                regels.append(regel(i, jaar, einde, geslaagd))
            if einde is None:
                i.jaar_in_opleiding += 1
                volgend.append(i)
            elif vervolg is not None:
                volgend.append(nieuwe_inschrijving(i.student, vervolg, jaar + 1))
        actief = volgend

    data = pd.DataFrame(regels)
    # Een export toont per inschrijving op elke regel dezelfde einddatum en uitslag.
    verbintenis = data.groupby(["Deelnemernummer", "Volgnummer"])
    data["einddatum"] = verbintenis.einddatum.transform("last")
    data["geslaagd"] = verbintenis.geslaagd.transform("max")
    return data


def main() -> None:
    """Schrijf de synthetische data naar de demomap."""
    data = genereer()
    DEMO_PAD.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(DEMO_PAD, index=False)
    print(f"{len(data)} regels geschreven naar {DEMO_PAD}")


if __name__ == "__main__":
    main()
