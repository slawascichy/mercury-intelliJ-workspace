# Lista artykułów blogowych z codziennej pracy (stan 2026-12-22)

Źródła: dzienne podsumowania i plany (`tasks/hgdb/podsumowanie-*.md`, `plan-*.md`), katalogi zadań (`TASK.md` i raporty), `docs/obserwacje*.md` oraz dokumenty `docs/procedura-masowy-import-i-indeks-lucene.md`, `docs/postgresql-max-connections-klaster.md`, `docs/analiza-join-fetch-zapytan-nazwanych.md`, `docs/wydanie-3.0.4.2.md`. Prywatny notatnik `tasks/workspace.txt` nie był czytany.

**Jak powstała lista.** Dwóch agentów przeczytało źródła niezależnie (78 kandydatów), ja scaliłem duplikaty i uporządkowałem w serie. **Fakty i liczby pochodzą z raportów agentów i nie są ponownie odtwarzane (decyzja autora, 2026-12-22).** Kolumna „Źródło” wskazuje, skąd je wziąć przy pisaniu.

**Zasady anonimizacji dla wszystkich artykułów:** bez nazw klientów, nazw typów spraw z ich branży, nazw maszyn, adresów IP, domen i rejestrów wewnętrznych, haseł i tokenów. Zbiór 22 mln spraw opisuj jako „zanonimizowany zbiór testowy”. Numerów zadań i obserwacji nie podawaj w tekście (są tu tylko do sprawdzenia).

Oznaczenia pewności: **P** = potwierdzone wynikiem, pomiarem lub zamkniętym zadaniem; **DS** = do sprawdzenia (hipoteza lub niedokończone).

## Plan generacji: chronologia i tagi (decyzja autora 2026-12-22)

**Zasada:** wpis dostaje datę zdarzenia (zdiagnozowania lub rozwiązania), nie datę napisania. Slug ma postać `RRRR-MM-DD-Tytul` (ta sama w en i pl). Temat grupują tagi serii, ale kolejność na blogu wyznacza chronologia.

**Tagi serii** (zdefiniowane w `blog/tags.yml` i w wersji pl): `lucene-queries` (C), `measure-first` (B i lekcje „pomiar obalił hipotezę”), dalej do dodania przy pierwszym wpisie serii: `concurrency` (A, wyścigi i blokady; zastępuje `import-22m`), `hibernate` (D), `cluster` (E), `platform` (F), `api` (G). Do tego tagi tematyczne (`lucene`, `performance` są już zdefiniowane). Nowy tag dopisz do obu plików `tags.yml`.

**Daty:** z raportów agentów (daty plików podsumowań). „~” oznacza przybliżenie, „?” brak daty w raporcie: do ustalenia z `TASK.md` zadania.

| Data | Pozycje | Status wpisu |
|---|---|---|
| 2026-10-26 | C1 (plan zapytania), C2 (wspólny czytnik; wpleciony w C1) | **C1 napisany** (`2026-10-26-Query-plan-chosen-by-measurement`) |
| 2026-11-02 | A8 (wyścig typu i JMS), D1 (N+1); eksperymenty Virtual Topic z E6 (zad. 082) | **A8 i D1 napisane**; E6 przesunięte na 11-05 (objaw „dwóch MASTER-ów” w Dockerze) |
| 2026-11-03 | E4 (Ehcache, `hashCode()` enuma), B5 (Terracotta Windows/Linux, do 11-05) | |
| 2026-11-05 | E3 (pule JDBC; dopełnione 11-12), F7 (pułapki obrazu), C7 (przekazywanie dokumentów, do 11-06) | |
| 2026-11-13 | A7 (zakleszczenie przy starcie, wydanie 3.0.4.25) | |
| 2026-11-13..21 | E1 (sesje w klastrze) | |
| 2026-11-17..19 | B1 (eksport do Excela), D4 (`saveList` 120 → 250 spraw/s, 11-19) | |
| 2026-11-20..21 | E7 (backup i restore indeksu w klastrze), B3 („duplikaty”, 11-21) | |
| 2026-11-23 | C8 (bufor hurtowy; wątek bufora sekretarza) | |
| 2026-11-23..25 | F1 (Java 17 i Lucene 9), F2, F3 (Terracotta, pakiet; zadanie 256) | |
| 2026-11-26 | F6 (obraz JDK 8 a bajtkod 17), C9 (indeks na NFS, dopełnione 12-02), B4 (import 22 mln, do 12-03) | |
| 2026-11-29..12-02 | A1, A2 (zator 14 h), A3 (sekwencje, ~12-02) | |
| 2026-12-02..04 | A5 (wersje typów), D3 (kopia encji), A6 (`ConcurrentModificationException`) | |
| 2026-12-03..05 | D2 (zwrotka `saveList`), A4 (`Calendar`, obs. 240, ~12-04/05), B2 (~12-05) | |
| 2026-12-06 | C5 (`additionalDateRange`) | |
| 2026-12-07..09 | E5 (RMI, 12-07), C6 (OOM, do 12-09), C3 (grupowanie, 12-08/09), C4 (obcięcie wyników, 12-09) | |
| 2026-12-08..10 | E9 (dynamiczna konfiguracja), F5 (dwa konteksty Springa, ~12-10) | |
| 2026-12-17 | F8 (pierwszy start na pustej bazie) | |
| ? | B6, B7, D*, F4 (zad. 278), F9 (zad. 232), G1, G2, G3, E2 (zad. 245), E8 | daty z `TASK.md` |

Uwaga: wpis z 2026-10-26 jest wcześniejszy niż istniejący wpis o poziomach logowania (2026-10-27). Oba są poprawne chronologicznie.

## Proponowana kolejność publikacji (10 najmocniejszych)

1. A1 Zator, którego baza nie widzi (14 h przestoju importu).
2. B1 Eksport do Excela: z 18 minut do 30 sekund, a winowajcą nie był POI.
3. C3 Grupowanie po polu tekstowym z 27 s do 1,4 s.
4. E5 Zapytania zdalne wiszące 2 minuty (porty RMI w Kubernetesie).
5. A4 Cicho brakujące dokumenty w indeksie (współdzielony `Calendar`).
6. E1 Sesje w klastrze za load balancerem.
7. B4 Import 22 mln spraw: ogranicza opóźnienie zapisu, nie CPU.
8. C6 Jedno zapytanie grupujące wyłączyło klaster (OOM koordynatora).
9. D1 N+1 w Hibernate, którego `JOIN FETCH` nie naprawił.
10. F4 SIGTERM, którego bash jako PID 1 nie słyszy.

Seria o imporcie (A1–A7) najlepiej wychodzi jako cykl 5–7 odcinków.

## Seria A: zatory, wyścigi i ciche błędy przy imporcie dużych danych

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ A1 | Zator, którego baza nie widzi: monitor JVM w parze z blokadą wiersza | Import stanął na ok. 14 h, PostgreSQL nie zgłosił zakleszczenia, procesy żyły. `synchronized` trzymany w transakcji z blokadą wiersza. Obejście `tryLock` 30 s, naprawa: kolejność blokad, blokada na wierszu typu. Cztery zatory (15,4 h) → 0. | 263, obs. 230 | P | zrzut wątków węzła 2 istnieje (`TASK.md` 263, linie 449/450 w `TypeCaseLogic.update`); sprzeczny zapis w procedurze importu poprawiony 2026-12-23. Pełnego cyklu nie odtworzono na prawdziwej bazie pod obciążeniem |
| ✅ A2 | Jak znaleźć korzeń łańcucha blokad w PostgreSQL | `idle in transaction`, `pg_blocking_pids`, `pg_terminate_backend`; próg 10 min bez postępu i zrzut wątków przed zdjęciem zatoru. | procedura importu, 263 | P | praktyczny odcinek towarzyszący A1 |
| ✅ A3 | Kolizje przedziałów sekwencji: gdy asynchroniczny zapis gubi relacje | 5826 błędów `duplicate key` w relacjach podrzędnych; przedział 10 000 nakładał się na przedziały innych węzłów (`SequenceIntervalOptimizer`). Test jednostkowy z symulacją dwóch węzłów. | 263 | P | |
| ✅ A4 | Współdzielony `Calendar` w wielowątkowym indeksowaniu | W indeksie brakowało 19–45 dokumentów, za każdym razem innych; 40 braków = 40 wpisów `ArrayIndexOutOfBoundsException`. Po poprawce komplet 21 992 610 dokumentów i 0 pominięć. Błędy ginęły w logu rotowanym co 1 MB. | obs. 240, 257 | P | przegląd pozostałych wspólnych `Calendar` jeszcze do zrobienia |
| ✅ A5 | Dlaczego jeden import utworzył 1994 wersje typów | To samo pole raz jako wartość, raz jako lista przełączało definicję; wersja typu jako nadzbiór pól; po zmianach 756, potem ok. 190 wersji. | 263, obs. 233 | P | zastąp nazwy typów ogólnymi („typ A”) |
| ✅ A6 | `ConcurrentModificationException` w puli wątków, który zostawiła poprzednia optymalizacja | Cache podtypu iterowany i uzupełniany równolegle; cztery bloki `synchronized` bez zapytań w środku. | obs. 230, 237 | P (korelacja) | efekt potwierdzony korelacją, bez logów serwera |
| ✅ A7 | Zakleszczenie przy równoczesnym starcie węzłów: HTTP wewnątrz transakcji | Transakcja z blokadą czekała na wywołanie HTTP do węzła, który czekał na tę transakcję. Poprawka: wywołanie po `commit`, ponowienie operacji. Test A/B: 29 s `idle in transaction` → 0 s. | 236, obs. 166 | P | |
| ✅ A8 | Test, który padał „czasem”: wyścig aktualizacji typu i odbiorcy JMS | Flaga odświeżenia rejestru ustawiana asynchronicznie; teraz lokalnie po zatwierdzeniu transakcji. | obs. 141 | P | krótki |

## Seria B: mierz, zanim uwierzysz

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ B1 | Eksport do Excela: z 18 minut do 30 sekund | Hipoteza „winny jest zapis POI” upadła (zapis 5–6,5 s). Prawdziwe koszty: `COUNT` i `OFFSET` na każdej stronie, ponowne wykonywanie zapytania Lucene, rosnący auto-flush Hibernate. Wynik: widok 60,7 → 10,2 s, sprawy xlsx 22–37 s. Strona z głębi widoku 540–570 → 30–100 ms dzięki paginacji po kluczu. | 219 | P | jeden klaster testowy; może być dwa odcinki (diagnoza, paginacja po kluczu) |
| ✅ B2 | Pomiar, który się mylił: skąd wzięło się „41 z 41 różnych wyników” | Opcja `MAX_HITS` nie docierała do serwera (czyta tylko z pliku), limit zostawał 10 000. Po poprawce 39 OK i 2 różne, po `maxHits` 1 000 000 komplet zgodny. | obs. 243, 244 | P | |
| ✅ B3 | „Duplikaty w indeksie”, których nie było | `fieldMetricQuery` liczy także usunięte, nieskalone dokumenty. Odczyt bezpośredni: 0 duplikatów. | obs. 201 | P | |
| ✅ B4 | Import 22 mln spraw: ogranicza opóźnienie zapisu, nie CPU | Spraw/s: NFS ok. 200/270/294 (1/2/3 węzły), dysk lokalny 337–384. Po usunięciu NFS nic nie jest nasycone; `synchronous_commit` w granicach rozrzutu. Strojenie PostgreSQL bez zysku i `OOMKilled`. | 257, procedura importu | P | pojedyncze przebiegi bez izolacji zasobów; usuń nazwy węzłów | **Przepisany 2026-12-23 na wpis o sześciu przebiegach (z serii `przebieg-importu-22-mln`), slug z datą 12-06.**
| ✅ B5 | Terracotta: 13–15 ms na Windowsie i 0,3–0,9 ms na Linuksie | Pomiary cache klastrowego na stacji deweloperskiej mylą; wnioski mierz na Linuksie. | 118, 226 | P | usuń nazwę hosta serwera |
| ✅ B6 | Test, który kłamał: współdzielona mapa w makiecie | To samo zapytanie w 8 wątkach dawało 37 albo 0 trafień; winna była makieta, produkcja była bezpieczna. | obs. 259 | P | |
| ✅ B7 | Lucene 7.5 → 9.12.3: co pomiar na 22 mln dokumentów wykazał | Brak wykazanej różnicy wydajności (sumy planów 16,9 vs 17,2 s, ale inne zestawy i dane). Uzasadnienie migracji to wsparcie. | 257, 191 | P (brak różnicy) | rozstrzygnąłby indeks 7.5 z tej samej bazy |

## Seria C: wydajność i bezpieczeństwo zapytań Lucene

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ C1 | Kolejność planu zapytania wybrana pomiarem: sondy liczności i kalibracja progu | Pomyłki optymalizatora kosztowały do 4,9× (tryb automatyczny). 39 z 41 zapytań w kryterium (było 28), suma 48,6 → 6,4 s. | 119, 171, podsumowanie końcowe | P | jedno zapytanie nadal z „żalem” 3,9; usuń nazwy zapytań i miejscowości |
| C2 | Wspólny czytnik indeksu zamiast otwierania go na każde żądanie | Zapytania lekkie 105 → 15 ms; p95 pulpitu 6 paneli 2,0/2,9/4,5 → 1,2/1,6/2,0 s. | 39, 119 | P | |
| ✅ C3 | Grupowanie po polu tekstowym: 27 s → 1,4 s | Pole bez rozróżniania wielkości liter ma DocValues małymi literami, oryginał tylko w polu zapisanym, więc silnik czyta stored fields (97 s). `lucene.query.groupby.codefields`: 1,4 s przy tym samym wyniku. Pułapka pomiaru: cache wyników ignoruje `cacheUsage=NONE`. | obs. 262, 119, 268 | P | pomiar na 22 mln potwierdzony |
| ✅ C4 | Wynik, który wygląda na kompletny: ciche obcięcie i dwa limity `maxHits` | `count(1)` zwracał 500 000 przy 550 980 trafieniach. Pola `truncated`, `totalHits`, błąd „Agregacja przerwana”. Efektywny limit = min(`maxResults` lub `mercury.query.maxHits`, `lucene.query.maxHits`). | 119 (W1), obs. 247, 251 | P | limit 1000 kluczy JOIN: DS |
| ✅ C5 | `additionalDateRange` niczego nie zawężał | `(zapytanie) +zakres`: zapytanie opcjonalne w składni Lucene. Poprawka `+(zapytanie) +zakres`; 244 sprawy zamiast 3. | obs. 248 | P | dotyczył każdego klienta API z tym parametrem |
| ✅ C6 | Jedno zapytanie grupujące wyłączyło klaster: OOM koordynatora | `maxResults=10 000 000` wyczerpało stertę; sonda liveness zabiła węzeł, reszta przestała odpowiadać. Agregacja w kolektorze, `maxgroups`, `-XX:+ExitOnOutOfMemoryError`. 105 s → 29,3 s z częściami zdalnymi. | obs. 257, 261, 263 | P | decyzje o `maxgroups` należą do autora |
| ✅ C7 | Co naprawdę przyspieszyło przekazywanie dokumentów Lucene w klastrze | Czas do spójnych indeksów 826 → 322 ms (paczka 100), 1654 → 549 ms (3 × 100); wcześniej wersja pośrednia wydłużała o ok. 70%. | 229, 226 | P | zysk CPU odbiorców niezmierzony |
| ✅ C8 | Indeksowanie hurtowe nie może zagłodzić zmian bieżących | Bufor 200 tys. wpisów opóźniał zmianę bieżącą o 9–89 s. Osobny bufor hurtowy, paczka bieżąca pierwsza. | 114 | P | ekstrapolacja dla 1 mln to przypuszczenie |
| ✅ C9 | Budowa indeksu na NFS: 160 spraw/s, lokalnie 2700 | Wątki czekają na jeden zamek `IndexWriter` (fsync małych segmentów). Budowa lokalna, potem kopia (70 s na trzy wolumeny). | procedura importu, 257 | P | |

## Seria D: Hibernate i JPA

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ D1 | N+1, którego `JOIN FETCH` nie naprawił | Cache zapytań plus encje `@Cacheable(false)` dawały lawinę odczytów. 3258 zapytań → 3, `findByIdList(1000)` 1000 → ok. 25 zapytań (656 → 83 ms). | analiza JOIN FETCH, 049 | P | na bazie testowej; częstość w produkcji nie badana |
| ✅ D2 | Zwrotka, której nikt nie czyta: 40% odczytów w imporcie na budowę odpowiedzi `saveList` | `maxResults=0` pomija odpowiedź; usunięcie `Thread.sleep` (dolna granica 48 ms). 1 sprawa 48 → 13 ms, 100 spraw 51 → 23–27 ms, okno ładowania −15,5%. | 267 | P | w tym samym imporcie wyłączono cache L2, więc udziału nie wyodrębniono |
| ✅ D3 | Kopia encji, która ładowała leniwie całą historię (−41%) | Profil JFR wskazał `Case.fullCopyTo` (57% zapisu z odwołaniami). 305 → 180 ms. | podsumowania 2026-12-02, 12-03 | P | źródło tylko podsumowania dzienne |
| ✅ D4 | Pułapki zbiorczego zapisu: seria małych wygranych (120 → 250 spraw/s) | Zbiorcze „ostatnie zmiany” zamiast JMS na sprawę (−18%), tryb `COMMIT` w wątkach (−38%), odczyty `IGO_DA_TYPEPARAMETERS` 10 759 → 221. | podsumowanie 2026-11-19 | P | |

## Seria E: klaster

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ E1 | Sesje w klastrze za load balancerem | Replikacja sesji Tomcata z własnym `FormAuthenticator`; `ip_hash` odrzucony (użytkownicy techniczni z jednego adresu), Redis odrzucony (0/36, 24/36, 12/36). | 227, 056 (obs. 170) | P | wylogowanie i wygasanie sesji nietestowane |
| ✅ E2 | Panele administracyjne za load balancerem: dlaczego strona migała | Stan monitora jest per węzeł; przypięcie parametrem `n=` i ciasteczkiem. Pułapka aktualizacji: skrypt tworzy konfigurację nginx tylko przy pustym woluminie. | 245, 056 (obs. 171) | P | seria z E1 |
| ✅ E3 | `too many clients already`: ile połączeń potrzebuje klaster | Zasada: `max_connections` ≥ liczba węzłów × suma `maxTotal`. Pule 140/40/20 (1 węzeł), 120/40/20 (2), 85/25/15 (3 węzły, limit 400). | postgresql-max-connections-klaster, 226 | P | |
| ✅ E4 | Cache Ehcache w klastrze, który niczego nie współdzielił; klucz zależny od `hashCode()` enuma | `clustered-store` bez zasobu nic nie współdzieli; `CustomExpiryPolicy` przedłużała wpis przy odczycie; `hashCode()` enuma inny w każdej JVM. | 118 | P | dwa odcinki do rozważenia |
| ✅ E5 | Zapytania zdalne wiszące 2 minuty: porty RMI w Kubernetesie | Port 1099 nie był w Service, losowy port eksportu, tworzenie proxy blokowało singletony Springa. Date Metric 3,9 s. | obs. 256 | P | wcześniejsze „wdrożone” z `-D` było nieprawdą: biblioteka ignorowała wartość |
| ✅ E6 | Dwóch MASTER-ów w klastrze: brakujący Virtual Topic w obrazie ActiveMQ | Kolejki `Consumer.<węzeł>.VirtualTopic.*` nie dostawały bicia serca. Eksperymenty: wildcard w `forwardTo` → `StackOverflowError`, `selectorAware=true` gubi wiadomości offline. | 082, podsumowania 11-02, 11-05 | P | |
| ✅ E7 | Backup i restore indeksu w klastrze: węzeł w konserwacji i pułapka `proxy_next_upstream` | Znacznik SCN w commitach Lucene, trwały wybór katalogu, odrzucanie paczek JMS na czas operacji; nginx i POST: wybrano `http_503 non_idempotent`. | hgdb-utils-011, 211c (obs. 198–200) | P | dwa odcinki do rozważenia |
| E8 | Failover Ehcache: nowy aktywny serwer jest, ale węzły się nie połączyły | Przejęcie w 5–7 s, dzierżawa 15 s wygasa; poprawna postać adresu `terracotta://h1:9410,h2:9410/clustered`. | obs. 245 (zad. 018), 257 | **DS** | poprawki i powtórki testu jeszcze nie ma: nie publikować, dopóki nie zostanie potwierdzone |
| ✅ E9 | Dynamiczna konfiguracja w bazie: dlaczego `NODE_NAME` ma wartość `*`, a nie `NULL` | Klucz złożony, `NULL` w kluczu zawodzi w PostgreSQL, MySQL i Oracle. Kolejność: wiersz węzła, `*`, `-D`, plik, domyślna. | 272, obs. 264 | P | |

## Seria F: platforma, kontenery, Kubernetes

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ F1 | Java 17 i Lucene 9: lista pułapek migracji | `jaxb-runtime` dla Ehcache 3.10.8, `jakarta.jms-api` 2.0.3 dla ActiveMQ 5.19, `ExactTotalHitsSearch` (dokładna liczba trafień tylko do 1000), indeksów 7.x nie da się otworzyć (przebudowa z bazy). | 191, 256, 257 | P | `StandardAnalyzer` bez domyślnych słów pomijanych: do sprawdzenia w wynikach |
| ✅ F2 | Terracotta na Javie 17: kit 3.10.8 jako most | Kit działa na Javie 8 i 17, aktywuje się bez licencji; zmiana modelu konfiguracji (`cluster.cfg`, `config-tool activate`). | 256 | P | licencja zamknięta decyzją autora 2026-11-25 (TPL 2.0, kit bez zmian, `legal/` w obrazach); w tekście bez porównania wydajności z 3.6.1 (nie mierzono) |
| ✅ F3 | Pakiet po aktualizacji bibliotek: stare jary w `lib` | Ant nie nadpisuje plików o innej nazwie; klient Terracotty 5.5.1 kontra serwer 5.9.5. | 256 | P | zbieżne z poprawką `clean` w `mercury-cmd` |
| ✅ F4 | SIGTERM, którego bash jako PID 1 nie słyszy | Pod zamykany po 31 s (SIGKILL); `trap` po `case`, do którego skrypt nie dochodził. 31 s → 7 s; ta sama wada w obrazach LB, POI i LDAP (16 s i kod 137 → 1 s i kod 0). | 278, obs. 267 | P | usuń nazwy węzłów i rejestrów |
| ✅ F5 | Dwa konteksty Springa w jednej aplikacji | Każdy bean dwa razy; kontenery JMS 24 → 12. | 276, obs. 265 | P | zamykanie aplikacji nietestowane |
| ✅ F6 | Obraz na JDK 8, pakiet na bajtkodzie 17 | Wydany pakiet 3.0.4.46, obraz JDK 8, węzły nie wstawały. | podsumowanie 2026-11-26 | P | krótki |
| ✅ F7 | Pułapki obrazu Docker: `upload` należący do root, indeks „zainicjowany” plikiem licencji | UID 1000 vs katalog po `VOLUME`; `initLucene` bierze niepusty katalog za gotowy; limit deskryptorów. | podsumowanie 2026-11-05 | P | |
| ✅ F8 | Pierwszy start na pustej bazie: indeks, który nie istnieje | `--skip-without-schema` z `createEmptyIndex`; dwie nieudane wersje; lekcja o teście na świeżej kompozycji. | 279 | P | |
| ✅ F9 | PostgreSQL 14 → 17 przed końcem wsparcia | Test dymny na 17.11 i 18.6, jawne `PGDATA`, sterownik 42.7.14. Poprawy nie przypisuj PostgreSQL 17 (rozrzut ok. 20%). | 232 | P | migracja chartu Helm nietestowana |

## Seria G: API, konfiguracja, bezpieczeństwo

| # | Tytuł roboczy | Problem i lekcja | Źródło | Pewn. | Uwagi |
|---|---|---|---|---|---|
| ✅ G1 | Cicha utrata danych przy zmianie przestrzeni nazw XML: kontrola wersji węzłów | Odbiorca starej biblioteki pomijał elementy bez błędu; `mercury.node.version.check`. | wydanie 3.0.4.2, 133 | P | zmiana zachowania w klastrach HA do sprawdzenia po wdrożeniu |
| ✅ G2 | Pole, którego flaga nic nie robiła: `valueIsNullIfFieldNotExisisInRequest` | Flaga była w DTO i dokumentacji, serwer jej nie czytał. | 056 | P | zgłoszenie pierwotne zawiera dane klienta: nie cytuj |
| ✅ G3 | NPE z zamienionego warunku w getterze formatu daty | Kopiuj-wklej i zależność od kolejności wywołań. | 234 | P | na serwerze nie odtworzono; krótki |

## Pomijam (celowo)

- Nexus: niekompaktowany blobstore i wysyłka obrazów (infrastruktura wewnętrzna, mała wartość dla czytelnika).
- Failover Ehcache (E8) do czasu poprawki i powtórki testu.
- Pozycje stricte organizacyjne i plany bez wyniku.

## Pokrycie istniejących wpisów

Na blogu są już: zmiana poziomów logowania bez restartu, wpis powitalny oraz aktualizacja z wydania 2021 (artykuł dla klientów). Tematy dynamicznego logowania i podsumowania zysków wydajności nie wymagają duplikatu.

## Status: wpisy napisane (2026-12-22)

✅ done: 48 nowych wpisów (en + pl; razem z dwoma wcześniejszymi 50 plików 2026-* w katalogu) w `blog/` i `i18n/pl/docusaurus-plugin-content-blog/` (docusaurus, gałąź `hgdb-279`, niezatwierdzone). Pozycja C2 weszła do wpisu C1, E4 rozbito na dwa wpisy (E4a, E4b). Nie napisano E8 (do sprawdzenia). G4 usunięto decyzją autora. Zbudowanie strony (`docusaurus build`) i commit zostają po stronie autora.

Chronologia opublikowanych slugów (data zdarzenia):

- 2026-10-18-Silent-data-loss-after-XML-namespace-change-node-version-check
- 2026-10-26-Query-plan-chosen-by-measurement
- 2026-10-27-Logging-levels-at-runtime
- 2026-11-02-Bulk-indexing-must-not-starve-current-changes
- 2026-11-02-Query-cache-turns-JOIN-FETCH-into-N-plus-1
- 2026-11-02-Race-between-type-update-and-JMS-listener
- 2026-11-03-Cache-key-that-differed-in-every-JVM-enum-hashCode
- 2026-11-03-Ehcache-cluster-that-shared-nothing
- 2026-11-03-Terracotta-latency-Windows-vs-Linux
- 2026-11-05-Docker-image-traps-upload-owner-index-init-file-descriptors
- 2026-11-05-too-many-clients-already-how-many-connections-a-cluster-needs
- 2026-11-05-Two-MASTER-nodes-the-ActiveMQ-image-had-no-Virtual-Topic
- 2026-11-06-PostgreSQL-14-to-17-before-end-of-support
- 2026-11-06-What-really-sped-up-Lucene-document-handoff-in-a-cluster
- 2026-11-11-NPE-from-a-swapped-condition-in-the-date-format-getter
- 2026-11-13-Deadlock-when-nodes-start-together-HTTP-inside-a-transaction
- 2026-11-13-Login-fails-behind-a-load-balancer-session-replication
- 2026-11-17-Admin-page-flickers-state-per-node
- 2026-11-17-Flag-that-did-nothing-valueIsNullIfFieldNotExisisInRequest
- 2026-11-19-Bulk-save-pitfalls-120-to-250-cases-per-second
- 2026-11-19-Excel-export-from-18-minutes-to-30-seconds
- 2026-11-21-Duplicates-in-the-index-that-did-not-exist
- 2026-11-21-Index-backup-and-restore-in-a-cluster-three-traps
- 2026-11-24-Stale-jars-in-lib-after-a-library-upgrade
- 2026-11-25-Java-17-and-Lucene-9-migration-pitfalls
- 2026-11-25-Terracotta-3-10-8-on-Java-17-a-bridge-kit
- 2026-11-26-Index-build-on-NFS-160-cases-per-second-locally-2700
- 2026-11-26-JDK-8-image-with-a-Java-17-package-nodes-did-not-start
- 2026-11-29-Finding-the-root-of-a-lock-chain-in-PostgreSQL
- 2026-11-29-Stall-the-database-cannot-see
- 2026-12-01-Sequence-interval-collisions-lose-relations
- 2026-12-02-Entity-copy-that-lazily-loaded-the-whole-history
- 2026-12-02-Why-one-import-created-1994-type-versions
- 2026-12-03-ConcurrentModificationException-left-by-an-optimization
- 2026-12-06-Importing-22-million-cases-from-25-hours-to-5-4
- 2026-12-05-Lucene-7-to-9-what-the-measurement-showed
- 2026-12-05-Response-nobody-reads-saveList
- 2026-12-05-Shared-Calendar-silently-drops-documents-from-the-index
- 2026-12-05-The-measurement-that-was-wrong
- 2026-12-06-Optional-clause-additionalDateRange-narrowed-nothing
- 2026-12-07-Remote-query-parts-hanging-for-2-minutes-RMI-ports-in-Kubernetes
- 2026-12-08-One-grouping-query-took-down-the-cluster
- 2026-12-08-Test-that-lied-shared-map-in-a-mock
- 2026-12-08-Why-NODE_NAME-is-a-star-and-not-NULL
- 2026-12-09-Grouping-by-a-text-field-from-27-s-to-1-4-s
- 2026-12-09-Result-that-looks-complete-silent-truncation
- 2026-12-13-Two-Spring-contexts-in-one-application
- 2026-12-15-SIGTERM-that-bash-as-PID-1-does-not-hear
- 2026-12-17-First-start-on-an-empty-database-the-index-that-did-not-exist
- 2026-12-22-Upgrade-from-the-2021-release
