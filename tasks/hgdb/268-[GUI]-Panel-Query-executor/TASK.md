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
7. **Gałąź i numer:** `hgdb-268`. Do założenia po zamknięciu `hgdb-257c` (w `mercury` jest teraz niezatwierdzona zmiana `SecurityContextHelper` na `hgdb-257c`), z aktualnego `master`.

8. **Dodatkowy typ wyjścia `LIST_PARAMETERS` (5.12.2026):** `outputType` dostaje piątą wartość. Po jej wybraniu panel pokazuje pole tekstowe z nazwami parametrów typu (pól spraw) rozdzielonymi przecinkiem, bez walidacji. Wartość domyślna pola: `mrc_case_id` i 2-3 pola z nagłówka sprawy (np. odpowiednik `typeCode`; dokładną listę ustalić przy implementacji na podstawie `CaseHeader`). Wynik to reprezentacja `MrcPagedResult`, w której elementami są `MrcSimplePropertyMapGroupedByCaseId` (`caseId` plus `fields` jako `MrcSimplePropertyMap`), czyli ten sam kształt co zwraca `getCaseParamsByParamNames`. Dla tego typu `resultTypeName`, jak dla `CASE_NARRATIVE`, nie ma znaczenia (wynik wyznacza lista pól), więc select `resultTypeName` jest wyłączony.

9. **Dodatkowe typy wyjścia `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON` (5.12.2026):** odpowiedź ma być zgodna ze standardem CCRTO z `D:\workspace\git\ccrto-openapi` (Context and Case Request Transportable Objects Open API, wzorowany na TMF). Razem z poprzednimi `outputType` ma więc siedem wartości: `JSON`, `XML`, `EXCEL_JSON`, `CASE_NARRATIVE`, `LIST_PARAMETERS`, `CCRTO_OPENAPI_XML`, `CCRTO_OPENAPI_JSON`.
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

## Stan otwartych pytań (6.12.2026)

- **CCRTO (punkt 9), odpowiedź autora 2026-12-06:**
  - **`resultTypeName` jest aktywny** także dla `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON`: użytkownik wybiera typ, do którego mają być skonwertowane sprawy, zanim powstanie odpowiedź. Konwersja do typu nie ma nic wspólnego ze standardem CCRTO, więc select `resultTypeName` w panelu jest wyłączony tylko dla `CASE_NARRATIVE` i `LIST_PARAMETERS`.
  - **Kształt odpowiedzi (rozstrzygnięte 2026-12-06):** stronicowany zbiór `CcrtoPropertyCase` (z informacją o stronie, jak w pozostałych wynikach stronicowanych). Dokładny kształt koperty (nazwy pól strony, przestrzenie nazw XML) ustalić przy implementacji na podstawie `case_sample.v2.xml` i zadania 269.
  - Zależność od zadania 269 (konwersja `MrcObject` → `CcrtoPropertyCase`) bez zmian.
- **Gałąź:** `hgdb-268` do założenia po zamknięciu `hgdb-267` (PR i merge po stronie autora) i z aktualnego `master`; `hgdb-257c` w `mercury` do ustalenia, czy jest zamknięta.
- Pierwszy krok kodu (propozycja): `outputType` w `SearchByQueryWithResultTypeRequest` i rozgałęzienie w `CaseSearchExtRest.searchByQuery`, potem panel.

## Obserwacja 246: kolejność wyniku `findByIdList` (decyzja autora 2026-12-06, w ramach 268)

Kolejność wyniku ma być taka jak lista identyfikatorów w kryterium (lista bywa już posortowana innymi kryteriami, więc zachowanie jej jest oczekiwane); brak gwarancji to błąd.

- **Przyczyna:** `MDataDAOSupport.baseFindByIdList` (`where id in (:idList)`, paczki po `DAOConstants.PACKAGE_SIZE`) zwraca wiersze w kolejności zależnej od planu zapytania. Dalsza ścieżka kolejność zachowuje: `CaseBusiness.findByIdList` → `transform2MrcList` → `Cases2MrcListTransformer` (paczki łączone w kolejności listy). Wyszukiwanie po indeksie (`MSearchProvider`, `resultOrderMap`) kolejność już gwarantuje, więc `searchByQuery` nie jest dotknięte.
- **Poprawka (`mercury-dao`, gałąź `hgdb-268`):** `baseFindByIdList` sortuje wynik stabilnie według pozycji identyfikatora w liście (`sortByIdListOrder`); wiersze spoza listy na koniec. Dotyczy wszystkich DAO opartych na `MDataDAOSupport`/`MBigDataDAOSupport` (m.in. `Case`, `Case2SubCase`). Kompilacja `mercury-dao` przechodzi; testu jednostkowego nie dodano (wymaga bazy).
- **Do sprawdzenia po wydaniu:** `findByIdList` tej samej listy 100 identyfikatorów na trzech węzłach (kolejność identyczna i zgodna z listą), `cmp267-all.sh` (bez pomijania kolejności tablic).
