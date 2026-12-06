# CLAUDE.md

Wskazówki dla Claude Code w pracy z tym repozytorium.

## Czym jest to repozytorium

Workspace IntelliJ IDEA dla systemu **Mercury DB (HgDB)**: serwera usług SOAP/REST/RMI do
zarządzania obiektami („sprawami”) na relacyjnej bazie SQL z indeksami Apache Lucene.

To repozytorium **nie zawiera kodu źródłowego**. Zawiera tylko:

- konfigurację `.idea/`, która spina sąsiednie repozytoria git w jeden projekt,
- dokumentację analizy w `README.md` i `docs/`.

Kod leży w sąsiednich repozytoriach. Ścieżki są względne do tego katalogu
(`D:\workspace\git\mercury-intelliJ-workspace`):

| Repozytorium | Ścieżka | Rola | Opis |
|---|---|---|---|
| mercury-lib | `../mercury-lib` | Biblioteki współdzielone: encje, API, DTO | `docs/moduly/mercury-lib.md` |
| mercury | `../mercury` | Serwer: DAO, Lucene, logika, WS, aplikacje WAR | `docs/moduly/mercury.md` |
| hgdb-client-open | `../hgdb-client-open` | Publiczny klient Java (CXF, multi-instancja) | `docs/moduly/hgdb-client-open.md` |
| mercury-client | `../mercury-client` | Biblioteki dla IBM BPM | `docs/moduly/mercury-client.md` |
| mercury-cmd | `../mercury-cmd` | Narzędzia CLI, transfer, pakiet instalacyjny (na GitHubie repozytorium nazywa się `hgdb-utils`, `mercury-cmd` to nazwa historyczna) | `docs/moduly/mercury-cmd.md` |
| mercury-docker | `../mercury-docker` | Obrazy Docker, kompozycje, Helm | `docs/moduly/mercury-docker.md` |
| docusaurus-hgdb | `../scisoftware-webpage/docusaurus-hgdb` | Serwis hgdb.org (submoduł git) | `docs/moduly/docusaurus-hgdb.md` |

Zanim zaczniesz analizę, przeczytaj `README.md` i `docs/architektura.md`. Zawierają mapę
modułów, zależności i kolejność budowania. Opisy w `docs/moduly/` są aktualne na dzień
ich utworzenia. Przed oparciem się na nich sprawdź w POM-ach, czy stan się nie zmienił.

## Zasady pracy

- **Nie modyfikuj sąsiednich repozytoriów bez wyraźnej prośby.** Domyślnie tylko je czytaj,
  a zmiany wprowadzaj w tym repozytorium (dokumentacja, `.idea/`).
- Nie commituj bez prośby. Domyślna gałąź: `main`. Lokalnie pracuje się na `master`.
- Pliki `.idea/*.xml` zmienia też IntelliJ. Nie nadpisuj ich bez sprawdzenia, co jest
  w nich obecnie.
- W sąsiednich repozytoriach pomijaj katalogi `target/`, `repo/` (lokalne repozytoria Maven),
  `node_modules/`, `.history/`, a także rozpakowane serwery w `mercury/mercury-server`
  i `mercury-cmd/mercury-install-package/bin`. Zawierają one tysiące obcych plików.
- Powłoka to PowerShell 5.1 na Windows. Pliki są w UTF-8, więc przy czytaniu ustaw
  `[Console]::OutputEncoding=[Text.Encoding]::UTF8` i `Get-Content -Encoding UTF8`.

## Dokumentacja – konwencje

- Język polski, krótkie zdania, strona czynna.
- Struktura pliku modułu (`docs/moduly/<repo>.md`): tabela metadanych (lokalizacja, GAV,
  Java, opis z POM), tabela modułów (moduł, nazwa, pliki Java main/test, pakiety, opis),
  diagram `mermaid` zależności, stos technologiczny, budowanie, na końcu linia `Źródło: …`.
- Moduły spoza reaktora Maven oznaczaj ⚠️.
- Spostrzeżenia i propozycje zmian dopisuj do `docs/obserwacje.md` z kolejnym numerem. Ostatnio nadany numer jest w
  `docs/obserwacje_counter.txt` (jedna liczba): odczytaj go, nadaj numer plus 1 i od razu zapisz nowy numer w tym pliku.
  Numeracja jest ciągła i nie zależy od kolejności wierszy ani sekcji; nie szukaj maksimum w `obserwacje.md` ani w archiwach
  `docs/obserwacje_poprawione_stan_na_<data>.md` (liczbę można sprawdzić tylko kontrolnie). Nowe obserwacje z nowego zadania
  wpisuj do **własnej sekcji** `## <temat> (zadanie N, RRRR-MM-DD)` na końcu pliku, z nagłówkiem tabeli jak w pozostałych
  sekcjach, a nie do ostatniej istniejącej tabeli; obserwacje z kolejnych zadań nie mają zbierać się w jednej długiej tabeli.
  Zrealizowane oznaczaj ✅, zamiast je usuwać. Znacznik ✅ stawiaj na początku **ostatniej kolumny** wiersza
  („Propozycja”), przed jej opisem, a potem data i krótki opis wykonania. Komórki z numerem nie zmieniaj. Nie dodawaj
  kolumny statusu. Obserwację wycofaną (np. wpisaną przez pomyłkę) oznacz ❌ w tym samym miejscu, z datą i powodem wycofania,
  i też jej nie usuwaj. Nowy wiersz dopisuj na końcu odpowiedniej tabeli, z tą samą liczbą kolumn co sąsiednie wiersze.
- **Archiwizacja obserwacji** (polecenie „archiwizacja obserwacji”, `.claude/commands/archiwizacja-obserwacji.md`): wiersze z ✅
  i ❌ przechodzą z `obserwacje.md` do nowego pliku `docs/obserwacje_poprawione_stan_na_<data>.md` (numery i treść bez zmian),
  a w `obserwacje.md` zostają tylko nierozwiązane i rozwiązane częściowo. Robi to `tools/archiwizuj_obserwacje.py`.
  Odwołania do numerów w plikach `tasks/` są historyczne i nie są poprawiane; numer spoza `obserwacje.md` szukaj w archiwach.
- Po dodaniu pliku w `docs/` dodaj link w `README.md` (tabela repozytoriów i sekcja „Dokumentacja”).
- Opisuj tylko to, co da się zweryfikować w POM-ach, kodzie lub README. Wnioski
  niepotwierdzone oznaczaj jako przypuszczenie.

## Budowanie (skrót)

Kolejność: `mercury-lib` → `mercury` → `hgdb-client-open` → `mercury-client` / `mercury-cmd`.

```bash
# mercury-lib
mvn clean install -Dmercury.static.version=<wersja> -Ddatabse.provider=POSTGRESQL -Dmaven.test.skip
# mercury
mvn -U clean install -Dmaven.test.skip=true
# hgdb-client-open
mvn --global-settings repo/settings.xml --settings maven/<user>/settings.xml clean install -Dmaven.test.skip
# docusaurus-hgdb
npm install && npm start
```

Pułapki:

- Właściwość `databse.provider` ma literówkę, zachowaną celowo. Wartości: `POSTGRESQL`
  (domyślna), `ORACLE`, `MYSQL`, `MSSQL`, `HSQL`. Od niej zależy wersja artefaktów encji.
- Każde repozytorium ma własne lokalne repozytorium Maven `<repo>/repo`. Artefakty
  przenosi się między projektami skryptami `install.sh` / `deploy.sh` / `deploy-api.sh`.
- `mercury-client` wymaga chronionych licencją bibliotek IBM BPM/WebSphere. Nie da się go
  zbudować bez lokalnego repozytorium IBM.
- `mercury-client` jest zamrożony (stan od 2026-11-11: wersja `4.0.4.17.1`, rodzic wszystkich modułów
  `4.0.4.17-SNAPSHOT`). `mercury-client-cmd` buduje się osobno (`./install.sh` w jego katalogu).
  Opis budowania jest w `mercury-client/README.md`.
- `mercury-cmd` zależy od wydanych wersji (stan 2026-11-25: `mercury-lib` 3.0.4.28, serwer 3.0.4.45, klient 3.4.28.45), a nie od
  bieżących snapshotów.
- Testy klientów i narzędzi wymagają działającego serwera Mercury DB
  (`src/test/resources-filtered/properties/<user>/test.properties`).
- Testy mają profile użytkowników w `src/test/resources*/properties/<nazwa_użytkownika>`.
  Nazwa pochodzi z właściwości Maven `user` (profil `sci-maven` w `~/.m2/settings.xml`).
  Tu to **`scichy`**. Plik `<user>/test.properties` jest w `.gitignore`, więc istnieje tylko
  lokalnie. Bez katalogu użytkownika testy korzystające z `TstProperties` nie ruszą.
- `mercury-lib`: testy nie wymagają bazy ani serwera. Bazowy `mvn test` (Oracle JDK
  1.8.0_202, `-Ddatabse.provider=POSTGRESQL`) przechodzi do `mercury-ws-dto-api`, gdzie
  3 z 4 testów kończy się błędem (stan z 2026-10-17, gałąź `hgdb-133`).
- `mvn` działa w bashu Cygwin (`D:\cygwin\bin\bash.exe`). Jest też `mvnibm` (Java IBM).

## Indeksy Lucene do testów wydajności

Gotowe indeksy leżą poza workspace, w `H:\mercury` (opis w `README.md`). Najważniejsze:

1. Model wyszukiwania 2.0: archiwum `H:\mercury\20190405_Case.2.0.tar.gz`, rozpakowane: `F:\mercury-indexes\20190405_Case.2.0` (powiązania w starym formacie `subCaseIds`).
2. Model wyszukiwania 3.0 (najbardziej istotny dla bieżących zadań, np. 119): `H:\mercury\20190705_Case_3.0`.

Obok indeksu wygenerowanego testem (`mercury/integrations/lucene/perf-100k`) mają dużą wartość dla pomiarów.
Kopie robocze są na `F:\mercury-indexes` (szybszy dysk niż `H:`). Nie modyfikuj ich. Pracuj na kopii albo wskaż je tylko do odczytu.

## Kontekst

Autor: Sławomir Cichy (Sci Software). Wersję komercyjną dystrybuuje IBPM S.A.
Biblioteki autora używane w projektach (`sccommon`, `ccrto-openapi`, `poi-toolkit`) leżą
w `D:\workspace\git`, ale nie należą do workspace.

## Dozwolone repozytoria kodu

Tylko te repozytoria można przeglądac w ramach wykonywania zadań. Ścieżki są względne do katalogu `D:\workspace\git`:

`MAIN_DIR=D:\workspace\git`

- ${MAIN_DIR}\bpm-security-provider
- ${MAIN_DIR}\ccrto-openapi
- ${MAIN_DIR}\poi-toolkit
- ${MAIN_DIR}\sccommon
- ${MAIN_DIR}\scisoftware-webpage\docusaurus-hgdb
- ${MAIN_DIR}\mercury-intelliJ-workspace
- ${MAIN_DIR}\mercury-lib
- ${MAIN_DIR}\mercury
- ${MAIN_DIR}\hgdb-client-open
- ${MAIN_DIR}\mercury-client
- ${MAIN_DIR}\mercury-cmd
- ${MAIN_DIR}\mercury-docker
- ${MAIN_DIR}\hgdb-grafana-datasource
- ${MAIN_DIR}\localization-project