# [276] Dwa konteksty Springa

https://github.com/slawascichy/hgdb/issues/276

**Status (2026-12-12):** etap 1 (rozpoznanie) wykonany; decyzja autora i pierwsza wersja poprawki w gałęzi `hgdb-276` (`mercury`), niezacommitowana, niewdrożona. Zadanie założone na podstawie audytu obserwacji 265 (`docs/obserwacje.md`, wiersz 265). Kodu jeszcze nie ma. Gałąź `hgdb-276` w `mercury` zostanie założona z odświeżonego `master` (po zmergowanym `hgdb-273`).

## Problem

W jednej aplikacji (`mercury-ws-app`, także `mercury-ws-server`) działają dwa konteksty Springa ładujące ten sam `single-configuration.xml` (w klastrze `cluster-configuration.xml`):

1. **kontekst webowy:** `mercuryWebContextSpring.xml` → `ws-server-context-single.xml` → `single-configuration.xml`;
2. **kontekst `LogicRegistry`:** `LogicRegistry.buildApplicationContext()` → `new ClassPathXmlApplicationContext("pro/ibpm/mercury/logic/logic-<dialekt>[-cluster].xml")` → `single-configuration.xml`. Powstaje przy pierwszym `getContextBean`.

Każdy bean z `single-configuration.xml` (`component-scan` `org.mercury.single.node`, `pro.ibpm.mercury.lucene.*`, `logic-context.xml`, `jms-configuration.xml`) istnieje więc dwa razy.

## Dowody (log `node1`, `mercury-ws-app.log`, start 2026-12-09 15:03)

- `HHH000204 Processing PersistenceUnitInfo` dla `mercuryDB` i `mercuryDBCommon` po dwa razy (dwie `EntityManagerFactory`, dwie pule połączeń, dwa zestawy pamięci podręcznych Hibernate).
- `ServerLicenseKeyService` „start węzła” 2 razy (15:03:21 i 15:03:22); `SystemSettingLogic` „Registered as the dynamic configuration provider” 2 razy.
- `NodeJmsMonitoring.registerContainer`: 12 + 12 (12 metod `@JmsListener`, każdy kontener powstaje w obu kontekstach; 15:03:22,6 i 15:03:25,4).

Odporne dzięki stanowi statycznemu: `CaseLastUpdatedCleaner`, `NodeStatusChecker` (`scheduler` pod blokadą), pula `CaseIndexSecretary`, `SystemSettingLogic` (poprawka z 272).

## Skutki (do potwierdzenia)

- Tematy JMS (`systemSettingChanges`, `licenseKeyChanges`, rejestry typów i atrybutów, `heartbeat`, `luceneWakeup`): komunikat obsługują oba konteksty, każdy odświeża własne pamięci podręczne.
- Kolejki (`caseRegistryChanges`, `caseViewCreator`, `caseLastUpdatedCleaner`, `bpmTaskNarrativeChanges`): konsumenci konkurują, komunikat dostaje jeden kontekst; pamięć podręczna drugiego może nie zostać odświeżona. Do sprawdzenia, czy te kolejki dotyczą stanu per kontekst.
- Podwójne zużycie połączeń do bazy (2 jednostki × 2 konteksty) i pamięci.

## Cel

Jeden zestaw beanów na aplikację: jeden kontekst Springa obsługuje logikę, DAO, JMS i pamięci podręczne.

## Kierunek (propozycja, do potwierdzenia)

`LogicRegistry` pobiera kontekst z `WebApplicationContext` (`ApplicationContextAware` albo rejestracja przy starcie) zamiast budować własny. Warunek: `LogicRegistry` działa także poza aplikacją webową (narzędzia CLI, testy `mercury-srv`), więc tam pozostaje budowanie własnego kontekstu (ścieżka awaryjna), ale tylko gdy kontekst webowy nie jest dostępny. Alternatywa: kontekst webowy jako rodzic kontekstu logiki (wspólne beany bez ponownego skanowania). Zmiana decyduje o tym, które instancje obsługują JMS, więc ryzyko jest wysokie.

## Etapy

1. **Rozpoznanie:** kto i kiedy woła `LogicRegistry.getContextBean` pierwszy raz (kolejność startu kontekstów; w logu nie widać), czy kontekst webowy może poczekać na gotowość logiki, czy `LogicRegistry` jest używany z kodu, który działa przed inicjalizacją kontekstu webowego (wątki, statyczne `getInstance()`), lista użytkowników poza aplikacją webową (CLI, testy, `mercury-srv-slave`).
2. **Test (przed zmianą):** pomiar na klastrze: liczba kontenerów JMS i połączeń do bazy na węźle (ActiveMQ: konsumenci kolejek, PostgreSQL: `pg_stat_activity`), odtworzenie, czy odświeżenie rejestru po zmianie na jednym węźle dociera do obu kontekstów.
3. **Zmiana:** jeden kontekst; ścieżka awaryjna dla CLI i testów; usunięcie obejść na podwójną instancję tam, gdzie powstały tylko dlatego (stan statyczny w `SystemSettingLogic` zostaje, jeśli jest wygodny).
4. **Weryfikacja na klastrze:** log startu (jedna `PersistenceUnitInfo` na jednostkę, jeden „start węzła”, 12 kontenerów JMS), brak spadku wydajności, test MERC_0168 (`WsServerTest`), propagacja ustawień między węzłami (zapis na node1 widoczny na node2/3).

## Wyniki etapu 1 (2026-12-12, tylko czytanie kodu i logu)

**Mechanizm wstrzykiwania już istnieje.** `ws-server-context-single.xml` deklaruje beany `LogicRegistryAware` i `DAORegistryAware` (`ApplicationContextAware`), które po utworzeniu kontekstu webowego wołają `LogicRegistry.setApplicationContext(webCtx)` (analogicznie `DAORegistry`). Docelowo w aplikacji webowej `LogicRegistry` ma więc używać kontekstu webowego.

**Skąd drugi kontekst.** `RegistrySupport.getApplicationContext()` buduje kontekst leniwie (`buildApplicationContext()` → `ClassPathXmlApplicationContext(logic-<dialekt>.xml)`), jeśli `registryCtx == null`. Gdy ktoś zawoła `LogicRegistry`/`DAORegistry` **zanim** `…Aware` ustawi kontekst webowy, powstaje drugi kontekst. `setApplicationContext` podmienia wskaźnik, ale **nie zamyka ani nie usuwa** kontekstu zbudowanego leniwie, więc oba żyją (z własnymi `EntityManagerFactory`, kontenerami JMS i beanami).

**Wyzwalacz (wniosek z logu i kodu, wymaga potwierdzenia w debuggerze lub logu TRACE):** `NodeStatusChecker.start()` (`init-method` w `single-configuration.xml`, wołany przy tworzeniu kontekstu webowego) wywołuje `CaseIndexSecretaryHelper.startSecretary()` → `wakeupLocalSecretary()` → `LogicRegistry.getBean(ICaseIndexSecretaryManager.class, …)`. Jeśli `LogicRegistryAware` nie zdążył jeszcze ustawić kontekstu, `getApplicationContext()` buduje kontekst B w środku inicjalizacji kontekstu A (webowego). Zgadza się to z logiem `node1` (9.12, 15:03): A: `PersistenceUnitInfo` 18,0 i 20,0, licencja 21,09; B: `PersistenceUnitInfo` 21,96 i 22,37, licencja 22,51, 12 kontenerów JMS 22,65; potem `Initializing FixedThreadPool CaseIndexSecretary` 23,05 (dalej `startSecretary` w A); dopiero potem 12 kontenerów JMS kontekstu A (25,41). Czyli **A = kontekst webowy startuje pierwszy, B (`LogicRegistry`) powstaje zagnieżdżony w jego inicjalizacji**, a kontener JMS B jest gotowy przed A.

**Co z tego wynika dla rozwiązania:**
- Problemu nie rozwiąże „kontekst webowy jako rodzic”: B jest tworzony zanim A jest gotowy (A jeszcze się inicjalizuje).
- Prawdopodobnie wystarczy **nie budować B w aplikacji webowej**: kolejność inicjalizacji musi zapewnić, że `LogicRegistryAware`/`DAORegistryAware` ustawią kontekst przed pierwszym użyciem rejestru (np. beany `…Aware` wcześniej: `depends-on` w `NodeStatusChecker`, albo ustawienie kontekstu w `BeanFactoryPostProcessor`), albo `startSecretary()` przeniesione na zdarzenie `ContextRefreshedEvent` (po pełnym utworzeniu kontekstu), albo `getApplicationContext()` rzuca wyjątek, jeśli wywołano go przed ustawieniem kontekstu w trybie webowym (wykrycie wszystkich takich użyć).
- `LogicRegistry` poza aplikacją webową (CLI, testy `mercury-srv`, `mercury-srv-slave`) nadal potrzebuje budowania własnego kontekstu; ścieżka awaryjna zostaje.
- Użytkownicy `LogicRegistry` w kodzie głównym: `mercury-srv` (46 plików), `mercury-ws-server` (5: m.in. `WsActionRoot`, `WsBusinessActionRoot`, `SecretaryActionRoot`, `CacheManagerAction`, `NotyficationAction`), `mercury-ws-app` (1: `AttributeTypeActionSupport`), `mercury-srv-slave` (2: obsługa błędów proxy RMI/HTTP).

**Pozostaje do sprawdzenia (etap 2):** czy to `startSecretary()` jest jedynym wcześniejszym użyciem rejestru (inne beany z `init-method`/`@PostConstruct` mogą też je wołać); czy w klastrze (`cluster-configuration.xml`) jest ta sama ścieżka; czy `DAORegistry` jest też tworzony leniwie przed `DAORegistryAware` (ślad w logu: dwie `EntityManagerFactory` po dwa razy sugeruje, że tak).

## Decyzja autora (2026-12-12)

Nie analizujemy dalej negatywnych skutków (autor obserwuje je od dawna: zwielokrotnienie konsumentów, problemy z zamykaniem aplikacji; przyczyny nie udało się dotąd wskazać, istnienie drugiego kontekstu było dla autora oczywiste). Kierunek: **wykrywać pracę w aplikacji webowej i nie dopuszczać do powstania drugiego kontekstu**.

## Poprawka (2026-12-12, gałąź `hgdb-276`, `mercury`)

- `LogicRegistryAware` (`mercury-srv`) i `DAORegistryAware` (`mercury-dao`) implementują dodatkowo `BeanFactoryPostProcessor` (metoda pusta). Spring tworzy takie beany przed jakimkolwiek zwykłym singletonem, więc rejestr zna kontekst aplikacji już przy pierwszym `init-method`/`@PostConstruct` (m.in. `NodeStatusChecker.start()` → `startSecretary()`), i nie buduje leniwie własnego kontekstu. Konfiguracje XML (`ws-server-context-single.xml`, `ws-server-context-cluster.xml`) bez zmian.
- Test `LogicRegistryAwareTest` (`mercury-srv`): bean z `init-method` zarejestrowany przed beanami `…Aware` widzi w obu rejestrach kontekst aplikacji. Z poprawką przechodzi, bez poprawki pada (sprawdzone).
- Poza aplikacją webową (CLI, testy) beany `…Aware` nie istnieją, więc rejestr nadal buduje własny kontekst (ścieżka awaryjna bez zmian).

## Do zrobienia

1. Wydanie i wdrożenie na klaster; weryfikacja w logu startu `node1–3`: jedno `PersistenceUnitInfo` na jednostkę, jeden „start węzła”, 12 kontenerów JMS (dziś 24), jeden `SystemSettingLogic` „Registered as the dynamic configuration provider”.
2. Jeśli nadal powstaje drugi kontekst: log TRACE ze stosem w `buildApplicationContext()` (znalezienie następnego wcześniejszego użycia).
3. Test MERC_0168, propagacja ustawień (zapis na node1 widoczny na node2/3), zamykanie aplikacji (restart węzła bez zawieszeń).

## Wynik wdrożenia 3.0.4.90 (2026-12-13, klaster)

`node1` po wymianie: `PersistenceUnitInfo` po 1 (`mercuryDB`, `mercuryDBCommon`; było 2 + 2), „start węzła” 1 (było 2), `SystemSettingLogic` „Registered…” 1 (było 2), `registerContainer` 12 (było 24). Drugi kontekst Springa już nie powstaje; potwierdza to hipotezę o wyzwalaczu (wcześniejsze użycie rejestru przed `…Aware`). Węzły `node2` i `node3` wymienione na 3.0.4.90 (liczby w sekcji niżej, jeśli dopisane). Zostaje test MERC_0168, propagacja ustawień i zamykanie aplikacji (restart węzła bez zawieszeń).

## Zasady

- Nowe klasy w pakiecie `org.mercury` tam, gdzie to możliwe.
- Wersja 3.0: zmiana wymienia mechanizm w całości, bez adapterów zgodności i okresów przejściowych; stary mechanizm usuwamy w tej samej zmianie.
- Przed zmianą kodu sprawdzić gałąź (`hgdb-276`).
- Infrastrukturę (Terracotta, ActiveMQ, Tomcat, bazy) uruchamia autor; testy `ws-server` wymagają Terracotty (9510) i ActiveMQ (51616).

## Otwarte

- Potwierdzenie wyzwalacza (`startSecretary`) w debuggerze albo przez log TRACE z zapisem stosu przy `buildApplicationContext()` (bez zmian w logice).
- Czy kolejki JMS z listy wyżej niosą stan per kontekst.
