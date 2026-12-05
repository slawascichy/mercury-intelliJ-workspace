# Mercury DB (HgDB) — Analiza produktu na podstawie postępu prac

> Dokument opracowany na podstawie artykułów roboczych z katalogu  
> `d:\workspace\git\mercury-intelliJ-workspace\docs`  
> (raporty importów, obserwacje, dokumentacja bezpieczeństwa, procedury operacyjne)

---

## Kontekst analizy

W odróżnieniu od [02_analiza_sprzedażowa.md](02_analiza_sprzedażowa.md), która opierała się na dokumentacji
technicznej produktu, niniejszy dokument bazuje na **materiałach roboczych zespołu developerskiego**:

- raporty z importów 22 mln spraw (kolejne iteracje: 28–29.11, 1–2.12, 2–3.12.2026)
- archiwum obserwacji i poprawek (stan na 2026-12-01, kilkaset pozycji)
- analiza modelu bezpieczeństwa i zaufania do kontekstu
- procedura masowego importu i budowy indeksu Lucene
- dane pomiarowe CMIS, dokumentacja wydań

---

## Skala i dojrzałość techniczna — imponująca

Trwają testy importu **22 milionów spraw** (dane INEA — operator telekomunikacyjny) na trzywęzłowym klastrze
Kubernetes z PostgreSQL. Czwarty pełny import z rzędu — każdy szybszy niż poprzedni:

| Import | Data | Czas ładowania | Prędkość | Uwagi |
|---|---|---|---|---|
| 1. | 28–29.11.2026 | 10,45 h | 608 spraw/s | 4 zatory w bazie (+15,4 h przestoju) |
| 2. | 1–2.12.2026 | 10,45 h | poprawa wersji typów | po poprawkach zadania 263 |
| 3. | 2–3.12.2026 | **6 h 14 min** | mediana 1235 spraw/s | −40% dzięki 3 zmianom |

To nie jest produkt w fazie demo. To system, który wgrywa dane produkcyjne na skalę operatora telekomów.

---

## Mechanizm ewolucji typów — realnie działający

Raporty importów dostarczają **twardych liczb** potwierdzających działanie automatycznej ewolucji schematu:

| Import | Wersji typów | Typów | Max wersji jednego typu |
|---|---|---|---|
| 28–29.11 (3.0.4.61) | 1994 | 92 | 368 (`FSMServiceOrder`) |
| 1–2.12 (3.0.4.63) | 756 | 92 | 454 (`FSMServiceOrderExtendedDetails`) |
| 2–3.12 (3.0.4.65) | **183** | 92 | **8** (`FSMServiceOrderExtendedDetails`) |

Redukcja z 1994 do 183 wersji typów w trzech iteracjach dzięki poprawkom zadania 263 udowadnia, że mechanizm
identyfikacji typów jest aktywnie dopracowywany i działa na danych rzeczywistych — nie jest to feature tylko na papierze.

---

## Zidentyfikowane problemy — poważne i uczciwie dokumentowane

Dokumenty robocze są precyzyjne i szczere w opisie problemów.

### 1. PostgreSQL OOMKilled — utrata 2 720 spraw

W imporcie z 2–3.12.2026 (godz. 00:20:23 UTC) kontener PostgreSQL dostał `OOMKilled` (kod 137) po 5 h 16 min pracy.
Bezpośrednia przyczyna: ustawienie `shared_buffers=2GB` w połączeniu z buforami WAL, pamięcią 18 wątków ładowarek
i stronicowaniem plików przekroczyło limit cgroup (6 GiB).

**Skutek:** 3 grupy warstwy `R` zapisały po 1007 odrzuconych spraw. Łączna utrata: **2 720 spraw** (`FsmGpsPosition`
i `FsmAgreement`) oraz 1 036 relacji.

**Wniosek z raportu:** dostrojenie PostgreSQL nie dawało żadnego zysku wydajnościowego (koszt sprawy bez zmian w
próbce), a prawdopodobnie spowodowało OOM. Parametry zostały wycofane do domyślnych.

### 2. Ładowarka nie rozróżnia błędu infrastruktury od odrzucenia biznesowego

`RemoteInvocationFailureException` (baza niedostępna) jest traktowany identycznie jak naruszenie reguły biznesowej
(np. duplikat `bpmProcessId`). Sprawy z błędem połączenia trafiają do odrzuconych, a wznowiona grupa nie ponawia
próby dla tych spraw. To znany dług, podniesiony wprost we wnioskach raportu.

### 3. Weryfikacja końcowa nie blokuje przy niezgodności węzłów

Po imporcie z 2–3.12 węzeł 3 nie przeładował indeksu i zwracał **1 trafienie** zamiast ~22 mln. Mimo to potok
kończył się komunikatem `GOTOWE`. Weryfikacja końcowa nie przerywa przy niezgodnej liczbie trafień między węzłami —
poważny gap w jakości procesu.

### 4. Niedeterministyczne wyniki indeksu Lucene

`bench-lucene.sh calibrate`: **41 z 41 zapytań `DIFFERENT_RESULTS`** — wyniki różnią się między kolejnymi buildami
indeksu. Drugi plan zwraca stałe liczby, pierwszy zmienia się między buildami. Przyczyna niezbadana.

---

## Model bezpieczeństwa — świadoma analiza z lukami

Dokument `bezpieczenstwo-zaufanie-do-kontekstu-i-rol.md` zawiera rzetelną analizę modelu zaufania. Kluczowe
ustalenia:

### Kanały wejścia a weryfikacja tożsamości

| Kanał | Uwierzytelnienie | Skąd tożsamość i role | Weryfikacja ról |
|---|---|---|---|
| REST | token OAuth | z tokenu i realmu LDAP | ✅ tak — role spoza grup klienta blokowane |
| CMIS | OAuth / Basic | z tokenu lub Principal | ✅ tak |
| GUI | sesja Tomcata | realm kontenera | ✅ tak |
| **SOAP** | jeden wspólny token | **z kontekstu klienta** | ❌ nie |
| **/remoting** | jeden wspólny token | **z kontekstu klienta** | ❌ nie |

**Konsekwencja:** kto zna token SOAP/remoting, może wystąpić jako dowolny użytkownik z dowolnymi rolami.
Autor zmian w audycie i pole `createdBy` mogą być dowolne. Serwer zakłada w bazie użytkowników i role,
które pojawiają się w kontekście.

### Domyślna konfiguracja uprawnień

W klastrze testowym (dane z obrazu Docker):

| Rola | Typ | Parametr | Uprawnienie |
|---|---|---|---|
| `mrc-user` | `*` | `*` | `RW` |
| `mrc-admin` | `*` | `*` | `RO` |

Każdy zalogowany użytkownik z rolą `mrc-user` (rolą domyślną) czyta i zapisuje wszystkie parametry wszystkich
typów. Paradoksalnie `mrc-admin` ma tylko odczyt.

### Pozostałe ryzyka

| # | Zagrożenie | Warunek | Skutek |
|---|---|---|---|
| T3 | Wyciek wspólnego tokenu | token w plikach konfiguracyjnych, pamięci, logach | pełny dostęp jak T1+T2; jeden token dla całego środowiska, bez wygasania |
| T4 | Podsłuch tokenu w sieci | brak TLS (`transport-guarantee NONE` w `web.xml`) | token do odczytania; zależy od TLS na balancerze |
| T6 | Domyślny token | puste `mercury.ws.security.*` | `cxf`/`secret` (publicznie znane) |
| T7 | Parametry zapisu bez kontroli roli | dostęp do zapisu | `skipLastModificationRegistry`, `bulkIndexing`, `caseWithoutId` bez weryfikacji roli |

Model SOAP/remoting jest świadomie zaprojektowany jako "zaufany kanał integracyjny między aplikacjami" (IBM BAW,
narzędzia `mercury-cmd`) — nie dla użytkowników końcowych. Bezpieczeństwo opiera się na poufności tokenu i
izolacji sieciowej.

---

## Dług techniczny — duży, aktywnie spłacany

Plik `obserwacje_poprawione_stan_na_2026-12-01.md` to archiwum kilkuset zidentyfikowanych i naprawionych problemów.
Wybrane przykłady świadczące o jakości procesu:

### Naprawione ✅

- migracja log4j 1.x (CVE-2019-17571) → Logback ✅
- wyciek sekretu OAuth do logów DEBUG ✅
- podwójne wywołanie łańcucha filtrów OAuthFilter (401 na każdym tokenie) ✅
- zamiana `userName`/`userFullName` w odpowiedzi listy dokumentów ✅
- NullPointerException przy `save` z pustą listą `[]` ✅
- PostgreSQL `max_connections` w klastrze wielowęzłowym (domyślne 100 → 400) ✅
- automatyczne ponowienie połączenia z Iron POI RMI po restarcie serwera ✅
- kontrola wersji węzłów klastra w heartbeat ✅
- dziesiątki innych NPE, warunków wyścigu, błędów integracji ✅

### Nadal otwarte ⚠️

- `mercury-client` zamrożony, niezgodny z bieżącą wersją API (zmiana `Long` → `String` dla `caseId`)
- brak rozróżnienia błędu infrastruktury od błędu reguły w ładowarce
- `DIFFERENT_RESULTS` w bench-lucene (41/41 zapytań)
- weryfikacja końcowa importu nie blokuje przy niezgodności węzłów
- dokumentacja integracji z IBM BAW oznaczona jako „under construction"
- niepełna obsługa CMIS QL (brak JOIN, brak pełnotekstowego na polach tekstowych)

---

## Wydajność i skalowalność — dane zmierzone

Z dokumentu procedury masowego importu:

| Operacja | Wynik |
|---|---|
| Pełny import 22 mln spraw (3 ładowarki × 3 wątki) | 608 spraw/s (10,05 h) |
| Pełny import po optymalizacji (6 wątków) | mediana 1235 spraw/s (6,06 h) |
| Budowa indeksu Lucene z bazy (22 mln, dysk lokalny) | ~4580 doc/s (1 h 20 min), 5,3 GB |
| Budowa indeksu na NFS | ~160–176 spraw/s (wąskie gardło: zamek `IndexWriter`) |
| Pamięć węzłów podczas importu | 86–90% limitu 6 GiB — blisko granicy |

Podwojenie wątków ładowarki daje przyspieszenie ×1,3–1,5 (nie ×2), bo wątki rywalizują o zasoby serwera.
Dalsze zwiększanie wątków bez zapasu pamięci jest nieuzasadnione.

---

## Zrewidowana ocena produktu

| Aspekt | Ocena | Uzasadnienie |
|---|---|---|
| **Skala produkcyjna** | ✅ Potwierdzona | 22 mln spraw, klaster K8s, dane telekomunikacyjne |
| **Ewolucja schematu** | ✅ Działa | 1994 → 183 wersji typów w 3 iteracjach |
| **Niezawodność** | ⚠️ Wymaga nadzoru | OOM, utracone dane, weryfikacja końcowa nie blokuje |
| **Bezpieczeństwo** | ⚠️ Wymaga świadomości | SOAP/remoting: tożsamość z klienta; domyślnie RW na wszystko |
| **Integralność indeksu Lucene** | ⚠️ Otwarte problemy | DIFFERENT_RESULTS, węzeł z 1 trafieniem po imporcie |
| **Jakość kodu** | 🔵 Aktywnie poprawiana | Setki pozycji naprawionych, systematyczna praca |
| **Gotowość na IBM BAW** | 🔵 W budowie | `mercury-client` zamrożony; nowy klient `hgdb-ibm-bpm-client` w toku |
| **Gotowość na WatsonX** | 🔵 Potencjalna | REST API + Lucene = dobry punkt wyjścia, brak natywnego konektora |

---

## Idealny profil klienta (na dziś)

Produkt jest **znacznie dalej niż MVP, ale jeszcze nie w pełni production-hardened** w sensie enterprise z SLA.
Idealny profil to organizacja, która:

1. Ma własny zespół DevOps gotowy monitorować klaster i reagować na incydenty operacyjne.
2. Akceptuje model SOAP/remoting jako "zaufany kanał wewnętrzny" (sieć wewnętrzna, kontrolowany dostęp).
3. Rozumie, że błąd importu masowego wymaga ręcznej korekty (uzupełnienia brakujących spraw z ZIP).
4. Potrzebuje zewnętrznego repozytorium danych dla IBM BAW i ma budżet poniżej IBM FileNet/Case Manager.
5. Ma dane o dynamicznie zmieniającym się modelu (startupy, operatorzy telko, agile projekty).

Dla klientów wymagających "plug and play" z certyfikowanym SLA i pełnym audytem bezpieczeństwa — produkt
potrzebuje jeszcze kilku kwartałów pracy nad niezawodnością i modelem bezpieczeństwa kanałów SOAP/remoting.
Tempo pracy jest jednak widoczne i realne.
