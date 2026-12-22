# Markov-chain

Prognose van het aantal mbo-studenten per studiejaar: hoeveel studenten doorstromen en uitstromen, en hoeveel er in totaal ingeschreven staan, voor de instelling als geheel, per niveau en per college. De instroom is die van het laatste bekende jaar. De app leert uit eerdere jaren hoe studenten van het ene jaar naar het volgende gaan, en toetst die voorspelling op jaren waarvan de uitkomst al bekend is.

De vorige versie staat onder de tag [`legacy`](https://github.com/cedanl/Markov-chain/tree/legacy).

## Demo

De video laat in ruim twee minuten zien hoe de app werkt: data kiezen, het overzicht lezen, instellingen kiezen, de prognose per opleiding met foutmarge en de modelvalidatie. De opname is gemaakt met de synthetische demodata.

https://github.com/user-attachments/assets/404267f4-ead7-495f-b13a-8abcee5f2d46

## Aan de slag

Vereist: [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/cedanl/Markov-chain.git && cd Markov-chain && uv sync && uv run markov-chain
```

De app opent in de browser. Zonder eigen data draait hij op synthetische demodata.

## Eigen data

Op het startscherm kies je eigen data of synthetische demodata. Eigen data is een CSV-, Excel- of Numbers-bestand met één regel per inschrijving per studiejaar. Een voorbeeld van het formaat staat in `data/01-raw/demo/synthetisch.csv`.

## Wat de app laat zien

- **Overzicht en historische data:** aantallen per studiejaar.
- **Markov-model:** de kans dat een student van de ene status naar de andere gaat.
- **Prognose:** verwachte aantallen voor de komende jaren.
- **Modelvalidatie:** hoe goed elk model eerdere jaren had voorspeld.
- **Modeluitleg en rekenvoorbeeld:** hoe de berekening werkt.

## Contact

Vragen of verbeteringen: maak een [issue](https://github.com/cedanl/Markov-chain/issues) aan.
