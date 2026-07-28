# Sprintziel
Ziel des ersten Sprints war, das Grundkonzept unseres Projektes zu erstellen. Das ist also der Weg von der Domain bzw. URL in das System, dann zum Download und dem schließlichen Bewerten nach ersten kleineren Kriterien. Dazu gehörte die Erstellung der Projektstruktur, die Einigung auf einen internen Kommunikationsweg zwischen den Komponenten und das Datenbankkonzept.

# Geplante und Erreichte Ergebnisse
In diesem Sprint wurde zum einen die grundlegende an die hexagonale Architektur angelehnte Projektstruktur festgelegt und die Grundfunktion des Tools implementiert. Das Projekt ist in server und worker unterterteilt und wird mittels docker deployed. Der Server verwaltet die Datenbank, nimmt Analyserequests per POST mittels einer REST-API entgegen und schreibt diese in den `Orders`-Table. Durch die atomare Funktionsweise der Datenbank können worker eine Order aus der Datenbank Thread-Sicher claimen und bearbeiten. Nachdem ein Worker eine Order geclaimt hat, downloaded die Scraper-Komponente einen gerenderten Scrape der Webseite und speichert ihn in die Datenbank. Danach werden sämtliche Scorer ausgeführt und scoren Scrape und URL nach diversen Kriterien, wobei ein Datensatz legitimer Domains und deren Scrapes eine Vergleichsbasis darstellt. Das Endergebnis wird zurück in die Datenbank gespeichert. Einige erste Informationen können im Grafana-Dashbaord eingesehen werden. In diesem Sprint wurde somit die die Grundpipeline des Analyseprozesses so wie die Interaktion mit dem System fast komplett umgesetzt.

Bisher wurden von den Scorern virustotal-score und jsEntropy-score umgesetzt der Domain-score muss noch im nächsten Sprint fertiggestellt werden. Die verwendung von secrets zur Speicherung von Access-tokens und Passwortern wurde auch in den nächsten Sprint verschoben.

# Verworfene Anforderungen
Ein eigenständiges DB-unabhängiges Queue-System wurde Schlussendlich wegen Race-Conditions und Implementierungs- sowie Skalieraufwand für eine DB-interner Queue verworfen. Ein dediziertes Web-Interface für Diagnostics wurde wegen fehlendem Bedarf auch gekippt.

# Probleme und Lösungen
Die Organisationsanforderungen an die Projektarbeit wurden anfänglich aus den Augen verloren, weshalb erste Merge-Requests keine Issues schlossen und erste Commits nicht direkt auf issues verwiesen. Auch die Rolle der TODO und Backlog labels wurde vertauscht. Auch KI-Verweise fehlten anfänglich. Zumindest issues und labels konnten hier jedoch nachträglich korrigiert werden.

Der Backlog war zu Beginn des Sprints leer und es existierten nur informelle Ideen. Diese Ideen wurden dann übertragen, jedoch fehlte es an umfangreicher Planung: Implementierungsaufgaben hatten oft keine oder nur oberflächliche Akzeptanzkriterien, weshalb Implementierungsaufgaben oft im Ermessen der Person waren, welche die Aufgaben für sich geclaimt hatte. Dadurch kam es bei Merge-Requests zu unnötigen Komplikationen und Überarbeitungen.

Fehleinschätzung von Zeitaufwand und Komplexität: Der Domain-Scorer sollte ursprünglich im ersten Sprint fertiggestellt werden, die Implementierung hat sich jedoch als komplizierter als erwartet herausgestellt. Deshalb wurde die Implementierung in den zweiten Sprint verlegt.

Beim Absegnen von Merge requests wurden diese in einigen Fällen nur visuell geprüft und nicht ausgeführt. Das führte zu einigen unnötigen Überarbeitungs-Merge-Requests

# Einsatz von KI
KI wurde in diesem Sprint zum Teil zur Identifikation von Python-Libraries für ein Problemfeld verwendet, da das Tool einen besseren Überblick über bewerte Libraries hat.

Die Datei “virustotal_score.py” wurde in der ersten Version von Claude Sonnet 4.6 geschrieben und danach überarbeitet, sodass nur noch kleine Teile des Codes von KI geschrieben sind.

Die Datei jsEntropy_score.py” wurde in der ersten Version von ChatGpt 4 geschrieben und danach mehrfach überarbeitet.

# Nächste sinnvolle Schritte
Im nächsten Sprint sind neben einer umfangreichen Testinfrastruktur und Test-Coverage auch einiges Refactoring der DB sowie weitere Scorer und fixes für diverse Hacks geplant. Hierbei sollen zum Beispiel alle credentials nach docker-secrets verschoben werden.
