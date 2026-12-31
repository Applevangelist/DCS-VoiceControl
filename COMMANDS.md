# Was der Bot versteht

Deutsch | [English](COMMANDS.en.md)

Gesprochen wird Englisch. Rufzeichen und Anrede dürfen davor stehen, sie sind aber nicht nötig: Die Frequenz bestimmt, wer gerufen wird.
Beispiel: "Batumi Tower, Enfield one one, request taxi". Pro Spruch nur ein Befehl.

## AWACS / GCI

| Das sagst du | Das passiert |
|---|---|
| "check in", "checking in" | Anmelden |
| "check out", "checking out" | Abmelden |
| "picture", "request picture" | Lagebild |
| "bogey dope" | Nächstgelegener Gegner |
| "declare" | Flugzeug in deiner Nähe bestimmen lassen (Freund oder Feind) |
| "show task", "say task", "request tasking" | Eigene Aufgabe anzeigen |
| "awacs info", "say info" | Informationen zum AWACS |
| "commit", "committing" | Aufgabe annehmen ¹ |
| "unable" | Aufgabe ablehnen ¹ |
| "abort", "aborting" | Aufgabe abbrechen ¹ |
| "hostile", "identified hostile" | Ziel als feindlich melden ² |
| "neutral", "identified neutral" | Ziel als neutral melden ² |
| "friendly", "identified friendly" | Ziel als eigenes melden ² |

¹ nur mit `PlayerCapAssignment`, ² nur bei ROE POLICE oder VID

## Tower, Ground, Approach, Departure

| Das sagst du | Das passiert |
|---|---|
| "radio check" | Funkprobe |
| "airbase info", "airfield information" | Informationen zum Platz |
| "atis", "request atis", "request weather" | ATIS |
| "request traffic", "traffic information" | Verkehr am Platz |
| "request startup", "request engine start" | Anlassen |
| "request taxi", "ready to taxi" | Rollen |
| "abort taxi", "cancel taxi" | Rollen abbrechen |
| "request takeoff", "ready for takeoff", "ready for departure" | Start |
| "abort takeoff", "cancel takeoff" | Start abbrechen |
| "inbound", "inbound for landing" | Anflug über das Holding |
| "inbound visual", "visual approach", "inbound for visual approach" | Sichtanflug |
| "abort inbound", "cancel inbound" | Anflug abbrechen |
| "request vector", "vector to holding" | Kurs zum Holding oder Platz |
| "holding", "established holding" | Im Holding angekommen |
| "abort holding", "leaving holding" | Holding verlassen |
| "direct approach", "straight in approach", "request landing", "airfield in sight" | Direkte Landung |
| "confirm landing", "confirm approach", "confirming approach", "on final" | Landung bestätigen |
| "abort landing", "going around" | Durchstarten |
| "request parking", "reserve parking" | Parkplatz reservieren |
| "cancel parking" | Reservierung aufheben |
| "arrived at parking", "on the blocks" | Am Parkplatz angekommen |

## Träger: Marshal

| Das sagst du | Das passiert |
|---|---|
| "request marshal", "marking moms", "marshal inbound" | Anmelden zum Marshal |
| "commencing", "request commence" | Anflug beginnen |
| "request refueling", "request tanker" | Tanken |
| "spinning", "request spin" | Spin im Landemuster |
| "emergency landing", "declaring emergency" | Notlandung |
| "carrier info", "say brc" | Informationen zum Träger |
| "weather report", "say weather" | Wetter am Träger |
| "my status", "say status" | Eigener Status |
| "my grades", "say grades" | Eigene Landenoten |
| "radio check", "marshal radio check" | Funkprobe |

## Träger: LSO

| Das sagst du | Das passiert |
|---|---|
| "radio check", "paddles radio check", "lso radio check" | Funkprobe |
| "my status", "say status" | Eigener Status |
| "my grades", "say grades" | Eigene Landenoten |

## Intercom: CTLD und CSAR

Taste "Intercom PTT" in SRS. Vor jedem Befehl steht "Crew" oder "Chief".

| Das sagst du | Das passiert |
|---|---|
| "chief, load crates", "chief, load all" | Alle Kisten in der Nähe laden |
| "chief, drop crates", "chief, unload crates" | Alle Kisten abladen |
| "chief, drop troops", "chief, ropes ropes ropes", "chief, unload troops" | Alle Truppen absetzen, am Boden oder im Schweben |
| "chief, extract troops" | Abgesetzte Truppen in der Nähe aufnehmen |
| "chief, build crates" | Kisten zusammenbauen |
| "chief, repair crates", "chief, start repair" | Reparieren |
| "chief, say cargo", "chief, cargo status" | Ladung anzeigen |
| "chief, drop smoke", "chief, pop smoke" | Rauch an deiner Position |
| "chief, drop beacon" | Funkfeuer absetzen |
| "chief, list survivors", "chief, active rescues" | CSAR: Vermisste anzeigen |
| "chief, who is on board", "chief, passenger status" | CSAR: Gerettete an Bord |
| "chief, request flare", "chief, request signal flare" | CSAR: Pilot am Boden schießt Leuchtkugel |
| "chief, request smoke", "chief, request signal smoke" | CSAR: Pilot am Boden wirft Rauch |
| "chief, request strobe", "chief, request infrared strobe" | CSAR: Pilot am Boden schaltet IR-Blitz ein ³ |

³ nur mit `AllowIRStrobe`

## Gut zu wissen

- Kleine Abweichungen sind erlaubt. Versteht der Bot etwas nicht sicher, kommt "Say again?" (nicht beim LSO und auf dem Intercom).
- Abbrüche, "check out" und Notlandung müssen genauer gesprochen werden als der Rest.
- Readbacks wie "cleared for takeoff" oder "holding short runway one three" lösen nichts aus.
