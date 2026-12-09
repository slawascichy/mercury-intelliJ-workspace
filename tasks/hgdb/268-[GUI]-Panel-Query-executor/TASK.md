# [268] [GUI] Panel Query Executor

https://github.com/slawascichy/hgdb/issues/268


Panel, ma dać możliwość przetestować/zweryfikować zapytanie metodą `CaseSearchExtRest.searchByQuery` z różnymi 
parametrami/wskazówkami kontekstu wpływającymi na prezentację i jakość wyników.
Ma zwierać:
1. Pole tekstowe na zapytanie
2. Opcje kontekstu: toc o mi teraz przychodzi do głowy: maxSerachResypt, numer strony (maksymalny rozmiar strony 100), cacheUsage + opcje poziomu, "only header", "without header", różne typy output: XML, JSON, Excel JSON
3. Przycisk `execute`
4. Panel/Pole z output jak w Mark Down, z przyciskiem kopiowania
5. Panel z prezentacją planu wykonania.
6. Panel z prezentacją statystyk wykonania.

Wcześniej wspominałem, by w usługach REST zrobić dla metody chuba `findByIds` rózniez metodę `findByIdsXML`. tutaj 
proponuję rozszerzyć `SearchByQueryWithResultTypeRequest` lub kontekst by wynik był odpowiednio prezentowany: różne 
typy output: XML, JSON, Excel JSON

## Ustalenia autora (2026-12-05)

1. `resultTypeName` jest opcją panelu w postaci listy wyboru (select) z listą typów.
2. GUI w `mercury-ws-app`, na tych samych zasadach co „Monitor zapytań” (`/admin/lucene-queries`), na liście tej samej kategorii („Administracja” na stronie głównej, obok „Zapytania Lucene”).
3. „Bez nagłówka” to `ignoreCaseHeaderInResponse`. Opcji „ONLY_HEADER” w kontekście nie ma.
4. Uprawnienia: dostęp tylko dla roli `mrc-sysadmin` (jak pozostałe panele administracyjne).
5. Dodatkowy typ odpowiedzi: **JSON CaseNarrative** (obok XML, JSON i Excel JSON). **`searchNarrativeByQuery` bez zmian**; to `searchByQuery` ma dla tego typu zwracać **to samo, co `searchNarrativeByQuery`** (`WsStatusWithCaseNarrativePagedResult`), więc panel wywołuje zawsze tylko `searchByQuery`.
6. **Excel JSON** to wynik w formacie jak z `PoiServerWriter` (dane tabelaryczne `IExcelData` → `Data` → JSON, serializowane przez `JSONSerializer`). Autor zakłada, że wynik Excel jest już zaimplementowany dla zapytań grupujących (zob. rozpoznanie: w kodzie jest dla zapytań metryk, nie dla `groupByQuery`).

## Rozpoznanie w kodzie (2026-12-05, tylko odczyt; kod niezmieniony)

**Wzorzec do naśladowania: „Zapytania Lucene” (zadanie 113), `mercury-ws-app`:**
- Strona JSP `src/main/webapp/pages/admin/lucene-queries.jsp`, adres `/admin/lucene-queries` obsługuje `AdminPagesController` (`GET`, metoda `page("lucene-queries", "queries", ...)`); `static/admin/lucene-queries.html` to przekierowanie meta-refresh do tego adresu.
- Zaplecze: `org.mercury.rest.server.actions.lucene.LuceneQueriesPanelController` (`@RestController`, `@RequestMapping("/admin/lucene-queries")`, metody `POST` zwracają JSON, np. `state`, `plan`, `reset`). Każda metoda woła `SysAdminAccess.checkPrivileges(RestServicesHelper.createContextBasedOnSession(request))`, więc rola jest sprawdzana także w kodzie.
- Ochrona: wzorzec `/admin/lucene-queries/*` w `security-constraint` w `web.xml` (rola `mrc-sysadmin`, logowanie formularzem), plus `/pages/admin/*` dla JSP.
- Link: `webapp/pages/index.jsp`, lista „Administracja” (`app.index.adminHeader`): `<li><a href=".../admin/lucene-queries"><fmt:message key="app.index.systemLuceneQueries"/></a></li>`.
- Teksty: `app.index.systemLuceneQueries` i klucze `admin.queries.*` w `WebAppMsg_pl/en/...` (dwie kopie: `src/main/resources/textmessages/` i `src/main/textmessages/*_utf8.properties`); tłumaczenia es/fr/ko i przegląd de robi `localization-project`, nie ręcznie.

**Co panel może wywołać (już istnieje):**
- `CaseSearchExtRest.searchByQuery` (`SearchByQueryWithResultTypeRequest`: `context`, `query`, `page`, `sortClause`, `additionalDateRange`, `resultTypeName`), odpowiedź zawiera `dto` i `queryStats` (np. `allExecTime`, `mainCollExecTime`, `mainCollExecCount`).
- `CaseSearchExtRest.explainPlanSearchByQuery` (te same parametry): zwraca plan wykonania w JSON bez wyniku. Dla `GROUP BY` jest `explainPlanGroupByQuery`.
- `searchNarrativeByQuery` (`CaseSearchRest`, wygenerowana; `SearchNarrativeByQueryRequest`: `context`, `query`, `page`, `sortClause`, `additionalDateRange`, bez `resultTypeName`): zwraca `WsStatusWithCaseNarrativePagedResult`, czyli stronicowany wynik w postaci `CaseNarrative`. **Nie zmieniamy jej.** Typ „JSON CaseNarrative” realizuje `searchByQuery`, zwracając dokładnie to samo.
- **Wynik w formacie Excel już jest** w `CaseSearchExtRest` dla zapytań metryk: `dateMetricQuery` i `fieldMetricQuery` zwracają `IExcelData` (`CaseSearcher`: `ExcelRowPagedResultTransformer` z `PagedResultSupport<ExcelRow>` i `PoiHeaderData`), a REST składa JSON przez `DataUtils.transform2Data` i `JSONSerializer`. `groupByQuery` zwraca natomiast `IPagedResult<MrcObject, IPage>` (zwykły JSON, bez `IExcelData`), więc jeśli autor ma na myśli `groupByQuery`, to ten wynik w repozytorium nie istnieje (do potwierdzenia, czy chodzi o metryki).
- `PoiServerWriter` (`mercury-srv`, `IPoiServerWriter`): `convertCase`, `convertCollectionByStream/ByCollection` (sprawa → `ExcelRow`), `createViewHeader` i `convertViewPage` (widok → `ExcelFileWriterData`). `CaseViewExtRest.readViewExcelData` składa to w JSON tak samo. To wzorce dla „Excel JSON” wyniku `searchByQuery`.
- `resultTypeName` w `searchByQuery`: „nazwa reprezentująca typ danych wyniku wyszukiwania; opcjonalna” (nie format wyjścia).
- Opcje kontekstu (`Context`): `maxResults`, `queryTimeout`, `cacheUsage` (`NONE`, `TO_USE`, `REFRESH`), warstwy odświeżania w `requestProperties["cache.refresh.layers"]` (`BUSINESS`, `DAO`, `LUCENE`, `HTTP`, `ATTRIBUTES`, `ALL`), `httpResponseCacheUsage`, `decodeResult`, `ignoreCaseHeaderInResponse`.

## Propozycja zakresu (do akceptacji)

- **Strona** `pages/admin/query-executor.jsp` (nazwa wstępna), adres `/admin/query-executor`, wpis w `AdminPagesController`, link w `index.jsp`, wzorzec w `web.xml`, `static/admin/query-executor.html` jak pozostałe.
- **Zaplecze** `QueryExecutorPanelController` (`/admin/query-executor/*`): `execute` (zawsze `searchByQuery` z wybranym typem wyjścia; wynik i `queryStats`), `plan` (`explainPlanSearchByQuery`), `types` (lista typów do selecta). Każda metoda z `SysAdminAccess.checkPrivileges`. Zapytanie wykonuje się w kontekście użytkownika z sesji (`createContextBasedOnSession`), z polami kontekstu ustawianymi z formularza.
- **Formularz:** pole zapytania (+ `sortClause`, `additionalDateRange`), `maxResults`, numer strony i rozmiar strony (do 100), `cacheUsage` z listą warstw (aktywną tylko dla `REFRESH`), `ignoreCaseHeaderInResponse`, `resultTypeName` (select), format wyjścia (XML, JSON, Excel JSON, JSON CaseNarrative), przycisk `execute`.
- **Wynik:** pole w Markdown z przyciskiem kopiowania; panele „Plan wykonania” i „Statystyki wykonania” (z `queryStats`).
- **Teksty:** klucze `admin.queryexec.*` w pl i en; pozostałe języki przez `localization-project`.

## Rozstrzygnięcia autora (2026-12-05, odpowiedzi na pytania otwarte)

1. **Typ wyjścia:** nowe pole `outputType` w `SearchByQueryWithResultTypeRequest`: `JSON` (domyślnie), `XML`, `EXCEL_JSON`, `CASE_NARRATIVE`, `LIST_PARAMETERS` (punkt 8), `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON` (punkt 9). Zmiana API wymaga aktualizacji `ICaseSearchExtRest` (opis, przykłady żądań) i kluczy tłumaczeń OpenAPI (`openapi-docs_*.properties`).
2. **Excel JSON dla wyniku wyszukiwania:** to samo, co zwracają dziś metryki (`fieldMetricQuery`, `dateMetricQuery`: `IExcelData` → `Data` → JSON).
3. **XML:** chodziło o **sposób budowy wyniku**, nie o wywołanie metody SOAP. XML ma być zbudowany tak jak w `CaseBusinessAction.searchByQueryXML`, czyli przez istniejący parser `ICaseBusinessInternal.buildMrcPagedResultXML(context, mrcPagedResult)` (wynik `Document`, w SOAP pakowany do `WsStatusWithXML`). `searchByQuery` ma więc wykonać zapytanie jak dotąd (z `resultTypeName`, jeśli podano) i zamiast zwykłego DTO złożyć odpowiedź tym parserem. Bez nowego parsera i bez zmian w `searchByQueryXML`.
4. **`resultTypeName`:** oczekuje nazwy (kodu) typu i następuje niejawna konwersja wyniku do tego typu przez zbiór nazw pól (np. `ZpiAddress` na `EliAddress`). Potwierdzone w kodzie: `CaseSearchBusiness.searchByQueryWithResultType` ładuje typ po kodzie (`typeCode`, `MType.QgetByCodeLastVersion`) i przekazuje go do `searchIndex(..., returnTypeCase)`; przy podanym `resultTypeName` pamięć podręczna transformatora jest wyłączana na czas wywołania (kontekst dostaje tymczasowo brak użycia cache), co panel powinien pokazać w opisie opcji. Lista w selecie to kody typów spraw.
5. **Rozmiar strony 100:** limit panelu, nie serwera.
6. **Dane osobowe:** wynik bez maskowania (panel tylko dla `mrc-sysadmin`); jeśli panel zostanie udostępniony innym rolom, dodać opcję anonimizacji. Zapisane jako obserwacja 242 w `docs/obserwacje.md`.
7. **Gałąź i numer:** `hgdb-268`. Gałąź `hgdb-268` założona i używana (stan 2026-12-08: `mercury`, `mercury-lib`, `mercury-docker`, `mercury-cmd`).

8. **Dodatkowy typ wyjścia `LIST_PARAMETERS` (5.12.2026):** `outputType` dostaje piątą wartość. Po jej wybraniu panel pokazuje pole tekstowe z nazwami parametrów typu (pól spraw) rozdzielonymi przecinkiem, bez walidacji. Wartość domyślna pola: `mrc_case_id` i 2-3 pola z nagłówka sprawy (np. odpowiednik `typeCode`; dokładną listę ustalić przy implementacji na podstawie `CaseHeader`). Wynik to reprezentacja `MrcPagedResult`, w której elementami są `MrcSimplePropertyMapGroupedByCaseId` (`caseId` plus `fields` jako `MrcSimplePropertyMap`), czyli ten sam kształt co zwraca `getCaseParamsByParamNames`. Dla tego typu `resultTypeName`, jak dla `CASE_NARRATIVE`, nie ma znaczenia (wynik wyznacza lista pól), więc select `resultTypeName` jest wyłączony.

9. ❌ **[Przeniesione do zadania 269, decyzja autora 2026-12-07; zob. sekcję „Decyzja: CCRTO przeniesione do 269”]** **Dodatkowe typy wyjścia `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON` (5.12.2026):** odpowiedź ma być zgodna ze standardem CCRTO z `D:\workspace\git\ccrto-openapi` (Context and Case Request Transportable Objects Open API, wzorowany na TMF). Razem z poprzednimi `outputType` ma więc siedem wartości: `JSON`, `XML`, `EXCEL_JSON`, `CASE_NARRATIVE`, `LIST_PARAMETERS`, `CCRTO_OPENAPI_XML`, `CCRTO_OPENAPI_JSON`.
   - **Rozpoznanie (tylko odczyt):** `ccrto-openapi` 2.0 (w `mercury` zależność `ccrto-openapi.version` 2.0.0.1 w `pom.xml`, używana dziś w `mercury-ws-app` i `mercury-core-server`, m.in. `CcrtoContextUtils`). Klasy rdzenia w `org.ccrto.openapi.core`: `Context`, `CcrtoPropertyCase` (sprawa), `CaseHeader`, `CcrtoPropertyList`, `CcrtoPropertyMap`, `CcrtoPropertyNameValuePair` i pozostałe typy własności; JSON przez `org.ccrto.openapi.core.json.JsonObjectMapper`, XML przez JAXB (przestrzenie `http://scisoftware.pl/CCRTO/1.0/Messaging` i `.../Core`, wzorce w `case_sample.v1/v2.xml`, `context_sample.v1.json/xml`). Koperta żądania `SaveRequest` (`context`, `data` jako lista `CcrtoPropertyCase`, `options`).
   - **Zależność od zadania 269** (`CaseBusinessCcrtoRest` i `CaseBusinessCcrtoSoap`, opis standardu w docusaurus-hgdb): konwersja wyniku (`MrcObject`/`MrcPagedResult`) na `CcrtoPropertyCase` w `mercury` jeszcze nie istnieje (poza raportami POI). Panel i `searchByQuery` mają ją **wykorzystać z 269, a nie budować drugi raz**, więc te dwa typy wyjścia wdrażamy po tej konwersji (albo razem z nią).
   - **Rozstrzygnięte 2026-12-06:** `resultTypeName` działa dla obu typów CCRTO jak dla `JSON` (konwersja do wskazanego typu, bez związku ze standardem); kształt odpowiedzi rozstrzygnięty: stronicowany zbiór `CcrtoPropertyCase`.

## Do zrobienia przy implementacji (z rozstrzygnięć)

- **Zasada ogólna (autor, 2026-12-06): dla każdego `outputType` wynikiem jest stronicowany wynik** (strona z `page`, informacja o stronie, `resultSize`, jak dziś w `searchByQuery`, `searchNarrativeByQuery`, metrykach i `buildMrcPagedResultXML`). Dotyczy też `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON` (stronicowany zbiór `CcrtoPropertyCase`), więc panel zawsze pokazuje numer strony i rozmiar strony (do 100), a nowe typy wyjścia nie mogą zwracać nieograniczonej listy.

- `SearchByQueryWithResultTypeRequest`: pole `outputType` (domyślnie `JSON`; wartości `JSON`, `XML`, `EXCEL_JSON`, `CASE_NARRATIVE`, `LIST_PARAMETERS`, `CCRTO_OPENAPI_XML`, `CCRTO_OPENAPI_JSON`) oraz pole z listą parametrów dla `LIST_PARAMETERS` (np. `parameterNames`, rozdzielone przecinkiem, bez walidacji), wartość spoza listy daje czytelny błąd; `CaseSearchExtRest.searchByQuery` rozgałęzia wynik: `JSON` jak dziś, `CASE_NARRATIVE` jak `searchNarrativeByQuery`, `XML` przez `buildMrcPagedResultXML` (jak `searchByQueryXML`), `EXCEL_JSON` jak metryki. Dla `CASE_NARRATIVE` `resultTypeName` nie ma znaczenia (format jest stały, `searchNarrativeByQuery` go nie ma): API ignoruje to pole, a panel wyłącza select `resultTypeName` po wybraniu tego typu wyjścia. Dla `XML` `resultTypeName` działa jak w JSON, bo parser dostaje ten sam `MrcPagedResult`; sprawdzić w teście, że XML jest poprawny dla wyniku skonwertowanego do innego typu.
- `ICaseSearchExtRest` i przykłady żądań (`CaseSearchExtRestRequests`), klucze OpenAPI w `openapi-docs_*.properties` (pl i en ręcznie; es/fr/ko i przegląd de przez `localization-project`).
- Panel `/admin/query-executor` jak „Zapytania Lucene” (JSP, `QueryExecutorPanelController`, `web.xml`, link w `index.jsp`, klucze `admin.queryexec.*`), formularz z wszystkimi opcjami z zadania i selectem `resultTypeName` z kodami typów (wyłączonym dla `CASE_NARRATIVE`).
- Testy: kontroler panelu (uprawnienia: odmowa bez `mrc-sysadmin`), każdy `outputType`, `maxResults` i rozmiar strony w granicach panelu (do 100).

## Przykładowe zapytania do ćwiczenia panelu (6.12.2026, klaster `mercury-cluster`, 3.0.4.74, indeks 21 992 599 dokumentów)

Wszystkie wykonane tylko do odczytu przez `CaseSearchExtRest/searchByQuery` (węzeł 1, `maxResults` 1–2, strona 1; token `mrc-sysadmin`). Czasy to `queryStats.allExecTime` (po rozgrzaniu mogą być niższe). Dane są zanonimizowane (wartości pól losowe, część pól `null`).

**Uwaga: kody typów rozróżniają wielkość liter** (indeks z bazy). `FSMServiceOrder` (224 803 spraw) i `FsmServiceOrder` (0) to różne zapytania; poprawny jest zapis taki jak w `mrcCaseHeader.typeCode`.

| # | Zapytanie (`query`) | Trafienia | Sprawy zależne (`subCollExecCount`) | Czas | Po co |
|---|---|---|---|---|---|
| 1 | `mrc_createDate:[0 TO 9999999999999]` | 21 992 599 | 0 | ok. 180 ms | wszystkie sprawy (punkt odniesienia, jak `verify`) |
| 2 | `mrc_typeCodeValue:FsmAgreement` | 550 980 | 0 | 9 ms | prosty filtr po typie |
| 3 | `mrc_typeCodeValue:FSMServiceOrder AND mrc_status:A` | 38 981 | 0 | 5 ms | typ + status |
| 4 | `mrc_typeCodeValue:(FsmAgreement OR FsmService)` | 3 722 218 | 0 | 68 ms | alternatywa typów |
| 5 | `mrc_typeCodeValue:FsmAgreement AND mrc_createDate:[1771628400000 TO 1771714800000]` | 3 077 | 0 | 10 ms | zakres dat (20–21.02.2026) |
| 6 | `mrc_typeCodeValue:FsmGpsPosition AND positionTime:[1771628400000 TO 1771714800000]` | 8 848 | 0 | 6 ms | zakres po polu daty typu |
| 7 | `mrc_typeCodeValue:FsmAgreement AND agreementId:797777` | 2 | 0 | 12 ms | wyszukanie po kluczu biznesowym (dwie wersje sprawy) |
| 8 | `mrc_typeCodeValue:FsmAgreement AND serviceList.serviceId:1807821` | 4 | 1 | 12 ms | **warunek na sprawie zależnej** (lista `serviceList`) |
| 9 | `mrc_typeCodeValue:FsmAgreement AND serviceList.serviceId:[1800000 TO 1810000]` | 16 007 | 1 | 12 ms | zakres na sprawie zależnej |
| 10 | `mrc_typeCodeValue:FsmAgreement AND serviceList.serviceId:[1800000 TO 1810000] AND mrc_createDate:[1771628400000 TO 1771714800000]` | 3 077 | 14 | 11 ms | korzeń + dziecko razem (dobry do planu wykonania) |

- Plan wykonania zapytania 8 (`explainPlanSearchByQuery`): `CHILD_FIRST`, powód `PROBE`, `rootHits` 550 980, `childHits` 3, `childFirstRatio` 2.0, zagnieżdżona pętla (`NESTED_LOOP`) po `serviceList`; dobry przykład do panelu planu.
- Tabelaryczne: `groupByQuery` z `query=mrc_typeCodeValue:FsmAgreement`, `groupByClause=mrc_status` zwraca 1 wiersz (zapytanie pasuje do 550 980 spraw). `fieldMetricQuery` (pole `mrc_typeCodeValue`, `loadTop=true`, `filterClause` `fsm*` i `Fsm*`) zwróciło `NO_DATA_FOUND`, a `dateMetricQuery` (moje parametry: `groupByClause=month`) `NullPointerException`; nie badałem, czy to błąd, czy zła konstrukcja żądania (do sprawdzenia przy implementacji panelu, bo Excel JSON bazuje na metrykach).
- Zapytanie `*:*` nie działa (obserwacja 48), a pole `sla` w `FakeCaseMapper` ma znaną niezgodność typów (zadanie 257), więc go unikaj.
- Szybkie powtórzenie: skrypt `~/lu2hgdb-run/` na masterze lub `curl` z tokenem (`rest_call` w `pipeline.sh`); przykładowe ciało: `{"context":{"userName":"admin","maxResults":10},"query":"...","page":{"size":10,"number":1}}`.

## Przykłady dla paneli Group By, Date Metric i Field Metric (7.12.2026, klaster `mercury-cluster`, 3.0.4.75, indeks 21 992 599 dokumentów)

Wszystkie sprawdzone tylko do odczytu na węźle 1 (zapytania z panelu: te same pola formularza). W polu „Okres” używaj pola `mrc_createDate`; poniższe zakresy dat to 20–21.02.2026 (`1771628400000` do `1771714800000`). **Ustaw „Maks. wyników” na dużą wartość** (np. 100000000) w panelach Group By i Date Metric: przy małej wartości agregat liczy tylko tyle dokumentów (z `maxResults` 50 grupa miała `cnt` 50).

**Group By** (`groupByQuery`; pole „Group By” to lista pól i funkcji agregujących)

| # | Zapytanie (`query`) | Group By | Wynik | Po co |
|---|---|---|---|---|
| G1 | `mrc_typeCodeValue:FsmAgreement AND mrc_createDate:[1771628400000 TO 1771714800000]` | `trunc(mrc_createDate, DD) as day, count(1) as cnt` | 2 wiersze: 20.02 = 1 260, 21.02 = 1 817 (razem 3 077), ok. 70 ms | liczba spraw na dzień; dobry do wykresu |
| G2 | `mrc_typeCodeValue:(FsmAgreement OR FsmService OR FsmGpsPosition) AND mrc_createDate:[1771628400000 TO 1771714800000]` | `mrc_typeCodeValue, count(1) as cnt` | 3 wiersze (po jednym na typ; FsmAgreement 3 077) | podział według typu |
| G3 | jak G1 | `trunc(mrc_createDate, DD) as day, count(1) as cnt, min(mrc_createDate) as first, max(mrc_createDate) as last` | jak G1 plus pierwsza i ostatnia data dnia (liczby w ms) | kilka funkcji agregujących naraz |
| G4 | jak G1 | `count(1) as cnt` | 1 wiersz, `cnt` 3 077 | samo `count(1)` bez pól (naprawione w zadaniu 268) |

Uwagi: (1) `trunc(..., HH)` zwraca poprawne grupy godzinowe, ale etykieta pokazuje tylko datę (`21-02-2026`), więc godzin nie da się odróżnić; do godzin użyj Date Metric `PER_HOUR`. (2) format miesiąca w `trunc` to `MO` (nie `MM`; dozwolone: YY, MO, WE, DD, HD, HH, MI, SS), nieznany format kończy się `IllegalArgumentException`. (3) **Zapytania obejmujące więcej niż 500 000 trafień są obcinane po cichu**: `mrc_typeCodeValue:FsmAgreement` (550 980 trafień) z `count(1)` daje `cnt` 500 000 i komunikat `ALL`; granica pochodzi z `lucene.query.maxHits`. Dlatego przykłady zawężają zapytanie zakresem dat. (4) Grupowanie po `mrc_status` w tym zakresie zwróciło jedną grupę bez wartości statusu, więc nie nadaje się na przykład.

**Date Metric** (`dateMetricQuery`; pole „Pola dat” = `mrc_createDate`)

| # | Zapytanie (`query`) | Okres | Czas trwania | Wynik |
|---|---|---|---|---|
| D1 | `mrc_typeCodeValue:FsmAgreement` | `mrc_createDate` 20–21.02.2026 | `PER_DAY` | 2026-02-20 = 3 073, 2026-02-21 = 4 |
| D2 | `mrc_typeCodeValue:FsmAgreement` | jak D1 | `PER_HOUR` | grupy godzinowe (np. 2026-02-21 09 = 71, 12 = 68), wykres słupkowy z pikiem w godzinach pracy |

Uwaga: zakres dat podaj w polu „Okres”; sam warunek w `query` nie ustawia przedziału wykresu. Daty w histogramie są w UTC (dlatego 3 073 spraw „20.02”: część to godz. 23 UTC). Pole `mrc_updateDate` nie istnieje w indeksie (`L0009`); używaj `mrc_createDate`.

**Field Metric** (`fieldMetricQuery`; pole „Nazwa pola”, „Filtr”, „Najczęstsze”)

| # | Pole | Filtr | Najczęstsze / sortowanie | Wynik | Po co |
|---|---|---|---|---|---|
| F1 | `mrc_typeCodeValue` | (pusty) | tak / malejąco | 84 wartości; FsmGpsPosition 6 082 682, CrsService 4 585 041, FsmService 3 171 238, Offer 1 270 104 | rozkład typów spraw |
| F2 | `mrc_status` | (pusty) | nie | 4 wartości: a 19 959 919, n 981 795, z 1 050 591, o 294 | wszystkie wartości pola |
| F3 | `mrc_status` | `a, n` | tak / malejąco | a 19 959 919, n 981 795 | filtr wartości (po przecinku, małe litery) |
| F4 | `mrc_typeCodeValue` | (pusty), strona 5 | tak / rosnąco | stronicowanie: `FRAGMENT`, 84 wartości, 17 stron | sprawdzenie stronicowania |

Znane problemy (do obserwacji): (1) filtr po polu o wartościach z wielkimi literami (`mrc_typeCodeValue`) małymi literami zwraca zero (`FsmAgreement, FsmService` daje wartości `fsmagreement` i `fsmservice` z licznością 0); (2) filtr z gwiazdką (`Fsm*`) daje `NO_DATA_FOUND`, a `*Agreement*` kończy się `PatternSyntaxException`.

## Stan otwartych pytań (6.12.2026)

- **CCRTO (punkt 9), odpowiedź autora 2026-12-06:**
  - **`resultTypeName` jest aktywny** także dla `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON`: użytkownik wybiera typ, do którego mają być skonwertowane sprawy, zanim powstanie odpowiedź. Konwersja do typu nie ma nic wspólnego ze standardem CCRTO, więc select `resultTypeName` w panelu jest wyłączony tylko dla `CASE_NARRATIVE` i `LIST_PARAMETERS`.
  - **Kształt odpowiedzi (rozstrzygnięte 2026-12-06):** stronicowany zbiór `CcrtoPropertyCase` (z informacją o stronie, jak w pozostałych wynikach stronicowanych). Dokładny kształt koperty (nazwy pól strony, przestrzenie nazw XML) ustalić przy implementacji na podstawie `case_sample.v2.xml` i zadania 269.
  - Zależność od zadania 269 (konwersja `MrcObject` → `CcrtoPropertyCase`) bez zmian.
- **Gałąź:** `hgdb-268` założona (stan 2026-12-08); PR i merge po stronie autora.
- Pierwszy krok kodu (propozycja): `outputType` w `SearchByQueryWithResultTypeRequest` i rozgałęzienie w `CaseSearchExtRest.searchByQuery`, potem panel.

## Obserwacja 246: kolejność wyniku `findByIdList` (decyzja autora 2026-12-06, w ramach 268)

Kolejność wyniku ma być taka jak lista identyfikatorów w kryterium (lista bywa już posortowana innymi kryteriami, więc zachowanie jej jest oczekiwane); brak gwarancji to błąd.

- **Przyczyna:** `MDataDAOSupport.baseFindByIdList` (`where id in (:idList)`, paczki po `DAOConstants.PACKAGE_SIZE`) zwraca wiersze w kolejności zależnej od planu zapytania. Dalsza ścieżka kolejność zachowuje: `CaseBusiness.findByIdList` → `transform2MrcList` → `Cases2MrcListTransformer` (paczki łączone w kolejności listy). Wyszukiwanie po indeksie (`MSearchProvider`, `resultOrderMap`) kolejność już gwarantuje, więc `searchByQuery` nie jest dotknięte.
- **Poprawka (`mercury-dao`, gałąź `hgdb-268`):** `baseFindByIdList` sortuje wynik stabilnie według pozycji identyfikatora w liście (`sortByIdListOrder`); wiersze spoza listy na koniec. Dotyczy wszystkich DAO opartych na `MDataDAOSupport`/`MBigDataDAOSupport` (m.in. `Case`, `Case2SubCase`). Kompilacja `mercury-dao` przechodzi; testu jednostkowego nie dodano (wymaga bazy).
- **Do sprawdzenia po wydaniu:** `findByIdList` tej samej listy 100 identyfikatorów na trzech węzłach (kolejność identyczna i zgodna z listą), `cmp267-all.sh` (bez pomijania kolejności tablic).

## Kształt odpowiedzi REST i statystyki (decyzja autora 2026-12-06)

- **`outputType=XML` i `EXCEL_JSON`: cała odpowiedź to czysty XML albo czysty Excel JSON** (jak dziś metryki `fieldMetricQuery` i `dateMetricQuery`), **bez koperty i bez `queryStats`**. Dla `JSON`, `CASE_NARRATIVE` i `LIST_PARAMETERS` zostaje dotychczasowy kształt (koperta z `dto`), żeby nie zmieniać zgodności wstecznej. Kształt dla `CCRTO_OPENAPI_*` (czysty XML albo JSON) do potwierdzenia z zadaniem 269.
- **Statystyki zbiera panel**, a nie odpowiedź REST: kontroler panelu woła tę samą logikę co REST, z własnym `QueryStats.queryStatsMonitorEnable(context)` i `getQueryStatsCollector(context)`, i zwraca statystyki obok wyniku (osobne pole w odpowiedzi kontrolera panelu).
- **Stan kodu (sprawdzone 2026-12-06):** statystyki **nie są opcjonalne flagą w kontekście**. `CaseSearchExtRest` zawsze wywołuje `QueryStats.queryStatsMonitorEnable(context)` przy `searchByQuery`, `explainPlan*` i `groupByQuery` (kolektor w `additionalProperty`, zbierany w `QueryStats`), a odpowiedź JSON zawsze dopisuje pole `queryStats`. Opcjonalne jest tylko ich pominięcie w nowych typach wyjścia.
- **Wniosek do implementacji:** wspólna metoda (np. w `CaseSearchExtRest` albo osobna klasa usługowa) wykonuje zapytanie i zwraca wynik razem z kolektorem statystyk; REST składa z niej kopertę (JSON) albo czysty ładunek (XML, Excel JSON), a panel pokazuje wynik i statystyki osobno. Pamięć podręczna odpowiedzi HTTP (`HttpResponseCacheManager`) musi uwzględniać `outputType` w kluczu.

## Postęp implementacji (6.12.2026, gałąź `hgdb-268` w `mercury`, kompiluje się, niewdrożone)

- `SearchByQueryWithResultTypeRequest`: pola `outputType` (enum `OutputType`) i `parameterNames`; brak `outputType` = `JSON` (bez zmian).
- `CaseSearchExtRest.searchByQuery`: `XML` (czysty dokument, `buildMrcPagedResultXML`), `CASE_NARRATIVE` (koperta + `queryStats`), `LIST_PARAMETERS` (koperta; wynik to `MrcSimplePropertyMapGroupedByCaseId` z `getCaseParamsByParamNames`, po jednej sprawie), `EXCEL_JSON` (czysty `Data` jak w metrykach). Domyślne kolumny: `mrcCaseHeader.typeCode`, `.status`, `.inventoryCode` (plus `mrc_case_id`). Typy CCRTO zwracają błąd „not supported yet” do czasu zadania 269.
- Klucz cache odpowiedzi HTTP zawiera `outputType` i `parameterNames` (`HttpResponseCacheManager`).
- Opisy: `ICaseSearchExtRest`, `openapi-docs_pl/en`; es/fr/ko/de do uzupełnienia przez translator.
- Do sprawdzenia po wdrożeniu: nagłówek `Content-Type` dla `XML` (ustawiany z kodu przy `produces` JSON), wydajność `LIST_PARAMETERS` (po jednym wywołaniu na sprawę, strona ≤100).

## Panel „Query Tester” (6.12.2026)

- Nazwa panelu: **Query Tester** (`/admin/query-tester`, `QueryTesterPanelController`, `query-tester.jsp`, teksty `admin.querytester.*`, link `app.index.systemQueryTester`).
- Uwagi autora po pierwszym teście na Tomcacie, wprowadzone: numeracja stron od 1; poprawny przykład zapytania (`mrc_typeCodeValue`, nie `mrc_typeCode`); okres zamiast pola tekstowego (pole daty, data od/do, „Ustaw domyślny okres” = od najwcześniejszej wartości pola w indeksie do dziś, endpoint `period`); prezentacja żądania REST (HTTP i curl) z ikoną kopiowania; wynik, żądanie i plan jako bloki w stylu Markdown z ikoną kopiowania; XML formatowany; węzeł wybiera się na pasku strony (`?n=`, jak w panelu sekretarzy; na pojedynczym Tomcacie pasek węzłów się nie pokazuje), a formularz przeżywa zmianę węzła (sessionStorage). Porównanie węzłów w jednym kliknięciu usunięte (autor chce przełączanie paskiem).
- Dane testowe w `mercury-db-test`: 243 sprawy, 96 typów (`DatasetScenario` z `-Dtest.keep.dataset=true`; nie załadował się `TestMrcObject2.003.xml`, `TypeBasisStaleException`).
- Indeks lokalny `integrations/lucene/index/Case` zbudowany z `mercury-db-test`: 243 dokumenty (zgodnie z bazą). Komenda `generate-lucene Case --threads 4` uruchomiona bez pakietu instalacyjnego: JDK 17, classpath = `mercury-srv-cmd/target/classes` + `picocli`, `fscontext`, `providerutil` (z wydanego pakietu 3.0.4.34) + `apache-tomcat/mercury/lib/*` + sterownik PostgreSQL + katalog `config` (kopia `IBPM/mercury/config` z `commandLine.properties` wskazującym `mercury-db-test`, JMS 51616, hasło zakodowane koderem narzędzia), katalog roboczy `bin` z `../config` i `../JNDI-Directory`. Wymaga zatrzymanego Tomcata (blokada `write.lock`). W logu 6 błędów budowy pól pojedynczych spraw (`ArrayIndexOutOfBounds` w `login.v#2`, `ClassCast` Double/Long dla pól dat), nieblokujących.
- **Dodatkowe kryterium daty (decyzja autora, 6.12.2026):** zawsze obie daty; pusta „od” = pierwszy wpis w indeksie, pusta „do” = dziś, obie puste = brak kryterium. Cel optymalizacyjny: serwer może podzielić zapytanie na np. 10 równoległych, rozłożonych po węzłach, o niepokrywających się przedziałach dat. Każde podzapytanie ma własny limit trafień indeksu (`lucene.query.maxHits`), więc łączny limit rośnie nawet 10-krotnie (wcześniejsza dyskusja o tym i o Grafanie). Panel uzupełnia puste daty przed wykonaniem (endpoint `period`), a zaplecze `searchByQuery` nadal przyjmuje dowolny `additionalDateRange`.
- **Korekta rozumienia podziału na przedziały (6.12.2026):** istotny jest limit **wewnątrz wykonania zapytania**, nie limit systemowy `maxHits`. `LuceneJoinUtil.createJoinQuery` (JOIN rodzic–dziecko) przenosi z podzapytania co najwyżej `MAX_RESULTS_IN_SUBQUERY` = 1000 różnych wartości klucza (limit klauzul `BooleanQuery` 1024); reszta jest pomijana po cichu. Podział na rozłączne przedziały dat daje każdemu podzapytaniu własne 1000 kluczy. Obserwacja 247.

## Domknięcie panelu (6.12.2026, wieczór; sprawdzone przez autora na lokalnym Tomcacie)

- **Poprawka `additionalDateRange` (obserwacja 248).** Plan zapytania w panelu ujawnił, że kryterium dat było doklejane jako `(zapytanie) +zakres`, czyli zapytanie stawało się opcjonalne i wyszukiwanie zwracało wszystko z zakresu. `QueryExplainPlan.prepare` i `DateMetricQuery.prepare` budują teraz `+(zapytanie) +zakres`. Zmiana dotyczy każdego klienta API z `additionalDateRange`, nie tylko panelu.
- **`IndexField.casePath`** (`mercury-lucene-indexes-api`): nazwa pola do użycia w `parameterNames`, w odróżnieniu od nazwy pola indeksu Lucene. Wylicza ją `CasePathResolver` (`mercury-lucene-indexes`): parametr sprawy = nazwa parametru; pola nagłówka sprawy = `mrcCaseHeader.<pole>` (np. `mrc_Case_id` → `mrcCaseHeader.caseId`, `mrc_typeCodeValue` → `mrcCaseHeader.typeCode`); pozostałe puste („tylko w indeksie”, dług techniczny: pola spoza indeksu nie mają podpowiedzi). Pole jest widoczne w WS i REST (`CaseIndexerFieldsManagerRest`).
- **Podpowiedzi w formularzu** (endpointy `fields` i `types` kontrolera panelu): `query` i `sortClause` podpowiadają nazwy z indeksu (sortowanie tylko pola `sorted=true`), `parameterNames` nazwy `casePath`, każda pozycja pokazuje obie nazwy (`mrc_typeCodeValue → mrcCaseHeader.typeCode`) z etykietą, kategorią i typem wyszukiwania; `resultTypeName` podpowiada kody typów spraw (`CaseTypeOpenApiService.listCodes`). Pola z etykietą `@deprecated` są pomijane. Etykieta pola `parameterNames` ostrzega, że to nazwy pól sprawy, a nie indeksu, i odsyła do https://hgdb.org/pl/docs/Architecture/Index_Lucene/.
- **`EXCEL_JSON` z `resultTypeName`:** kolumny wynikają z typu, jak w eksporcie (pola nagłówka bez `caseId` + parametry typu w kolejności pozycji; `CaseTypeOpenApiService.typeParamNames` czyta leniwą listę w transakcji); pole `parameterNames` jest wtedy nieaktywne. Jawna lista `parameterNames` ma pierwszeństwo na poziomie REST. Typ nie zawęża wyników (robi to zapytanie).
- **Tłumaczenia:** de, es, fr, ko dla `admin.querytester.*` i opisów `outputType` i `parameterNames` w `openapi-docs_*` wykonał translator (`localization-project`, Gemini, walidacja bez błędów; jedno ostrzeżenie dla fr: wartość identyczna ze źródłem). Zmiany w plikach tylko dopisują klucze.
- **Testy:** autor sprawdził panel ręcznie; testów jednostkowych kontrolera i `CasePathResolver` nie dodano (decyzja autora).
- **Do zrobienia po zadaniu:** `CCRTO_OPENAPI_*` (zadanie 269); weryfikacja obserwacji 246 i 247 po wydaniu na klastrze; pomiar kosztu `EXCEL_JSON` z pełnym zestawem pól typu (wywołanie `getCaseParamsByParamNames` na sprawę).

## CCRTO w 268: rozpoznanie przed wdrożeniem (2026-12-07)

Decyzja autora: wyjścia `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON` mają wejść do wydania 3.0.5.1, jako wstęp do standardu przed zadaniem 269 (które zostaje „not now”). Konwersja powstaje **raz, w 268**, a 269 użyje jej w `CaseBusinessCcrtoRest/Soap` (zasada reuse).

**Stan, zweryfikowany w kodzie (tylko odczyt):**

- `ccrto-openapi` (`D:\workspace\git\ccrto-openapi`): `CcrtoPropertyCase` ma `caseHeader` (`CaseHeader`) i dynamiczne parametry (`add(CcrtoProperty)`, nazwa parametru wymagana, JAXB przez `@XmlAnyElement(lax)`). Typy własności: `String`, `Number`, `Integer`, `Currency`, `Date`, `Boolean`, `Lob`, `URL`, `List`, `Map`, `NameValuePair`, `Entry`, `Any`, a także zagnieżdżony `Case`. JSON przez `JsonObjectMapper`, XML przez JAXB (wzorzec `case_sample.v2.xml`). Test `CcrtoPropertCaseTest` pokazuje budowę sprawy ręcznie.
- **Brak konwersji Mercury → CCRTO.** W `mercury` i `mercury-lib` nie ma kodu budującego `CcrtoPropertyCase` z `MrcObject`. `org.mercury.ccrto.CcrtoContextUtils` tworzy tylko `Context` dla serwera POI.
- **Brak koperty strony wyniku w `ccrto-openapi`.** W `messaging` jest tylko `SaveRequest` (`context`, `data`, `options`). Stronicowany zbiór `CcrtoPropertyCase` wymaga nowej koperty (propozycja: `QueryResponse` z `context`, `data`, informacją o stronie i `resultSize`), po stronie `ccrto-openapi` albo `mercury`.
- **Niezgodność typu id:** `ccrto-openapi` `CaseHeader.previousVersionId` to `Long`, a w Mercury (po zadaniu 169) `String` (`MrcCaseHeader.previousVersionId`, `rootVersionId`). Wymaga poprawki w `ccrto-openapi` (zmiana na `String`, nowa wersja biblioteki i podbicie `ccrto-openapi.version` w `mercury`). `CaseHeader.id` jest już `String`.
- **Źródło danych w Mercury:** `MrcObject` z `MrcCaseHeader` (id, typ, grupa, magazyn, daty, użytkownicy, status, ceny, wersje, `subCaseReferenceId`, `dirty`) oraz własności `MrcSimpleProperty`, `MrcList`, `MrcLobProperty`, zagnieżdżony `MrcObject` (podsprawy).

**Zakres do zrobienia:**

1. Konwerter `MrcObject` → `CcrtoPropertyCase` (nagłówek: mapowanie pól `MrcCaseHeader` → `CaseHeader`, w tym `CaseType`, `CaseGroup`, `CaseStore`, `ContextUser`, `ContextUserRole`, status; parametry: wg typu atrybutu na `CcrtoProperty*`; listy, LOB i podsprawy), w `org.mercury.ccrto` (nowe klasy w `org.mercury`).
2. Koperta strony (`data` + informacja o stronie + `resultSize`) i serializacja do JSON i XML.
3. Poprawka `ccrto-openapi` (`previousVersionId` na `String`, ewentualnie koperta) i podbicie wersji.
4. Obsługa `outputType` w `CaseSearchExtRest.searchByQuery` (z `resultTypeName` aktywnym) i w panelu (zakładka wyniku, podpowiedź, tłumaczenia, opis OpenAPI).

**Szacunek (nie pomiar):** 2–3 dni roboczych, z czego największe ryzyko to mapowanie typów atrybutów na `CcrtoProperty*` oraz serializacja JAXB z dynamicznymi nazwami parametrów (wzorzec w testach `ccrto-openapi` istnieje). Wymaga zmiany w drugim repozytorium (`ccrto-openapi`) i jego wydania przed wydaniem Mercury.

## Decyzja: CCRTO przeniesione do 269 (2026-12-07)

Po rozpoznaniu (sekcja wyżej) autor zdecydował: **zakres CCRTO nie wchodzi do 268 ani do 3.0.5.1**; przechodzi do zadania 269 (konwerter `MrcObject` → `CcrtoPropertyCase`, koperta strony, poprawka `ccrto-openapi` `previousVersionId` na `String`, obsługa `outputType` w `searchByQuery` i w panelu).

Zmiana w kodzie 268: z listy `outputType` w panelu (`query-tester.jsp`, tablica `OUTPUT_TYPES`) usunięto `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON`. Klucze `admin.querytester.outputTypes.CCRTO_*` w `WebAppMsg_*` i wartości enumu `OutputType` zostają (nieużywane w GUI), do wykorzystania w 269. Obsługa w usłudze `searchByQuery` nie istnieje (`outputType` CCRTO jest „jeszcze niewspierany”, jak w opisie OpenAPI).

## Równoległe wykonanie zapytań po przedziałach dat (decyzje autora 2026-12-07)

Mechanizm w 268, bez osobnego zadania. **`additionalDateRange` jest opcją**: gdy zakres jest jawny (`pole:[od TO do]`), serwer dzieli go na rozłączne przedziały i wykonuje części równolegle; zakres otwarty (`*`) lub brak zakresu oznacza wykonanie sekwencyjne jak dotychczas. Nie ma osobnego parametru w żądaniu.

**Konfiguracja w `mercury.properties`:**

- `mercury.query.parallel.threads` (domyślnie **10**, 1 wyłącza mechanizm): liczba wątków i maksymalna liczba części.
- `mercury.query.parallel.remote.percent` (zakres **0–60**, domyślnie **0**): jaki procent części równoległych ma być wysłany na inne węzły klastra; reszta jest wykonywana lokalnie. Nowe, do zrobienia.

**Zakres usług:** wszystkie, które przyjmują `additionalDateRange`: `searchByQuery`, `groupByQuery`, `dateMetricQuery`, `explainPlanSearchByQuery`, `explainPlanGroupByQuery`. `fieldMetricQuery` nie ma dat, więc nie wchodzi.

**Scalanie:** `dateMetricQuery`: suma histogramów (zrobione). `groupByQuery`: sumowanie grup o tym samym kluczu. `searchByQuery`: `totalHits` jako suma, flaga obcięcia jako OR, listy scalane wg sortowania (`TopDocs.merge`), każda część zwraca do `offset + pageSize` wyników. Plany: plany części i czas łączny.

**Rozpoznanie klastra (tylko odczyt):**

- Przekazywanie zapytań do innego węzła już istnieje: `mercury-srv-slave`, `CaseSearchBusiness` (metody typu `dateMetricQuery`) sprawdza `ClusterUtils.checkLocalExcecution(context, ClusterMethodType.LUCENE_SERACH, RMI)` i woła `clientCaseSearcherRMI.<operacja>(…, additionalDateRange, …)` na wybranym węźle; przy `RemoteAccessException` wraca do wykonania lokalnego (`isPossibleLocalExecution`). Wybór węzła i kontrola wersji węzłów są w `NodeStatusMonitor`.
- **Do zaprojektowania:** (1) **ochrona przed rekurencją**: węzeł, który dostaje część, wykonuje ją lokalnie i nie dzieli dalej (znacznik w kontekście wywołania); (2) **wybór węzłów** dla części zdalnych (partnerzy z zgodną wersją, rozkład równomierny); (3) **liczba części zdalnych** = zaokrąglenie `części × procent / 100`, lokalnie co najmniej 40%; (4) **awaria węzła**: część wraca do wykonania lokalnego; (5) **orkiestracja na poziomie biznesowym** (wspólna dla trybu jednowęzłowego i klastra), nie w `DateMetricQuery`; `DateMetricQuery.prepareAndExecute` zostaje wykonawcą części lokalnych.
- Przy trybie jednowęzłowym (`single.node`) procent jest ignorowany (brak innych węzłów). Wariant kodu klastra sprawdzić śladem w logu przed wnioskiem (zasada z pamięci).

**Stan kodu (hgdb-268, `mercury`, kompilacja offline `mvn -o compile` modułów, bez testów i bez instalacji):**

- **Zrobione dla `dateMetricQuery`** (lokalnie i na klastrze): `ParallelDateRange` (podział zakresu, pula wątków, `mercury.query.parallel.threads`, `mercury.query.parallel.remote.percent` obcięty do 0–60), `DateMetricQuery.prepareAndExecute` (części lokalne w puli, części zdalne przez `RemoteParts`, suma histogramów, **awaria węzła: część wraca do wykonania lokalnego**), `CaseSearcher.doDateMetricQuery` i `dateMetricQueryPart`, rozdział części proporcjonalnie do `cpuIdle` węzłów metodą największej reszty (`CaseSearcher.assignNodes`, od najmniej obciążonego), `NodeStatusMonitor.getOnlineLucenePartnerNodes` (online, zgodna wersja, własny indeks, rola odczytu, bez własnego węzła), `QueryStatsCollector.collect` jako `synchronized`.
- **Zmiana API RMI (`hgdb-rmi-server-api`):** nowa metoda `ICaseSearcherRMI.dateMetricQueryPart` i klasa `DateMetricPartResult` (surowe histogramy). Implementacje: `CaseSearcherRMI` (`mercury-ws-server`), `ClientCaseSearcherRMI` (`mercury-srv-slave`), `ClusterRemoteQueryPartExecutor` (`mercury-srv-slave`, żądanie `directRequest`, więc węzeł docelowy nie przekazuje części dalej). `Context.additionalProperties` jest `transient`, więc ochroną przed odbiciem jest `directRequest` i wywołanie metody `...Part` bez decyzji klastra.
- **Właściwości w `integrations/mercury.properties`:** `mercury.query.parallel.threads=10`, `mercury.query.parallel.remote.percent=0`.
- **Do zrobienia:** `groupByQuery`, `searchByQuery`, plany (`explainPlan*`) razem z częścią zdalną (wymagają kolejnych metod `...Part` w RMI i scalania `QueryResultSupport`), panel (pokazanie części i czasów), tłumaczenia opisów, testy poprawności i pomiary. Ograniczenie: węzeł, do którego trafiło całe zapytanie przez przekierowanie klastra, może sam rozesłać części; pętla nie powstaje, bo części idą metodą `...Part`.

**Test poprawności (do zrobienia):** wynik dla N = 2, 4, 10 części identyczny z N = 1 (jak w 119), osobno lokalnie i na klastrze trójwęzłowym; granice przedziałów (rekord dokładnie na granicy trafia do jednej części).

## Stan po implementacji pozostałych usług i testach (2026-12-07, popołudnie)

**Zrobione (hgdb-268, `mercury`, niezacommitowane):**

- `searchByQuery`, `groupByQuery`, `explainPlan*` korzystają z tego samego podziału co `dateMetricQuery`. Każda część wykonuje `QueryExplainPlan.executeRows`, potem scalane są `TopDocs` i wiersze (`ParallelPlanExecutor.merge`), a grupowanie, sortowanie i stronicowanie robi jednorazowo `finishExecute`. Dzięki temu `avg`/`min`/`max` są poprawne (nie sumujemy gotowych grup). `QueryExplainPlan.execute` rozdzielono na `executeRows` + `finishExecute`.
- Części zdalne dla wszystkich usług: `ICaseSearcherRMI.queryRowsPart` (wynik jako zserializowany `PlanRowsPart`), `ClusterRemoteQueryPartExecutor` (liczniki `getPartsSent`/`getPartsFailed`); numery dokumentów części zdalnych przesuwane o `1<<27 * (i+1)`.
- REST `explainPlan`: pole `parallelParts`.

**Błędy znalezione przy testach klastrowych i naprawione:**

1. **Klucz pamięci podręcznej zapytania cząstkowego** (`QueryExplainPlan.executeQuery`) nie zawierał pól odczytywanych z dokumentów. Wyszukiwanie (id w pierwszej komórce) i grupowanie z tym samym warunkiem, sortowaniem i `maxResults` dostawały ten sam wynik z cache, więc `groupByQuery` po `searchByQuery` kończył się `NumberFormatException` (id sprawy parsowane jako liczba). To **nie** był problem zmiany `Long`→`String` w identyfikatorach. Błąd dotyczył także dotychczasowego kodu (produkcji). Poprawka: `DataCollectorManager.getArguments()` wchodzi do klucza.
2. **`groupByQuery` z samym `count(1)`** (bez pól) kończył się `NullPointerException` w `QueryResultExcelRow.initPoiHeaderData` (brak nagłówka wyniku). Poprawka: przy pustych argumentach grupowania plan czyta pole id sprawy (`QueryExplainPlan.prepare`).

**Testy:**

- `ParallelDateRangeTest` (podział zakresu), `ParallelDateMetricPerfTest`, `ParallelPlanPerfTest` (1 vs 10 wątków, części zdalne zaślepką, awaria węzła): wyniki identyczne. Pomiar na 22 mln spraw: `dateMetric` 3,7×, `searchByQuery` 2,2×, `groupBy` niewielki zysk.
- `ParallelQueryClusterTest` (`mercury-srv-slave`, profil `scichy-test`, węzeł 2 = test, węzeł 1 = Tomcat): wiersze i grupy lokalnie równolegle oraz z 4 z 10 części na węźle 1 równe wynikowi sekwencyjnemu, 0 nieudanych części, `count(1)` bez pól. Przechodzi. Klucz `test.skip.package.ParallelQueryClusterTest` w profilu `scichy` powinien być `true`.
- Istniejące `LuceneQuery*Test`, `SingleLuceneQuery*Test`: bez błędów (8 pominiętych przez klucze `test.skip`).

**Do zrobienia:** panel „Tester zapytań” (pokazanie części i czasów), tłumaczenia opisów OpenAPI dla `parallelParts` i nowych właściwości, sprawdzenie ścieżki zdalnej dla rodzaju CASE w klastrze (przetestowane ROWS i GROUP BY), pomiar na klastrze trójwęzłowym.

## Cztery panele testera i ikona pomocy (2026-12-07, wieczór)

**Decyzja autora:** cztery osobne panele na wspólnej bazie (wariant B), z wykresem wyniku w jednej zakładce. Autor jest skłonny zrezygnować z Grafany w wydaniu 3.0.5.1, jeśli panele z wykresami (`dateMetric`, `fieldMetric` i wybrane `groupBy`) to zastąpią. Panele sprawdzone przez autora na Tomcacie: działają.

- **Zaplecze:** `AbstractQueryTesterController` (wspólne `period`, `types`, `fields`, `defaults`, kontekst, strona, statystyki) i cztery kontrolery: `QueryTesterPanelController` (`/admin/query-tester`, `searchByQuery`), `GroupByTesterPanelController` (`/admin/group-by-tester`, `groupByQuery` i `explainPlanGroupByQuery`), `DateMetricTesterPanelController` (`/admin/date-metric-tester`, `dateMetricQuery`), `FieldMetricTesterPanelController` (`/admin/field-metric-tester`, `fieldMetricQuery`). Metryki nie mają planu, `fieldMetric` nie ma okresu. Ścieżki są w `web.xml` (rola `mrc-sysadmin`) i w menu głównym.
- **Frontend:** wspólne fragmenty `pages/admin/include/queryTester{Style,Period,Options,Results,Lib}.jsp`. Biblioteka `QT.start(konfiguracja)` niesie całą logikę, panel to formularz i konfiguracja (pola, opcje kontekstu, podpowiedzi, `collect`/`body`/`validate`). Wykres jest w czystym SVG (słupkowy i liniowy, do 8 serii, paleta kategorialna o stałej kolejności, podpowiedź po najechaniu), bez bibliotek zewnętrznych.
- **Teksty:** wspólne klucze `admin.querytester.*`, własne `admin.groupbytester.*`, `admin.datemetrictester.*`, `admin.fieldmetrictester.*`; `AdminMessages.forPage` przyjmuje kilka stron (szczegółowa przesłania wspólną we wszystkich językach). Klucze pl i en są, de/es/fr/ko wykonuje translator (`localization-project`); do tego czasu `AdminMessagesTest.everyAdminKeyExistsInAllLanguages` pada (zamierzona blokada).
- **Ikona pomocy** (`mercury-gui-core`, wspólny szablon `mercury-ui/navbar.jsp`, więc w `mercury-ws-app` i `mercury-gui-auth`): „?” obok wyboru języka, otwierana w nowej karcie. Adres liczy `org.mercury.gui.help.HelpLinks` ze ścieżki strony (najdłuższy pasujący prefiks; przy forwardzie bierze adres pierwotny). Reguły i adres bazowy są w `mercury-ui-help.properties`, filtrowanym przez Maven (`hgdb.docs.baseUrl`, domyślnie `https://hgdb.org`, nadpisanie `-Dhgdb.docs.baseUrl=...`), czyli ustawiane przy budowaniu, nie w konfiguracji produkcyjnej. Mapowanie: `/mercury-ws-app/` i pozostałe strony → `intro`; `/mercury-gui-auth/*` → `GUI_Application_overview/Auth_administration`; `admin/secretaries` → `GUI_Application_overview/Data_secretaries`; `admin/lucene-queries` i cztery testery → `API/Search_services` (osobnych artykułów brak). Język dokumentacji: `pl` dla interfejsu polskiego, `en` dla pozostałych (w `docusaurus-hgdb` są tylko `pl` i `en`). Klucz tekstu `mgui.help` dodany do pl i en (pozostałe języki biorą angielski z pakietu bazowego do czasu tłumaczenia). Test: `HelpLinksTest`.

## Agregacja groupBy, części zdalne i domknięcie (2026-12-08)

**Rozwiązane (obserwacje 257, 259, 261, 262; szczegóły w `docs/obserwacje.md`):**

- `groupByQuery` liczy grupy na bieżąco w kolektorze (`GroupByMetricQuery`, `DocGroupByAggregateCollector`, `DocGroupByJoinCollector` dla CHILD/PARENT), pamięć zależy od liczby grup (`lucene.query.groupby.maxgroups`), wynik nie jest obcinany `maxHits`. Odczyt pól z DocValues (`lucene.query.groupby.read`).
- Części zdalne (RMI `groupByQueryPart`): działają na klastrze 3.0.4.80. Podział na części jest po **wartościach** zakresu dat, nie po liczbie dokumentów, więc zakres musi pasować do rozkładu dat (zakres 1970–2100 dawał 94,7 s i puste części zdalne, zakres 2000–2026 dał 29,3 s przy poprawnych 21 992 598 sprawach).
- `count(1)` bez pól grupujących: naprawione w `isApplicable` (jedna grupa z pustym kluczem), testy `GroupByMetricQueryTest` (21 testów).
- Przyczyna niestabilnych testów (259): `FakeCaseMapper.getLuceneFields()` zmieniał współdzieloną mapę bazową; naprawione kopią. Produkcyjne mappery nie mają tego błędu.
- Opcja B z obserwacji 262: `lucene.query.groupby.codefields` (plikowo, przez `LuceneProperty`), tryb `CODED` w `GroupByFieldReader`; dynamiczne ustawienie dostarczy zadanie 272 przez fasadę `LuceneProperty`, bez zmian w kodzie grupowania.

**Zostaje poza 268:** obserwacja 263 (domyślny `maxgroups`, `ExitOnOutOfMemoryError`, sonda liveness), obserwacja 260 (`mercury-cmd` 3.1.4.60 i `lu2hgdb-runner`), zadanie 272.

**Wydanie:** 3.0.4.81 (poprawka `count(1)` i opcja B) buduje autor lokalnie; wdrożenie na klaster `kubectl set image` po zgodzie autora.

**Wdrożenie 3.0.4.81 (2026-12-08):** pakiet wysłany do Nexusa, obraz `mercury-hgdb-3.0.4.81` zbudowany i wypchnięty, `kubectl set image` node1→node2→node3 (JAVA_OPTS bez zmian, `percent=50`). Sprawdzenie: `groupByQuery` z samym `count(1) as cnt` (zakres 2000–2026) zwraca HTTP 200 w 1,9 s, 21 992 598 spraw (wcześniej `NullPointerException`). `lucene.query.groupby.codefields` na klastrze nieustawione i niezmierzone.

**Pomiar `lucene.query.groupby.codefields=mrc_status` na klastrze (2026-12-09, 3.0.4.83, ok. 22 mln spraw, `percent=50`):** `groupByQuery` `mrc_status, count(1) as cnt`, zakres dat 2000–2026, wywołanie panelu `/admin/group-by-tester/execute` na node1, nadpisanie ustawiane z panelu `/admin/settings` dla `*` (bez restartu).

| Stan | Czas | Wynik |
|---|---|---|
| bez `codefields` (domyślnie) | 29,3 s; 27,4 s | A 19 959 919, N 981 795, O 294, Z 1 050 591 |
| `codefields=mrc_status` | 1,37 s; 1,45 s | identyczny |
| po usunięciu nadpisania | 27,4 s; 28,6 s | identyczny |

Przyspieszenie ok. 20×, wynik bez zmian. **Pułapka pomiaru:** `cacheUsage=NONE` nie omija pamięci podręcznej wyniku zapytania; przy powtórzeniu tego samego zapytania odpowiedź przychodzi w ok. 1,5 s niezależnie od ustawień (pierwsze podejście dawało takie czasy i było bezwartościowe). Każde wywołanie trzeba różnicować (tu: koniec zakresu dat −1 ms).
