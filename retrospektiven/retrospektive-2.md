# Sprintziel
Ziel des zweiten Sprints war, Unit-, Integration- und Performancetests zu schreiben, sowie die Grund-Architektur aus dem ersten Sprint weiter zu stabilisieren.
Hierbei soll auch alles URL-spezifische Handling entfernt werden, da es aus dem Scope unseres Projektes liegt.
Ein weiteres ist die Umsetzung von Docker secrets und ein wichtiges Ziel ist die Umsetzung von Ähnlichkeitsüberprüfung, anhand von Bildern.

# Geplante und Erreichte Ergebnisse
In diesem Sprint wurden neben der grundliegenden Testarchitektur mit pytest auch Tests für die REST API, die DB, den Scraper und alle Scorer geschrieben. Aus diesen Tests gingen außerdem auch einige ungeplante Bugfixes hervor, wie zum beispiel die falsche Speicherung der Scores in der DB die aufgrund des fehlers zuvor nur 0 oder 1 als wert haben konnten. Die DB an sich wurde stark refactoriert und hier von rohen SQL-Queries auf ein viel kompaketeres und leichter wartbares ORM (Peewee) umgestellt. In der DB wurde auch das Score-Speicherkonzept überarbeitet, um Score-Ergebnisse kleinschrittiger und nachvollziehbar zu gestalten.

Geplant und nicht (rechtzeitig) umgesetzt waren zudem die Entropy-Scorer Tests und der Webseiten-Ähnlichkeits-Vergleich sowie dessen Tests. Letzteres blockierte auch die Umsetzung der geplanten Performance-Tests.

Die Umsetzung der verbesserten Score-Gewichtung wurde wegen des nicht umgesetzten Ähnlichkeitsvergleichs auf Sprint 3 verschoben. Die Umsetzung weiterer Widgets für das Grafana-Dashboard wurde aufgrund von einigen nicht-oberflächlichen, für diesen Sprint geplanten Änderungen im Datenbank-Schema auch auf Sprint 3 verschoben.

Nachdem im letzten Sprint-Review die Anforderungen bezüglich Domains klarer wurden, war auch die Entfernung von allem URL-Spezifischen Handling geplant. Dies wurde jedoch aus Zeitgründen auf Sprint 3 verschoben.

# Verworfene Anforderungen
Das Abwarten von URL-Redirects wurde aus obigem Grund auch verworfen (#24). Spezifische Backend-Gesamttests wurden wegen zu großer Überlappung mit anderen Testmechanismen und deren spezifischer Teststrategie auch verworfen (#36)
Auch die Umsetzung von Docker secrets (#12) wurde verworfen, da es für unser Projekt keinen Sicherheitsmehrwert bietet und nur mehr Overhead durch das Handling von secret files hinzufügt.

# Probleme und Lösungen
Wegen des aus Termingründen relativ späten letzten Sprint-Reviews und fehlender Team-Absprache bezüglich der Sprinttermine ist das Team-Zeitmanagement deutlich durcheinander gekommen. Dadurch wurden Zeiten falsch eingeschätzt und einige geplante Sprint-Ziele nicht erreicht (siehe oben). Um dieses Problem in der Zukunft zu vermeiden, wurden Sprinttermine besser abgestimmt.

# Einsatz von KI
Die Überarbeitung der Score-Speicherung wurde durch Cursor AI unterstützt. Es wurde erst ein Plan erstellt, der dann an Cursor zur Umsetzung gegeben wurde. Das Ergebnis wurde mit ein paar Anpassungen und Prüfung dann noch einmal per Hand auf Basis der Cursor-Umsetzung zu der Codebase hinzugefügt. Um die Übersicht über den Code nicht zu verlieren.

Curser wurde gewählt, da es den entscheidenden Vorteil hat direkt in der Codebase zu arbeiten und so den Kontext aller Files, wenn benötigt, selbst holen kann.
Für die Umsetzung von dem Ähnlichkeitsscorer (WIP) wurde von Cursor aufgrund des Usage-Limits zu  Copilot CLI gewechselt. Ein weiterer Nachteil des Free Tiers von Cursor ist, dass nicht ersichtlich ist, welches KI-Modell zur Bearbeitung verwendet wird.

# Nächste sinnvolle Schritte
Im nächsten Sprint sollen neben den vorgegebenen Fokusthemen Qualität und Konsolidierung definitiv die Versäumnisse dieses Sprints gelöst werden. Im nächsten Sprint soll außerdem ermittelt werden, warum die Domain-Scorer-Tests auf manchen Hosts 90s und auf anderen Hosts 15m benötigen. Hierfür fehlte in diesem Sprint auch die Zeit.
