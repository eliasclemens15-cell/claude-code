---
name: video-analyse
description: Trainingsvideos (Kniebeuge, Bankdrücken, Kreuzheben) messen statt nur anschauen - Wiederholungen zählen, Gelenkwinkel, Tempo der Hochphase. Nutzen, sobald ein Trainingsvideo zur Technik-Analyse geschickt wird.
---

# Trainingsvideo auswerten

1. Installieren (einmal je Sitzung, in einen Ordner außerhalb des Repos):
   `python3 -m venv VENV && VENV/bin/pip install -r tools/video-analyse/requirements.txt`
   Beim ersten Lauf werden die Modelle (ca. 150 MB) von `download.openmmlab.com` geladen. Der Host muss in der Umgebung erlaubt sein.
2. Kontaktbogen mit ffmpeg ansehen und den Zeitraum des Satzes bestimmen.
3. `VENV/bin/python tools/video-analyse/analyse.py VIDEO --art bank|beuge|heben --aus ORDNER --von S --bis S --fps 8`
   Etwa 50 Sekunden Rechenzeit für 25 Sekunden Video. Ein zweiter Lauf mit gleichen Werten nutzt den Zwischenspeicher.
4. `uebersicht.jpg` immer ansehen, bevor Zahlen genannt werden: Liegt das Skelett auf der trainierenden Person und nicht auf dem Spotter? Sind die Gelenke frei sichtbar?

## Grenzen

- Winkel kommen aus einem 2D-Bild. Bei schräger Kamera taugen sie zum Vergleich der Wiederholungen untereinander, nicht als absolute Werte.
- `hoch_s` ist auf etwa 0,2 s genau. Wird die Hochphase im Satz deutlich länger, war der Satz nah am Limit.
- `neigung`: 0 = aufrecht, 90 = liegend.
- Verdeckt eine Hantelscheibe das Gelenk, rät das Modell. Das dann offen sagen.
- Videos und Ergebnisse nicht ins Repo legen, es ist öffentlich erreichbar.
