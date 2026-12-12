# [276] Dwa konteksty Springa

https://github.com/slawascichy/hgdb/issues/276

**Status (2026-12-12):** zadanie założone na podstawie audytu obserwacji 265 (`docs/obserwacje.md`, wiersz 265). Kodu jeszcze nie ma. Gałąź `hgdb-276` w `mercury` zostanie założona z odświeżonego `master` (po zmergowanym `hgdb-273`).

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

## Zasady

- Nowe klasy w pakiecie `org.mercury` tam, gdzie to możliwe.
- Wersja 3.0: zmiana wymienia mechanizm w całości, bez adapterów zgodności i okresów przejściowych; stary mechanizm usuwamy w tej samej zmianie.
- Przed zmianą kodu sprawdzić gałąź (`hgdb-276`).
- Infrastrukturę (Terracotta, ActiveMQ, Tomcat, bazy) uruchamia autor; testy `ws-server` wymagają Terracotty (9510) i ActiveMQ (51616).

## Otwarte

- Który kontekst startuje pierwszy (etap 1).
- Czy kolejki JMS z listy wyżej niosą stan per kontekst.
