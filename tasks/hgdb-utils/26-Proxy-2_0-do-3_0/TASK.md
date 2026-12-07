# [26] Proxy 2.0 do 3.0

https://github.com/slawascichy/hgdb-utils/issues/26

**Status (2026-12-07):** pomysł i analiza wstępna, kod nie powstał. Zadanie jest **poza wydaniem 3.0.5.1** (decyzja autora 2026-12-07: w wydaniu najwyżej zapowiedź i pilotaż). Analiza szczegółowa: `docs/migracja-z-3-0-1-na-3-0-5.md` w workspace.

## Idea

Aplikacja proxy (osobny moduł w `mercury-cmd`/`hgdb-utils`), która pozwala klientom na starej wersji (INEA, Fiberhost: gałąź `v3.0.1.20210709`, model API 2.0, model indeksu Lucene 2.0) przejść na serwer 3.0.5.x **bez zmian w ich integracjach** na czas przejściowy. Proxy wystawia **zamrożony kontrakt SOAP klienta** (`Long` jako id sprawy) i woła nowy serwer (`String` jako id sprawy). Po przepięciu integracji na nowe API proxy się wyłącza.

Po co: klienci nie przechodzą na nowe wersje, bo (relacja autora):

1. używają SOAP na własnej szynie (klient z WSDL) i RMI, więc **zmiana API** jest dla nich problemem,
2. zmiana identyfikatora sprawy z `Long` na `String` łamie systemy zewnętrzne, które trzymają id jako `Long` i **nie przyjmą nowego formatu**,
3. **zmiana modelu** (indeks Lucene 2.0 → 3.0).

Nowy serwer daje zmierzone zyski (plan zapytań 7,6×, import 22 mln spraw, eksport, `findByIdList`), więc upgrade ma sens biznesowy; brakuje tylko ścieżki bez bólu. To jest główny argument sprzedażowy dla starych klientów (patrz `docs/zmiany-od-2022-dla-klientow.md`, `docs/mapa-demo-3-0-5-1.md`).

## Ustalenia (zweryfikowane w kodzie lub podane przez autora)

- **Kontrakt klienta:** `mercury-v3.0.1.20210709/mercury-ws-app/wsdls/CaseBusinessAction/CaseBusinessAction.wsdl` i `CaseBusinessAction_1.wsdl`. Zostały **specjalnie wygenerowane dla klienta** (2017-05-31) i dołączone do aplikacji, aby klient miał stałą definicję usługi mimo zmieniającego się serwera. Usługa `ICaseBusinessAction`, 32 operacje, parametry `arg0…argN`. „W głównej mierze” klienci używają tej usługi.
- **Id sprawy w `master`:** `Case.id` to `String`; nowe id ma postać `<kodTypu>.<numer z sekwencji>` (`CaseHelper.createCaseId`, wywołanie w `CaseDAO` przez `createNewId()`). `createNewId()` jest **wspólne dla wszystkich typów** (potwierdził autor), więc numer jest globalnie unikalny. Istniejące sprawy zachowają id bez prefiksu, jeśli migracja kolumny użyje zwykłego rzutowania na `varchar` (**do potwierdzenia dla tabeli spraw**).
- **Tablica mapująca jest konieczna** (decyzja autora, wariant 1): dla `find(Long)` nie wiadomo, jakim prefiksem uzupełnić numer. Tablica `numer (Long) → pełne id (String)` żyje **w proxy** (nie w bazie Mercury). Wpis powstaje, gdy id wychodzi do klienta przez proxy.
- **Zakres operacji `ICaseBusinessAction` względem `master`:**
  - 8 operacji z id sprawy w parametrze (`Long` → `String`): `find`, `findXML`, `findByIdList`, `findByIdListXML`, `getCaseParamsByParamNames`, `loadSubCaseXML`, `remove`, `removeList`,
  - `updateCaseParamsByParams`: inny kształt żądania (WSDL `(Context, Long id, mapa)`, `master` `(Context, MrcSimplePropertyMapGroupedByCaseId)`), więc proxy musi przebudować żądanie,
  - **`findByGroupCaseIds`(+XML) i `findLastByBpmId`(+XML) zostają `Long`** (id grupy, id procesu BPM): proxy **nie tłumaczy** ich po typie, tylko po nazwie operacji,
  - pozostałe operacje mają te same podpisy, ale **odpowiedzi** (`MrcObject`, `MrcList`, XML) zawierają id spraw i trzeba je przepisywać,
  - 44 operacje z `master` są nowe i klienta nie dotyczą.
- **Kanały klientów:** SOAP z WSDL **oraz RMI** (dlatego zamrożono `mercury-client` i szuka się nowej integracji z IBM BAW, zadanie 215). W `v3.0.1.20210709` `remoting-servlet.xml` eksportuje 67 usług przez `HttpInvokerServiceExporter` i 2 przez `RmiServiceExporter` (serializacja Javy).
- **Model indeksu:** nie wymaga proxy. Indeks buduje się od nowa z bazy, także w modelu 2.0 (`mercury.lucene.model.version=2`), co zachowuje nazwy pól w zapytaniach klienta.
- **Zasada projektu:** upgrade wymienia cały serwer, bez warstw zgodności w serwerze. Proxy jest **poza serwerem**, więc zasady nie łamie; to osobny produkt, który trzeba utrzymać i wygasić.

## Zakres

**W zakresie (etap 1):** proxy SOAP dla usługi `ICaseBusinessAction` według zamrożonego WSDL.

**Poza zakresem (do osobnej decyzji):**

- **RMI/HttpInvoker.** Proxy dla serializacji Javy jest znacznie droższe: pośredniczy między dwiema wersjami tych samych klas (`Case.id` `Long` u klienta, `String` na serwerze, różne `serialVersionUID`), więc wymaga osobnych classloaderów albo własnych DTO. Propozycja: klienci przepinają RMI na SOAP/REST przed upgrade; trzeba ustalić, które usługi RMI faktycznie wołają.
- Pozostałe usługi SOAP poza `ICaseBusinessAction` (do ustalenia z logów klienta).

## Założenia projektowe (propozycje do potwierdzenia)

1. **Szkielet z WSDL klienta** (`wsdl2java` CXF), a nie z interfejsów `master`. Klient wygenerowany z tego samego WSDL jest gotowym testem zgodności.
2. **Tablica** w bazie (nie w pliku), z indeksem po numerze, zapisem wsadowym (`INSERT … ON CONFLICT DO NOTHING`), współdzielona przez wiele instancji proxy, z kopią zapasową razem z bazą klienta.
3. **Reguły przepisywania id** opisane danymi (które pola `MrcObject`/`MrcList`/XML niosą id sprawy), nie rozproszone po kodzie.
4. Id spoza wzorca (`<typ>.<numer>` lub liczba) obsłużyć jawnie (np. błąd), bo nie ma dla nich odwzorowania na `Long`.
5. Dane klienta (nawet zanonimizowane INEA) tylko w sieci autora.

## Ryzyka i niewiadome

- **Kolizja numerów:** sekwencja po migracji musi startować powyżej największego dotychczasowego `Long`.
- **Gdzie w `MrcObject`, `MrcList` i XML siedzi id sprawy**, i jak wygląda `saveXML` (w `master` parametr to `Object`): **nie zbadane**, to pierwszy punkt analizy.
- **Czy serwer 2021 realizuje WSDL dokładnie** (zwłaszcza `updateCaseParamsByParams`): nie sprawdzone.
- **Schemat bazy 2021 → 3.0.5:** czy poza typem id wymaga migracji; nie porównywano skryptów `db/` obu gałęzi.
- **Rozmiar tablicy** (liczba spraw tworzonych po upgrade u klienta) i **opóźnienie** dodatkowego skoku sieciowego: do zmierzenia w pilotażu.
- Sprawa utworzona poza proxy (GUI, REST, import) nie ma wpisu, dopóki nie wyjdzie przez proxy; klientowi nie szkodzi, bo jej nie zna.
- Koszt utrzymania drugiego produktu i moment jego wyłączenia (kto jest właścicielem, jak długo działa).

## Porównanie skryptów `db/` (2026-12-07, `mercury-v3.0.1.20210709` vs `mercury`)

Różnice (`diff -rq`): w `master` doszły tylko **skrypty PostgreSQL 01–07** i katalog `db/common`. Poza tym katalogi są takie same (poza arkuszem `.ods` w Oracle). Skrypty w `master`:

| Skrypt | Co robi | Wpływ na migrację klienta |
|---|---|---|
| `01_createCaseTable_partitioned.sql` | `DROP` i nowa tabela `igo_da_cases` z `id varchar(255)`, **partycjonowana `BY RANGE(id)`**, partycja `case_default` | zmiana typu i struktury tabeli spraw |
| `02_createFunction_typecode_trigger.sql` | trigger tworzy partycję typu: zakres `<kodTypu>.0` … `<kodTypu>.Z` | partycja zależy od **prefiksu typu w id** |
| `03`–`05` | partycje dziennikowe tabel archiwalnych BPM i bufora indeksu | nowe dla baz PostgreSQL |
| `06_igo_da_logger_case_id_varchar.sql` | `ALTER … create_case_id TYPE varchar(255) USING create_case_id::varchar` (tabela `igo_da_logger`): „dotychczasowe wartości (liczby) zostają jako tekst” | dowodzi, że **dla loggera** id stare zostają bez prefiksu |
| `07_igo_luc_save_buffer_bulk.sql` | bufor hurtowy sekretarza indeksu (zadanie 114) | nowa tabela |

Skrypt zmieniający istniejącą tabelę spraw ze starego schematu **nie istnieje**: `01_…` jest `DROP` + `CREATE`, a w gałęzi 2021 w `db/postgresql` są tylko skrypty indeksów. Dla nowych baz tabelę tworzy Hibernate (`hibernate.hbm2ddl.auto`), w PostgreSQL jest ustawione `none`.

**Wnioski i pytania (przypuszczenia oznaczone):**

1. **Migracja danych tabeli spraw jest do zaprojektowania** (skryptu nie ma). Dwie drogi, obie z konsekwencjami dla proxy:
   - **Id bez prefiksu** (`12345`): trafią do partycji `case_default` (przypuszczenie: zakres `<typ>.0…<typ>.Z` ich nie obejmuje), więc tracą korzyść z partycjonowania po typie; tablica proxy dla starych spraw zbędna (`String.valueOf`).
   - **Id z doklejonym prefiksem typu** (`<typ>.12345`, kod typu jest w wierszu): sprawy trafiają do właściwych partycji, ale **zmieniają id**, więc tablica proxy musi być wsadowo załadowana dla wszystkich istniejących spraw (dla INEA rząd milionów; wyznaczalna deterministycznie z tabeli spraw) i zmieniają się klucze obce oraz indeks Lucene (przebudowa i tak jest konieczna).
   **Wybrano drugą drogę** (decyzja autora 2026-12-07, patrz niżej).
2. **Silnik bazy klientów: PostgreSQL** (potwierdził autor 2026-12-07, dotyczy INEA i Fiberhost). Skrypty 01–07 są więc właściwe dla migracji; wariant Oracle/MySQL odpada z zakresu.
3. **Sekwencja:** skrypty nie dotykają sekwencji spraw (`CaseSeq`). Warunek „start powyżej największego `Long`” trzeba zapewnić osobno.
4. **Nie porównywałem** treści skryptów 2021 z tabelami tworzonymi przez Hibernate (różnice kolumn encji `Case` w `mercury-core-server` 2021 vs `mercury-lib` `master`). To kolejny krok analizy.

## Decyzja o migracji id istniejących spraw (autor, 2026-12-07)

**Migracja dokleja do istniejących id prefiks typu:** `12345` → `<kodTypu>.12345` (kod typu jest w wierszu sprawy). Numer z sekwencji zostaje ten sam, więc stary `Long` klienta jest częścią nowego id.

Konsekwencje (przypuszczenia, do sprawdzenia w analizie):

- **Tablica proxy `Long → String` jest ładowana wsadowo dla wszystkich istniejących spraw** (z tabeli spraw: numer i `<typ>.<numer>`), a potem uzupełniana dla nowych. Dla INEA to rząd milionów wierszy, więc ładowanie jest jednorazowym zadaniem migracji, nie logiką proxy.
- **Przy `Long` → `String` wystarczy zawsze trafienie w tablicy.** Brak wpisu oznacza błąd (`sprawa nie istnieje`), a nie zgadywanie id bez prefiksu.
- **Skrypt migracji danych trzeba napisać** (skryptu dla tabeli spraw w repozytoriach nie ma): przepisanie `id` w tabeli spraw i **we wszystkich kluczach obcych** (powiązania spraw, podsprawy, historia, dziennik `igo_da_logger`, bufory indeksu, wersje: `root_version_id`, `piervous_version_id`), z zachowaniem spójności; partycje typów (`02_…`) muszą istnieć przed wstawieniem. Wersje dużych tabel (22 mln wierszy w danych testowych) wymagają pomiaru czasu i okna serwisowego.
- **Indeks Lucene i tak jest budowany od nowa z bazy**, więc nowe id trafi do niego bez dodatkowej pracy.
- **Zewnętrzne systemy klienta nie widzą zmiany:** dostają ten sam `Long` przez proxy.
- **Kod typu dla starych spraw** wyznacza się przez `case_type_id` → typ → kod typu (potwierdził autor 2026-12-07), więc nie trzeba sprawdzać, czy tabela 2021 ma kolumnę `type_code`.

## Etapy

1. **Analiza (bez kodu):** lista operacji faktycznie wołanych przez klientów (logi szyny/serwera 2021, osobno SOAP i RMI); format id w `MrcObject`/`MrcList`/XML; porównanie skryptów `db/` (**wstępnie zrobione 2026-12-07**, patrz sekcja wyżej; zostaje porównanie encji `Case` 2021 vs `master` i wybór sposobu migracji id); porównanie realizacji WSDL w serwerze 2021.
2. **Prototyp:** szkielet z WSDL, tablica, 8 operacji z id w parametrach, przepisywanie odpowiedzi dla `find`/`findByIdList`.
3. **Pilotaż** na zanonimizowanych danych INEA: indeks 2.0 zbudowany z bazy, proxy, klient z WSDL, reprezentatywne wywołania; pomiar opóźnienia i rozmiaru tablicy.
4. **Pełny zakres `ICaseBusinessAction`** i test zgodności klientem z WSDL.
5. Decyzja o RMI.
6. Dokumentacja migracji dla klienta (kolejność: baza, indeks 2.0, serwer 3.0.5, proxy, przepięcie integracji, wyłączenie proxy).

## Powiązania

- Workspace: `docs/migracja-z-3-0-1-na-3-0-5.md` (analiza), `docs/zmiany-od-2022-dla-klientow.md`, `docs/mapa-demo-3-0-5-1.md`.
- Zadania: 169 (id sprawy na `String`), 75 (przebudowa indeksu), 215 (nowa komunikacja IBM BPM, „not now”), 211b (wydanie obrazów).
- Kod: `mercury-lib` `CaseHelper`, `mercury` `CaseDAO`, `mercury-ws-server-api20` (`ICaseBusinessAction`), `mercury-v3.0.1.20210709` (WSDL, `remoting-servlet.xml`).
