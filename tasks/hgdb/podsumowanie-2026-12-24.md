# Podsumowanie pracy, 2026-12-23 i 2026-12-24

Zadanie 279 (wydanie 3.0.5.1), gałąź `hgdb-279`. Poprzednie podsumowanie: `podsumowanie-2026-12-22.md`, plan dnia: `plan-2026-12-23.md`. Szczegóły są w `279-Wydanie-3.0.5.1/TASK.md` (sekcje „Blog i dokumentacja REST API” i „Czyszczenie Nexusa dev”).

## Statusy

| Obszar | Status | Uwagi |
|---|---|---|
| Przegląd 48 wpisów bloga | ✅ przejrzane przez autora | agenci sprawdzili treść ze źródłami; usunięto zdania bez pokrycia i odwołania do treści spoza wpisów. Pozostały uczciwe zastrzeżenia („nasze przypuszczenie”) |
| Wpis o imporcie 22 mln (`2026-12-06-Importing-22-million-cases-from-25-hours-to-5-4`) | ✅ napisany od nowa | seria `docs/2026-*-przebieg-importu-22-mln.md`, 6 wykresów w `static/img/blog/import-22m/` |
| Wpis RMI (`2026-12-07-...`) | ✅ poprawiony | bez „sprostowań” do treści spoza wpisu |
| A1 (zrzut wątków) | ✅ rozstrzygnięte | zrzut węzła 2 istniał (linie 449 i 450 w `TypeCaseLogic.update`); poprawiono `docs/procedura-masowy-import-i-indeks-lucene.md` i uwagę na liście |
| Docusaurus: build en i pl | ✅ bez ostrzeżeń | tłumaczenia przycisków paneli (`translate()`, klucze `hgdb.rail.*` w `i18n/pl/code.json`) |
| Docusaurus: przegląd zmian autora | ✅ | zastrzeżenia: polskie napisy w wersji en (naprawione), CRLF w 46 plikach katalogu roboczego (autor: zostaje) |
| REST API: `*ExtRest` w `openapi_en.json` i `openapi_pl.json` | ✅ w docusaurus | 10 kontrolerów, +55 ścieżek, +33 schematy |
| `ExtRestOpenApiExport` i `mercury/install.sh` (`exportOpenApi`) | ✅ w `mercury`, zacommitowane przez autora | funkcję sprawdzono osobno; pełnego `install.sh` nie uruchamiano |
| PR i merge `hgdb-279` (mercury, mercury-docker, mercury-cmd, docusaurus-hgdb) | ✅ zrobione przez autora | |
| Publikacja prd | ✅ 2026-12-22 | 8 plików pakietów (potwierdzone przez autora), obrazy na Docker Hub |
| Opisy repozytoriów Docker Hub (`README-DOCKERHUB.md`) | ✅ wklejone przez autora | |
| Linki `/rest-api?target=...` | ✅ sprawdzone przez autora w przeglądarce | |
| `_functions.js` (ukryty drugi znaczek SonarCloud) | ✅ zamierzone | |
| `mercury-docker/charts/workspace.txt` (hasło jawnym tekstem) | ✅ usunięty przez autora | 10 innych `workspace.txt` w tym repozytorium zostaje (poza gitem) |
| Czyszczenie Nexusa dev | ✅ | usunięty `scisoftware/openldap:ubuntu-24.04`; z `mercury-docker-packages` usunięto 19 starszych plików (zostało 5 aktualnych) |
| Kompaktowanie blob store `default` | ✅ | 21 918 → 21 829 blobów, 311,8 → 306,2 GB, wolne 182,4 → 188,1 GB |
| `ai-models-raw` (117,6 GB), obrazy `demo-cars`, `fintin*`, `ibpm-virtual-salon` | bez zmian | decyzja autora: zostaje |

## Co zrobiono w skrócie

- Blog: przegląd i poprawki 44 wpisów agentów, nowy wpis o imporcie, poprawka wpisu RMI, kontrola końcowa (kompilacja MDX, tagi, slugi, para en i pl, brak nazw klientów, hostów i numerów zadań).
- Docusaurus: przegląd zmian autora (zmiany w docs API, strona `/rest-api`, archiwum bloga), tłumaczenia komponentów, pliki OpenAPI z `*ExtRest`.
- `mercury`: klasa `ExtRestOpenApiExport` (źródła testowe, Java 17) i krok `exportOpenApi` w `install.sh` (wynik w `mercury-server/target/openapi/`, kopiowanie do docusaurusa przy `DOCS_OPENAPI_DIR`).
- Nexus dev: czyszczenie i kompaktowanie, notatka w `TASK.md`.

## Otwarte, bez terminu

- Pomysł 4 (opowiadanie na podstawie projektu): po zgodzie autora, z ustaleniem formatu, języka, tonu i zasad poufności (wymyśleni ludzie i firmy, brak realnych liczb).
- Wpis E8 (failover Ehcache): po poprawce adresu wielu serwerów i powtórce testu. Autor uznał, że kolejnych wpisów nie trzeba.
- Obserwacje 260 i 211b, propozycje porządkowe do obserwacji 268, materiał dla klientów (proxy `Long`→`String`, tylko analiza).
- Pełny `install.sh` z `DOCS_OPENAPI_DIR` i `OPENAPI_JAVA` (JDK 17): sprawdzić przy następnym wydaniu.
- Odświeżenie inwentarza bibliotek Java w Annex 1 (obserwacja 271): przy następnym wydaniu (`gen_server.py` dla 3.0.5.x, `build.py`).
- Pozostałe `workspace.txt` w `mercury-docker` (poza gitem): do decyzji autora.

## Stan repozytoriów

Wszystkie repozytoria kodu są zacommitowane i po merge `hgdb-279`. W workspace niezacommitowane są: `279-Wydanie-3.0.5.1/TASK.md` (notatki o Nexusie, kompaktowaniu i potwierdzeniach autora) oraz te dwa pliki (podsumowanie i plan).
