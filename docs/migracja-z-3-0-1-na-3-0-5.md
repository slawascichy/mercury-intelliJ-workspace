# Upgrade klientów z `v3.0.1.20210709` na 3.0.5.x: analiza i propozycja proxy (szkic, 2026-12-07)

Dotyczy INEA i Fiberhost. Klienci stoją na gałęzi `v3.0.1.20210709` (`D:\workspace\git\mercury-v3.0.1.20210709`, tag `…178`, ostatni opis `…178-22-g9f6de932`), z modelem indeksu Lucene 2.0 i modelem API 2.0 (SOAP, parametry `arg0`, `arg1`, …) wołanym z własnej szyny.

Opis opiera się na porównaniu kodu obu gałęzi (moduły `mercury-ws-server-api20`) i na decyzji autora z 2026-12-07. Co jest przypuszczeniem, jest tak oznaczone.

## Dlaczego klienci nie przechodzą (relacja autora)

1. **Zmiana API.** Integracje SOAP na szynie klienta są zbudowane na interfejsach 2.0.
2. **Zmiana identyfikatora sprawy z `Long` na `String`.** Dotyka każdej integracji, która trzyma lub generuje id.
3. **Zmiana modelu** (indeks Lucene, nazwy pól).

## Co pokazuje porównanie interfejsów API 2.0 (zweryfikowane w kodzie)

| Cecha | `v3.0.1.20210709` | `master` |
|---|---|---|
| Moduł `mercury-ws-server-api20` (interfejsy generowane z `mercury-ws-server-api`, `arg0…argN`) | jest, 60 plików interfejsów | jest, 59 plików |
| Sygnatury z typem `Long` (wiersze z `Context`) | 131 | 73 |
| `ICaseAction.findByKey` / `findByKeyBag` | `Long` / `Collection<Long>` | `String` / `Collection<String>` |
| Różnice między plikami | 59 z 60 plików różni się | dodane m.in. `searchByQueryXML`, widoki (`getViewInfo`), `forceAddPK`, `checkCaseStatus`; brak `IBpmTaskNarrativeBufferSecretaryManagerAction` |

Wniosek: **moduł API 2.0 w `master` nie jest drop-in dla klienta z 2021**. Kształt metod jest ten sam (`arg0, arg1…`), ale wszędzie tam, gdzie klient przekazuje id sprawy, typ zmienił się na `String`, a dochodzą nowe metody. Zmiana typu dotyka też obiektów przesyłanych w treści (encja `Case`, DTO), nie tylko parametrów. Tego nie sprawdzałem metodą po metodzie.

## Propozycja autora: aplikacja proxy w fazie przejściowej

Proxy stoi między szyną klienta (SOAP 2.0 z `Long`) a nowym serwerem (SOAP z `String`) i tłumaczy identyfikatory.

**Co z tego wynika (przypuszczenia do weryfikacji):**

- **Systemy zewnętrzne trzymają id jako `Long` i nie przyjmą innego formatu** (korekta autora). Proxy musi więc zawsze zwracać `Long`, także dla spraw utworzonych po upgrade.
- **Jak wyglądają id w `master` (zweryfikowane):** nowa sprawa dostaje id `<typeCode>.<numer z sekwencji>`, np. `FsmAgreement.12345` (`CaseHelper.createCaseId` w `mercury-lib`, wywołanie w `CaseDAO` przez `createNewId()`). Istniejące sprawy po rzutowaniu kolumny na `varchar` zachowają postać `12345` (skrypty `db/postgresql/06_…varchar.sql` używają `USING …::varchar`; dla tabeli spraw nie sprawdzałem).
- **Konsekwencja dla proxy (korekta autora: tablica jest konieczna):** przy wywołaniu z `Long` (np. `findByKey`) proxy nie wie, czy szukać `12345`, czy `<typ>.12345`, bo prefiksu nie da się odtworzyć z numeru. Bez tablicy działałoby to tylko dla spraw sprzed upgrade, a i tam nie rozróżni ich od nowych. Dla nowych `Long` niesie sam numer sekwencji (`CaseHelper.getCaseIdLongPart`), ale z samego numeru nie da się odtworzyć prefiksu typu. Są trzy wyjścia:
  1. **Tablica `Long ↔ String` w proxy** (pomysł autora), uzupełniana przy odpowiedziach, w których pojawia się nowe id; jako `Long` idzie numer sekwencji.
  2. **Wyszukanie po sufiksie** w bazie przy każdym wywołaniu z `Long`: odpada (brak indeksu, koszt).
  3. **Zmiana generatora w serwerze** (opcja konfiguracyjna: id bez prefiksu typu, czysto numeryczne): usuwa tablicę, ale to zmiana serwera pod klienta; do rozważenia osobno.
  Warunek poprawności wariantu 1: numer sekwencji jest **globalnie unikalny** i sekwencja po migracji startuje powyżej największego dotychczasowego `Long`. Autor potwierdził (2026-12-07), że `createNewId()` jest wspólne dla wszystkich typów, więc numer jest globalnie unikalny. Zostaje warunek startu sekwencji po migracji powyżej największego dotychczasowego `Long`.
- **Tłumaczenie obejmuje tylko pola id.** Proxy musi przepisywać także treść obiektów (`Case`, DTO, listy powiązań, wyniki wyszukiwania), a nie tylko parametry metod. Przy ~130 sygnaturach z `Long` jest to największa część kosztu. Dobry kandydat do **generowania z tego samego generatora** (`mercury-ws-server-api20-generator`), który już produkuje interfejsy 2.0.
- **Zakres:** proxy nie rozwiąże trzech spraw: nowych metod (klient ich nie zna, więc nie szkodzą), metod usuniętych (`IBpmTaskNarrativeBufferSecretaryManagerAction`), oraz zmian formatu XML od 3.0.4.2 (Dla klientów XML, nie `arg0`; do sprawdzenia, czy klienci go używają).
- **Zmiana modelu indeksu:** nie wymaga proxy. Indeks buduje się od nowa z bazy, także w modelu 2.0 (`mercury.lucene.model.version=2`), co zachowuje nazwy pól w zapytaniach klienta. Zapytania Lucene z id `Long` w treści (np. `mrc_Case_id:123`) są w porządku, bo indeks i tak trzyma id jako tekst.

**Zastrzeżenie wobec reguł projektu:** ustalona zasada brzmi „upgrade wymienia cały serwer, bez okresów przejściowych i warstw zgodności w serwerze”. Proxy jest **poza serwerem** (osobna aplikacja, osobny cykl życia, wygaszana po migracji integracji klienta), więc zasady nie łamie, ale to nowy produkt do utrzymania. Warto uzgodnić z autorem: kto go wdraża, kto jest właścicielem i jak długo działa.

## Szkic proxy SOAP z tablicą w proxy (wariant 1, decyzja autora 2026-12-07)

Szkic projektowy. Nie ma kodu ani repozytorium. Zakres: tylko SOAP (WSDL); RMI osobno.

**Zasada tablicy.** Para `numer (Long) → pełne id (String)`. Wpis powstaje **w chwili, gdy id wychodzi do klienta przez proxy**. Z tego wynika niezmiennik: każdy `Long`, który klient posiada, przeszedł przez proxy (albo pochodzi sprzed upgrade), więc proxy go zna albo to stare id.

**Tłumaczenie w dwie strony:**
- **Klient → serwer (`Long` → `String`):** trafienie w tablicy daje pełne id (`FsmAgreement.12345`). Brak wpisu: id sprzed upgrade, więc `String.valueOf(numer)` (przy założeniu rzutowania kolumny na `varchar` bez prefiksu; **do potwierdzenia na migracji danych**).
- **Serwer → klient (`String` → `Long`):** id z prefiksem zapisuje parę w tablicy i zwraca numer (`CaseHelper.getCaseIdLongPart`); id bez prefiksu to `Long.parseLong`. Id spoza tego wzorca (np. zewnętrzne) trzeba obsłużyć osobno: **brak reguły**, decyzja do podjęcia.

**Co trzeba przepisywać:** parametry metod z `Long` id, ale też treść odpowiedzi: `Case.id`, `rootVersionId`, `previousVersionId`, powiązania (`Case2Case`, podsprawy), wyniki wyszukiwania (`PagedResult`), identyfikatory w XML (`mrcCaseHeader.caseId`, parametry zawierające id). Reguły przepisywania najlepiej generować z opisu typów, a nie pisać ręcznie.

**Wymagania na magazyn tablicy:**
- trwały (restart proxy nie może gubić par), z kopią zapasową razem z bazą klienta,
- szybki odczyt po numerze (indeks), zapis przy każdej odpowiedzi z nowymi id, więc wsad i `INSERT … ON CONFLICT DO NOTHING`,
- wiele instancji proxy musi współdzielić jedną tablicę (baza, nie plik),
- wzrost: liczba spraw tworzonych po upgrade (dla INEA rzędu milionów, więc to nie jest mała tablica; **liczby nie znam**).

**Ryzyka:**
- sprawa utworzona poza proxy (GUI, REST, import) nie ma wpisu, dopóki nie wyjdzie przez proxy; nie szkodzi to klientowi, który jej nie zna,
- start sekwencji po migracji musi być powyżej największego dotychczasowego `Long` (kolizja numerów),
- usunięcie sprawy w serwerze zostawia wpis w tablicy (martwy, nieszkodliwy),
- opóźnienie: dodatkowy skok sieciowy i odczyt tablicy; do zmierzenia w pilotażu.

**Kolejne kroki (bez kodu, do decyzji):**
1. Lista metod SOAP faktycznie wołanych przez klientów (z logów szyny/serwera 2021) → zakres.
2. Porównanie skryptów migracji `db/` (start sekwencji, rzutowanie id, zmiany schematu).
3. Pilotaż na zanonimizowanych danych INEA (dane tylko w sieci autora): indeks 2.0 z bazy, proxy, kilka metod.

## Zakres z WSDL `CaseBusinessAction` (wskazanie autora, 2026-12-07)

Klienci „w głównej mierze” używają usługi `ICaseBusinessAction` z `D:\workspace\git\mercury-v3.0.1.20210709\mercury-ws-app\wsdls\CaseBusinessAction\CaseBusinessAction.wsdl` i `CaseBusinessAction_1.wsdl` (przestrzeń nazw `http://data.business.actions.api.server.ws.mercury.ibpm.pro/`). WSDL-e zostały **specjalnie wygenerowane dla klienta i dołączone do aplikacji** (2017-05-31), żeby klient miał stałą definicję usługi mimo zmieniającego się serwera (wyjaśnienie autora). To **zamrożony kontrakt**: proxy ma go implementować 1:1. Wynika z tego, że szkielet proxy można wygenerować z tych plików (`wsdl2java` CXF), a nie z interfejsów `master`, a klient wygenerowany z tego WSDL jest gotowym testem zgodności proxy. Nie sprawdzałem, czy serwer 2021 dokładnie realizuje ten kontrakt (np. czy `updateCaseParamsByParams` ma tam wciąż postać z WSDL).

Porównanie 32 operacji z WSDL z interfejsem `ICaseBusinessAction` z `master` (`mercury-ws-server-api20`):

| Grupa | Operacje | Zmiana w `master` | Proxy |
|---|---|---|---|
| Id sprawy `Long` → `String` | `find`, `findXML`, `findByIdList`, `findByIdListXML`, `getCaseParamsByParamNames`, `loadSubCaseXML`, `remove`, `removeList` (8) | typ parametru `String` | tłumaczy przez tablicę |
| Zmiana struktury | `updateCaseParamsByParams`: WSDL `(Context, Long id, mrcSimplePropertyMap)`, `master` `(Context, MrcSimplePropertyMapGroupedByCaseId)` | inny kształt żądania, nie tylko typ | proxy musi przebudować żądanie |
| **Pozostają `Long`** | `findByGroupCaseIds`(+XML): id grupy; `findLastByBpmId`(+XML): id procesu BPM | bez zmian | **nie tłumaczyć** (to nie id sprawy) |
| Bez id w parametrach | `echo`, `findFirst`(+XML), `save`, `saveList`, `saveXML`, `searchInDB`(+XML), `searchLucene*`(+XML), `loadLastUpdated*`, `getSystemChangeNumber` | te same podpisy | **ale odpowiedź i treść (`MrcObject`, `MrcList`, XML) zawierają id spraw** i trzeba je przepisywać |
| Nowe w `master` | 44 operacje (m.in. `searchByQuery`, `searchByParams`, `loadSubCaseList`, `removeSubCase`, `checkCaseStatus`) | klient ich nie zna | bez wpływu |

Wnioski:
- Zakres proxy dla głównego kanału klientów to **jedna usługa, 32 operacje**, z czego tylko 9 ma id sprawy w parametrach. Cięższa część to przepisywanie id w odpowiedziach (`MrcObject`, `MrcList`, XML).
- **Nie każdy `Long` to id sprawy.** Id grupy (`findByGroupCaseIds`) i id procesu BPM (`findLastByBpmId`) zostają `Long`; proxy musi je znać po nazwie operacji, nie po typie.
- Nie sprawdzałem, w którym polu `MrcObject`/`MrcList` siedzi id sprawy ani jak wygląda `saveXML` (w `master` parametr to `Object`). To pierwszy punkt do zbadania przy projektowaniu przepisywania odpowiedzi.

**Decyzja autora (2026-12-07): migracja dokleja do istniejących id prefiks typu** (`12345` → `<kodTypu>.12345`; skrypt migracji danych do napisania). Wtedy tablica proxy `Long → String` jest ładowana wsadowo dla wszystkich istniejących spraw, a brak wpisu oznacza błąd, nie zgadywanie id bez prefiksu. Szczegóły i ryzyka: `tasks/hgdb-utils/26-Proxy-2_0-do-3_0/TASK.md`.

## Kanały integracji klientów (odpowiedź autora, 2026-12-07)

INEA i Fiberhost wołają **SOAP z klientem generowanym z WSDL** oraz **RMI**. Dlatego zamrożono `mercury-client` i szuka się nowej integracji z IBM BAW (zadanie 215).

- **SOAP (WSDL):** proxy musi wystawiać WSDL zgodny z 2021 (te same porty, operacje, `arg0…`) i wołać nowy serwer. To wykonalne (patrz wyżej).
- **RMI:** w `v3.0.1.20210709` plik `mercury-ws-app/src/main/webapp/WEB-INF/remoting-servlet.xml` eksportuje **67 usług przez `HttpInvokerServiceExporter` i 2 przez `RmiServiceExporter`** (Spring remoting, serializacja Javy). Klient wysyła zserializowane obiekty z `mercury-lib`, m.in. encję `Case`. Zweryfikowana tylko liczba eksporterów, nie użycie przez klientów.
- **Skutek dla proxy (przypuszczenie):** proxy dla RMI/HttpInvoker nie tłumaczy pól, tylko pośredniczy między **dwiema wersjami tych samych klas Javy** (`Case.id` jako `Long` u klienta, `String` na serwerze; różne `serialVersionUID`). Wymaga osobnych classloaderów ze starymi i nowymi jarami albo własnych DTO. To znacznie droższe niż proxy SOAP.
- **Możliwe cięcie zakresu:** proxy tylko dla SOAP, a klienci przepinają RMI na SOAP (lub REST) przed upgrade. Wymaga ustalenia, które usługi RMI faktycznie wołają.
- `mercury-client` zależy od `mercury-lib` 3.0.4.16 i `hgdb-rmi-server-api` 3.0.3.2.11 (`docs/moduly/mercury-client.md`). Wersje jarów u klientów z 2021 mogą być inne; nie sprawdzałem.

## Pozostałe pytania, od których zależy plan

1. Które usługi RMI/HttpInvoker (z 69 eksporterów) klienci faktycznie wołają i czy da się je przepiąć na SOAP przed upgrade (patrz sekcja „Kanały integracji”).
2. Czy migracja bazy 2021 → 3.0.5 wymaga zmian schematu poza typem id (skrypty `db/` obu gałęzi). **Nie porównywałem.**
3. Które metody klienci faktycznie wołają. Z logów usług i szyny dałoby się zawęzić zakres proxy z ~60 interfejsów do kilku–kilkunastu.
4. Czy generowane `rest2` (REST 2.0 z `arg0`) jest używane. Gałąź 2021 ma je jako deprecated.

## Co to zmienia w „wow” dla 3.0.5.1

- Dla INEA i Fiberhost sprzedawane jest **nie „nowe funkcje”, tylko „upgrade bez zmian w integracjach”**: ten sam SOAP (przez proxy), ten sam model nazw (indeks 2.0 z bazy), a w zamian zmierzone zyski z `docs/zmiany-od-2022-dla-klientow.md`.
- Pierwszy krok to **pilotaż na zanonimizowanych danych INEA**: indeks 2.0 z bazy + proxy + wywołanie reprezentatywnych metod ich integracji. Dane tylko w sieci autora.
