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

### Etap 5 (konfiguracja i inicjalizacja), stan 2026-11-29

**Zrobione (gałęzie `hgdb-260`, niezacommitowane, nic nie uruchomione na serwerze):**

- Usunięto `mercury.remote.security.enabled` z konfiguracji: `mercury-docker` (`mercury-3.0/docker-init-config/config/mercury.properties`), `mercury-cmd` (`system-config-sample/linux/config/mercury.properties` i `README.txt`), `mercury` (`test-mercury.properties` w 3 profilach dla `mercury-ws-server` i `mercury-srv-slave`). Testy dalej używają pary `cxf`/`secret` jako tokenu klastra.
- Klient OAuth realmu dla weryfikacji kontekstu: `mercury.ws.security.oauthClientId` i `...oauthClientSecret` w Docker `mercury.properties` (domyślnie `GIUPortalClient`, jak w CMIS), z nadpisaniem zmiennymi `WS_OAUTH_CLIENT_ID` i `WS_OAUTH_CLIENT_SECRET` w `mercury-server.sh`; w przykładowej konfiguracji pakietu z placeholderem sekretu.
- Token klastra bez wartości domyślnej:
  - kompozycje (`mercury-hgdb.env` ×3): `SECURITY_TOKEN=` (puste); `mercury-server.sh` odmawia startu przy pustym tokenie i przy `CHANGE_ME`; nowy skrypt `mercury-docker/bin/generate-security-token.sh` (`--env` wypisuje linię do `.env`);
  - Helm (`mercury-single-node` i `mercury-three-node-cluster`): `credentials.securityToken: ""`, helper `mercury.securityToken` generuje losowy token (64 znaki) przy pierwszej instalacji i zachowuje go przy `upgrade` (lookup ConfigMapu `mercury-hgdb`); `helm template` renderuje poprawnie; token działającego klastra `mercury-cluster` pozostanie po `upgrade`;
  - przykładowa konfiguracja pakietu: placeholder `ZMIEN_NA_LOSOWY_TOKEN_KLASTRA` zamiast stałej wartości; README kompozycji i `charts/README.md` zaktualizowane.
- Lokalne pliki `.env` (poza gitem) w katalogach kompozycji mają jeszcze stary token; nie ruszone.

**Zostaje do zrobienia:**

1. **Klienci startowi** (`admin`, `lu2hgdb-load` z kontem `lu2hgdb`, tokeny generowane i pokazywane raz): wymaga warstwy logiki `WsClientLogic` w `mercury-srv` (identyfikator z `MSequenceDAO` dla `WsClientSeq`, hasz SHA-256, transakcja `commonData`) i mechanizmu inicjalizacji przy starcie; ta sama logika służy endpointowi administracyjnemu (etap 6). Decyzja do podjęcia: gdzie token startowy ma być pokazany (plik 0600 w katalogu konfiguracji, log jednorazowo, wyjście skryptu).
2. Skrypt aktualizacji istniejących baz (`INSERT` użytkownika realmu `lu2hgdb`, `SystemUser` `lu2hgdb` i `admin`) oraz tabeli `COM_WS_CLIENTS` na bazach bez `hbm2ddl=update`.
3. Pakiet instalacyjny `mercury-cmd`: generowanie tokenu klastra przy instalacji (dziś tylko placeholder w przykładzie) i opis w README pakietu.
4. Klienci: `hgdb-client-open`, `mercury-cmd`, `lu2hgdb-load` (etap 7).

### Etap 5, klienci startowi (2026-11-29): zrobione

- `WsClientLogic` (`mercury-srv`, `org.mercury.logic.common`, `@Service`, transakcje `commonData`): `create` (token losowy 256 znaków zwracany jednorazowo, w bazie tylko SHA-256), `ensureClient`, `regenerateToken`, `setActive` (odwołanie i przywrócenie), `update`, `list`. Identyfikator = `MAX(id)+1` (`IWsClientDAO.findMaxId`); równoczesne utworzenie w dwóch węzłach może dać naruszenie klucza głównego (powtórzyć). `WsClientTokens` przeniesiony do `mercury-srv` (współdzielony z `WsClientAuthenticator`). `WsClientSeq` usunięty (nieużywany; był już w commicie autora).
- `WsClientBootstrap` (`mercury-ws-app`, bean w `webService.xml`): przy starcie (kontekst główny, jeden raz) tworzy klientów z `mercury.ws.security.bootstrapClients` (`nazwa:konto[,nazwa:konto]`); token trafia **jednorazowo do pliku 0600** (`mercury.ws.security.bootstrapTokensFile`, domyślnie `ws-clients-bootstrap.txt` obok pliku z `-Dmercury.config.file`), a do dziennika tylko informacja o utworzeniu klienta i ścieżka (bez tokenu). Istniejących klientów pomija. Błąd nie zatrzymuje startu. W Docker `mercury.properties`: `admin:admin,lu2hgdb-load:lu2hgdb`.
- Kompiluje się (`mvn -o compile`). **Nie uruchomione**; wymaga testu na kompozycji (tabela `COM_WS_CLIENTS` z `hbm2ddl=update`, konto `lu2hgdb` w realmie, odczyt pliku z tokenami).

### Klient `hgdb-client-open` (przegląd 2026-11-29, gałąź `hgdb-260`)

**Ustalenia.** Klient wysyła poświadczenia tak jak wymaga serwera: dla `/remoting` nagłówek `Authorization: Basic base64(nazwa:token)` (`BasicHttpInvokerRequestExecutor`, moduł `hgdb-ws-client-cxf`, konfiguracja `<instancja>.ws.security.identifier` i `.token` w `hgdb-multi-client`), dla SOAP `UsernameToken` z hasłem tekstem (`SOAPClientServiceFactory` + `WSSEUsernameTokenCallback`). Protokół się nie zmienił: nazwa klienta to dawny identyfikator, a token klienta to dawne hasło. Zmiany wymagały trzy rzeczy:

1. flaga `<instancja>.ws.security.enabled` (klient bez niej nie wysyłał poświadczeń; serwer jest teraz zawsze zabezpieczony, więc taki klient dostawał błąd HTTP 401 bez jasnej przyczyny);
2. `BasicHttpInvokerRequestExecutor` przy pustym identyfikatorze lub tokenie po cichu pomijał nagłówek;
3. domyślne poświadczenia `cxf` i `secret` (`ClientConfigParams`, `ClientAuthConstants`, test `SimpleClientTest`).

**Zrobione (kompiluje się: `mvn -o test-compile`, testów nie uruchamiano).**
- Usunięte `WS_DEFAULT_IDENTIFIER`, `WS_DEFAULT_TOKEN`, `WS_REMOTE_SECURITY_ENABLED_PROP`, `WS_SECURITY_ENABLED_PROP` i `isRemoteSecurityEnabled`; wykonawca `/remoting` jest zawsze ustawiany.
- `getBasicHttpInvokerRequestExecutor(instancja)` rzuca `IllegalStateException` z nazwami brakujących właściwości, gdy nazwa klienta lub token jest pusty; `BasicHttpInvokerRequestExecutor.prepareConnection` też odmawia przy braku poświadczeń zamiast pomijać nagłówek.
- Przykładowe konfiguracje testowe (`sample/test-mercury.properties`, `sample/test.properties`) bez `*.ws.security.enabled` i z placeholderami `nazwa-klienta` i `token-klienta`; `SimpleClientTest` wymaga właściwości zamiast domyślnych wartości.
- Dokumentacja (docusaurus, gałąź `hgdb-260`, en i pl): `Mercury_transfer` (konfiguracja `source` i `target` bez `enabled`, nazwa i token klienta) i `Mercury_DB_configuration` (para klastra bez domyślnych, `oauthClientId` i `oauthClientSecret`, `bootstrapClients`, `cache.seconds`; usunięte `mercury.remote.security.enabled`).

**Uwagi i ryzyka.**
- **Wersje:** `mercury-cmd` zależy od wydanych wersji klienta (`3.4.28.45`), więc `mercury-transfer`, `lu2hgdb-load` i pozostałe narzędzia zobaczą zmianę dopiero po wydaniu `hgdb-client-open` i podniesieniu wersji w `mercury-cmd`. Do tego czasu konfiguracje z `*.ws.security.enabled` są po prostu ignorowane, ale klient bez tokenu klienta lub klastra dostanie odmowę.
- **Kontekst:** klient nie buduje `Context`; aplikacja podaje go sama. Od teraz `userName` i `userRoles` muszą mieścić się w regułach 217 dla konta klienta (rola `mrc-useradmin` do reprezentowania innych użytkowników, role w grupach i rolach z realmu). Dla `lu2hgdb-load` to konto `lu2hgdb` z rolą `mrc-admin`.
- **RMI:** klient ma też `<instancja>.rmi.security.identifier` i `.token` (`RmiServiceExporter`); kanał RMI jest poza zakresem 260 i bez zmian.
- **Projekty zamrożone** (`mercury-client`, `bpm-security-provider`): bez zmian (decyzja autora 2026-11-29). Nie były przeglądane i poza zakresem zadania 260.
- Nazwa pliku `spring-remoting-no-auth.xml` w `hgdb-ws-client-cxf` jest myląca: konfiguruje ten sam wykonawca z poświadczeniami (nie zmieniano).

### Etap 6 (endpoint administracyjny i GUI), stan 2026-11-29

**Zrobione (kompiluje się, niczego nie uruchomiono w przeglądarce ani na serwerze):**

- `WsClientAdminController` (`mercury-ws-app`, `/admin/ws-clients`, rola `mrc-sysadmin` w `web.xml` i sprawdzana w kontrolerze, nagłówek `X-Requested-With`): `GET` lista (bez skrótów tokenów), `POST` utworzenie (token w odpowiedzi jeden raz), `POST {name}/token` (nowy token), `POST {name}/revoke` i `{name}/restore`, `POST {name}/update` (data ważności i opis), `POST cache/invalidate` (czyszczenie pamięci podręcznej uwierzytelniania w tym węźle). Po zmianie czyści pamięć w węźle, który odpowiedział; pozostałe węzły przez TTL (`mercury.ws.security.cache.seconds`) albo wywołanie `cache/invalidate` na każdym węźle (robi to strona).
- `mercury-gui-auth`: sekcja `WS_CLIENTS` (`/ui/ws-clients`, rola `mrc-sysadmin`), `WsClientsController`, strona `ws-clients.jsp` (lista klientów, formularz nowego klienta, odwołanie, przywrócenie, nowy token, jednorazowy token z ostrzeżeniem), teksty `wsclients.*` i `section.ws-clients.*` po angielsku i polsku (`AuthAdminMsg`, `AuthAdminMsg_pl` oraz źródła `*_utf8`). Teksty de, es, fr, ko do uzupełnienia (przechodzą na język domyślny).
- Przeglądarka woła `/mercury-ws-app/admin/ws-clients` jak w odświeżaniu konfiguracji OAuth; po każdej zmianie czyści pamięć podręczną we wszystkich węzłach z listy `/admin/oauth-refresh/nodes`.

**Do sprawdzenia na żywo:** czy `@RestController` w pakiecie `org.mercury.rest.server.actions.oauth` jest wykrywany (ten sam pakiet co `OAuthRefreshPanelController`), czy `@RequestParam` w kontrolerze działa z `application/x-www-form-urlencoded`, wyświetlanie strony (JSP), logowanie rolą `mrc-sysadmin`.

### Etap 7 (klienci i dokumentacja), stan 2026-11-29 (po wydaniach: mercury 3.0.4.56, hgdb-client-open 3.4.32.56.1)

**Zrobione (nic nie uruchomione):**

- `mercury-cmd` (gałąź `hgdb-260`; wersje w `pom.xml` podniósł autor: lib 3.0.4.32, serwer 3.0.4.56, klient 3.4.32.56.1): Java bez zmian (nie używa usuniętego API klienta); usunięte `*.ws.security.enabled` z `transfer.properties`, `system-config-sample/linux/config/commandLine.properties`, `README.txt`, README `mercury-transfer`; zakodowany w repozytorium token klastra zastąpiony placeholderami (`nazwa-klienta`, `token-klienta`).
- `lu2hgdb` (`mercury-lu2hgdb/cluster`): ładowarka używa **tokenu klienta** `lu2hgdb-load` (zmienne `LOAD_CLIENT_NAME` i `LOAD_CLIENT_TOKEN` w `run.env`, przechowywane w `/work/secret.env` 0600; `LOAD_CLIENT_TOKEN` wymagane; `preflight` sprawdza jego obecność), a nie tokenu klastra z `mercury.properties` węzła; bez `target.ws.security.enabled`. README uzupełnione. Konto `lu2hgdb` z rolą `mrc-admin` jest potrzebne dla `KEEP_DATES`.
- Docusaurus (gałąź `hgdb-260`): nowa strona `005_Configuration/Service_clients.mdx` (en i pl): token klastra, klienci, GUI i endpoint, klienci startowi, role (reguły 217), konfiguracja aplikacji klienckiej, aktualizacja; plus wcześniej `Mercury_transfer` i `Mercury_DB_configuration`.

**Zostaje:** skrypt aktualizacji istniejących baz (INSERT-y realmu i `SystemUser`, tabela `COM_WS_CLIENTS` bez `hbm2ddl=update`), generowanie tokenu klastra w pakiecie instalacyjnym `mercury-cmd`, testy z `test.properties` (profil `scichy`, `scichy-test`), tłumaczenia komunikatów (`de`, `es`, `fr`, `ko` w `mercury-gui-auth`, robi je projekt lokalizacji), obrazy i **test na kompozycji**.

### Obrazy i test na kompozycji (2026-11-29)

**Obrazy w Nexusie** (`nexus.scisoftware.local:5000`, zbudowane z roboczego stanu `mercury-docker` z gałęzi `hgdb-260`): `ibpm/mercury:mercury-hgdb-3.0.4.56` (pakiet instalacyjny 3.0.4.56.POSTGRESQL.20261129 wysłany do repozytorium raw `mercury-docker-packages`) i `ibpm/postgres:mercury-hgdb-3.0` (znacznik nadpisany: nowe skrypty inicjalizacji realmu i `igo_adm_users` z kontami `lu2hgdb` i `admin`; skrypty działają tylko przy pustym katalogu danych, więc istniejące bazy się nie zmieniają). Pierwsze wysłanie obrazu serwera nie dotarło do rejestru (powtórzone z `--no-build`, wtedy przeszło).

**Test kompozycji jednowęzłowej** w katalogu `scratchpad/compose260` (poza repozytorium): `docker-compose.yml` z portami LDAP przesuniętymi na 10389 i 10636 (domyślne 389 i 636 zajmuje kontener `openldap` stosu deweloperskiego), wolumeny jako katalogi w tym samym folderze (nie w `D:\mercury`), `.env` z losowym tokenem klastra, `HGDB_REGISTRY=nexus.scisoftware.local:5000/`. Do sprawdzenia: (1) log serwera: utworzenie klientów `admin` i `lu2hgdb-load`, ścieżka pliku `ws-clients-bootstrap.txt`; (2) bez poświadczeń `/remoting` daje HTTP 401, z tokenem klastra i z tokenem klienta nie; zły token daje 401; (3) tabela `COM_WS_CLIENTS` powstała (`hbm2ddl=update`); (4) strona „Klienci usług” w `mercury-gui-auth` (rola `mrc-sysadmin`): lista, nowy klient, odwołanie, nowy token; (5) po odwołaniu klient dostaje 401 (po czyszczeniu pamięci podręcznej); (6) weryfikacja kontekstu klienta (SOAP i `/remoting`): rola spoza realmu odrzucona; (7) ładowarka `lu2hgdb-load` z tokenem klienta i kontem `lu2hgdb` (`--keep-dates`).

### Wynik testu na kompozycji (2026-11-29, `mercury-single-node` z obrazem serwera 3.0.4.56)

**Znalezione błędy i naprawy**

1. **Błąd w kodzie (naprawiony w źródle, wymaga nowego wydania `mercury`).** Klucz mapy `wss4j.validator.map` w `webService.xml` był zwykłym tekstem, a CXF rzutuje klucze na `QName` (`ClassCastException: String cannot be cast to QName`), więc **cały kontekst `mercury-ws-app` się nie uruchamiał**. Poprawka: bean `wssUsernameTokenQName` (`javax.xml.namespace.QName`) i `<entry key-ref="wssUsernameTokenQName" value-ref="wsUsernameTokenValidator"/>` we wszystkich 48 endpointach. Na kompozycji sprawdzone przez wgranie poprawionego pliku do kontenera; **obraz 3.0.4.56 ma jeszcze błąd, trzeba wydać 3.0.4.57**.
2. **Nieaktualne tagi obrazów** (obserwacja 231): `ibpm/ehcache:mercury-hgdb-3.0` to Terracotta 3.6.1 (serwer wymaga 3.10.8, węzeł nie łączy się z Terracottą), `ibpm/activemq:mercury-hgdb-3.0` ma konfigurację brokera bez `id="broker"`. W teście użyto tagów jak w klastrze: `ehcache:mercury-hgdb-3.0-3.10.8` i `activemq:mercury-hgdb-3.0-5.19.12`.
3. Test `SimpleClientTest` w `hgdb-client-open` nie uruchamia się (`NoClassDefFoundError: org/apache/log4j/config/PropertyPrinter` w `TestPropertiesLoader`, pozostałość po usunięciu log4j 1.x); niezwiązane z 260. Wywołania sprawdzono sondą z tego samego klienta.

**Potwierdzone na kompozycji (wszystko po wgraniu poprawki z punktu 1)**

- **Start i inicjalizacja:** serwer wstaje bez `SEVERE`; `hbm2ddl=update` tworzy `COM_WS_CLIENTS` w bazie „common”; bootstrap utworzył klientów `admin` (konto `admin`) i `lu2hgdb-load` (konto `lu2hgdb`); plik `ws-clients-bootstrap.txt` ma uprawnienia 0600; w bazie są tylko skróty SHA-256 (64 znaki); tokeny mają 256 znaków, token klastra 64.
- **`/remoting` (uwierzytelnianie):** bez poświadczeń, zły token, token cudzego klienta, nieistniejący klient i identyfikator klastra ze złym tokenem dają HTTP 401; token klastra, token `admin` i token `lu2hgdb-load` przechodzą (HTTP 500 to `GET` na usłudze `POST`).
- **SOAP (`UsernameToken`):** dobre poświadczenia przechodzą (dalszy błąd to pusta treść), złe i nieistniejący klient dają `SecurityError`.
- **Cykl życia klienta** (`/admin/ws-clients`, sesja `admin`): utworzenie (token raz), odwołanie (natychmiast 401), przywrócenie, nowy token (stary 401), wygasły klient (401), duplikat i nazwa z dwukropkiem i zła data (czytelne błędy), brak nagłówka `X-Requested-With` (odmowa), brak sesji (302), lista bez skrótów i tokenów.
- **Strona `mercury-gui-auth` `/ui/ws-clients`:** HTTP 200, tytuł „Klienci usług”, brak brakujących kluczy tekstów, wspólna sesja logowania. Nie sprawdzono interakcji w przeglądarce (przyciski, jednorazowy token), tylko wyrenderowanie strony.
- **Weryfikacja kontekstu** (`NotyficationAction.echo(Context, "Test")` klientem `hgdb-client-open`, SOAP i `/remoting`, identyczne wyniki): klient `admin` z domyślnym kontekstem (użytkownik spoza konta) odrzucony; `admin` jako `admin` (role domyślne i `mrc-sysadmin`) OK; `admin` z rolą `mrc-admin` (jej nie ma w realmie) odrzucony; `lu2hgdb-load` jako `lu2hgdb` z `mrc-user,mrc-admin` OK; `lu2hgdb-load` jako `admin` (brak `mrc-useradmin` w koncie) odrzucony; token klastra z dowolnym użytkownikiem i rolą OK (zaufany).

**Nie sprawdzone:** ładowarka `lu2hgdb-load` na pełnym przepływie, kompozycja trzywęzłowa i Helm (generowanie tokenu, `lookup`), unieważnianie pamięci podręcznej na wielu węzłach, `license-registry`, aktualizacja istniejących baz, interakcje w przeglądarce.

### Układ formularzy w `mercury-gui-auth` (2026-11-29)

Na prośbę autora formularze mają ten sam układ co „OAuth configuration”: ramka (`panel panel-default`) z nagłówkiem (`panel-title`), formularz poziomy (`form-horizontal`, etykiety `col-sm-3`, pola `col-sm-5`), na pełną szerokość okna (bez `max-width: 560px`).

- `users.jsp` (dodawanie użytkownika), `user-edit.jsp` (nagłówek panelu „Edycja konta”, klucz `users.edit.formTitle`) i `profile.jsp` (dwa panele: pełna nazwa, zmiana hasła; usunięty tryb `narrow` strony).
- `ws-clients.jsp`: formularz w ramce z nagłówkiem; ten sam formularz służy do **dodawania i zmiany** klienta (przycisk „Edytuj” przy każdym klientze, nazwa i konto tylko do odczytu, zmiana daty ważności i opisu przez `POST {name}/update`, puste pole usuwa wartość, przycisk „Anuluj”); nowe teksty `wsclients.edit*` (en, pl).
- Sprawdzone na kompozycji: struktura wyrenderowanych stron (HTTP 200; `panel-heading`, `form-horizontal`, `col-sm-3`; brak `max-width: 560px` i `mgui-narrow`; brak brakujących kluczy tekstów) oraz endpoint `update`. **Nie sprawdzono wyglądu w przeglądarce** ani działania skryptu strony (przyciski, tryb edycji).
- Poprawka błędu dat w `WsClientAdminController`: data ważności jest teraz datą w UTC i obowiązuje do końca wskazanego dnia (23:59:59 UTC); wcześniej była parsowana w strefie serwera (na serwerze poza UTC edycja pokazałaby datę o dzień wcześniejszą) i klient przestawał działać na początku tego dnia. Wymaga wydania `mercury` (razem z poprawką `QName`).

### Test obrazu z wydania 3.0.4.57 (2026-11-29, kompozycja od zera, bez ręcznych poprawek)

Wydania: `mercury` 3.0.4.57 (z poprawkami `QName`, dat i widoków GUI), `mercury-cmd` 3.1.4.34; obraz `ibpm/mercury:mercury-hgdb-3.0.4.57` w Nexusie (wysłany z drugiej próby; pierwsza przerwała się `unexpected EOF`, a po niej przestał odpowiadać Docker Desktop i trzeba go było zrestartować). Kompozycja `mercury-single-node` z czystymi danymi (katalog `scratchpad/compose260`), obrazy pomocnicze jak w klastrze (`ehcache:-3.10.8`, `activemq:-5.19.12`).

**Wynik: wszystko zgodne z założeniami.**

- Start: serwer wstaje, `SEVERE: 0`, poprawka `QName` obecna w obrazie (48 wpisów `key-ref`), bootstrap utworzył klientów `admin` i `lu2hgdb-load`, plik z tokenami 0600, w bazie tylko skróty.
- `/remoting` i SOAP: odrzucenia (bez poświadczeń, zły token, token cudzego klienta, nieistniejący klient, identyfikator klastra ze złym tokenem) i przejścia (token klastra, tokeny klientów) jak wcześniej.
- Weryfikacja kontekstu (SOAP i `/remoting`, wyniki identyczne): `admin` jako `admin` (również z rolą `mrc-sysadmin`) OK; `admin` z rolą `mrc-admin` i z domyślnym kontekstem odrzucony; `lu2hgdb-load` jako `lu2hgdb` z `mrc-user,mrc-admin` OK; `lu2hgdb-load` jako `admin` odrzucony; token klastra z dowolnym użytkownikiem i rolą OK.
- Cykl życia klienta i błędy jak wcześniej; zmiana klienta: data ważności zapisywana jako 23:59:59 UTC wskazanego dnia (`2031-01-15T23:59:59Z`), usunięcie daty i opisu działa.
- Strony GUI: `oauth`, `users`, `profile`, `ws-clients` (HTTP 200, układ jak OAuth); strona edycji użytkownika sprawdzona wcześniej (adres z parametrem `name`).

**Nadal nie sprawdzone:** ładowarka `lu2hgdb-load` na pełnym przepływie (wymaga części ZIP i wstępnie założonych magazynów i grup), kompozycja trzywęzłowa i Helm (generowanie tokenu, `lookup`), unieważnianie pamięci podręcznej na wielu węzłach, `license-registry`, skrypt aktualizacji istniejących baz, interakcje strony w przeglądarce, tokeny klastra w pakiecie instalacyjnym `mercury-cmd`.

**Uwaga o stosie deweloperskim:** po restarcie Docker Desktop kontenery `mercury-activemq`, `mercury-terracotta` i `openldap` (stos testów Maven) są zatrzymane (`Exited (137)`); wstał tylko `mercury-mysql`.

## Test ładowarki lu2hgdb-load (2026-11-29)

- Na kompozycji (obraz 3.0.4.57) ładowarka z klientem `lu2hgdb-load` i domyślnym kontekstem (użytkownik systemu, wszystkie role systemowe) dostała `SecurityException: The context was rejected.` Dodano `--user` i `--roles` w `Lu2HgdbLoad`; `pipeline.sh` przekazuje `LOAD_CLIENT_ACCOUNT` (domyślnie `lu2hgdb`) i `LOAD_CLIENT_ROLES` (domyślnie `mrc-user,mrc-admin`); opis w `mercury-lu2hgdb/README.md`.
- Wynik z `--user lu2hgdb --roles mrc-user,mrc-admin` na 2 częściach z runnera (233 sprawy): 0 odrzuconych, 0 błędnych partii.
- Błąd Windows (usuwanie otwartego ZIP w `processPart`) poprawiony: usuwanie części po zamknięciu `ZipFile`.
- Autor musi ponownie wydać mercury-cmd, żeby poprawka trafiła do pakietu. Kompozycja compose260 zatrzymana.

## Skrypt upgrade istniejących baz (2026-11-29)

- `mercury-docker/postgresql/upgrade/260-ws-clients-realm-postgresql.sh`: idempotentny; dopisuje konto `lu2hgdb` w realmie (hash zerowy, role mrc-user i mrc-admin) oraz wiersze SystemUser `lu2hgdb` (-1) i `admin` (-2). Tabelę `com_ws_clients` tworzy serwer (hbm2ddl=update); klientów tworzy bootstrap. Opis w `mercury-docker/postgresql/README.md`.
- Test na compose260: po usunięciu wierszy dwa przebiegi, wiersze uzupełnione, drugi przebieg bez zmian. Dla Oracle, MySQL, MSSQL nie powstał osobny skrypt (są `mercury/db/common/01_ws_clients_*.sql` i skrypty realmu w `mercury-gui-core/db`).

## Token klastra w pakiecie instalacyjnym mercury-cmd (2026-11-29)

- `system-config-sample/linux/bin/generate-security-token.sh` (nowy): losowy token (openssl rand -hex, 64 znaki); `--env` wypisuje linię `mercury.ws.security.token=...`.
- `bin/mercury-server.sh`: `start` odmawia, gdy `config/mercury.properties` ma pusty token albo wartość `ZMIEN_NA_*` (komunikat z podpowiedzią generatora, STATUS=BAD, kod wyjścia 1). Sprawdzone na plikach z wartością przykładową, pustą i poprawną.
- `README.txt` (pakiet): usunięty sztywny przykładowy token `3e67...`, jest placeholder; komentarze w README i `mercury.properties` wskazują generator. Całość `system-config-sample` kopiuje `build-installation.xml`, więc skrypt trafi do pakietu bez zmian w buildzie.
- Nie sprawdzono pełnego startu Tomcata z pakietu (skrypt jest sprawdzony osobno).

## Test trzech węzłów i Helm (2026-11-29)

Kompozycja `mercury-three-node-cluster` z obrazem 3.0.4.57 (kopia w scratchpadzie `compose260-3`, tagi ehcache `-3.10.8` i activemq `-5.19.12`, dodane `hostname: ehcache-nodeN`, uwaga w obserwacji 231), losowy token klastra.

- Start: bootstrap wykonał tylko MASTER (plik `ws-clients-bootstrap.txt`, 0600, tylko na node1); w bazie `admin` i `lu2hgdb-load` bez duplikatów; SLAVE-y nie tworzą klientów.
- `/remoting` na każdym z 3 węzłów oraz przez load balancer (https): brak poświadczeń 401, zły token 401, token klastra i klient `admin` przechodzą uwierzytelnianie (500 = metoda GET na usłudze POST).
- Ruch węzłów: SLAVE-y (node2, node3) wołają `/remoting/CaseIndexSecretaryManagerAction` na MASTER z tokenem klastra, odpowiedź 200; w logach żadnych odrzuceń.
- Zmiana klienta na jednym węźle: klient utworzony na node1 działa od razu na node2 i node3 (baza wspólna). Po odwołaniu: node1 odrzuca od razu, node2 i node3 jeszcze przyjmują (cache 30 s). `POST /admin/ws-clients/cache/invalidate` na node2 odrzuca od razu; node3 bez wywołania odrzuca po TTL (sprawdzone po 35 s). Zgodne z opisem w kontrolerze: unieważnienie trzeba wywołać na każdym węźle albo poczekać `mercury.ws.security.cache.seconds`.
- Helm (`helm template` przez obraz alpine/helm 3.16.2, bez instalacji w klastrze): renderuje się; `SECURITY_TOKEN` w ConfigMapie losowy 64 znaki, `--set credentials.securityToken=...` go nadpisuje; ehcache 2 serwery (`EHCACHE_TERRACOTA_CONNECTION=ehcache-node1:9410/clustered,ehcache-node2:9410/clustered`). Zachowania `lookup` przy upgrade nie sprawdzono (wymaga klastra K8s zajętego importem 257).
- license-registry: WAR nie jest wdrażany w żadnej kompozycji ani chartcie; jego filtr `RemoteBasicAuthFilter` działa w trybie tylko-token-klastra (`WsClientAuthenticator.clusterOnly()` przy braku beana). Nieprzetestowane end-to-end (przegląd kodu).
- Błąd `relation "igo_da_license_keys" does not exist` w logu node1 przy pierwszym starcie na pustej bazie: tabelę tworzy potem hbm2ddl, po starcie ma 1 wiersz (klucz licencji) — niezwiązane z zadaniem.

## Obserwacja 231 zrealizowana w gałęzi hgdb-260 mercury-docker (2026-11-29)

Zmiany opisane w wierszu 231 `docs/obserwacje.md` (tagi `-5.19.12` i `-3.10.8` w kompozycjach, chartach, README i skrypcie budowania, `hostname` w usługach ehcache, źródła obrazów ActiveMQ i Ehcache odzyskane z obrazów w Nexusie). Zmiana jest w tej samej gałęzi co zadanie 260, bo test trzech węzłów ujawnił brak `hostname`; autor może ją wydzielić przy commitach.

## GUI w przeglądarce (2026-11-29)

Test w prawdziwej przeglądarce (Chrome sterowany przez puppeteer-core 23.11.1 z katalogu w scratchpadzie, bez zmian w repozytoriach), na compose260 z obrazem 3.0.4.57. Użytkownik `admin`.

- Logowanie formularzem, przekierowanie na `/ui/ws-clients`; lista pokazuje klientów (admin, lu2hgdb-load, wygasły, utworzeni testowo) ze stanem, datą ważności i akcjami.
- Dodanie klienta: formularz w panelu „Nowy klient”, po zapisie token pokazany raz w ramce (przycisk „Skopiowałem, ukryj” ją chowa), nowy wiersz na liście.
- Błąd (ta sama nazwa): ramka błędu widoczna, po następnej udanej operacji znika.
- Edycja: przycisk Edytuj przełącza formularz („Zmiana klienta”, nazwa zablokowana, „Zapisz zmiany”), zapis zmienia datę ważności i opis, formularz wraca do trybu dodawania.
- Nowy token i Odwołaj pytają o potwierdzenie (okno confirm); Odwołaj zmienia stan na „odwołany” i przycisk na „Przywróć”; Przywróć wraca do „aktywny”.
- Układ stron OAuth, Lokalni użytkownicy, Zmiana użytkownika i Profil: panele na pełną szerokość (panel 1248 px przy oknie 1280), nagłówki paneli, formularze `form-horizontal`. Brak błędów JavaScript na żadnej stronie.
- Uwaga (nie zmieniana): komunikat błędu pokazuje surowy tekst serwera („M0001#node1.<uuid>: This is Throwable message. : Klient o nazwie 'admin' …”); czytelny jest dopiero koniec.
- Nie sprawdzono: dostępu użytkownika bez roli mrc-sysadmin do strony; innych języków interfejsu; przeglądarek innych niż Chrome.

## Testy Maven na stosie deweloperskim i tłumaczenia (2026-11-29)

Stos autora działał (Terracotta 9510, ActiveMQ 51616, POI 10090, PostgreSQL 5432), profil `scichy-test` (baza mercury-db-test), mvn z JDK 17.

- `mercury-ws-server`: 20 testów, 0 błędów (w tym `WsServerTest` z `testMERC_0168_Scenarios` i `TypeCaseConcurrentSaveTest`).
- `mercury-srv`: `SrvTest` uruchomiony osobno przechodzi (wszystkie scenariusze OK). W pełnym przebiegu `migrationScenario` pada przez przeciek konfiguracji z `ServerLicenseKeyServiceTest` (zadanie 96): obserwacja 232. Poza tym 223 testy OK, 1 pominięty (w tym `TypeCaseLogicUpdateLockTest`).
- `mercury-dao` (104), `mercury-gui-auth` (14, 2 pominięte), `mercury-ws-app` (267): bez błędów.
- Nie uruchomiono: testów `hgdb-client-open` (wymagają działającego serwera z konfiguracją tokenów, klient sprawdzony sondą na kompozycji), `mercury-lib`, `mercury-cmd`.
- Indeks testowy ws-server (`mercury/integrations/lucene-test/index`, `index2`, poza gitem): zawierał indeksy w starym formacie (`IndexFormatTooOldException` przy Lucene 9.12.3; test wisiał w pętli czekania na sekretarza). Stare katalogi przemianowane na `index.old-20261129` i `index2.old-20261129` (do usunięcia po uznaniu za zbędne), w ich miejsce puste indeksy Lucene 9 (`Case`, `GroupCase`, `GroupCase2Participant`) utworzone małym programem w scratchpadzie, bo kod nie zakłada brakującego katalogu indeksu.
- Zmiana kodu produkcyjnego i testów: żadna w tym kroku.

### Tłumaczenia GUI (de, es, fr, ko)

35 kluczy (`section.ws-clients.*`, `users.edit.formTitle`, `wsclients.*`) przetłumaczył `localization-project` (`localizer.py translate`, Gemini `gemini-3.8-flash`, `validate`: 0 błędów, brak zmiennych i znaczników straconych). Ręczne poprawki: „realm” zamiast „domaine” (fr) i „영역” (ko), spójnie z istniejącymi tekstami. Dopisane na końcu `mercury-gui-auth/src/main/resources/textmessages/AuthAdminMsg_{de,es,fr,ko}.properties` jako sekwencje `\uXXXX` (jak reszta plików), po 36 linii w pliku; każdy plik ma 294 klucze jak wzorzec. Teksty nie były czytane przez native speakera.
