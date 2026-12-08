# Podsumowanie 2026-12-07

Dzień upłynął na zadaniu **268** (panele testera zapytań Lucene, równoległe wykonanie zapytań z częściami na innych węzłach) i na wydaniach 3.0.4.75–3.0.4.79 wgrywanych na klaster `mercury-cluster`. Wieczorem pierwsze realne użycie równoległości na klastrze ujawniło dwie przyczyny zawieszeń części zdalnych (RMI), a ciężkie zapytanie grupujące zakończyło się `OutOfMemoryError` na `mercury-node1`.

## Zrobione 7.12

- **Wydania i klaster.** Obrazy zbudowane i wypchnięte do Nexusa dla 3.0.4.75, .76, .78 i .79. Węzły `mercury-node1/2/3` wymieniane po kolei przez `kubectl set image` (bez `helm upgrade`). Stan na wieczór: wszystkie trzy na **3.0.4.79** z `JAVA_OPTS=-Dmercury.query.parallel.remote.percent=50`. Zapis stanu: pamięć `klaster-reczne-odstepstwa-od-chartu`.
- **Panele (zadanie 268).** Przykłady dla Group By, Date Metric i Field Metric w `268-[GUI]-Panel-Query-executor/TASK.md`. Przyciski „poprzednia/następna strona” i odświeżanie wykresu przy zmianie strony. `maxResults` wypełniane wartością systemową (`mercury.query.maxHits`) zamiast pustego pola. Tłumaczenia kluczy paneli i `mgui.help` (de/es/fr/ko) oraz klucz OpenAPI `schema.IndexField.casePath` we wszystkich katalogach.
- **Stronicowanie metryk i list (obserwacja 255 ✅).** `DocDateValueHitsTransformer`, `FieldMetricQueryResult`, `CaseListPagedResult` i `Case2CaseListPagedResult` korzystały z domyślnych `PagingParams`, więc każda strona zwracała stronę 1. Test `DocDateValueHitsTransformerPagingTest`.
- **`MercuryConfig`.** Wartość z `-D` ma pierwszeństwo przed plikiem konfiguracyjnym (mercury-lib 3.0.4.36; autor poprawił też `CmdConfig` i `LuceneConfig`). Wcześniejsza moja uwaga „wdrożone z percent=50” była błędna: biblioteka ignorowała wtedy `-D`.
- **Części zdalne zapytań przez RMI (obserwacja 256 ✅).** Diagnoza zawieszeń (zrzut wątków i gniazd): (1) port RMI 1099 nie był w Service węzłów; (2) `RmiServiceExporter` eksportował obiekty na losowym porcie; (3) brak limitu połączenia, a tworzenie proxy blokowało singletony Springa. Poprawki: port 1099 w chartcie i `EXPOSE` w Dockerfile, `registryPort` i `servicePort` w `remoting-servlet.xml`, `checkReachable` (limit 2 s, pamięć niedostępności 30 s) w `ClusterRemoteQueryPartExecutor`. Test w 3.0.4.79: Date Metric na całym zakresie 3,9 s, część wykonana na node2 (+9 s CPU).
- **Filtr Field Metric (obserwacja 252 ✅).** Filtr z gwiazdką na początku (`*gree*`) kończył się `PatternSyntaxException`, a filtr dokładny na polu `*Value` zwracał licznik 0. Naprawione (`wildcardToRegexp`, próba oryginalnej wielkości liter), test `FieldMetricFilterTest` (7 przypadków). Wildcard na polach `*Value` nie jest wspierany z założenia (działa na `*Name`, które mają małe litery w indeksie); mój pierwotny zapis obserwacji wynikał z użycia złego pola.
- **`trunc`.** Nieznany format daje komunikat z listą dozwolonych (`YY, MO, WE, DD, HD, HH, MI, SS`). Obserwacja 253 wycofana (❌): miesiąc to `MO`, nie `MM`.
- **Obserwacje 251–257** w sekcji „Metryki, Group By i RMI w panelach testera (zadanie 268, 2026-12-07)” w `docs/obserwacje.md`: 251, 254, 257 otwarte; 252, 255, 256 ✅; 253 ❌.
- **Incydent OOM (obserwacja 257).** Około 20:15 zapytanie `mrc_status:[A TO Z]` z grupowaniem `mrc_status, trunc(mrc_createDate, DD) as day, count(1)` i `maxResults=10000000` wyczerpało stertę `mercury-node1` (`-Xmx4098m`). Po ok. 2 minutach sonda liveness zabiła węzeł (kod 137); node2 i node3 w tym czasie nie mogły wysłać wiadomości kanałem klastra Tomcata i same przestały odpowiadać na sondy. Po restarcie klaster działa. W `docker-init-config/apache-tomcat/bin/setenv.sh` włączone `-XX:+HeapDumpOnOutOfMemoryError` (zrzut na wolumen `upload/heapdumps/<host>`); wejdzie z kolejnym obrazem.

## Stan na koniec dnia

- Klaster: node1–3 na 3.0.4.79, `percent=50`, wszystkie pody Running; `mercury-node1` ma 1 restart po OOM. Po 3.0.4.79 nic nie wdrożono.
- Po 3.0.4.79 (w kodzie, jeszcze nie na klastrze): poprawka filtra Field Metric z testem, komunikat błędu `trunc`, `HeapDumpOnOutOfMemoryError` w `setenv.sh`. Stan commitów w `mercury` i `mercury-docker` sprawdź przed wydaniem (autor commituje).
- Dokumentacja: `docs/obserwacje.md` (251–257), licznik 257; plan na jutro w pamięci `plan-2026-12-08-obserwacja-257`.

## Otwarte

- **Obserwacja 257:** ile zasobów potrzeba, żeby zapytanie z incydentu zakończyło się sukcesem, i jak się przed nim chronić (plan 8.12).
- **Obserwacje 251, 254:** ciche obcinanie powyżej 500 tys. trafień; etykieta `HH` bez godziny.
- **Obserwacje 246 i 247:** weryfikacja na trzech węzłach po wydaniu.
- **Wydanie 3.0.5.1:** commity i PR zadania 268 (autor), wydanie i wdrożenie po zmianach z punktów powyżej, 211b, materiał dla klientów.
- Kompozycje Docker (`mercury-three-node-cluster` itd.) nie wymagają poprawki portu RMI (porty są wewnętrzne w sieci kompozycji); to ustalenie z rozmowy, nie z testu.
