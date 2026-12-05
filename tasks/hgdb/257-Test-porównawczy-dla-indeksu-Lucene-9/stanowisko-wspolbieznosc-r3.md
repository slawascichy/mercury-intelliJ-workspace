# Zadanie 257: stanowisko do testu współbieżności na indeksie r3 (22 mln spraw)

Stan na 2026-12-05. Test `LuceneConcurrencyPerfTest` (`mercury-lucene-indexes`) odtwarza pulpit Grafany: 1, 4 i 8 klientów
odświeża ten sam pulpit (6 paneli, cztery zapytania grupujące i dwa tabelaryczne z dzieckiem) i mierzy p50, p95 i maksimum
opóźnienia każdego panelu. Działa na lokalnej kopii indeksu przez Maven, nie w podzie ani na węźle (brakuje tam klas testowych).

## Co jest przygotowane

| Element | Wartość |
|---|---|
| Indeks | `F:\mercury-indexes\hgdb257-r3\Case`: indeks r3 zbudowany z bazy (21 992 610 dokumentów, komplet względem bazy, `CheckIndex` bez problemów, Lucene 9.12.3 z `mercury-dao` po poprawce `Calendar`); kopia z poda `lu2hgdb-runner` (`/work/gen-r3/Case`) |
| Konfiguracja Lucene | `mercury/mercury-lucene-indexes/src/test/resources/properties/scichy/test-lucene-hgdb257-r3.properties` (jak `-l9`, `lucene.base.indexDir=F:/mercury-indexes/hgdb257-r3`, `lucene.query.maxHits=1000000`); plik nieśledzony |
| Kod | gałąź `hgdb-257c` w `mercury` (poprawka `SecurityContextHelper` jest w drzewie roboczym, niezatwierdzona) |

## Uruchomienie

Z katalogu `mercury` (dla kompilacji zależności `-am` jest konieczne, inaczej `NoSuchMethodError: TopDocs.getMaxScore()`):

```bash
mvn -o test -pl mercury-lucene-indexes -am -Dtest=LuceneConcurrencyPerfTest -DfailIfNoTests=false \
  -Dperf.query=true -Dperf.typeCodeCaseSensitive=true -Dperf.maxResults=1000000 \
  -DadditionalArgLine=" -Dperf.typeCodeCaseSensitive=true -Dperf.rounds=10 -Dperf.clients=1,4,8 -Dperf.report=<plik.csv> \
  -Dmercury.lucene.config.file=/properties/scichy/test-lucene-hgdb257-r3.properties \
  -Dmercury.config.file=/properties/scichy/test-mercury3.properties \
  -Dsclogger.config.file=/properties/scichy/sclogger.properties -Xmx6g"
```

Uwagi:

- Flaga `-Dperf.typeCodeCaseSensitive=true` jest konieczna (indeks z bazy zachowuje wielkość liter w kodach typów), inaczej każde zapytanie ma 0 trafień.
- Spacja przed pierwszym `-D` w `additionalArgLine` chroni ścieżki w Git Bash.
- Terracotta (9510) i ActiveMQ (51616) muszą działać na stanowisku (infrastrukturę uruchamia autor).
- Domyślnie 3 odświeżenia pulpitu na klienta (`perf.rounds`), w pomiarze z 27.11 było 10.
- Panele liczą zakres dat od końca danych w indeksie (`maxDateInIndex`), więc test sam dopasuje się do danych INEA po anonimizacji.
- Wariant porównawczy Lucene 7.5 wymaga indeksu zbudowanego z bazy na kodzie 3.0.4.44 (jak w pomiarze z 27.11), a tu mamy tylko indeks Lucene 9.
- Klaster nie jest potrzebny; pomiar obciąża tylko lokalny komputer, więc uruchamiaj go, gdy nic innego nie liczy (poprzednie pomiary: przebiegi wariantów na zmianę, nie seriami).
- **Wynik pierwszego przebiegu (5.12.2026):** `Tests run: 1, Failures: 0`, 31 s; wyniki w `pomiar-wspolbieznosc-r3-2026-12-05.csv` i w sekcji 4 raportu końcowego.
