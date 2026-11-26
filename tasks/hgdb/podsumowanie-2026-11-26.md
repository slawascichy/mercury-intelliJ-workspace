# Podsumowanie 2026-11-26

Dzień upłynął na zadaniu **257** (test porównawczy dla indeksu Lucene 9). Zrobiliśmy cały **etap 0** (narzędzie `mercury-lu2hgdb`), załadowaliśmy dane INEA (zanonimizowane) do `mercury-db` na klastrze, zmierzyliśmy zapis, dodaliśmy **wstrzymanie indeksowania na czas importu** i zbudowaliśmy indeks Lucene 9 z bazy dla 318 865 spraw. Nic nie jest zacommitowane (commity robi autor).

## Zrobione

- **`mercury-lu2hgdb` (`mercury-cmd`, gałąź `hgdb-257`):**
  - Moduły `lu2hgdb-api`, `-core`, `-lucene7`, `-lucene9`, `-load`, skrypt `lu2hgdb.sh`, 47 testów.
  - Odczyt indeksu INEA 3.0 (Lucene 7.5.0, 22 028 880 dokumentów), korzenie i podsprawy, status sprawy z `mrc_status`.
  - Anonimizacja domyślnie włączona: `Fpe`, maskowanie tylko ASCII, `JsonMixer` (nazwy pól i struktura JSON zostają), PESEL, deterministyczna z kluczem.
  - Raport w Markdown (`--report`), próbka po haszu korzeni (`--root-from`, `--root-fraction`), części ZIP z manifestem (`--zip-out`, 10 000 spraw na część).
  - Ładowarka `lu2hgdb-load` (ścieżka jak w `mercury-client`: `save` i `saveList`), pomijanie pustych korzeni i podspraw.
- **Dane w klastrze:** baza `mercury-db` ma **318 865 spraw** (faza 1 oraz zbiory testowe do pomiarów).
- **Pomiary zapisu** (spraw na sekundę, pojedyncze przebiegi, bez pełnej izolacji zasobów hosta):

  | Układ | 1 węzeł | 2 węzły | 3 węzły |
  |---|---|---|---|
  | PostgreSQL na NFS | ok. 200 | 270 | 294 |
  | PostgreSQL na dysku lokalnym worker4-ai | | 337 | |
  | j.w. z `synchronous_commit=off` | | 358 | 384 |
  | j.w. z wstrzymanym indeksowaniem | | | 362 |

  Wniosek: NFS dla bazy był częścią wąskiego gardła, ale po jego usunięciu nic nie jest nasycone (CPU PostgreSQL ok. 78% wolnego, węzły 60–86%). Ogranicza latencja zapisu, więc więcej węzłów prawie nie pomaga. `synchronous_commit` ma wpływ w granicach rozrzutu.
- **Wstrzymanie indeksowania na czas importu:**
  - `mercury`: `CaseIndexHold` (przełącznik `MercuryConfig.setLuceneIntegration`, w pamięci węzła), bezpiecznik w `CaseIndexSecretarySingleton.wakeup()` i `breakCurrentWork()`, REST `startHold` i `stopHold` w `LuceneIndexBackupExtRest`, pole `indexingHeld` w `getBackupState`.
  - `mercury-cmd`: polecenia `index-hold` (`ih`) i `index-release` (`irl`), komunikaty en i pl.
  - Sprawdzone na klastrze: przy wstrzymaniu bufor nie rośnie, sekretarz stoi.
  - Pierwszy projekt (własna flaga i opróżnianie bufora) odrzuciłem po uwadze autora: istniejąca flaga integracji z Lucene już pilnuje zapisu do bufora (`CaseChangesRegistry`).
- **Budowa indeksu z bazy:** `generate-lucene Case` w podzie node1, **318 865 dokumentów, `CheckIndex` bez problemów, 79 MB, ok. 2,5 minuty**, na lokalnym dysku poda (`/tmp/gen`). Na NFS ta sama budowa dawała 160–176 spraw/s niezależnie od liczby wątków, bo wątki czekały na jeden zamek `IndexWriter` (fsync małych segmentów na NFS). Indeks skopiowany na wolumeny trzech węzłów (stary jako `Case.old257`).
- **`mercury-docker` (gałąź `hgdb-257`):** wspólny wolumen kopii `mercury-lucene-backup` w chartach i kompozycjach docker, skrypt `bin/copy-lucene-index.sh` (index-backup i index-restore), opisy w `docs/moduly/mercury-docker.md`. Nie wdrożone na klaster.
- **Poprawka Javy 17 w `mercury-docker`:** `Dockerfile` (`JAVA_VERSION 17.0.21.1+2`, `JAVA_PACKAGE OpenJDK17U-...`) i `docker-init-config/apache-tomcat/bin/setenv.sh` (bez `-d64` i rotacji logu GC, `-Xlog:gc*`, `-Djava.locale.providers=COMPAT`). Komentarz w `bin/release/upload-packages.sh`. Pakiet 3.0.4.46 miał bajtkod Javy 17, a obraz JDK 8, więc węzły nie wstawały.
- **Dokumentacja:** sekcja o kopiowaniu indeksu w `Kubernetes_installation.mdx` (en i pl), obserwacja 221 (metoda REST `loadAsXML`), zapis w `TASK.md` zadania 257, `docs/moduly/mercury-docker.md`.
- **Pamięć:** kryterium anonimizacji autora.

## Wydania i obrazy

- Wydania lokalne autora: `mercury` **3.0.4.47**, `mercury-cmd` **3.1.4.23**.
- Obraz `nexus.scisoftware.local:5000/ibpm/mercury:mercury-hgdb-3.0.4.47` (JDK 17, z Dockerfile z repo po poprawce, pakiet z lokalnego wydania).
- W Nexusie zostały tagi testowe: `mercury-hgdb-3.0.4.46` (**wadliwy, JDK 8**), `3.0.4.46-j17`, `3.0.4.46-j17-hold`.

## Stan klastra `mercury-cluster`

- `mercury-node1..3` na obrazie 3.0.4.47, wdrożone przez `kubectl set image` (bez `helm upgrade`), wszystkie 1/1. Pody rozeszły się po workerach inaczej niż wcześniej.
- **Tymczasowe zmiany, które zniknęłyby po `helm upgrade`:** Postgres na `hostPath` `/var/lib/hgdb/postgres-db` na `k8s-worker4-ai` (kopia oryginału: `~/k8s-test/backup-257/postgres-db-deploy.yaml` na masterze), `synchronous_commit=off`, obrazy węzłów. Wersja chartu nadal wskazuje NFS i stary obraz.
- Bufor zmian indeksu, bufor hurtowy i archiwum obcięte (kopii nie ma, indeks zbudowany od zera). Wstrzymanie indeksowania zdjęte (restart zerował flagę), sekretarz działa na pustym buforze.
- Indeks Lucene 9 (318 865 dokumentów) na wolumenach wszystkich węzłów.

## Decyzje autora

- Zapis tylko do `mercury-db` na klastrze (nie lokalnie), pomiary traktować orientacyjnie (brak izolacji zasobów hosta).
- Wstrzymać indeksowanie na czas importu, indeks zbudować na końcu z bazy i skopiować na węzły (sekretarz nie ma co przetwarzać).
- **Generowanie indeksu lokalnie, potem kopia na NFS** (wchodzi do procedury).
- Nie robić `helm upgrade` w trakcie eksperymentu, tylko `kubectl set image` na `mercury-nodeX` (żeby nie stracić tymczasowych ustawień bazy).
- Dla bazy lokalny wolumen wiąże ją z jednym workerem: rozwiązanie tymczasowe, docelowo dwa pody bazy z replikacją. Przy 22 mln spraw baza będzie duża (ok. 1,4–1,5 KB na sprawę, plan 40–50 GB).

## Otwarte

- **Autor:** commity i push gałęzi `hgdb-257` (`mercury`, `mercury-cmd`, `mercury-docker`, docusaurus, ten workspace), usunięcie lub zignorowanie wadliwego tagu `ibpm/mercury:mercury-hgdb-3.0.4.46`, tłumaczenia komunikatów `index-hold` i `index-release` (es, fr, ko, de przez `localization-project`).
- **Zmiana API:** po dodaniu `startHold` i `stopHold` trzeba uzupełnić klucze `openapi-docs_*.properties` według `openapi-doc-report.txt`.
- **Niezweryfikowane:** czy węzły zwracają wyniki z nowego indeksu (sprawdzono tylko brak błędów przy starcie i `CheckIndex`), przypadek wstrzymania w chwili, gdy sekretarz pracuje (przerwanie w locie), wymiana indeksu przez `index-backup` i `index-restore` ze wspólnego wolumenu (chart nie wdrożony).
- **Ślady w bazie:** 600 spraw próbnych (pilot) załadowanych bez statusu (wszystkie `A`), mogą dublować część korzeni z fazy 1. Usunięcie wymaga zgody autora.
- **Zadanie 211b:** bez zmian (załączniki OWLK, obserwacje 214 i 215, nazwa produktu, logo, Trial, artykuły o Dockerze, obs. 219, wydanie 3.0.5.x, przycisk „Inwaliduj” token OAuth).
- **Sprostowanie z dnia:** zużycie CPU procesu budowy indeksu podałem na początku błędnie (110% rdzenia), faktycznie było ok. 22%.
