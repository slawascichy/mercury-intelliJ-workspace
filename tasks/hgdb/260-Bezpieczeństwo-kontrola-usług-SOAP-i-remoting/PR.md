# hgdb-260 Bezpieczeństwo - kontrola usług SOAP i remoting

https://github.com/slawascichy/hgdb/issues/260

## Po co
Usługi SOAP (`/services`) i zdalne (`/remoting`, 66 eksporterów HttpInvoker) miały jedną wspólną parę identyfikator/token z wartościami domyślnymi (`cxf`/`secret`) i przełącznik `mercury.remote.security.enabled`. Kto znał wartości domyślne, wołał serwer jak zaufany klient i podawał dowolnego użytkownika i dowolne role w `Context`. Zadanie wprowadza osobnych klientów z własnymi tokenami i weryfikację kontekstu wywołania po stronie serwera.

## Model (zmiana niekompatybilna)
- **Klient usług** = nazwa + token + konto w realmie + opcjonalna data ważności (tabela `COM_WS_CLIENTS` w bazie "common"). Token jest losowy (192 B, base64url), w bazie tylko skrót SHA-256, pokazywany **jeden raz**. Porównanie w stałym czasie, cache uwierzytelniania `mercury.ws.security.cache.seconds` (domyślnie 30 s, max 10 000 wpisów).
- **Token klastra** (`mercury.ws.security.identifier`/`token`, ta sama para w każdym węźle) zostaje dla ruchu między węzłami i aplikacji serwerowych (np. license-registry): jest zaufany, bez weryfikacji ról. Nie ma wartości domyślnych: serwer w Dockerze i skrypt pakietu odmawiają startu z pustym tokenem albo `CHANGE_ME`/`ZMIEN_NA_*`.
- **Weryfikacja kontekstu** dla klienta z własnym tokenem (SOAP: `WsContextInterceptor`, remoting: `WsContextRemoteInvocationExecutor`), zasada z zadania 217: własne konto bez dodatkowych uprawnień; występowanie w imieniu innych użytkowników wymaga roli `mrc-useradmin`; role są podzbiorem grup i ról konta w realmie plus `mrc-user`.
- **Usunięte:** `mercury.remote.security.enabled`, domyślne `WS_DEFAULT_IDENTIFIER/TOKEN`, `isRemoteSecurityEnabled` w kliencie. Klient bez identyfikatora i tokenu rzuca `IllegalStateException` zamiast cicho używać `cxf`/`secret`.
- **Pierwsi klienci** powstają przy inicjalizacji (`WsClientBootstrap`, właściwość `mercury.ws.security.bootstrapClients=nazwa:konto,...`): `admin` (konto `admin`) i `lu2hgdb-load` (konto `lu2hgdb`, role `mrc-user`, `mrc-admin`). Tokeny trafiają do pliku `ws-clients-bootstrap.txt` (0600, obok pliku konfiguracji), w logu tylko wpis o utworzeniu. Tworzy je tylko węzeł MASTER.
- **Zarządzanie:** strona „Klienci usług” w `mercury-gui-auth` (`/ui/ws-clients`, rola `mrc-sysadmin`) nad `/admin/ws-clients` w `mercury-ws-app` (lista, utworzenie, nowy token, odwołanie, przywrócenie, zmiana daty i opisu, `cache/invalidate`). Data ważności to data UTC, ważna do 23:59:59 UTC.
- **Poza zakresem:** CMIS i projekty zamrożone (`mercury-client`, `bpm-security-provider`).

## Zakres po repozytoriach
- **mercury-lib:** encje `MWsClient` i `WsClient`.
- **mercury:** DAO i logika (`WsClientLogic`), skrypty DDL `db/common/01_ws_clients_*`, uwierzytelnianie (`WsClientAuthenticator`, `WsUsernameTokenValidator`, `RemoteBasicAuthFilter`), weryfikacja kontekstu, `WsClientAdminController`, konfiguracja `webService.xml`, `remoting-servlet.xml`, `web.xml`, `HttpInvokerProxyFactoryDynamicRegistry` (zawsze Basic z tokenem klastra), GUI auth (sekcja, JSP, układ paneli na pełną szerokość jak „OAuth configuration” także dla Lokalnych użytkowników i Profilu), konta `admin` i `lu2hgdb` w SystemUser i realmie, teksty w 6 językach.
- **hgdb-client-open:** usunięte wartości domyślne, wymagane poświadczenia, przykłady konfiguracji.
- **mercury-docker:** `SECURITY_TOKEN` wymagany (generator `bin/generate-security-token.sh`, Helm generuje losowy i zachowuje go przy upgrade), bootstrap klientów, konta w skryptach inicjalizacji PostgreSQL, skrypt upgrade `postgresql/upgrade/260-ws-clients-realm-postgresql.sh` (idempotentny), obserwacja 231 (niżej).
- **mercury-cmd:** pakiet instalacyjny (generator tokenu, `mercury-server.sh start` odmawia przy pustym lub przykładowym tokenie, usunięty sztywny token z README), potok lu2hgdb (`LOAD_CLIENT_NAME`, `LOAD_CLIENT_TOKEN`, `LOAD_CLIENT_ACCOUNT`, `LOAD_CLIENT_ROLES`), ładowarka `lu2hgdb-load` z opcjami `--user` i `--roles` (bez nich serwer odrzuca kontekst z użytkownikiem systemu i wszystkimi rolami systemowymi) oraz poprawka usuwania przetworzonej części ZIP na Windows (usuwanie po zamknięciu `ZipFile`).
- **docusaurus-hgdb:** `Service_clients` (en, pl), konfiguracja serwera, `Mercury_transfer`; build przechodzi.
- **workspace:** `docs/obserwacje.md` (230, 231, 232), logi zadań 260 i 263.

## Elementy poza tematem w tej gałęzi
- **Obejście zatoru `TypeCaseLogic.update`** (obserwacja 230, zadanie 263): `ReentrantLock.tryLock` z limitem `mercury.typeCase.update.lockTimeoutSeconds` (domyślnie 30 s) zamiast `synchronized`, 4 testy jednostkowe (`TypeCaseLogicUpdateLockTest`). To obejście, nie naprawa. Właściwa naprawa (spójna kolejność blokad, brak monitora JVM na czas dostępu do bazy) jest w zadaniu 263. Zator wystąpił na klastrze importu także dziś.
- **Obserwacja 231** (mercury-docker): kompozycje, wykresy Helm, README i skrypt budowania używają tagów z wersją (`activemq:...-5.19.12`, `ehcache:...-3.10.8`), `hostname` w usługach ehcache, odzyskane źródła obrazów ActiveMQ 5.19.12 i Ehcache 3.10.8 (Dockerfile, `*_activemq.xml` z `id="broker"`, `jetty.xml`, `startServer*.sh`). Baza obrazów to JDK 17 zgodnie z działającymi obrazami. Budowa sprawdzona, pliki zgodne z obrazami z Nexusa.

## Jak sprawdzono
- **Kompozycje (obraz 3.0.4.57), single i trzy węzły:** bootstrap, uwierzytelnianie `/remoting` i SOAP (brak poświadczeń lub zły token 401, `SecurityError` w SOAP), macierz weryfikacji kontekstu na SOAP i remoting, cykl życia klienta (utworzenie, nowy token, odwołanie, przywrócenie, zmiana daty), cache między węzłami (odwołanie od razu na węźle zmiany, na pozostałych po TTL lub po `cache/invalidate`), ruch SLAVE → MASTER z tokenem klastra, load balancer.
- **GUI w Chrome:** dodanie, błąd, edycja, token, odwołanie, przywrócenie, układ stron.
- **Ładowarka:** 233 sprawy z 2 części, 0 odrzuconych; po poprawce usuwania ZIP na Windows część znika.
- **Maven (profil `scichy-test`, mercury-db-test):** `mercury-ws-server` 20/20 (w tym `testMERC_0168_Scenarios`), `mercury-srv` `SrvTest` osobno OK, `mercury-dao` 104, `mercury-gui-auth` 14, `mercury-ws-app` 267: bez błędów. Helm: tylko `helm template`.
- **Nie sprawdzono:** instalacji Helm na klastrze K8s i zachowania `lookup` przy upgrade; license-registry end-to-end (nie jest wdrażany w kompozycjach, tylko przegląd kodu); testów `hgdb-client-open` na serwerze; innych przeglądarek niż Chrome; dostępu do strony przez użytkownika bez `mrc-sysadmin`; tłumaczeń de, es, fr, ko przez native speakera (przetłumaczone przez `localization-project`).

## Znane uwagi
- **Obserwacja 232:** w pełnym `mvn test` modułu `mercury-srv` pada `SrvTest.migrationScenario` przez przeciek konfiguracji z `ServerLicenseKeyServiceTest` (zadanie 96); `SrvTest` osobno przechodzi.
- Komunikat błędu na stronie „Klienci usług” pokazuje surowy tekst serwera (prefiks `M0001#…`).
- W Nexusie zostają tagi obrazów bez wersji (`activemq:mercury-hgdb-3.0`, `ehcache:mercury-hgdb-3.0`): do decyzji.

## Po scaleniu
1. Wydanie `mercury` i `mercury-cmd` (poprawka ładowarki), pull master i nowa gałąź w każdym repozytorium.
2. Istniejące instalacje: ustawić `mercury.ws.security.token` (generator), uruchomić skrypt upgrade (PostgreSQL) albo skrypty realmu dla innych baz, po pierwszym starcie odebrać tokeny z `ws-clients-bootstrap.txt` i skonfigurować klientów (`mercury.ws.security.identifier` i `token` = nazwa i token klienta).
3. Klaster importu 257: po zakończeniu importu wdrożyć obraz z `tryLock` i zadaniem 260 przez `kubectl set image`.
4. Zadanie 263 (naprawa blokady) i poprawka testu z obserwacji 232 jako osobne zmiany.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
