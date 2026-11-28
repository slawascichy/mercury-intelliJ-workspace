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
