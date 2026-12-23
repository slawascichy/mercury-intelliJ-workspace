# Podsumowanie pracy, 2026-12-22

Zadanie 279 (wydanie 3.0.5.1), gałąź `hgdb-279`. Plan dnia: `plan-2026-12-18.md` (punkt 1 wykonany dziś, wynik w `279-Wydanie-3.0.5.1/TASK.md`).

## Statusy

| Obszar | Status | Co zostało |
|---|---|---|
| Instrukcja własnego obrazu dla Oracle, MySQL, MSSQL (`mercury-docker/mercury-3.0/README.md`) | ✅ zatwierdzone przez autora | kroki dla Oracle/MySQL/MSSQL nie były przetestowane od początku do końca (zapisane w README) |
| Pakiety ORACLE, MYSQL, MSSQL w `mercury-cmd` (`build-installation.xml`, `install.sh`) | ✅ zbudowane przez autora (4 pakiety `3.0.5.1.<DB>.20261217`) | `mvn versions:revert` po ewentualnym nieudanym przebiegu `install.sh`; obserwacja 269 (MSSQL `hbm2ddl=create`) |
| `publish-packages-prd.sh` dla wielu baz | ✅ gotowy, `--dry-run` listuje 8 plików | wysyłka na polecenie autora (`bash bin/release/publish-packages-prd.sh`) |
| Chart bez sekretu docker-hub (`pullSecret` puste) | ✅ `helm template` i `helm lint` przeszły | `values-klaster-testowy.yaml` zostaje z `nexus-registry` |
| Akapit „Trial images” w 7 plikach `README-DOCKERHUB.md` | ✅ w repozytorium | wklejenie na Docker Hub (autor); linki wskazują `main` |
| Dokumentacja docusaurus (8 poprawek, strona obrazów Docker, JDBC, Annex 1) | ✅ zatwierdzone przez autora | pełny `docusaurus build` po stronie autora; lista bibliotek Java w Annex 1 wciąż z 3.0.4.45 (obserwacja 271) |
| Artykuł dla klientów (aktualizacja z wydania 2021) | ✅ w blogu (en, pl), `2026-12-22-Upgrade-from-the-2021-release` | przegląd autora |
| **Lista artykułów blogowych** | ✅ `279-Wydanie-3.0.5.1/lista-artykulow-blogowych.md` (ok. 45 pozycji, 7 serii, chronologia) | pozycja E8 (failover Ehcache) czeka na poprawkę i powtórkę testu |
| **48 nowych wpisów bloga (en + pl)** | ✅ napisane, 96 plików nieśledzonych w docusaurus; kompilacja MDX i kontrola anonimizacji przeszły | przegląd autora, `docusaurus build`, commit |

## Co zrobiono dziś w skrócie

- Obraz własny i pakiety: instrukcja dla innych baz, naprawa `clean` i `windows` w `build-installation.xml` (pakiety nie mieszały jarów i nie traciły `libExt`), kontrola `verify` (encje, dialekt, plik Spring), pętla `DB_PROVIDERS` w `install.sh`.
- Chart i obrazy: bez sekretu pull, akapit „trial”.
- Dokumentacja: poprawki en i pl, nowa strona obrazów Docker, sekcja JDBC, Annex 1.
- Blog: artykuł dla klientów, lista tematów i 48 wpisów z codziennej pracy (serie: `concurrency`, `measure-first`, `lucene-queries`, `hibernate`, `cluster`, `platform`, `api`; tagi w `blog/tags.yml` i wersji pl). Wpisy mają datę zdarzenia, a nie datę napisania. Pisały je trzy fale agentów (sonnet), a ja sprawdziłem kompilację, tytuły, tagi i anonimizację.

## Do decyzji autora (z przeglądu wpisów)

1. **A1 (zator 14 h):** wpis opisuje zrzut wątków jako dowód (zgodnie z `TASK.md` zadania 263), a `docs/procedura-masowy-import-i-indeks-lucene.md` pisze, że zrzutu nie zebrano. Rozstrzygnąć, który zapis jest prawdziwy, i poprawić wpis albo dokument.
2. **Daty z odstępstwem od listy:** C8 (11-02 zamiast 11-23), A3 (12-01 zamiast ~12-02), B4 (12-03 zamiast 11-26), E3 (11-05), E2 (11-17). Zmiana daty wymaga zmiany nazwy pliku i sluga w obu językach.
3. **Długość:** A5 ok. 865 słów, A7 ok. 965, E1 854; pl wersja F8 ok. 420 (poniżej minimum 450).
4. **Przypuszczenia oznaczone w tekście** (A4, E6, E7, F6, F7, F5): przejrzeć przed publikacją.
5. `docs/_functions.js` i `i18n/pl/.../current/_functions.js` w docusaurus są zmodyfikowane (116/114 linii, wygląda na skutek budowania lub zmiany zakończeń linii; nie ruszałem). Sprawdzić `git diff`, zanim trafią do commita.

## Stan repozytoriów

- Workspace: czysty poza nieśledzonym `tasks/hgdb/279-Wydanie-3.0.5.1/lista-artykulow-blogowych.md` (oraz tym podsumowaniem i planem).
- `mercury-docker`, `mercury-cmd`: `hgdb-279`, bez zmian niezatwierdzonych.
- `docusaurus-hgdb`: `hgdb-279`; zmodyfikowane `tags.yml` (en, pl), `Docker_images.mdx` (en, pl, usunięty tag `installation`), dwa `_functions.js`; 96 nowych plików wpisów.
- Nic nie commitowałem.

## Obserwacje i licznik

Licznik `docs/obserwacje_counter.txt` = 271. Dziś dodane: 269, 270, 271 (sekcja „Obraz serwera dla innych baz danych (zadanie 279, 2026-12-22)” i wpis 271 o Annex 1).
