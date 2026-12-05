# Mercury DB (HgDB) 3.0 — Analiza sprzedażowa

> Dokument opracowany na podstawie dokumentacji technicznej projektu  
> `d:\workspace\git\scisoftware-webpage\docusaurus-hgdb\docs`

---

## Czym jest produkt?

**Mercury DB (HgDB) 3.0** to serwer bazy danych obiektowych (*case database*) oparty na relacyjnym silniku SQL, z warstwą Apache Lucene do pełnotekstowego wyszukiwania. Dane przechowywane są fizycznie w SQL (Oracle, DB2, PostgreSQL, MySQL, MSSQL), ale ekspozycja jest jako NoSQL/obiektowa przez API SOAP/REST. Produkt posiada własny interfejs GUI (Mercury Portal 2.0) i jest już wdrożony produkcyjnie u kilku klientów (m.in. IBPM, INEA, FiberHost, Wiener).

---

## Obszary zastosowań

### 1. Repozytorium danych dla aplikacji procesowych (BPM / Case Management)

To jest **główna nisza** produktu. Idealnie nadaje się jako:

- Centralny magazyn danych dla aplikacji zbudowanych w IBM BAW / IBM BPM — przechowuje dowolne obiekty biznesowe (*cases*) tworzone w trakcie procesów.
- Rejestr spraw (*case tracker*) niezależny od systemu procesowego.
- Auditowy dziennik zmian (historia wersji przypadków — snapshot oraz stream zmian pól).

### 2. MDM (Master Data Management)

Dzięki architekturze „omnichannel/SOA" produkt może pełnić rolę centralnego repozytorium master data dla wielu systemów przedsiębiorstwa — jeden punkt prawdy dla danych używanych przez wiele aplikacji.

### 3. Zarządzanie dokumentami (CMIS)

HgDB implementuje standard **CMIS 1.1** (Content Management Interoperability Services) przez Apache Chemistry OpenCMIS. Może działać jako repozytorium dokumentów kompatybilne z narzędziami CMIS. Wspiera foldery, dokumenty, wersjonowanie dokumentów (`checkOut`/`checkIn`) oraz zapytania CMIS QL.

### 4. Systemy raportowe i BI

Dane fizycznie trzymane w SQL — można podłączyć zewnętrzne narzędzia BI (Jasper Reports, Power BI) bezpośrednio do bazy. Generowanie raportów do DOCX/XLSX/PDF przez integrację z Iron POI Excel Server i JasperReports.

### 5. Systemy z ewoluującym modelem danych

Unikalną cechą jest mechanizm **automatycznego wersjonowania definicji typów** — zmiana schematu nie migruje danych; stare przypadki czytane są przez mapowanie swojej wersji. Idealne do systemów, gdzie model danych zmienia się wraz z rozwojem aplikacji.

### 6. Aplikacje mobilne i wielokanałowe

REST API + OAuth 2.0 + cache wielopoziomowy — gotowe do użycia jako backend dla aplikacji mobilnych i webowych.

---

## Szanse integracji z produktami IBM

| Produkt IBM | Szansa integracji | Uzasadnienie |
|---|---|---|
| **IBM BAW / IBM BPM** | ✅ Bardzo wysoka | Wprost wymienione w dokumentacji jako docelowe środowisko. Dedykowany klient `Mercury BPM Client`. HgDB działa jako repozytorium danych dla zmiennych procesowych BAW. |
| **IBM Db2** | ✅ Gotowe | Wprost wymieniona obsługa DB2 jako silnika SQL. |
| **IBM MQ / ActiveMQ** | ✅ Gotowe | W architekturze klastra HgDB używa Apache ActiveMQ (JMS 1.1) — możliwa integracja z IBM MQ. |
| **IBM FileNet / Content Manager** | ⚠️ Uzupełniające | CMIS jest wspólnym mianownikiem — HgDB może zastąpić FileNet w prostszych scenariuszach lub współistnieć przez protokół CMIS. |
| **IBM Case Manager** | ⚠️ Konkurent / uzupełnienie | Case Manager jest produktem premium. HgDB jest lżejszy i tańszy, lecz brakuje mu graficznego designera przypadków. W prostych scenariuszach może go zastąpić. |
| **WatsonX / Watson AI** | 🔵 Potencjalna | HgDB jako magazyn danych ustrukturyzowanych mógłby być źródłem wiedzy/kontekstu dla modeli WatsonX (np. RAG). Brak natywnej integracji w dokumentacji, ale REST API + indeks Lucene to dobry punkt wyjścia. |

---

## Pozycja wobec konkurencji

| Kryterium | IBM FileNet | IBM Case Manager | Mercury HgDB |
|---|---|---|---|
| Cena / TCO | Wysoka (licencje IBM) | Wysoka | Niska / open-source friendly |
| Model danych | Stały schemat (dokumenty) | Grafy przypadków + zadania | Ewoluujące typy obiektów |
| Standard CMIS | ✅ pełny | ✅ pełny | ✅ częściowy (rozwijany) |
| Pełnotekstowe wyszukiwanie | IBM IER / IDOL | IBM IDOL | Apache Lucene (wbudowany) |
| Integracja z BPM | IBM BAW (natywna) | IBM BAW (natywna) | IBM BAW (przez API) |
| Skalowalność | Enterprise | Enterprise | Cluster (NGINX + EhCache + ActiveMQ) |
| GUI designer | ✅ bardzo bogaty | ✅ bardzo bogaty | Mercury Portal 2.0 (uproszczony) |
| Obsługa SQL / BI | Przez IBM Cognos | Przez IBM Cognos | Bezpośrednio w RDBMS |
| Wersjonowanie schematu | Manualne DDL | Manualne DDL | **Automatyczne** (kluczowa przewaga) |
| Bariera wejścia | Bardzo wysoka | Bardzo wysoka | Niska |

---

## Kluczowe przewagi i słabości

### Przewagi

- **Automatyczne wersjonowanie schematu** bez migracji danych — unikalna cecha na tle konkurencji.
- **Niezależność od producenta RDBMS** — Oracle, DB2, PostgreSQL, MySQL, MSSQL.
- **Bezpośredni dostęp do danych przez SQL** → raportowanie przez zewnętrzne narzędzia BI.
- **Niski koszt wdrożenia** w porównaniu do IBM FileNet / Case Manager.
- **Gotowa integracja z IBM BAW** jako zewnętrzne repozytorium przypadków.
- Obsługa ACID, OAuth 2.0, klastrowanie (NGINX + EhCache + ActiveMQ).

### Słabości

- Brak graficznego designera typów i przepływów (vs IBM Case Manager).
- CMIS jeszcze niepełny — brak CMIS QL na polach tekstowych, brak `JOIN`.
- Dokumentacja integracji z IBM BAW oznaczona jako „under construction".
- Brak natywnej integracji z WatsonX / AI.

---

## Rekomendacja sprzedażowa

Produkt ma realną szansę rynkową jako **tańsza alternatywa dla IBM FileNet / Case Manager** w średnich organizacjach, szczególnie gdy:

1. Klient już używa IBM BAW i potrzebuje zewnętrznego repozytorium danych sprawy.
2. Model danych zmienia się dynamicznie (projekty agile, startupy, szybko ewoluujące systemy).
3. Budżet nie pozwala na pełny stack IBM.

Największa szansa na synergię z IBM to **IBM BAW** — już jest tam udokumentowany jako use case. Integracja z **WatsonX** to duży potencjał wymagający jednak zbudowania dedykowanego konektora (np. jako źródło danych RAG dla Watson Assistant lub kontekst dla WatsonX Orchestrate).
