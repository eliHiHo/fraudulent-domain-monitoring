# Sprintziel
In diesem Sprint sollten die Versäumnisse des vorherigen Sprints nachgeholt werden, also den Webseiten-Ähnlichkeits-Vergleich sowie dessen Tests und die des Score-Handlers und jsEntropy scorers. Zusätzlich sollten endlich weitere Grafana-Widgets umgesetzt werden.

# Geplante und Erreichte Ergebnisse
Die geplanten Ziele konnten soweit alle umgesetzt werden.

# Probleme
Ein signifikantes Problem ist, dass viele Scam-Domains von Cloudflare geschützt sind. Cloudflare zu umgehen ist extrem schwierig und zeitaufwändig und damit nicht sinnvoll umsetzbar. Dadurch sind alle Scrape-Basierten Scores auf solchen Webseiten unwirksam.

Außerdem wird der Rechenaufwand mit steigender Anzahl Scrapes auf Dauer nicht mehr bewältigbar. Gleiches gilt auch für den Speicheraufwand.

Zudem stellt sich heraus, dass wir trotz Performance-Tests nicht einfach für eine Zukunft mit potentiell weit mehr Einträgen planen können, als wir momentan einfach testen können. Das Verhalten unter Hochlast ist damit unbekannt.

Ein weiteres Problem ist die fehlende Verfügbarkeit großer und verlässlich klassifizierter Datensätze mit legitimen und betrügerischen Domains. Dadurch ist es schwierig, die Qualität der einzelnen Scorer objektiv zu bewerten und deren Genauigkeit zuverlässig einzuschätzen.

Zusätzlich stellte sich heraus, dass die Kalibrierung der Score-Gewichtungen ohne solche Referenzdatensätze nur eingeschränkt möglich ist. Die Gewichtungen können derzeit hauptsächlich anhand technischer Überlegungen und manueller Tests festgelegt werden.

Im Team gab es zum Ende des Sprints einige Probleme mit der Zuständigkeits-Abstimmung. Speziell wurden hier Tests von der jeweils anderen Seite angenommen, und dadurch komplett vergessen. Dies führte zu einer teilweise defekten Testumgebung. Die Zuständigkeiten wurden daraufhin vorbeugend abgestimmt.

# Einsatz von KI
Sonnet 4.6 und GPT-5.2-Codex wurden verwendet, um mit der Umsetzung des Ähnlichkeits-Vergleichs zu helfen.

# Nächste sinnvolle Schritte
Als nächstes stehen Refactoring und Stabilisierung der Codebasis im Vordergrund. Zusätzlich sollen die Testabdeckung und Fehlerbehandlung abschließend überprüft werden. Parallel dazu beginnt die Vorbereitung der Abschlusspräsentation, des Posters sowie einer reproduzierbaren Live-Demo.
