# Mercury DB (HgDB) — Czy warto rozwijać ten produkt?

> Opinia strategiczna opracowana na podstawie analizy dokumentacji technicznej,
> materiałów roboczych zespołu i danych z eksploatacji produkcyjnej.

---

## Krótka odpowiedź

**Tak, ale z jasno zdefiniowanym zakresem i klientem docelowym.**

---

## Argumenty ZA

### 1. Unikalna, udowodniona przewaga techniczna

Automatyczna ewolucja schematu bez migracji danych to coś, czego IBM FileNet, Case Manager ani żaden popularny
RDBMS nie robią natywnie. Redukcja z **1994 do 183 wersji typów** w trzech iteracjach na 22 mln rekordów to dowód
działania w produkcji — nie slajd z prezentacji.

### 2. Produkt ma klientów i dane produkcyjne

INEA, FiberHost, IBPM, Wiener — to nie są instalacje testowe. 22 miliony spraw telekomunikacyjnych to poważna
skala. Produkt działa, generuje przychód i ma rzeczywiste use-case'y.

### 3. Nisza jest realna i niezagospodarowana

Przestrzeń między "własna tabela w PostgreSQL" a "IBM FileNet za milion dolarów" jest ogromna. Organizacje
mid-market (500–5000 pracowników) w Polsce i Europie Środkowej często nie mają budżetu na pełny stack IBM, ale
mają złożone dane procesowe. HgDB trafia dokładnie w tę lukę.

### 4. Stack technologiczny jest solidny

Java, Spring, Apache Lucene, CMIS, OAuth 2.0, Kubernetes, PostgreSQL/Oracle/DB2 — to nie są egzotyczne wybory.
Łatwo znaleźć ludzi, łatwo integrować, łatwo utrzymać.

### 5. Integracja z IBM BAW to konkretny kanał sprzedażowy

IBM BAW jest wdrożony u dziesiątek dużych firm w Polsce. Każda z nich potrzebuje czegoś do przechowywania danych
procesowych. HgDB jako "data repository dla BAW" to gotowy pitch, który nie wymaga edukowania rynku od zera.

---

## Argumenty PRZECIW (warunki, które muszą być spełnione)

### 1. Produkt nie może być projektem jednej osoby

Z dokumentów wynika, że "decyzja autora" pojawia się przy niemal każdej nietrywialnej kwestii architektonicznej.
To ryzyko — zarówno dla rozwoju produktu, jak i dla zaufania klientów. *Bus factor* = 1 to bloker enterprise.

### 2. Bez adresowania bezpieczeństwa SOAP/remoting nie wejdzie do regulowanych branż

Banki, ubezpieczyciele, NFZ — każdy z nich ma dział security, który na pierwszym audycie zatrzyma produkt na
modelu zaufania kanału `/remoting`. Wymaga to konkretnej decyzji architektonicznej, nie tylko dokumentacji.

### 3. Rynek nie będzie czekał

Nowe narzędzia low-code (Mendix, OutSystems) i platformy danych (Databricks, Snowflake z wariantem operacyjnym)
wchodzą w tę samą przestrzeń z ogromnym budżetem marketingowym. HgDB musi mieć wyraźnie zdefiniowane
pozycjonowanie, zanim zostanie zepchnięty do kategorii "legacy".

### 4. CMIS bez JOIN i pełnotekstowego na polach tekstowych to połowiczny standard

Jeśli produkt pozycjonuje się jako alternatywa dla FileNet, klienci oczekują pełnej zgodności ze standardem.
Częściowa obsługa CMIS jest argumentem *przeciwko*, nie "wersją okrojoną".

---

## Rekomendacja strategiczna

Rozwijać — ale **zdecydować o jednej z dwóch ścieżek**, bo obecna sytuacja jest "pomiędzy":

| Ścieżka | Opis | Wymagania |
|---|---|---|
| **A. Produkt niszowy, integracja IBM** | HgDB jako "data layer dla IBM BAW" — sprzedawany przez partnerów IBM, wdrażany razem z BAW | Skończyć `hgdb-ibm-bpm-client`, zdobyć IBM Business Partner, napisać case study z wdrożeń |
| **B. Produkt ogólny, mid-market** | Samodzielne repozytorium danych procesowych z własnym GTM | Zaadresować bezpieczeństwo, napisać GUI designer typów, zbudować zespół sprzedaży |

Próba realizacji obu jednocześnie przy obecnych zasobach skończy się tym, że żadna z nich nie zostanie
doprowadzona do końca.

---

## Podsumowanie

Fundament techniczny jest solidniejszy niż u większości polskich produktów software'owych B2B — ale produkt stoi
na granicy między "ambitnym projektem jednego inżyniera" a "rzeczywistym produktem rynkowym" i ta granica musi
być świadomie przekroczona, zanim wartość techniczna przełoży się na wartość biznesową.
