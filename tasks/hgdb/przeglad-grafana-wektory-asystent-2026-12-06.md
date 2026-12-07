# Przegląd: Grafana, wyszukiwanie wektorowe i API pod asystenta AI (2026-12-06)

Przegląd służy decyzji o zakresie wydania 3.0.5.1. Opisuje tylko to, co sprawdzono w repozytoriach i w dokumentacji; wnioski niepotwierdzone oznaczono jako przypuszczenie. Rozmiary prac są szacunkami Claude'a, nie pomiarami.

## 1. Grafana

**Stan sprawdzony (`D:\workspace\git\hgdb-grafana-datasource`):**
- Ostatnie prawdziwe zmiany z 2022 r. (`GetData`, 23.06.2022); późniejszy commit z 25.10.2026 to tylko „Zatwierdzenie przed otworzeniem w workspace”.
- Wtyczka jest szablonem `grafana-typescript-template-datasource` 0.0.1, TypeScript 3.7, budowana pod **Grafanę 6.2/6.5** (w repozytorium leżą `grafana-6.2.1` i `grafana-6.5.2`). Instrukcja budowania: `npm run build`, skopiowanie `dist` do `data/plugins`.
- Interfejs jest mieszany: stary AngularJS (`query_ctrl.ts`, `config_ctrl.ts`, `partials/*.html`) i szkielet React (`QueryEditor.tsx`, `ConfigEditor.tsx`). `module.ts` eksportuje kontrolery Angulara.
- `datasource.ts` (298 linii) ma cztery typy zapytań: `fieldMetricQuery`, `dateMetricQuery`, `groupByQuery`, `searchByQuery`; uwierzytelnianie przez trasę `mercurydb` z tokenem OAuth (`plugin.json`).
- Po stronie serwera są odpowiednie usługi w `CaseSearchExtRest`: `fieldMetricQuery`, `dateMetricQuery`, `groupByQuery`, `explainPlanGroupByQuery`, `explainPlanSearchByQuery`.
- W `mercury-docker` nie ma żadnej wzmianki o Grafanie (kompozycje, chart, skrypty).

**Wniosek:** wtyczka wymaga przepisania na React z aktualnym SDK (Grafana 12 usunęła AngularJS całkowicie, wtyczki zależne od niego się nie ładują, [źródło](https://grafana.com/blog/2025/04/03/angularjs-support-will-be-removed-in-grafana-12-what-you-need-to-know)). To nie jest „dokończenie”, tylko nowa wtyczka z istniejącą logiką zapytań. Generator zapytań w edytorze zapytań (grupowanie, zakres dat zawsze obecny) jest do zaprojektowania; kierunek zapisano w zadaniu 119 (analiza 24.10.2026).

**Rozmiar (szacunek):** duży (wtyczka od nowa + kompozycja + dokumentacja). Do ustalenia: docelowa wersja Grafany (np. 11 LTS albo 12), a w kompozycji źródło danych jako provisioning.

## 2. Wyszukiwanie wektorowe

**Stan sprawdzony:**
- W `mercury` i `mercury-lib` **nie ma żadnego kodu wektorowego** (brak `KnnFloatVectorField`, `KnnVectorQuery`, `embedding`).
- Lucene w projekcie: **9.12.3** (`mercury/pom.xml`). KNN i HNSW są w rdzeniu Lucene 9 (wiedza ogólna, do potwierdzenia na konkretnych klasach przy projektowaniu).
- Zadanie 193 (porównanie wektorowe definicji typu) jest „not now”; nie dotyczy wyszukiwania po treści.
- `tasks/ai-brief.md`: wektory mają sens dla podobieństwa spraw, wyszukiwania po znaczeniu, RAG dla asystenta, wyszukiwania hybrydowego i duplikatów; ścisłe dopasowania zostają przy Lucene i SQL; GPU tylko, gdy wąskim gardłem jest ANN na dużą skalę.

**GPU:** biblioteka NVIDIA `cuvs-lucene` według dokumentacji celuje w **Lucene 10.2** ([dokumentacja NVIDIA](https://docs.nvidia.com/cuvs/user-guide/lucene)), a projekt jest na Lucene 9.12.3 i Javie 17. Przypuszczenie (do sprawdzenia): Lucene 10 wymaga Javy 21, więc bezpośrednia integracja wymaga upgrade'u platformy. Tryb „GPU tylko przy budowie grafu” zapisuje zwykły indeks HNSW, ale i on wymaga kodeka z Lucene 10. **Na 3.0.5.1 GPU odpada**; ewentualny start to CPU/HNSW.

**Co trzeba zaprojektować, zanim powstanie kod** (to są decyzje, nie implementacja):
1. Skąd embeddingi (model, hosting, język polski), kiedy się liczą (zapis? osobny proces?) i co przy zmianie modelu (przeliczenie całego indeksu).
2. Nowy typ pola w `SearchField`/`IndexField` i jego miejsce w modelu indeksu 3.0.
3. Spójność z wersjonowaniem spraw (wektor ostatniej wersji, `mrc_isLatestVersion`) i uprawnieniami (filtr przed rankingiem).
4. Indeks leży na wolumenach NFS i jest kopiowany do węzłów: rozmiar grafu HNSW dla milionów spraw, czas budowy.
5. API: nowy parametr `searchByQuery` albo osobna usługa; hybryda BM25 + wektor.

**Rozmiar (szacunek):** duży, z ryzykiem upgrade'u indeksu (wymiana całego serwera, bez okresów przejściowych). Wersja „eksperymentalna, wyłączona domyślnie, jeden typ spraw” może być mała, ale wymaga decyzji o embeddingach.

## 3. API pod asystenta AI

**Stan sprawdzony:** w repozytoriach i zadaniach nie ma specyfikacji ani kodu „API dla asystenta”. Gotowe klocki:
- `searchByQuery` z wyborem formatu (`JSON`, `XML`, `EXCEL_JSON`, `CASE_NARRATIVE`, `LIST_PARAMETERS`; CCRTO po 269), metryki i plany zapytań.
- OpenAPI typów spraw (`CaseTypeOpenApi`, `CaseTypeOpenApiService`, `CaseTypeServicesController`): opisy typów po kodzie, wersji i języku (zadanie 133).
- Metadane pól indeksu (`CaseIndexerFieldsManager`) z `casePath`, etykietami i typami wyszukiwania (dodane 6.12).
- Zadanie 269: CCRTO jako standardowa reprezentacja spraw, REST i SOAP.

**Czego brakuje do decyzji:** definicja, czym jest „całe API pod asystenta”. Warianty: (a) opis istniejących usług jako narzędzi (np. MCP) bez zmian w serwerze; (b) nowe usługi: odczyt stanu i historii sprawy, wyszukiwanie podobnych, podpowiadanie pól; (c) (b) plus uwierzytelnianie, limity i audyt zapytań asystenta.

**Rozmiar (szacunek):** (a) mały, (b) średni, (c) duży.

## Decyzje potrzebne od autora

1. Czy 3.0.5.1 musi zawierać wektory i API asystenta, czy może zawierać tylko część (np. Grafana + 268 + 269 + 246), a reszta w 3.0.5.2?
2. Grafana: docelowa wersja (11 LTS czy 12), czy wtyczka ma być publikowana poza wewnętrznym użyciem.
3. Wektory: model embeddingów i miejsce jego uruchomienia; czy pierwsza wersja ma być opcją wyłączoną domyślnie.
4. Asystent AI: wariant (a), (b) czy (c), i który z trzech trybów z `ai-brief.md` (streszczenie stanu i historii, podobne sprawy, weryfikacja danych) jest pierwszy.

## Propozycja zakresu 3.0.5.1 (rekomendacja Claude'a, do decyzji autora)

**Pewne:** 268 (z wydaniem i klastrem), weryfikacja 246 i 247, 269, 211b. **Warunkowe:** Grafana (nowa wtyczka React + provisioning w kompozycji), jeśli wersja Grafany i zakres generatora zapytań zostaną ustalone w poniedziałek. **Poza wydaniem lub jako eksperyment:** wektory (decyzje 1–5 powyżej), API asystenta w wariancie (a) jako dokument i opis narzędzi, wariant (b) i (c) w następnym wydaniu.

Źródła zewnętrzne: [NVIDIA cuVS Lucene](https://docs.nvidia.com/cuvs/user-guide/lucene), [usunięcie AngularJS w Grafanie 12](https://grafana.com/blog/2025/04/03/angularjs-support-will-be-removed-in-grafana-12-what-you-need-to-know).
