# Bezpieczeństwo: komu ufa serwer Mercury DB i skąd bierze role

Dokument opisuje model zaufania serwera: jakimi kanałami przychodzą żądania, skąd serwer bierze tożsamość i role, co
weryfikuje, a co przyjmuje od klienta bez sprawdzenia, jakie są z tego zagrożenia i jak je zweryfikować. Powstał przy
zadaniu 257, gdy parametr `saveRequestContext.setCustomModifyDate` (zachowanie dat spraw przy imporcie z indeksu
Lucene) wymusił pytanie, czy kontrola roli naprawdę chroni. Parametr dat jest tu tylko jednym z przykładów (rozdział 9).

Stan na 2026-11-28 (serwer 3.0.4.52, `mercury-lib` 3.0.4.30). To **analiza kodu i kilku sprawdzeń na klastrze testowym,
nie audyt bezpieczeństwa**. Oznaczenia: **(kod)** zweryfikowane w źródłach, **(klaster)** sprawdzone na klastrze
`mercury-cluster`, **(niesprawdzone)** nie sprawdzałem.

## 1. Streszczenie

1. Serwer ma sześć sposobów wejścia z zewnątrz: REST, GUI, CMIS, SOAP, `/remoting` i połączenia między węzłami klastra.
2. **REST, GUI i CMIS wyprowadzają tożsamość i role z uwierzytelnienia po stronie serwera** (token OAuth, sesja,
   realm). Klient nie może tam przypisać sobie roli, której nie ma (kod).
3. **SOAP i `/remoting` uwierzytelniają jednym wspólnym tokenem, a tożsamość i role przyjmują z kontekstu przysłanego
   przez klienta** (kod). Kto zna token, może wystąpić jako dowolny użytkownik z dowolnymi rolami.
4. Serwer **zakłada w bazie** użytkowników i role, które pojawią się w kontekście (kod). Autor zmian w audycie to
   użytkownik z kontekstu.
5. Role służą głównie do uprawnień do typów i parametrów (`igo_da_typeparameterroles`). Egzekwowane są w wybranych
   operacjach odczytu i w CMIS (kod). W bazie klastra testowego `mrc-user` ma `RW` na wszystko, więc w praktyce nie
   ogranicza niczego (klaster).
6. Parametry zapisu w `requestProperties` (np. `skipLastModificationRegistry`, `bulkIndexing`, `caseWithoutId`) nie mają
   kontroli roli. Jedyny z kontrolą to `setCustomModifyDate` (rola `mrc-admin`), która chroni tylko tam, gdzie roli
   nie da się dopisać samemu (REST, CMIS).
7. Bezpieczeństwo kanałów SOAP i `/remoting` opiera się więc na **poufności jednego tokenu i na kontroli sieci**.

## 2. Kontekst żądania: co jest wrażliwe

Obiekt `Context` (moduł `mercury-core`) towarzyszy każdemu wywołaniu. Pola istotne dla bezpieczeństwa (kod):

| Pole | Znaczenie | Kto je ustawia |
|---|---|---|
| `userName`, `userFullName` | tożsamość użytkownika w audycie (autor zmian, `createdBy`) | REST/CMIS/GUI: serwer z uwierzytelnienia; SOAP, `/remoting`: klient |
| `userRoles` | role użytkownika (grupy i role) | j.w. |
| `currentRole` | rola, w której działa użytkownik (zapisywana w historii) | j.w.; w REST musi być grupą użytkownika |
| `trustedData` | czy dane użytkownika z kontekstu mają aktualizować jego rekord w bazie | serwer (REST: `false`; GUI: `true`, gdy znana jest nazwa pełna) albo klient |
| `requestProperties` | parametry żądania, np. `saveRequestContext.*`, `cache.refresh.layers` | klient |
| `additionalProperties` | wewnętrzne właściwości (np. `CaseChangesRegistry.*`) | serwer; czy klient może je przesłać kanałem `/remoting`, jest **niesprawdzone** |

Role systemowe (kod, `MRole`): `mrc-user` (rola domyślna), `mrc-admin` (`SUPERUSER_ROLE_NAME`). Rola `mrc-admin` jest też
tą, której używają wewnętrzne wątki serwera (sekretarze, JMS, mapper Lucene: `MRole.SYSTEM_ROLES`); takie konteksty
mają dodatkowo właściwość `SKIP_CHECKING_PRIVILEGES_PROP`, która wyłącza sprawdzanie uprawnień. Rola `mrc-sysadmin` jest
rolą kontenera (panele administracyjne, część CMIS), nie rolą systemu uprawnień do typów.

## 3. Kanały wejścia

Ścieżki podane względem aplikacji `mercury-ws-app` (`/mercury-ws-app/...`).

| Kanał | Ścieżka | Uwierzytelnienie | Skąd tożsamość i role | Weryfikacja ról |
|---|---|---|---|---|
| REST | serwlet `moduleDb-3.0` (`/`), filtr `OAuthFilter` | token OAuth (wzorce ścieżek z bazy, np. `/rest/service/**`) | z tokenu i realmu LDAP/lokalnego (`createContextBasedOnOAuth`) albo z kontekstu klienta po weryfikacji (`verifyContext`) | **tak** (kod): role spoza grup i ról użytkownika dają `OAuthInvalidGrant`, `currentRole` musi być grupą |
| GUI | `/login/*`, `/files/*`, `/lobs/*` (rola `mrc-user`), panele `/admin/*` (rola `mrc-sysadmin`) | formularz Tomcata (realm `UserDatabase`) | `Principal` realmu | tak (role kontenera) |
| CMIS | `/atom/*`, `/atom11/*`, `/cmisws10/*`, `/cmisws11/*`, `/browser/*` | nagłówek `Bearer` (OAuth) albo `Basic` (użytkownik i hasło sprawdzone w realmie) | z tokenu albo `Principal` | tak (kod: `HttpCmisAuthenticator`) |
| SOAP | `/services/*` (48 endpointów) | WSS4J `UsernameToken`, hasło tekstem, **jeden identyfikator i token** z konfiguracji | z kontekstu w treści żądania | **nie** (kod: brak weryfikacji ról w `mercury-ws-server`) |
| `/remoting` | `/remoting/*` (Spring HttpInvoker) | `Authorization: Basic` z **jedną** parą identyfikator:token (`RemoteBasicAuthFilter`) | z kontekstu przesłanego przez klienta | **nie** (kod) |
| klaster | połączenia węzłów (klient HttpInvoker w `HttpInvokerProxyFactoryDynamicRegistry`, nagłówek Basic zależny od `mercury.remote.security.enabled`) | ten sam mechanizm co `/remoting` | j.w. | **nie** |
| wewnętrzne | wątki serwera, JMS, Lucene | brak (w procesie) | `MRole.SYSTEM_ROLES` + pominięcie uprawnień | nie dotyczy |

Wyniki sprawdzeń na klastrze (żądania bez uwierzytelnienia do `mercury-node1`, 2026-11-28) **(klaster)**:

| Żądanie | Wynik |
|---|---|
| `POST /remoting/caseBusiness` bez nagłówka `Authorization` | HTTP 401 |
| `POST /remoting/caseBusiness` z błędnym tokenem | HTTP 401 |
| `GET /rest/service/caseTypes` bez tokenu OAuth | HTTP 401 |
| `GET /admin/loggers/` bez logowania | HTTP 302 (przekierowanie do formularza) |
| `GET /login/` bez logowania | HTTP 302 |
| `GET /services/` (lista usług SOAP, bez WSSE) | HTTP 200: lista jest publiczna; wywołań operacji nie sprawdzałem |

### Szczegóły kanału `/remoting` (kod)

1. Filtr `RemoteBasicAuthFilter` działa tylko przy `mercury.remote.security.enabled=true`. Wartość jest `true` w
   dostarczanych konfiguracjach i w obrazie Docker. **Gdy właściwości brakuje, filtr przepuszcza każde żądanie**
   (`Boolean.parseBoolean(null)` to `false`), a `REMOTE_USER` dostaje identyfikator z konfiguracji.
2. Przy włączonym zabezpieczeniu filtr porównuje nagłówek z `identyfikator:token` z `mercury.ws.security.identifier` i
   `mercury.ws.security.token`. Przy pustych wartościach używa domyślnych `cxf` i `secret`. W obrazie Docker identyfikator
   to `mercury`, a token jest podstawiany przy starcie.
3. Po przejściu filtra serwer wykonuje metodę z obiektem `Context` zdeserializowanym z żądania. Nie znalazłem kodu, który
   zastępuje `userName` ani `userRoles` tożsamością z uwierzytelnienia. Kod, który ustawia `setUserRoles` po stronie serwera,
   dotyczy wątków wewnętrznych i raportów.
4. `WSSEUsernameTokenCallback` (SOAP) ma metodę `addToken`, więc dla SOAP da się zarejestrować wiele par; filtr `/remoting`
   porównuje tylko jedną.

### Szczegóły kanału REST (kod)

`RestServicesHelper.verifyContext` dopuszcza w kontekście sumę grup i ról użytkownika (z realmu) oraz `mrc-user`. Każda
inna rola w `context.userRoles` kończy się `OAuthInvalidGrant`. `currentRole` musi należeć do grup użytkownika. Dzięki
temu klient REST nie podniesie sobie uprawnień przez własny kontekst. Zakres ochrony wyznaczają jednak wzorce ścieżek w
bazie (`mrc_ldap_oauth_config`, `OAuthFilter`): ścieżka poza wzorcem jest niechroniona (obserwacja 119: wzorzec
`/rest/service/**` pomija dokumentację OpenAPI pod `/rest/`, co jest zamierzone).

## 4. Co serwer robi z tożsamością i rolami z kontekstu

### 4.1. Zakładanie użytkowników i ról (kod)

`ModifyInfoHelperImpl.getOrCreateUser` zakłada w bazie (`igo_adm_users`) każdego użytkownika z `context.userName`, którego
jeszcze nie zna, a `getOrCreateRole` robi to samo dla każdej roli z `context.userRoles` (`igo_adm_roles`). Przy
`trustedData=true` dane użytkownika z kontekstu **aktualizują** jego rekord. Skutek: dla kanałów, w których kontekst
pochodzi od klienta (SOAP, `/remoting`), klient wprowadza do bazy dowolne nazwy użytkowników i ról. Role te nie dają
uprawnień same z siebie (uprawnienia wynikają z `igo_da_typeparameterroles`), ale trafiają do audytu i słowników.

### 4.2. Uprawnienia do typów i parametrów (kod, klaster)

- Tabela `igo_da_typeparameterroles` łączy rolę, typ sprawy (`ae_type_code`), parametr i uprawnienie (`RO`, `RW`).
  `SecurityContextHelper` buduje z niej uprawnienia dla pary (użytkownik, role) i trzyma je w pamięci podręcznej
  zależnej od kontekstu.
- Egzekwowanie widziałem w: `CaseLogic.search`, `CaseLogic.loadLastUpdated*` (odmowa `SC001…`), w odczycie wybranych
  parametrów (`CaseBusiness.getCaseParamsByParamNames`), w kilku miejscach `CaseBusiness` oraz w `CmisRepositoryBusiness`.
  `CaseLogic.findByProperty` woła DAO bez sprawdzenia. Pełnej listy operacji, które sprawdzają uprawnienia, nie
  sporządzałem (**niesprawdzone**).
- Dane domyślne w bazie klastra testowego (z obrazu Docker) **(klaster)**:

  | `role_name` | `ae_type_code` | `param_name` | `privilege` |
  |---|---|---|---|
  | `mrc-user` | `*` | `*` | `RW` |
  | `mrc-admin` | `*` | `*` | `RO` |

  Czyli każdy użytkownik z rolą `mrc-user` (rola domyślna: serwer nadaje ją, gdy kontekst nie ma żadnych ról)
  czyta i zapisuje wszystkie parametry wszystkich typów, a `mrc-admin` ma tylko odczyt. Nazwa „admin” nie oznacza więc w tym systemie uprawnień do zapisu.
- Rola nie daje dostępu do konkretnych spraw (nie ma uprawnień na poziomie wiersza), tylko do typów i parametrów
  (**niesprawdzone** dla wszystkich ścieżek).

## 5. Zagrożenia

| # | Zagrożenie | Kanał | Warunek | Skutek |
|---|---|---|---|---|
| T1 | Podszycie się pod użytkownika | SOAP, `/remoting`, klaster | znajomość tokenu | autor zmian w audycie i `createdBy` dowolny; użytkownik zostaje założony w bazie |
| T2 | Podniesienie ról | SOAP, `/remoting`, klaster | znajomość tokenu | dowolne role w kontekście (REST i CMIS to blokują); wpływa na uprawnienia do typów i na parametry z kontrolą roli |
| T3 | Wyciek wspólnego tokenu | wszystkie z tokenem | token w plikach (`mercury.properties`, pliki `load-*.properties` loadera, `commandLine.properties`), w pamięci procesów, w logach | pełny dostęp jak T1 i T2; jeden token dla całego środowiska, bez rozróżniania aplikacji, bez wygasania, bez rotacji |
| T4 | Podsłuch tokenu w sieci | `/remoting`, SOAP, CMIS Basic | brak TLS: `transport-guarantee NONE` w `web.xml`; Basic to base64, WSSE ma hasło tekstem | token do odczytania w ruchu; zależy od TLS na balanserze i sieci (**niesprawdzone** dla obrazów) |
| T5 | Wyłączone zabezpieczenie remotingu | `/remoting` | brak `mercury.remote.security.enabled` albo `false` | brak uwierzytelnienia (kod); w dostarczanych konfiguracjach włączone |
| T6 | Domyślny token | SOAP, `/remoting` | puste `mercury.ws.security.*` | `cxf`/`secret` (kod) |
| T7 | Parametry zapisu bez kontroli roli | SOAP, `/remoting`, REST | dostęp do zapisu | `skipLastModificationRegistry` (pomija bufor ostatnich zmian), `bulkIndexing` (zmienia kolejkę indeksowania), `caseWithoutId` (ignoruje id sprawy), `forceChangeType`: dostępne dla każdego, kto może zapisywać (ostatnie dwa **niesprawdzone** pod kątem kontroli) |
| T8 | Ścieżka REST poza wzorcem OAuth | REST | wzorzec w `mrc_ldap_oauth_config` nie obejmuje ścieżki | brak uwierzytelnienia tej ścieżki |
| T9 | Szerokie uprawnienia domyślne | wszystkie | domyślne dane z obrazu (`mrc-user` `RW` `*`) | każdy uwierzytelniony użytkownik czyta i zapisuje wszystko |
| T10 | Zaśmiecanie słowników | SOAP, `/remoting` | token | dowolne wpisy w `igo_adm_users` i `igo_adm_roles` (4.1) |

## 6. Kto komu ufa

| Strona | Ufa | Nie ufa (weryfikuje) |
|---|---|---|
| REST | tokenowi OAuth i realmowi | roli z kontekstu klienta |
| CMIS | tokenowi OAuth lub hasłu sprawdzonemu w realmie | kontekstowi klienta (nie ma go) |
| GUI | sesji i realmowi kontenera | danych z formularzy (osobno) |
| SOAP | posiadaczowi wspólnego tokenu w całości (tożsamość, role, parametry) | niczemu poza tokenem |
| `/remoting` | posiadaczowi wspólnego tokenu w całości | niczemu poza tokenem |

W praktyce SOAP i `/remoting` traktują token jako „klucz administratora systemu”. To zamierzony model kanału
integracyjnego między zaufanymi aplikacjami (BPM, narzędzia `mercury-cmd`, serwer-serwer), a nie kanału dla
użytkowników końcowych.

## 7. Jak to zweryfikować (przykłady)

### 7.1. Czy remoting wymaga uwierzytelnienia

```bash
B=http://mercury-node1:8080/mercury-ws-app
curl -s -o /dev/null -w "%{http_code}\n" -X POST "$B/remoting/caseBusiness"                    # oczekiwane: 401
curl -s -o /dev/null -w "%{http_code}\n" -u mercury:zly-token -X POST "$B/remoting/caseBusiness" # oczekiwane: 401
grep -n "mercury.remote.security.enabled" /opt/mercury-3.0/config/mercury.properties            # oczekiwane: =true
```

Wynik 200 zamiast 401 oznacza, że zabezpieczenie jest wyłączone (T5).

### 7.2. Czy ścieżka REST jest chroniona

```bash
curl -s -o /dev/null -w "%{http_code}\n" "$B/rest/service/caseTypes"   # bez tokenu: oczekiwane 401
```

Dla każdej ścieżki, która ma być chroniona, sprawdź wzorzec w `mrc_ldap_oauth_config` (kolumna ze wzorcem ścieżki).

### 7.3. Czy kontekst REST nie przepuści obcej roli

Wyślij żądanie REST z poprawnym tokenem zwykłego użytkownika i w `context.userRoles` wpisz `mrc-admin`. Oczekiwany wynik:
`OAuthInvalidGrant`, a w logu ostrzeżenie `role … w kontekście użytkownika … wykraczają poza jego grupy i role`
(kod: `RestServicesHelper.verifyContext`). Tego scenariusza nie wykonywałem (**niesprawdzone**).

### 7.4. Czy klient zdalny może wystąpić jako dowolny użytkownik (T1, T2)

To wynika z kodu, a nie z wykonanego testu, bo test założyłby użytkownika i role w bazie testowej. Aby go wykonać świadomie:
klient z tokenem kanału wysyła kontekst z `userName=ktokolwiek` i `userRoles=[mrc-admin]`, po czym w bazie pojawia się
wiersz w `igo_adm_users` i autor zmiany w audycie to `ktokolwiek`:

```sql
select id, username, fullname, is_technical from igo_adm_users where username = 'ktokolwiek';
```

### 7.5. Jakie uprawnienia do typów mają role

```sql
select role_name, ae_type_code, param_name, privilege from igo_da_typeparameterroles;
select name from igo_adm_roles;
```

## 8. Zalecenia

### 8.1. Teraz, bez zmian w kodzie

1. Utrzymać `mercury.remote.security.enabled=true`, nie zostawiać `cxf`/`secret`, nie kopiować tokenu do repozytoriów ani
   dokumentacji (pliki `load-*.properties` loadera i konfiguracja serwera go zawierają).
2. Włączyć TLS między klientami a serwerem (balanser `mercury-lb` ma centrum certyfikatów; w `web.xml`
   `transport-guarantee` jest `NONE`) albo ograniczyć sieciowo dostęp do `/remoting` i `/services/*` do hostów
   integracyjnych.
3. Rotować token po zmianach osób mających do niego dostęp. Token jest jeden dla środowiska, więc rotacja wymaga zmiany
   u wszystkich klientów naraz.
4. Zmienić dane domyślne uprawnień (`igo_da_typeparameterroles`) w środowiskach, w których role mają coś znaczyć.
5. Przeglądać `igo_adm_users` i `igo_adm_roles` pod kątem wpisów, których nikt nie założył świadomie.

### 8.2. Małe zmiany w kodzie (propozycje, niewdrożone)

1. Dziennik użycia parametrów administracyjnych (poziom INFO: kto, jaki kanał, ile spraw). Dziś serwer loguje tylko
   odmowę `setCustomModifyDate`, raz na uruchomienie.
2. Kontrola roli lub konfiguracji dla pozostałych parametrów zapisu (`skipLastModificationRegistry`, `bulkIndexing`,
   `caseWithoutId`), jeśli mają być operacją administracyjną.
3. Dodatkowy przełącznik konfiguracyjny dla parametrów, które zmieniają ślad audytowy (`mercury.save.allowCustomDates`).

### 8.3. Większe zmiany (propozycje, niewdrożone)

1. **Role dla tożsamości kanału po stronie serwera.** Kilka par identyfikator:token (SOAP już to umożliwia przez
   `addToken`, `/remoting` nie), każda z własnymi rolami nadanymi po stronie serwera, a role z kontekstu klienta
   ignorowane albo ograniczone do podzbioru ról tego identyfikatora. Tak jak `verifyContext` robi dla REST.
2. Ograniczenie automatycznego zakładania użytkowników i ról (4.1) dla kanałów zdalnych: lista dozwolonych ról.
3. Rozszerzenie egzekwowania uprawnień do typów i parametrów na pozostałe operacje (po audycie, które ich nie
   sprawdzają) i bezpieczniejsze dane domyślne.

## 9. Przykład: parametr `setCustomModifyDate`

Parametr `saveRequestContext.setCustomModifyDate=true` każe serwerowi zachować daty z nagłówka sprawy (`createDate`,
`lastModifyDate`) zamiast ustawić je na czas zapisu. Serwer honoruje go tylko dla kontekstu z rolą `mrc-admin`
(`CaseLogicHelperService.isCustomModifyDateRequested`, mercury 3.0.4.53). Bez roli ignoruje parametr i zapisuje
ostrzeżenie w logu (raz na uruchomienie serwera).

Co z rozdziału 3 wynika dla tego parametru:

| Kanał | Czy kontrola roli chroni |
|---|---|
| REST, CMIS | tak: rolę `mrc-admin` ma tylko użytkownik, który ma ją w grupach lub rolach |
| SOAP, `/remoting` | nie: klient z tokenem wpisze sobie `mrc-admin`; ochroną jest poufność tokenu |

### Użycie w imporcie z indeksu Lucene

```bash
MERCURY_HOME=/opt/mercury-3.0 lu2hgdb-load.sh /work/zip \
  --config /work/cfg/load-node1.properties \
  --batch-size 40 --threads 3 --with-ids --keep-dates
```

`--keep-dates` ustawia `saveRequestContext.setCustomModifyDate=true`, a loader zawsze wysyła rolę `mrc-admin`
(`Lu2HgdbLoad.newContext`: `MRole.SYSTEM_ROLES`).

### Klient Java

```java
Context c = MercuryConfig.createDefaultContext();
c.setUserRoles(new HashSet<>(Arrays.asList(MRole.SUPERUSER_ROLE_NAME)));   // mrc-admin
SaveRequestContext.SET_CUSTOM_MODIFY_DATE.setContextValue(c, "true");
caseBusiness.saveList(c, list, true, Collections.<TypeCode>emptySet());
```

### REST (schemat)

Parametry zapisu leżą w `context.requestProperties` (nazwa pola z kodu klienta i opisu w `ContextRequestProperties`;
dokładnego kształtu JSON nie sprawdzałem):

```json
{ "context": { "requestProperties": { "saveRequestContext.setCustomModifyDate": "true" } } }
```

### Odmowa i efekt w bazie

Test z 2026-11-28 na obrazie 3.0.4.52, który sprawdzał jeszcze rolę `mrc-sysadmin`, podczas gdy loader wysyłał
`mrc-admin` (błąd, poprawiony w 3.0.4.53):

```text
WARN  [CaseLogicHelperService.java:1924] : Żądanie użytkownika 'root' zawiera parametr
saveRequestContext.setCustomModifyDate, ale użytkownik nie ma roli mrc-sysadmin: daty spraw ustawia serwer.
```

| Sprawa | `createDate` w XML | `create_date` w bazie |
|---|---|---|
| 13634949 | 2018/09/28 16:46:53 | 2026-11-28 13:35:14 (data zapisu, parametr zignorowany) |
| 500521 | 2016/12/08 16:38:48 | 2026-11-28 13:35:14 (data zapisu, parametr zignorowany) |

```sql
select id, create_date, modify_date, status from igo_da_cases where id in ('13634949', '500521');
```

Daty zgodne z nagłówkiem XML oznaczają, że parametr zadziałał.

### Wynik po poprawce roli (serwer 3.0.4.53, 2026-11-28)

Ładowanie 3 spraw typu `Offer` z `--keep-dates --with-ids` (loader wysyła `mrc-admin`) **(klaster)**:

| Sprawa | `createDate` i `lastModifyDate` w XML | `create_date` i `modify_date` w bazie |
|---|---|---|
| 1600434 | 2017/07/21 11:36:19.273 | 2017-07-21 11:36:19 |
| 3548948 | 2018/01/24 15:06:51.160 | 2018-01-24 15:06:51 |
| 26463 | 2016/06/12 14:24:01.551 | 2016-06-12 14:24:01 |

W logach trzech węzłów nie ma ostrzeżenia o braku roli. Dwie uwagi:

- Daty w bazie nie mają milisekund (w XML są), a przy zapisie bez parametru mają (np. `13:35:14.431`). Przyczyny nie
  sprawdzałem; możliwe, że parsowanie daty z nagłówka (`CaseDateUtils.parseDate`) pomija milisekundy.
- W tych trzech sprawach `createDate` i `lastModifyDate` są równe, więc ten test nie rozróżnia przywracania
  oryginalnej `lastModifyDate` po `setCreateInfo`. Rozróżnia je test poniżej.

### Sprawa z różnymi datami (przywracanie `lastModifyDate`)

Sprawa `FSMServiceOrder` 4403074 (`createDate` 2018/02/15 23:44:05.070, `lastModifyDate` 2018/02/19 14:00:02.182),
załadowana z `--keep-dates --with-ids` **(klaster)**:

| `create_date` w bazie | `modify_date` w bazie |
|---|---|
| 2018-02-15 23:44:05 | 2018-02-19 14:00:02 |

Obie daty różne i zgodne z XML (bez milisekund), więc oryginalna `lastModifyDate` jest przywracana. Przyczyna braku
milisekund jest niezbadana; `CaseDateUtils.parseDate` wybiera format po długości napisu, więc możliwy winowajca to
format długiej daty w konfiguracji bez milisekund.

## 10. Czego nie sprawdziłem

- Pełnej listy operacji (`CaseBusiness`, `CaseLogic`, DAO), które sprawdzają uprawnienia do typów i parametrów.
- Wywołań operacji SOAP (tylko publiczność listy `/services/`) oraz tego, jak serwer SOAP traktuje kontekst w treści żądania poza
  brakiem kodu weryfikującego role.
- Przenoszenia `Context.additionalProperties` z klienta kanałem `/remoting`.
- GUI i `mercury-gui-auth` pod kątem parametrów zapisu (obserwacja 111 opisuje realm i grupy).
- TLS w obrazach i na balanserze `mercury-lb`.
- Skutku dat zachowanych z nagłówka dla wpisów historii (`CaseHistoryStream`), powiązań i grup.
- Kontroli innych parametrów `requestProperties` (`forceChangeType`, `valueIsNullIfFieldNotExisisInRequest`,
  `modifyComment`).
- Tego, czy konfiguracje produkcyjne (poza Docker i klastrem testowym) mają włączone `mercury.remote.security.enabled`.

Źródło: `mercury-ws-app` (`web.xml`, `webService.xml`, `RemoteBasicAuthFilter`, `WSSEUsernameTokenCallback`,
`HttpCmisAuthenticator`), `mercury-gui-core` (`RestServicesHelper`, `AbstractController`), `mercury-srv`
(`ModifyInfoHelperImpl`, `CaseLogic`, `CaseBusiness`, `CmisRepositoryBusiness`, `CaseLogicHelperService`,
`CaseChangesRegistry`), `mercury-dao` (`TypeParamRoleDAO`, `SecurityContextHelper`), `mercury-lib` (`MRole`,
`ContextRequestProperties`), `mercury-cmd` (`Lu2HgdbLoad`), `mercury-docker` (`mercury.properties`), baza
`mercury-db` klastra testowego (2026-11-28).
