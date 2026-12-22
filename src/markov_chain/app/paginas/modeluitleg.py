import streamlit as st

from markov_chain.app.ui import setup

df, years, train, test, model, horizon, variant = setup()
st.title("Modeluitleg")
st.markdown("""### Definities
- **Instroom:** eerste waarneming of terugkeer na een onderbreking. In het eerste datajaar telt een student die volgens de begindatum eerder begon als bestaande student; de jaren daarvoor tellen mee in de jaartelling.
- **Doorstroom:** aanwezig in twee opeenvolgende studiejaren.
- **Uitstroom:** niet meer aanwezig in het volgende studiejaar binnen de instelling. Toegerekend aan het college en niveau van herkomst.
- **Peildatum:** 1 oktober. Een interne wisseling is geen uitstroom uit de instelling.

### Vijf statusindelingen
| Model | Status | Betekenis jaar |
|---|---|---|
| M1 | Jaar | Verblijfsjaar instelling |
| M2 | Niveau × jaar | Jaar binnen niveau |
| M3 | College × jaar | Jaar binnen college |
| M4 | College × niveau × jaar | Jaar binnen niveau |
| M5 | Opleiding × jaar | Jaar binnen opleiding |

Alle modellen onderscheiden nieuwe en bestaande studenten. Bij M3 begint de jaartelling opnieuw bij een collegewissel. Bij M2 en M4 begint deze opnieuw bij een niveauwisseling of herinstroom.

M5 rekent per opleiding apart en telt de uitkomsten op. Een wissel van opleiding telt bij M5 als uitstroom bij de oude en instroom bij de nieuwe opleiding. Bij M5 tonen Overzicht en Prognose per opleiding een foutmarge: hoe ver de prognose van het totaal er in de testjaren gemiddeld naast zat, voorspeld zoals een echte prognose zonder de werkelijke instroom te kennen.

### Schattingsmethoden
- Stationair: overgangsaantallen over alle trainingsjaren samenvoegen en per rij normaliseren.
- Gewogen gemiddelde: hetzelfde, met extra gewicht voor recente jaren (factor 0,75 per jaar terug).
- Laatste jaar: laatste historische matrix; ontbrekende rijen vallen terug op de gezamenlijke matrix.
- Moving average: laatste drie overgangsjaren samenvoegen.
- Lineaire regressie: trend per overgangskans met jaargewichten.
- Exponential smoothing: afgevlakte trend; bij coronacorrectie worden afwijkingen rond het gewogen gemiddelde aangepast. Dit is geen rechtstreeks gewogen smoothing. Bij onvoldoende waarnemingen wordt de gezamenlijke kans gebruikt.

Geeft een trend een kans onder 0% of boven 100%, dan zet het model die op 0% of 100%. Welke methode het best voorspelt, staat op de pagina Modelvalidatie. Een prognose die in een jaar meer dan 20% afwijkt van het jaar ervoor krijgt ook een melding. Bij M5 geldt die controle alleen voor het totaal.

### Validatie en prognose
Training gebruikt uitsluitend overgangen binnen de trainingsperiode. De voorspelde populatie wordt gebruikt voor het volgende testjaar. Werkelijke instroom wordt toegevoegd tijdens validatie; bij toekomstprognoses wordt de laatste bekende instroom herhaald. Alleen doorstroom en uitstroom worden gevalideerd. De definitieve prognose gebruikt alle historische jaren.

### Coronacorrectie
Bij correctie van 3% krijgt overgang 2020 → 2021 gewicht 1,03 en 2021 → 2022 gewicht 0,97. Andere jaren houden gewicht 1. Historische aantallen veranderen niet. Bij Laatste jaar heeft de correctie meestal geen effect; een uniforme weging van één matrix valt weg bij normalisatie.

### Foutmaten en beperkingen
MAE is de gemiddelde absolute fout, MSE de gemiddelde kwadratische fout, RMSE de wortel daarvan, MAPE de gemiddelde absolute procentuele fout (zonder werkelijke nullen), WAPE de som absolute fouten gedeeld door de som werkelijke aantallen. De gekozen rapportagegroepen en jaren bepalen de waarnemingen. Kleine groepen kunnen instabiele kansen hebben; lege rijen krijgen een behoudstatus. Geen diplomaverdeling, onzekerheidsintervallen of onafhankelijke instroomvalidatie. Coronagewichten zijn aannames, geen bewezen correcties.""")
