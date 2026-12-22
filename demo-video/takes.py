"""Declarative description of the demo video: title cards, takes and their order.

Each take is a list of (action, arguments) steps that record.py executes.
Targets are tried in order; the first one with a usable bounding box wins.
"""

DEMO_BUTTON = {"role": "button", "name": "Gebruik demodata"}
UPLOADER = {"css": '[data-testid="stFileUploader"]'}
METRIC_ROW = {"css": '[data-testid="stHorizontalBlock"]', "has_text": "Totaal 2024"}
METRIC_TOTAL = {"css": '[data-testid="stMetric"]', "has_text": "Totaal 2024"}
METRIC_FORECAST = {"css": '[data-testid="stMetric"]', "has_text": "Prognose 2025"}
CHART = {"css": '[data-testid="stPlotlyChart"]'}
SELECT_VARIANT = {"css": '[data-testid="stSelectbox"]', "has_text": "Statusindeling"}
SELECT_METHOD = {"css": '[data-testid="stSelectbox"]', "has_text": "Model"}

CARDS = {
    "intro": {
        "eyebrow": "CEDA · Npuls",
        "titel": "Studentenprognose MBO",
        "sub": "Hoeveel studenten stromen door of uit, en hoeveel staan er volgend jaar ingeschreven?",
    },
    "k1": {
        "eyebrow": "Stap 1",
        "titel": "Data kiezen",
        "sub": "Een eigen bestand of de synthetische demodata",
    },
    "k2": {
        "eyebrow": "Stap 2",
        "titel": "Het overzicht lezen",
        "sub": "Het laatste jaar met data en de prognose voor het jaar erna",
    },
    "k3": {
        "eyebrow": "Stap 3",
        "titel": "Instellingen kiezen",
        "sub": "Indeling, methode en wat niet meetelt",
    },
    "k4": {
        "eyebrow": "Stap 4",
        "titel": "Prognose per opleiding",
        "sub": "Met een foutmarge uit eerdere jaren",
    },
    "k5": {
        "eyebrow": "Stap 5",
        "titel": "Hoe goed voorspelt het model?",
        "sub": "De prognose getoetst op jaren die al bekend zijn",
    },
    "outro": {
        "eyebrow": "Zelf proberen",
        "titel": "github.com/cedanl/Markov-chain",
        "sub": "Installatie en uitleg staan in de README",
    },
}
CARD_FOOTER = "Opgenomen op synthetische demodata · geen echte studentgegevens"

TAKE_START = [
    ("goto", {"url": "app"}),
    (
        "sub",
        {"text": "De app draait op je eigen computer. Studentgegevens verlaten je machine niet."},
    ),
    ("wait", {"s": 4.4}),
    ("sub", {"text": "Upload een export met één regel per inschrijving per studiejaar."}),
    (
        "annotate",
        {
            "id": "a1_upload",
            "targets": [UPLOADER],
            "label": "1 · Eigen data",
            "text": "CSV, Excel of Numbers. Minstens zes opeenvolgende studiejaren.",
            "kleur": "blauw",
            "hold": 4.4,
        },
    ),
    ("sub", {"text": "Zonder eigen data probeer je de app met verzonnen studenten."}),
    (
        "annotate",
        {
            "id": "a2_demo",
            "targets": [DEMO_BUTTON],
            "label": "2 · Demodata",
            "text": "Een fictieve instelling, 2015 tot en met 2024. Geen echte studenten.",
            "kleur": "blauw",
            "hold": 4.0,
        },
    ),
    ("click", {"target": DEMO_BUTTON, "settle": False}),
    ("wait_for", {"text": "Totaal 2024", "timeout": 120}),
    ("sub", {"text": "De app leest de data in en opent het overzicht."}),
    (
        "annotate",
        {
            "id": "a3_klaar",
            "targets": [METRIC_ROW],
            "label": "Klaar",
            "text": "De aantallen van het laatste jaar met data staan bovenaan.",
            "kleur": "groen",
            "hold": 3.6,
            "chip": "onder",
        },
    ),
]

TAKE_OVERVIEW = [
    ("goto", {"url": "app"}),
    ("open_demo", {}),
    ("marker", {"terug": 0.6}),
    ("sub", {"text": "Bovenaan staan de aantallen van 2024, het laatste jaar in de demodata."}),
    (
        "annotate",
        {
            "id": "b1_laatste_jaar",
            "targets": [METRIC_ROW],
            "label": "1 · Laatste jaar",
            "text": "Totaal, nieuwe studenten, doorstromers en vertrekkers.",
            "kleur": "blauw",
            "hold": 4.2,
            "chip": "onder",
        },
    ),
    ("sub", {"text": "Daaronder het verwachte aantal studenten voor het jaar erna."}),
    (
        "annotate",
        {
            "id": "b2_prognose",
            "targets": [METRIC_FORECAST],
            "label": "2 · Prognose",
            "text": "Het model leert uit eerdere jaren hoeveel studenten blijven en vertrekken.",
            "kleur": "groen",
            "hold": 4.4,
        },
    ),
    (
        "sub",
        {"text": "Het model voorspelt doorstroom en uitstroom. De instroom is die van 2024."},
    ),
    (
        "annotate",
        {
            "id": "b3_instroom",
            "targets": [METRIC_FORECAST],
            "label": "Let op",
            "text": "Nieuwe studenten worden niet voorspeld, maar overgenomen van het laatste jaar.",
            "kleur": "oranje",
            "hold": 4.6,
        },
    ),
    ("scroll", {"px": 520, "steps": 34}),
    (
        "sub",
        {"text": "De grafiek toont een lijn per niveau. Gestippeld is de prognose."},
    ),
    (
        "annotate",
        {
            "id": "b4_grafiek",
            "targets": [CHART],
            "label": "3 · Lijn per groep",
            "text": "Doorgetrokken: wat echt gebeurde. Gestippeld: wat het model verwacht.",
            "kleur": "blauw",
            "hold": 4.6,
            "chip": "boven",
        },
    ),
]

TAKE_SETTINGS = [
    ("goto", {"url": "app"}),
    ("open_demo", {}),
    ("marker", {"terug": 0.6}),
    ("sub", {"text": "In de zijbalk kies je hoe de app rekent."}),
    (
        "annotate",
        {
            "id": "c1_indeling",
            "targets": [SELECT_VARIANT],
            "label": "1 · Indeling",
            "text": "Van de hele instelling (M1) tot per opleiding (M5).",
            "kleur": "blauw",
            "hold": 4.2,
        },
    ),
    ("scroll", {"px": 0}),
    (
        "annotate",
        {
            "id": "c2_methode",
            "targets": [SELECT_METHOD],
            "label": "2 · Methode",
            "text": "Zes manieren om de kansen uit eerdere jaren te schatten.",
            "kleur": "blauw",
            "hold": 4.0,
        },
    ),
    ("sub", {"text": "Onder Niet meetellen laat je clusters of opleidingen weg."}),
    ("click", {"target": {"text": "Niet meetellen"}}),
    ("click", {"target": {"role": "combobox", "name": "Clusters"}, "settle": False}),
    ("click", {"target": {"role": "option", "name": "Cluster Techniek"}}),
    ("press", {"key": "Escape"}),
    (
        "annotate",
        {
            "id": "c3_niet_meetellen",
            "targets": [{"text": "Niet meegeteld:"}],
            "label": "3 · Niet meetellen",
            "text": "De app laat zien hoeveel studenten daardoor wegvallen.",
            "kleur": "oranje",
            "hold": 4.4,
        },
    ),
    ("sub", {"text": "Alle getallen worden opnieuw berekend zonder cluster Techniek."}),
    (
        "annotate",
        {
            "id": "c4_nieuw_totaal",
            "targets": [METRIC_TOTAL],
            "label": "Nieuw totaal",
            "text": "In 2024 nu 2.806 studenten in plaats van 3.439.",
            "kleur": "groen",
            "hold": 4.0,
            "chip": "onder",
        },
    ),
]

TAKE_PER_PROGRAMME = [
    ("goto", {"url": "app"}),
    ("open_demo", {}),
    ("marker", {"terug": 0.6}),
    ("sub", {"text": "Kies bij Statusindeling M5 om per opleiding te rekenen."}),
    ("click", {"target": {"role": "combobox", "name": "Statusindeling"}, "settle": False}),
    ("click", {"target": {"role": "option", "name": "M5 – Opleiding × jaar"}}),
    ("click", {"target": {"role": "link", "name": "Prognose", "exact": True}}),
    ("sub", {"text": "Het model rekent elke opleiding apart en telt de uitkomsten op."}),
    (
        "annotate",
        {
            "id": "d1_opleiding",
            "targets": [{"role": "combobox", "name": "Opleiding", "exact": True}],
            "label": "1 · Opleiding",
            "text": "Kies een opleiding om de lijn en de prognose te zien.",
            "kleur": "blauw",
            "hold": 4.0,
        },
    ),
    ("scroll", {"px": 560, "steps": 34}),
    (
        "sub",
        {"text": "De band rond de stippellijn laat zien hoe ver de prognose er eerder naast zat."},
    ),
    (
        "annotate",
        {
            "id": "d2_foutmarge",
            "targets": [CHART],
            "label": "2 · Foutmarge",
            "text": "Gemeten op de testjaren: de prognose vergeleken met wat echt gebeurde.",
            "kleur": "oranje",
            "hold": 5.0,
            "chip": "boven",
        },
    ),
    ("sub", {"text": "Verderop staan alle opleidingen in één tabel."}),
    (
        "annotate",
        {
            "id": "d3_tabel",
            "targets": [{"css": '[data-testid="stDataFrame"]', "nth": 1}],
            "label": "3 · Alle opleidingen",
            "text": "Studenten nu, prognose en foutmarge. De kleinste foutmarge staat bovenaan.",
            "kleur": "groen",
            "hold": 5.0,
            "chip": "boven",
        },
    ),
]

TAKE_VALIDATION = [
    ("goto", {"url": "app"}),
    ("open_demo", {}),
    ("marker", {"terug": 0.6}),
    ("click", {"target": {"role": "link", "name": "Modelvalidatie"}}),
    (
        "sub",
        {"text": "De app voorspelt 2022 tot en met 2024 alsof die jaren nog niet bekend zijn."},
    ),
    (
        "annotate",
        {
            "id": "e1_jaren",
            "targets": [CHART],
            "label": "1 · Leren en toetsen",
            "text": "Blauw: jaren om van te leren. Oranje: jaren om de voorspelling te toetsen.",
            "kleur": "blauw",
            "hold": 5.0,
            "chip": "onder",
        },
    ),
    ("sub", {"text": "Daarna vergelijkt de app de voorspelling met wat echt gebeurde."}),
    ("scroll", {"px": 640, "steps": 34}),
    (
        "annotate",
        {
            "id": "e2_foutmaten",
            "targets": [{"css": '[data-testid="stDataFrame"]', "nth": 0}],
            "label": "2 · Per methode",
            "text": "Hoe kleiner het verschil, hoe beter de methode de doorstroom voorspelde.",
            "kleur": "groen",
            "hold": 5.0,
            "chip": "boven",
        },
    ),
    (
        "sub",
        {"text": "Kies de methode die in de testjaren het dichtst bij de werkelijkheid zat."},
    ),
    ("wait", {"s": 3.6}),
]

TAKES = {
    "start": TAKE_START,
    "overzicht": TAKE_OVERVIEW,
    "instellingen": TAKE_SETTINGS,
    "opleiding": TAKE_PER_PROGRAMME,
    "validatie": TAKE_VALIDATION,
}

SEQUENCE = [
    ("card", "intro"),
    ("card", "k1"),
    ("take", "start"),
    ("card", "k2"),
    ("take", "overzicht"),
    ("card", "k3"),
    ("take", "instellingen"),
    ("card", "k4"),
    ("take", "opleiding"),
    ("card", "k5"),
    ("take", "validatie"),
    ("card", "outro"),
]
