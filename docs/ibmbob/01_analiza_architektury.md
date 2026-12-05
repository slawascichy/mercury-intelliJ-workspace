# Przegląd architektoniczny repozytorium `mercury`

Data: 2026-12-04  
Autor analizy: IBM Bob  
Źródła: kod w `D:\workspace\git\mercury`, dokumentacja `docs/moduly/mercury.md`, `README.md`

---

## 1. Ogólna struktura i skala

Reaktor Maven zawiera **23 moduły** (20 jarów, 4 WAR-y, 1 testowy pakiet Tomcat).
Łącznie **~1 650 klas Java** w kodzie produkcyjnym.
Największy moduł to `mercury-srv` – 510 klas, co odzwierciedla jego rolę „serca" systemu.

| Moduł | Klas (main) | Rola |
|---|---|---|
| `mercury-srv` | 510 | Logika, biznes, JMS, sekretarze |
| `mercury-core-server` | 196 | Abstrakcje rdzenia, konektory, bazowy DAO |
| `mercury-dao` | 199 | Implementacje DAO (Hibernate + JDBC) |
| `mercury-ws-app` | 199 | Główny WAR: REST, CMIS, OpenAPI |
| `mercury-lucene-indexes` | 139 | Budowanie zapytań i wyszukiwanie Lucene |
| `mercury-ws-server` | 99 | Akcje SOAP i RMI (CXF) |
| `mercury-gui-core` | 82 | Tomcat Realm, OAuth 2.0 |
| `mercury-dao-api` | 95 | Interfejsy domenowe DAO (~90 interfejsów) |
| `mercury-srv-slave` | 69 | Warstwa klastra SLAVE (proxy RMI/HTTP) |
| `mercury-gui-auth` | 51 | GUI uwierzytelniania (Spring MVC / JSP) |

---

## 2. Warstwy architektoniczne

```
┌──────────────────────────────────────────────────────────────┐
│  Klienci zewnętrzni                                          │
│  SOAP/WSDL (CXF)  │  REST/OpenAPI (Spring MVC)  │  RMI      │
└────────────────────────────────┬─────────────────────────────┘
                                 │
┌────────────────────────────────▼─────────────────────────────┐
│  mercury-ws-app  (WAR)                                       │
│  WsAction* (SOAP/RMI)  │  *Rest/*ExtRest (REST)              │
│  OAuthFilter  │  WsUsernameTokenValidator (WSS4J)            │
└────────────────────────────────┬─────────────────────────────┘
                                 │
┌────────────────────────────────▼─────────────────────────────┐
│  mercury-ws-server                                           │
│  WsActionRoot<E,P,L>  (generyczna baza akcji SOAP/RMI)       │
└────────────────────────────────┬─────────────────────────────┘
                                 │ @Autowired / LogicRegistry
┌────────────────────────────────▼─────────────────────────────┐
│  mercury-srv  (logika i biznes)                              │
│  *Logic / *Business  (org.mercury.single.node.logic/business)│
│  Secretary Pattern  (buforowanie asynchroniczne)             │
│  JMS/ActiveMQ  (org.mercury.logic.jms)                       │
└──────────┬──────────────────────────────────┬────────────────┘
           │                                  │
┌──────────▼──────────┐          ┌────────────▼───────────────┐
│  mercury-lucene-    │          │  mercury-dao               │
│  indexes            │          │  Hibernate + JDBC          │
│  Searchers/Indexers │          │  DAO Cache (Ehcache)       │
└──────────┬──────────┘          └────────────┬───────────────┘
           │                                  │
┌──────────▼──────────┐          ┌────────────▼───────────────┐
│  Lucene Index       │          │  mercury-core-server       │
│  (filesystem)       │          │  DAOSupport + JPA/Hibernate │
└─────────────────────┘          └────────────┬───────────────┘
                                              │ @PersistenceContext
                                 ┌────────────▼───────────────┐
                                 │  Baza danych               │
                                 │  PostgreSQL / Oracle /     │
                                 │  MySQL / MSSQL / HSQL      │
                                 └────────────────────────────┘
```

W trybie **SLAVE** (klaster) warstwa logiki jest zastępowana przez klasy `Client*` z `mercury-srv-slave`, które proxy-ują wywołania do węzła MASTER przez RMI lub HTTP Invoker.

---

## 3. Wzorce projektowe

### 3.1 Template Method + Generic DAO

Hierarchia DAO jest trójpoziomowa:

```
DAOInterface
  └── DAOSupport           (abstrakcja: @PersistenceContext, batch, flushAnalyze)
        └── MCommonDAO<Obj,PK>
              └── MDataDAO / MDictDAO / MBigDataDAO
                    └── ICaseDAO / ITypeCaseDAO / …  (interfejsy domenowe, ~90 szt.)
                          └── implementacje w mercury-dao  (Hibernate + JDBC)
```

Klasa `DAOSupport` wstrzykuje `EntityManager` przez
`@PersistenceContext(unitName="mercuryDB")` i udostępnia metody `flushAnalyze`,
zarządzanie batchem itp. Każda implementacja domenowa nadpisuje tylko specyficzne
zapytania – klasyczny **Template Method**.

Dualna ścieżka DAO: Hibernate dla standardowych operacji CRUD, JDBC
(`pro.ibpm.mercury.dao.jdbc`) dla operacji zbiorczych (bulk insert/update)
omijających narzut ORM. Jest to celowe i uzasadnione wydajnościowo.

### 3.2 Secretary Pattern (buforowanie asynchroniczne)

Własny wzorzec z `mercury-srv`. Każdy „sekretarz" to trójka klas:

| Element | Klasa | Rola |
|---|---|---|
| **Singleton** | `*SecretarySingleton` | Stanowy menedżer wątków, jeden na JVM |
| **Manager** | `*SecretaryManager` | Punkt wejścia logiki; implementuje `ISecretaryManagerWithSingleton<S>` |
| **Callable** | `*SecretaryCallable` | Zadanie wykonywane w puli wątków |

Przykłady: `CaseIndexSecretaryManager` (asynchroniczne indeksowanie Lucene),
`BpmTaskBufferSecretaryManager` (bufor zadań BPM),
`StatsBufferSecretaryManager` (statystyki).

### 3.3 Registry / Service Locator

Klasy `LogicRegistry` i `RegistrySupport` realizują rejestr beanów Spring
dostępny przez statyczne metody – warstwa akcji SOAP/REST pobiera implementacje
logiki bez bezpośredniego `@Autowired`. Jest to **Service Locator**, który
umożliwia dynamiczne przełączanie implementacji (single-node vs slave), ale
utrudnia testowanie jednostkowe.

### 3.4 Action Root – generyczna baza akcji SOAP/RMI

Klasa `WsActionRoot<E, P, L>` (w `mercury-ws-server`) przez refleksję na typach
generycznych (`ParameterizedType`) odtwarza klasę encji `E` i klasę logiki `L`,
eliminując duplikację kodu przy każdej nowej usłudze. Hierarchia dziedziczenia:

```
WsActionRoot<E,P,L>
  └── WsActionDict     (słowniki)
  └── WsActionData     (dane/sprawy)
  └── WsActionCatalog  (katalogi)
  └── WsActionBigData  (duże zbiory danych)
        └── CaseAction, TypeCaseAction, StoreAction, …
```

### 3.5 Context Object

`Context` (z `mercury-lib`) to serializowalny obiekt DTO przekazywany przez
wszystkie warstwy (SOAP → logika → DAO → Lucene). Niesie `userName`, `locale`,
`timeZone`, `maxResults`, `queryTimeout`, flagi buforowania i właściwości
kontekstu żądania (`ContextRequestProperties`). Eliminuje długie listy parametrów
– klasyczny **Parameter Object / Context Object**.

### 3.6 Cluster Proxy (mercury-srv-slave)

W trybie SLAVE każda klasa logiki jest zastąpiona przez klasę `Client*`
(`ClientCaseLogic`, `ClientCaseBusiness`, …). Klasy te delegują wywołania
do węzła MASTER przez `MRmiProxyFactoryBean` lub `MHttpInvokerProxyFactoryBean`.
Interfejsy logiki są wspólne (`ICaseLogic`, `ICaseBusiness` z `mercury-lib`) –
warstwa akcji SOAP/REST nie wie, czy działa w trybie single-node czy slave.

---

## 4. Organizacja przestrzeni nazw – dwie hierarchie

| Prefiks | Rola | Szac. liczba klas |
|---|---|---|
| `pro.ibpm.mercury.*` | Stary namespace (historyczny, sprzed rebrandingu) | ~710 klas |
| `org.mercury.*` | Nowy namespace | ~940 klas |

W module `mercury-srv` obie hierarchie koegzystują w jednym module:
362 klas w `org.mercury`, 148 w `pro.ibpm.mercury`. Klasy z obu pakietów
wzajemnie się importują bez warstwy adaptacyjnej.

---

## 5. Stos technologiczny

| Warstwa | Technologia | Wersja | Uwagi |
|---|---|---|---|
| Trwałość | Hibernate | 5.6.14.Final | Ostatnia linia 5.x; zgodna z Java 17 |
| Framework webowy | Spring MVC | 5.3.21 | EoL, nie obsługuje Java 21+ |
| SOAP / RMI | Apache CXF | 3.5.10 | Aktualna linia 3.5.x |
| Wyszukiwanie | Apache Lucene | 9.12.3 | Aktualna |
| Pamięć podręczna | Ehcache | 3.10.8 | |
| Messaging | Apache ActiveMQ | 5.19.12 | |
| JSON | Jackson | 2.18.11 | Aktualna |
| Kontener | Apache Tomcat | 9.0.123 | Java EE / Jakarta EE 8 |
| Java | JDK | 17 | LTS |
| Spring Security | | 5.4.10 | **EoL** |
| AspectJ | | 1.7.3 | Era Java 7 – potencjalne problemy |
| cglib | | 2.2.2 | Era Java 7 – potencjalne problemy |

---

## 6. Ocena spójności

| # | Obszar | Ocena | Opis |
|---|---|---|---|
| 1 | Separacja warstw | ✅ dobra | DAO-API, logika i WS są rozdzielone modułami Maven. Interfejsy z `mercury-lib` chronią granice warstw. |
| 2 | Hierarchia DAO | ✅ spójna | Generic DAO + Template Method dobrze skaluje przy ~90 interfejsach domenowych. |
| 3 | Secretary Pattern | ✅ przemyślany | Eleganckie rozwiązanie dla asynchronicznego buforowania – trójka Singleton/Manager/Callable. |
| 4 | Context Object | ✅ konsekwentny | `Context` jest obecny we wszystkich warstwach, eliminuje rozproszenie parametrów przekrojowych. |
| 5 | Cluster Proxy | ✅ eleganckie | Klasy `Client*` w `mercury-srv-slave` z fabrykami proxy RMI/HTTP – czyste oddzielenie trybu single/cluster. |
| 6 | Dualne pakiety | ⚠️ dług techniczny | `pro.ibpm.mercury` i `org.mercury` koegzystują w obrębie jednego modułu. Migracja nie została ukończona. |
| 7 | Konfiguracja Spring | ⚠️ archaiczne | XML (`moduleDb-3.0-servlet.xml`, `webService.xml`). `@Transactional` w kontekście serwletu nie działa; obejście przez `TransactionTemplate`. |
| 8 | Service Locator | ⚠️ anty-wzorzec | `LogicRegistry` / `RegistrySupport` jako Service Locator zamiast DI utrudnia testowanie jednostkowe. |
| 9 | Stare zależności | ⚠️ ryzyko | Spring Security 5.4.x (EoL), AspectJ 1.7.3, cglib 2.2.2 to biblioteki z ery Java 7. |

---

## 7. Podsumowanie

Architektura `mercury` jest **wielowarstwowa i modularyzowana** w sposób konsekwentny:
wyraźny podział na rdzeń, DAO, logikę, usługi sieciowe i GUI,
z dobrze zdefiniowanymi interfejsami między warstwami (w `mercury-lib`).

**Mocne strony:**
- Generyczna hierarchia DAO eliminuje boilerplate przy ~90 interfejsach domenowych.
- Secretary Pattern to dojrzałe rozwiązanie buforowania asynchronicznego.
- Transparentny Cluster Proxy – zmiana trybu single/cluster bez modyfikacji warstw wyższych.
- `Context` jako spójny nośnik parametrów przekrojowych w całym stosie.

**Główne obszary do poprawy:**
- Dokończenie migracji przestrzeni nazw (`pro.ibpm` → `org.mercury`).
- Migracja konfiguracji Spring z XML na adnotacje / Spring Boot.
- Zastąpienie Service Locatora (`LogicRegistry`) wstrzykiwaniem zależności.
- Aktualizacja Spring Security i bibliotek z ery Java 7 (AspectJ, cglib).

Źródło: analiza kodu `D:\workspace\git\mercury`, stan na 2026-12-04.
