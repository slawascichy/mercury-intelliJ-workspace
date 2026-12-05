# Ocena opinii Lovable o Mercury DB (HgDB 3.0)

Data: 2026-12-04  
Autor: IBM Bob  
Oceniany dokument: [`docs/opinia_lovable.txt`](opinia_lovable.txt)

---

## Kontekst

Opinia Lovable odpowiada na pytanie biznesowe: **czy Mercury DB ma sens jako komponent systemu CaseBox** (opartego na PostgreSQL JSONB + Event Sourcing + Supabase Edge Functions). Nie jest recenzją architektury Mercury DB samej w sobie. Ocena poniżej uwzględnia ten kontekst.

---

## Co jest prawdziwe i dobrze uargumentowane

**1. Mercury DB to middleware, nie baza danych.**  
Absolutna racja. Nazwa „DB" jest myląca. To serwer aplikacji Java (Tomcat + Spring + Hibernate + Lucene) z własną warstwą abstrakcji encji. Wymaga relacyjnej bazy pod spodem. Opis w pkt. 1 opinii jest technicznie trafny i zgodny z kodem.

**2. Lucene nie wnosi przewagi nad PostgreSQL FTS + JSONB GIN** – w kontekście CaseBox.  
Lucene 9.x jest efektywny przy dużych wolumenach danych z modelem indeksowania dopasowanym do Mercury (schemat `TypeParam`, hierarchie typów spraw). W systemie CaseBox, gdzie dane są natywnie w JSONB, przewaga byłaby marginalna i trudna do uzasadnienia.

**3. Narzut sieciowy.**  
Dodatkowy przeskok HTTP/RPC przez Tomcat zamiast bezpośredniego zapytania SQL to realna wada. Bezsporne.

**4. Ciężkość infrastruktury.**  
JVM, Tomcat, Lucene na dysku, klaster Nginx – to rzeczywisty koszt operacyjny. W środowisku bezserwerowym (Supabase Edge Functions) Mercury DB jest technicznie niekompatybilne.

---

## Gdzie opinia jest nieprecyzyjna lub za ostra

**1. „Lucene realizuje wyłącznie klasyczne dopasowanie leksykalne"**  
To uproszczenie. Lucene 9.x obsługuje m.in. `KnnVectorQuery` (przybliżone wyszukiwanie wektorowe, ANN) od wersji 9.0. Jednak patrząc na kod `mercury-lucene-indexes` – system indeksuje pola `TypeParam` przez klasyczne mappery leksykalne (`pro.ibpm.mercury.lucene.mappers`), bez obsługi wektorów. Zarzut jest więc słuszny **dla Mercury DB konkretnie**, nawet jeśli Lucene sam w sobie ma nowsze możliwości.

**2. „Mercury DB omijałoby RLS w PostgreSQL"**  
Technicznie nieprecyzyjne. Mercury DB nie omija RLS – działa jako klient Postgres z jednym użytkownikiem bazodanowym i zarządza autoryzacją na poziomie aplikacji (OAuth 2.0 + LDAP + role Mercury). RLS w Postgres można stosować niezależnie od klienta. Problem polega na tym, że Mercury miałby własne połączenie bazodanowe i własny model użytkowników, co *de facto* uniemożliwia korzystanie z RLS skonfigurowanego pod konta Supabase. Wniosek jest właściwy (komplikacja bezpieczeństwa), ale mechanizm opisany jest niedokładnie.

**3. Pominięcie głównego przypadku użycia Mercury DB.**  
Opinia ocenia Mercury przez pryzmat „czy zastąpi PostgreSQL JSONB w CaseBox". Ale Mercury DB nie jest narzędziem do zastępowania baz danych – jest systemem zarządzania sprawami (Case Management). Porównanie jest trochę jak ocena Jiry pod kątem „czy zastąpi PostgreSQL". Nie tego Mercury DB jest od.

**4. „Jedynym elementem wartym odnotowania jest rejestr ontologii"**  
Niedoszacowanie. Mechanizm wersjonowania typów spraw (`TypeCase`, `TypeParam`, historia wersji), blokady optymistyczne na rekordach, buforowanie wielowątkowe (Secretary Pattern) czy przezroczysty klaster MASTER/SLAVE to rozwiązania przemyślane inżyniersko. Jako inspiracje architektoniczne mają wartość większą niż jeden punkt.

---

## Wniosek

**Co do głównej tezy – zgadzam się.** Użycie Mercury DB jako komponentu systemu CaseBox byłoby złą decyzją techniczną. Powody podane przez Lovable są w większości słuszne: narzut infrastrukturalny, brak kompatybilności z architekturą bezserwerową, zbędna warstwa translacji danych między modelem MRC a JSONB.

**Co do tonu i precyzji – opinia jest miejscami zbyt kategoryczna** i zawiera drobne nieścisłości (opis mechanizmu RLS, uproszczenie o Lucene). Czyta się jak dokument perswazyjny przekonujący do konkretnej decyzji, a nie neutralna analiza techniczna.

**Kluczowy kontekst, którego w opinii brak:** Mercury DB nie jest konkurentem dla CaseBox ani dla PostgreSQL JSONB. To zupełnie inny produkt w innej niszy – korporacyjne systemy zarządzania sprawami, integracja IBM BPM/BAW. Porównanie jest zasadniczo poprawne, ale działa tylko dlatego, że ktoś rozważał użycie Mercury w roli, do której nie jest przeznaczony.
