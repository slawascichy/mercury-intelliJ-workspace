# Podsumowanie 2026-12-08

Dzień: zamknięcie zadania **268** (wydanie 3.0.4.81, opcja B `groupby.codefields`) i niemal całe zadanie **272** „Dynamiczna konfiguracja systemu”, wdrożone i sprawdzone na dev oraz klastrze (3.0.4.83).

## Zadanie 268

- Wydanie 3.0.4.81 (`count(1)`, opcja B), wdrożone na klaster po kolei node1→2→3; części zdalne `groupByQuery` działają (zakres dat musi pasować do rozkładu danych: 29,3 s dla 2000–2026, 94,7 s dla 1970–2100).
- Obserwacje 257 ✅, 262 ✅ (pole z DocValues 4,7 s zamiast 97 s dla `mrc_status`), nowa 263 (domyślny `maxgroups`, ochrona).
- PR #273 (`mercury`) i #48 (`mercury-lib`) zmergowane przez autora; gałąź `hgdb-272` od świeżego mastera.

## Zadanie 272: Dynamiczna konfiguracja systemu

- **Zasada:** dynamic → `-D` → plik → wartość domyślna z katalogu w kodzie; w bazie tylko nadpisania (`COM_SYSTEM_SETTINGS`, `NODE_NAME` = węzeł albo `*`).
- **Etap 1** (`mercury-lib`): hak w `MercuryConfig`, katalog (`SettingsCatalog`), maskowanie (`isSecret`).
- **Etap 2** (`mercury`): encja, DDL w 5 dialektach, DAO, `SystemSettingLogic`, JMS, testy z bazą.
- **Etap 3:** REST i panel `/admin/settings` (pl/en; de/es/fr/ko przez translator Gemini), link pomocy do artykułu, klocek „Administracja” (panel pierwszy, link „Klucz licencji” usunięty).
- **Etap 4:** migracja do katalogu: Lucene 14, Serwer 14, Mercury 14 (3 dynamiczne, 11 z `restartRequired`); `lucene.query.maxHits` i `truncation.error` czytane teraz przez `LuceneProperty` (wcześniej tylko plik, więc „dynamiczne” nie działało).
- **Po wdrożeniu na dev:** proaktywne wczytanie w tle z ponowieniem; odkryta podwójna instancja beana (dwa konteksty Springa) → stan statyczny.
- **Klaster 3.0.4.83:** tabela utworzona w `mercury-common`, wymiana węzłów, test propagacji (zapis na node1 widoczny na node2/3 po ok. 2 s, usunięcie też).
- **Dokumentacja:** artykuł `Mercury_DB_configuration` (en, pl), nazwy w tabelach łamią się po kropce.
- **Obserwacje 264–266** (sekcja „Konfiguracja dynamiczna: pozostałości po wdrożeniu”); 264 ✅.

## Stan na koniec dnia

- Klaster: node1–3 na **3.0.4.83**, `JAVA_OPTS=-Dmercury.query.parallel.remote.percent=50` bez zmian, brak nadpisań w `com_system_settings`.
- **Niezacommitowane:** poprawka `isTruncationAnError` w `MLuceneIndexerSupport` (`mercury-lucene-indexes`, kompiluje się; bez nowego testu) i dokumentacja w workspace (`PR-272.md`, ten plik, plan, `docs/obserwacje.md`, licznik 266). Poprawka wymaga wydania 3.0.4.84, jeśli ma być na klastrze.
- Opisy PR: `tasks/hgdb/272-Dynamiczna-konfiguracja-systemu/PR-272.md`.

## Otwarte

- PR i merge 272 (autor, 9.12), potem rytuał: pull master, nowa gałąź.
- Pomiar `groupby.codefields` na klastrze (A/B per węzeł dzięki nadpisaniom z panelu): nie zrobiony.
- Obserwacje 246/247 (weryfikacja na trzech węzłach), 251/254, 260, 263, 264–266.
