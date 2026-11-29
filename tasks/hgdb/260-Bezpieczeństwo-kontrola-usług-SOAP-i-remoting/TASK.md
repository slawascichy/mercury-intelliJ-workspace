# [260] Bezpieczeństwo: kontrola usług SOAP i remoting

https://github.com/slawascichy/hgdb/issues/260

**Status (2026-11-28):** projekt. Zakres ustalony z autorem (poniżej), pytania otwarte, kod jeszcze nie ruszony. Gałąź: `hgdb-260` (jeszcze nie utworzona; przed zmianą kodu sprawdzić gałąź w każdym repozytorium).

Powiązania: zadanie 217 (reprezentowanie użytkowników w REST i GUI), zadanie 96 (`mercury-gui-auth`), obserwacje 227–229 w `docs/obserwacje.md`, analiza `docs/bezpieczenstwo-zaufanie-do-kontekstu-i-rol.md`.

## Problem (zweryfikowany w kodzie 2026-11-28)

- Kanały **SOAP** (`/services/*`, 48 endpointów, WS-Security `UsernameToken` z hasłem tekstem) i **`/remoting`** (Spring HttpInvoker, `RemoteBasicAuthFilter`) uwierzytelniają **jedną wspólną parą** identyfikator:token z konfiguracji serwera (`mercury.ws.security.identifier`, `mercury.ws.security.token`; przy pustych wartościach `cxf`/`secret`). Gdy brak `mercury.remote.security.enabled`, `/remoting` nie wymaga uwierzytelnienia.
- Po uwierzytelnieniu serwer używa `userName`, `userRoles` i `requestProperties` z `Context` przysłanego przez klienta, bez weryfikacji. Kto zna token, może wystąpić jako dowolny użytkownik z dowolnymi rolami (w tym `mrc-admin`) i ustawić dowolne parametry zapisu.
- Serwer zakłada w bazie użytkowników i role z kontekstu (`ModifyInfoHelperImpl.getOrCreateUser`, `getOrCreateRole`).
- Ten sam token jest używany przez wszystkich klientów (BPM, `mercury-cmd`, `lu2hgdb-load`, `hgdb-client-open`, testy) i przez węzły klastra.
- REST i CMIS wyprowadzają tożsamość i role z uwierzytelnienia (zadanie 217: `RestServicesHelper.verifyContext`), czyli to są kanały bez tej kontroli.

## Założenia autora (2026-11-28)

1. **Token reprezentuje użytkownika (konto techniczne), który ma prawo reprezentować innych.** Tokeny są używane tylko w SOAP i `/remoting`.
2. **Token z pliku konfiguracji jest generowany przy inicjalizacji produktu** (nie ma domyślnych wartości `cxf`/`secret`).
3. **Token z pliku konfiguracji służy tylko węzłom klastra**, we wszystkich węzłach jest taki sam. Unieważnienie tokenu zatrzymuje cały klaster i to jest akceptowane.
4. **Pozostali klienci mają własne tokeny:** nazwa klienta i token o długości **co najmniej 256 znaków** w bazie, w tabeli bazy „common” (`mercury-common`, obok sekwencji `igo_seq_pk`). Nowe encje w `mercury-entities-ids`. To lokalny mechanizm aplikacji serwera, **bez udziału `mercury-gui`** (tak jak dzisiejsze mechanizmy oparte na bazie parametrów).
5. **GUI do zarządzania tymi tokenami w `mercury-gui-auth`** (GUI AUTH).
6. **Lista ról jest weryfikowana i ograniczana wg zasad zadania 217**, na podstawie danych z DB/LDAP (reprezentowany użytkownik: grupy i role z realmu, plus `mrc-user`; `currentRole` z grup).

## Zasady z zadania 217 do przeniesienia na SOAP i remoting

`userName` wymagany; reprezentowanie siebie bez uprawnień, innych wymaga roli `mrc-useradmin`; `userRoles` ⊆ (grupy ∪ role reprezentowanego z realmu) ∪ `{mrc-user}`; `currentRole` z grup i z `userRoles`, nieustawione dostaje grupę główną; zakres tokenu nie jest źródłem ról; `mrc-admin` to zwykła rola procesowa; pusta lista ról = brak uprawnień; użytkownik bez ról odrzucany.

## Propozycja projektu (do akceptacji)

**Rodzaje poświadczeń:**

| Rodzaj | Skąd | Kto używa | Weryfikacja ról kontekstu |
| :--- | :--- | :--- | :--- |
| token klastra | para `mercury.ws.security.identifier` (dziś `mercury`) i `mercury.ws.security.token` w konfiguracji; token generowany raz na klaster przy inicjalizacji, taka sama para w każdym węźle | tylko węzły klastra (master i slave, przekazywanie kontekstu użytkownika końcowego już zweryfikowanego na wejściu REST) | brak (zaufany) |
| token klienta | tabela w `mercury-common`, zarządzany z `mercury-gui-auth` | zewnętrzni klienci SOAP i remoting | tak, wg zasad 217 |

**Uwierzytelnianie:** nazwa klienta jest identyfikatorem w Basic (`/remoting`) i w `UsernameToken` (SOAP), token jest hasłem. Serwer szuka klienta po nazwie, porównuje token w stałym czasie, ustala konto techniczne reprezentujące i stosuje reguły 217.

**Tabela w `mercury-common` (propozycja):** nazwa klienta (unikalna), skrót tokenu, konto techniczne reprezentujące, aktywny, daty utworzenia i ważności, opis. Skrypty DDL dla PostgreSQL, Oracle, MySQL, MSSQL i HSQL (`hbm2ddl=none`), w obrazie Docker obok `03-init-activemq-tables.sql`.

**GUI i zarządzanie:** strona w `mercury-gui-auth` (lista klientów, utworzenie z jednorazowym pokazaniem tokenu, odwołanie, ważność). GUI woła endpoint administracyjny serwera (`ws-app`, rola `mrc-sysadmin`, jak `/admin/oauth-refresh` z zadania 96), a nie bazę bezpośrednio: `mercury-gui-auth` pracuje na `mercury-ldap`, a tabela jest w `mercury-common`, i unieważnianie pamięci podręcznej w klastrze musi być w jednym miejscu.

**Wydajność:** SOAP i remoting obsługują setki żądań na sekundę, więc odczyt z bazy przy każdym żądaniu odpada. Pamięć podręczna z krótkim TTL i unieważnianiem w klastrze po zmianie lub odwołaniu tokenu (klastrowy cache Terracotta).

**Migracja:** zasada „upgrade wymienia cały serwer”, bez okresów przejściowych i adapterów zgodności: stary mechanizm wspólnego tokenu jest usuwany w tej samej zmianie. Klienci, którzy dziś używają tokenu z konfiguracji (`lu2hgdb-load`, `mercury-cmd`, BPM, `hgdb-client-open`, testy z `test.properties`), muszą dostać własne tokeny klientów. Lista klientów i sposób wydania tokenów do ustalenia.

## Decyzje autora (2026-11-28)

1. Token klienta w bazie jako **skrót SHA-256**, pokazywany raz przy utworzeniu.
2. Bez listy reprezentowanych użytkowników: obowiązuje reguła z 217 (rola `mrc-useradmin` reprezentuje każdego).
3. Token klastra jest akceptowany pod identyfikatorem z `mercury.ws.security.identifier` (dziś `mercury`); **każdy węzeł musi mieć tę samą parę** `mercury.ws.security.identifier` i `mercury.ws.security.token`. Ta para działa dziś w `RemoteBasicAuthFilter` (`/remoting`), w `WSSEUsernameTokenCallback` (SOAP) i jako dane klienta w `HttpInvokerProxyFactoryDynamicRegistry` (przekazywanie między węzłami, mercury-srv-slave); w obrazie Docker wartość wstawia `SECURITY_TOKEN`.
4. Ruch między węzłami (token klastra) pomija weryfikację ról.
5. Pierwszy klient: skrypt inicjalizacji tworzy go przy starcie produktu, obok tokenu klastra; GUI służy potem do zarządzania i odwoływania.
6. CMIS poza zakresem 260.
7. Opcja `mercury.remote.security.enabled` jest usuwana (zabezpieczenie zawsze włączone). Uwaga: `mercury.ws.security.enabled` z `commandLine.properties` to inna, klienckia właściwość narzędzi CLI i nie jest tym samym.

## Ustalenia o strukturze kodu (2026-11-28)

- Encje bazy "common" (pakiet `pro.ibpm.mercury.entities.common`, jednostka `mercuryDBCommon`, JNDI `jdbc/MercuryDBCommon`, tabele `COM_*`) leżą w **mercury-lib**: interfejs `M*` w `mercury-core`, klasa w `mercury-entities`. W `mercury-entities-ids` (mercury) są tylko generatory identyfikatorów (`*Seq`, tabela `TMP_SEQ_*`). Etap 2 obejmuje więc **mercury-lib i mercury** (gałęzie `hgdb-260` w obu); mercury-lib trzeba wydać lokalnie, zanim `mercury` zobaczy nową encję.
- W Dockerze `hibernate.hbm2ddl.auto=update` (ws-app), więc tabela powstaje sama; w pozostałych instalacjach `none`, stąd potrzebne skrypty DDL.
- Dodane w mercury-lib (kompiluje się): `MWsClient`, `WsClient` (tabela `COM_WS_CLIENTS`: ID, CLIENT_NAME unikalna, TOKEN_HASH, ACCOUNT_NAME (konto klienta w realmie mercury-ldap, z którego serwer ustala role), IS_ACTIVE, CREATE_DATE, CREATED_BY, EXPIRE_DATE, DESCRIPTION).
- Dodane w mercury (jeszcze bez DAO): `WsClientSeq` (`TMP_SEQ_WS_CLIENTS`; wiersz segmentu w `IGO_SEQ_PK` tworzy generator przy pierwszym użyciu) oraz skrypty DDL `db/common/01_ws_clients_{postgresql,oracle,mysql,mssql,hsql}.sql`.
- Brak istniejących DAO na jednostce `mercuryDBCommon` (jest tylko baza `CommonDAOSupport`/`MCommonDAOSupport`), więc `WsClientDAO` będzie pierwszym; wymaga wydanej wersji mercury-lib z `WsClient`.
- Dodane w mercury: `IWsClientDAO` (mercury-dao-api, `findByName`), `WsClientDAO` (mercury-dao, `pro.ibpm.mercury.dao.common`) oraz `executeUpdate` w `MCommonDAOSupport` (brakowało implementacji, dotąd nie było konkretnego DAO na bazie common). `mvn -o compile` dla mercury-dao-api i mercury-dao przechodzi (mercury-lib 3.0.4.32 rozwiązany).
- `RemoteBasicAuthFilter` jest zarejestrowany w 5 `web*.xml` aplikacji `mercury-ws-app` (web.xml, web-INEA, web-REST-2.0, web-REST-3.0) i w osobnej aplikacji `license-registry` (jej `web.xml`); `WSSEUsernameTokenCallback` to bean `wsseUsernameTokenCallback` w `webService.xml`. Filtr nie jest beanem Springa, więc dostęp do logiki trzeba zapewnić przez kontekst aplikacji. Do ustalenia: co z `license-registry` (czy ma bazę common).
- Etap 3 (uwierzytelnianie), mercury, kompiluje się: `WsCaller`, `WsClientTokens` (token 256 znaków Base64 URL, SHA-256, porównanie w stałym czasie), `WsClientAuthenticator` (token klastra z `mercury.ws.security.*` bez wartości domyślnych albo klient z `COM_WS_CLIENTS`; pamięć podręczna `mercury.ws.security.cache.seconds`, domyślnie 30 s, limit 10 000 wpisów; bez bean DAO tylko token klastra), `RemoteBasicAuthFilter` (zawsze włączony; wynik w atrybucie żądania), `WsUsernameTokenValidator` zamiast `WSSEUsernameTokenCallback` (usunięty; 48 endpointów w `webService.xml` używa `wss4j.validator.map`). Slave zawsze wysyła Basic z tokenem klastra; usunięto `WS_DEFAULT_*` i `WS_REMOTE_SECURITY_ENABLED_PROP`.
- Unieważnianie w klastrze: na razie przez krótki TTL (odwołanie działa najpóźniej po TTL w każdym węźle); `invalidate()` usuwa wpis w bieżącym węźle. Wspólny region Terracotta możliwy później.
- Do zrobienia w etapie 3: usunąć `mercury.remote.security.enabled` z plików konfiguracji (docker `mercury.properties`, pakiet instalacyjny, `test-mercury.properties`), gdzie ustawić pierwszego klienta.
- Etap 4: tożsamość wywołującego (`WsCaller`) trzeba przekazać do warstwy biznesowej (ThreadLocal ustawiany w filtrze i w walidatorze) i weryfikować `Context` wg 217 przez aspekt na interfejsach `I*Business`/`I*Action`; REST już weryfikuje własną ścieżką.
- Konto klienta importu: użytkownik lokalny realmu `lu2hgdb` (role `mrc-user` i `mrc-admin`; hasło zablokowane, bo uwierzytelnia token klienta) oraz predefiniowany `SystemUser` `lu2hgdb` (id -1, techniczny). Dodane w skryptach realmu: mercury-docker `02-init-ldap-tables.sql` i `04-init-igo_adm_tables.sql`; mercury-cmd (pakiet instalacyjny) `03_init-ldap-tables.sql`, `MRC_LDAP_CREATE_SCHEMA_{db2,mysql,oracle,postgreSQL}.sql`, `05_igo_adm_users_*.sql`; mercury `mercury-gui-core/db/MRC_LDAP_CREATE_SCHEMA_*.sql` i `SystemUser.csv`. Dla istniejących baz potrzebny jest skrypt aktualizacji (INSERT-y), do zrobienia przy wdrożeniu.
- Etap 4 (weryfikacja kontekstu), mercury, kompiluje się: `WsContextVerifier` (token klastra: bez weryfikacji; klient: `RestServicesHelper.verifyContext` z kontem klienta i realmem z `OAuthService.getInstance(mercury.ws.security.oauthClientId, ...oauthClientSecret)`, analogicznie do CMIS; brak konfiguracji lub tożsamości = odmowa, `SecurityException`), SOAP: `WsContextInterceptor` na magistrali CXF (`cxf:bus` w `webService.xml`; tożsamość zapisuje `WsUsernameTokenValidator` we wiadomości), remoting: `WsContextRemoteInvocationExecutor` ustawiony we wszystkich 66 eksporterach `HttpInvokerServiceExporter` w `remoting-servlet.xml` (tożsamość z atrybutu żądania ustawianego przez `RemoteBasicAuthFilter`). RMI (`RmiServiceExporter`) bez zmian.
- Do ustawienia w konfiguracji (etap 5): `mercury.ws.security.oauthClientId` i `mercury.ws.security.oauthClientSecret` (klient OAuth realmu); bez nich klienci z własnym tokenem dostaną odmowę.

## Do sprawdzenia przed implementacją

- Kto i jak dziś ustawia `SECURITY_TOKEN` (kompozycje, wykres Helm, pakiet instalacyjny) i gdzie dodać generowanie.
- Gdzie jest cały kod `RemoteBasicAuthFilter` i `WSSEUsernameTokenCallback` oraz klienci tych kanałów (`hgdb-client-open`: `BasicHttpInvokerRequestExecutor`, `SOAPClientServiceFactory`).
- Czy `RestServicesHelper.verifyContext` (w `mercury-gui-core`) można wywołać z `mercury-ws-app` dla SOAP/remoting, czy wydzielić wspólnego pomocnika do `mercury-core-server`.
- Skutki dla `Context.additionalProperties` przesyłanych przez remoting (czy klient może ustawić właściwości wewnętrzne).

## Plan etapów

1. **Projekt** (ten dokument): akceptacja autora, odpowiedzi na pytania.
2. **Encje i DDL** w `mercury-entities-ids` (+ DAO i logika), skrypty dla pięciu baz.
3. **Uwierzytelnianie**: filtr `/remoting` i walidator SOAP z tokenem klastra i tokenami klientów, pamięć podręczna z unieważnianiem.
4. **Weryfikacja kontekstu** wg 217 dla tokenów klientów (wspólny pomocnik z REST).
5. **Generowanie tokenu klastra** przy inicjalizacji (kompozycje, Helm, pakiet instalacyjny), usunięcie domyślnych wartości.
6. **Endpoint administracyjny i GUI** w `mercury-gui-auth`.
7. **Klienci**: `hgdb-client-open`, `mercury-cmd`, `lu2hgdb-load`, BPM, testy; dokumentacja i tłumaczenia (OpenAPI, komunikaty).
8. **Testy**: lokalny Tomcat i kompozycja Docker (klaster zajęty importem do jego zakończenia).

## Ograniczenia pracy

- Klaster `mercury-cluster` jest zajęty importem 22 mln spraw (start 2026-11-28): bez zmian i testów na nim do końca importu; testy lokalnie i na kompozycji.
- Przed pracą na pojedynczych modułach `mercury` uprzedzić autora o `mvn clean install -Dmaven.test.skip` (snapshoty).
- Zmiana wymaga nowego wydania `mercury-lib` (jeśli dotyka `Context`/stałych) i `mercury`; wydania robi autor.

## Wrzutka krytyczna: zakleszczenie przy aktualizacji typu (obserwacja 230, 2026-11-29)

**Naprawa przyczyny jest w zadaniu 263** (`tasks/hgdb/263-Bloakada-TypeCaseLogic.update/TASK.md`); tutaj tylko szybka poprawka, zabezpieczenie i obejście.

**Problem.** Import 22 mln stanął na ok. 14 godzin (od 2026-11-28 19:31 UTC, start grup warstwy L1). `TypeCaseLogic.update` (`mercury-srv`) trzymał `synchronized (updateLock)` podczas `find(..., forUpdate=true)` i `insertWithParams`/`flush` na wierszu typu w `IGO_DA_TYPES`. Inny wątek tego samego JVM miał w transakcji `update IGO_DA_TYPESUBS set CASE_TYPE_ID=…` (blokada `FOR KEY SHARE` klucza obcego na wierszu typu) i czekał na ten sam monitor. Cykl przebiegał przez JVM i bazę, więc PostgreSQL go nie wykrył. Obejście: `pg_terminate_backend` sesji `idle in transaction` (wykonane 2026-11-29 09:35 UTC za zgodą autora, import ruszył).

**Naprawa (etap 1, w tym zadaniu).** `TypeCaseLogic.update` bierze blokadę przez `ReentrantLock.tryLock(timeout)` zamiast `synchronized`. Klucz blokady ten sam (`LockGeneratorUtils.generateLock`), limit z `mercury.typeCase.update.lockTimeoutSeconds` (domyślnie 30 s). Po przekroczeniu: `MercuryException` (`InternalErrorException.ERROR_CODE`), wycofanie transakcji i zwolnienie blokad wierszy; loader dla takiej partii przechodzi na zapis pojedynczy. Kompilacja: `mvn -o compile` (`mercury-srv`).

**Do zrobienia (osobno).**
- Test odtwarzający (zrobiony, 4 testy zielone: `TypeCaseLogicUpdateLockTest` w `mercury-srv`, bez bazy): blokada wiersza w bazie jest modelowana blokadą bez limitu czasu; wątek A trzyma blokadę aktualizacji typu i czeka na wiersz, wątek B trzyma wiersz i czeka na blokadę aktualizacji; po limicie B dostaje `MercuryException`, zwalnia wiersz, A kończy. Test sprawdza `lockWithTimeout` (pakietowa metoda `TypeCaseLogic`) w modelu, nie pełną ścieżkę zapisu z bazą.
- Szybka ścieżka w `CaseDependencySaverCallable.runInTransaction`: pominąć `typeCaseLogic.update`, gdy typ jest niezmieniony (po analizie `checkMinorVersion`).
- Przegląd tego samego wzorca (`synchronized` wokół operacji bazodanowych): `CaseLogic` linia 1278, `ModifyInfoHelperImpl` 260 i 281, `MSequenceSupport` 62, `CaseTransactionManager`, `AttributeTypeParameterFactory`.
- Wdrożenie na klaster dopiero po imporcie (wydanie `mercury`, obraz, `kubectl set image`); zastój w trakcie importu wykrywa monitor (brak przyrostu przez 30 min).

### Test integracyjny zakleszczenia (2026-11-29): wynik

`TypeCaseConcurrentSaveTest` (`mercury-ws-server`, stos deweloperski, baza `mercury-db-test`, profil `scichy-test`): równoległe zapisy spraw nowych typów przez `ICaseBusiness.save`, z limitem blokady 3600 s (stare zachowanie, faza A).

- **8 wątków:** zawieszenie, ale to **wyczerpanie puli połączeń DBCP** (`maxActive=8`): wątki żądań trzymają połączenie i czekają na `DocumentTypesManager`/sekretarzy, którzy też potrzebują połączenia; w zrzucie 0 wątków w `TypeCaseLogic.update`. To nie jest błąd z obserwacji 230. Pulę w kontekście testowym podniesiono do 60 (`WsServer-POSTGRESQL-Test-context.xml`).
- **3–6 wątków, 10–25 rund, po powiększeniu puli:** bez zawieszenia (3 przebiegi po 6 wątków: 140–145 zapisów udanych, 5–10 odrzuconych przez unikalność kluczy z szablonu). **Zakleszczenia z klastra nie odtworzono.**
- **Tryb współdzielonych typów** (zmiana definicji typu podrzędnego, aby przepinać `IGO_DA_TYPESUBS`): 99 z 100 zapisów kończyło się `TypeCodeUniqueConstraintUpdateException`, więc scenariusz nie dochodził do ścieżki błędu; tryb usunięty z testu.
- **Wniosek:** dowodem działania poprawki są testy jednostkowe `TypeCaseLogicUpdateLockTest` (model odwrócenia blokad, 4 testy) oraz analiza zrzutu wątków z klastra. Realne odtworzenie wymaga obciążenia typu „import w układzie `refs`” (ładowarka `lu2hgdb-load` na kompozycji, wiele typów w warstwie L1); do wykonania po imporcie lub na osobnym środowisku. Zostaje test jako test dymny: współbieżne zapisy nowych typów nie zawieszają się.
- **Uwaga o danych testowych:** predefiniowany `SystemUser` `admin` (id -2) kolidował z użytkownikiem `admin` z `mercury-mock/.../tSystemUser.csv`; wiersz testowy (id 1) przemianowano na `mockadmin` (klucze obce spraw testowych bez zmian).
