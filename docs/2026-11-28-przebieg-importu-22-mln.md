# Przebieg importu 22 mln spraw na klastrze (zadanie 257)

Artykuł opisuje pełny import danych INEA (21 992 599 spraw) na klastrze testowym `mercury-cluster` w dniach 28–29.11.2026. Pokazuje, jak zmieniało się tempo ładowania, od czego zależał czas załadowania jednej sprawy i jak lepiej szacować czas do końca. Statystyki pomijają przestoje wywołane blokadą w bazie (obserwacja 230, zadanie 263; [archiwum](obserwacje_poprawione_stan_na_2026-12-06.md)). Procedurę importu opisuje [procedura-masowy-import-i-indeks-lucene.md](procedura-masowy-import-i-indeks-lucene.md), a narzędzie [lu2hgdb-instrukcja.md](lu2hgdb-instrukcja.md).

Wszystkie godziny są w UTC (czas lokalny w Polsce to UTC+1).

## W skrócie

- Załadowano **21 992 599 spraw**: 15 958 178 korzeni i 6 034 421 podspraw (warstwy `L0`, `L1`, `L2`). Odrzucone sprawy opisuje raport końcowy zadania 257.
- **Odpowiedź na „ile trwa załadowanie 22 mln spraw”: ok. 10 h pracy** (21 992 599 spraw w 10,05 h). Dalej: czas pracy importu 10,05 h, średnio **608 spraw/s**, a przy pełnym obciążeniu trzech ładowarek **ok. 950 spraw/s**. Przestoje wywołane blokadą w bazie (cztery zatory, łącznie 15,4 h, najdłuższy 14 h 04 min) są wadą serwera, a nie cechą importu, więc **nie wchodzą do żadnej statystyki**; podajemy je osobno, żeby nie myliły czasu rzeczywistego importu, który po usunięciu blokad będzie inny.
- **Czas załadowania sprawy zależy od jej podspraw, nie od rozmiaru.** Sprawa bez podspraw kosztuje ok. 8–10 ms pracy jednego wątku niezależnie od rozmiaru wiersza (315–887 B). Każda podsprawa dodaje średnio ok. 8 ms.
- Warstwy `L1` i `L2` to 3,9% spraw, a 17% pracy. Tempo spadało w tych fazach do ok. 200 spraw/s.
- Czas załadowania typowej sprawy **nie rósł** wraz z rozmiarem bazy (od 6 do 22 mln spraw: +3%).
- Dotychczasowy szacunek czasu do końca (pozostałe sprawy podzielone przez tempo z 15 minut) mylił się przeciętnie o **5,3 h**. Szacunek z modelu kosztu i przepustowości mylił się o **1,0 h** (test wsteczny na tym imporcie).

## Warstwy ładowania

Konwerter `lu2hgdb` używa układu `refs`: każda podsprawa jest osobną sprawą, a rodzic ma w nagłówku tylko odwołania do niej. Ładowarka musi więc załadować dziecko przed rodzicem. Dlatego sprawy dzielą się na warstwy, które ładuje się rosnąco: `L0`, `L1`, `L2`, na końcu `R`.

| Warstwa | Co zawiera | W tym imporcie | Koszt jednej sprawy |
|---|---|---|---|
| `L0` | Podsprawy **bez własnych podspraw** (liście drzewa spraw). Nie mają od czego zależeć, ładuje się je pierwsze. | 5 174 360 spraw (23,5%) | 8,4 ms |
| `L1` | Podsprawy, których dzieci są w `L0` (wysokość poddrzewa 1). Zawierają odwołania do spraw z `L0`. | 786 185 spraw (3,6%) | 46,0 ms |
| `L2` | Podsprawy, których dzieci są w `L1` (wysokość poddrzewa 2). Odwołują się do spraw z `L0` lub `L1`. | 73 876 spraw (0,3%) | 51,9 ms |
| `R` | **Korzenie**, czyli sprawy, które nie są podsprawą niczego. Mają odwołania do dzieci z warstw `L*` (albo nie mają dzieci wcale, jak `FsmGpsPosition`). Ładowane na końcu. | 15 958 178 spraw (72,6%) | 9,5 ms |

Zasady, które wynikają z kodu konwertera (`CaseXmlBuilder`):

- Numer `n` w `L<n>` to **wysokość poddrzewa** podsprawy: 0 oznacza liść, a każdy kolejny poziom to o jeden więcej niż najwyższe dziecko. W danych INEA nie wystąpiła warstwa `L3`.
- Podsprawa współdzielona przez kilku rodziców jest zapisywana **raz, w najniższej warstwie**, w której jest potrzebna.
- Warstwa `R` pojawia się w kolejce ładowania dopiero po skonwertowaniu wszystkich fragmentów, bo korzeń musi znać wszystkie swoje dzieci. Do tego czasu ładowarki pracują na warstwach `L*` kolejnych fragmentów.
- Wszystkie sprawy mają identyfikatory ze źródła (`--with-ids`), więc odwołania rodzica wskazują dziecko po identyfikatorze.

Koszt rośnie od `L0` do `L1`, bo sprawa z podsprawami wymaga rozwiązania odwołań do nich (szczegóły w rozdziale 2). Sprawa z warstwy `R` bez dzieci kosztuje tyle samo co liść (9,5 ms wobec 8,4 ms), a korzenie z kilkoma podsprawami (np. `FSMServiceOrder`) nawet 89 ms.

## Przebieg

Potok `lu2hgdb` (konwerter indeksu Lucene do ZIP-ów, ładowarki `lu2hgdb-load` na trzech węzłach) działał na jednym podzie roboczym. Dane dzielono na 44 fragmenty po ok. 500 tys. spraw. Sprawy ładowano warstwami: najpierw `L0` (bez podspraw), potem `L1`, `L2`, na końcu korzenie `R`.

| Czas (UTC) | Zdarzenie |
|---|---|
| 28.11 14:27–14:30 | Prefaza: analiza indeksu (71 typów korzeni, 15 959 093 korzeni), założenie 71 magazynów |
| 28.11 14:34 | Pierwsza próba kończy się błędem zakładania grup, potok zatrzymany (34 min strat, inna przyczyna niż blokada) |
| 28.11 15:09 | Ponowny start, pierwsze ładowanie `L0`, konwersja fragmentów trwa równolegle (ok. 4,4 min na fragment) |
| 28.11 18:22 | Koniec konwersji 44 fragmentów |
| 28.11 18:24 | Koniec `L0`, początek `L1` |
| 28.11 19:31 – 29.11 09:35 | **Zator 14 h 04 min** (sesja w transakcji blokuje aktywne sesje; zdjęty ręcznie) |
| 29.11 09:35–09:44 | `L2` |
| 29.11 09:44 | Początek `R` (korzenie) |
| 29.11 11:23–12:16, 15:45–16:00, 16:02–16:14 | Trzy kolejne zatory (53, 14 i 12 min), każdy zdjęty ręcznie |
| 29.11 16:36 | Załadowano ostatnią część |

Przestoje wykryto z logów ładowarek: partia, która stała dłużej niż minutę, wskazuje długość przestoju. Ich suma to 15,4 h. Obejmują zatory z obserwacji 230, ale nie pierwszą nieudaną próbę.

## 1. Tempo w czasie

![Tempo ładowania w czasie](img/import-22m-tempo-w-czasie.png)

Tempo w czasie pracy miało trzy wyraźne poziomy:

| Faza | Czas pracy | Spraw | Średnie tempo | Dlaczego |
|---|---|---|---|---|
| `L0` | 3,26 h | 5 174 360 | 441/s | Ładowarki czekają na kolejne fragmenty z konwertera (ok. 117 tys. spraw `L0` na fragment co 4,4 min = ok. 440/s) |
| `L1` | 1,12 h | 786 092 | 196/s | Sprawy z podsprawami, ok. 46 ms na sprawę |
| `L2` | 0,14 h | 73 876 | 148/s | Jak wyżej, ok. 52 ms na sprawę |
| `R` | 5,53 h | 15 958 178 | 801/s (do 950/s) | Korzenie, ładowarki pracują bez przerw |

Tempo w oknach 15-minutowych (poza przestojami): mediana 477/s, 10. percentyl 237/s, 90. percentyl 944/s, maksimum 951/s.

Największe tempo w fazie `R` wynika z przepustowości: trzy ładowarki po trzy wątki to 9 wątków, a jedna sprawa korzenia zajmuje wątek na ok. 9,5 ms, czyli 9 × 1000 / 9,5 ≈ 950 spraw/s. To dokładnie zmierzone maksimum. Węzły pracowały równo: 7,23 / 7,32 / 7,45 mln spraw.

![Tempo grup wg warstwy](img/import-22m-tempo-wg-warstwy.png)

Mediany tempa jednej grupy na węzeł: `L0` 305/s, `R` 311/s, `L1` 73/s, `L2` 55/s.

## 2. Czas ładowania a „wielkość” sprawy

Z logów ładowarek (co 10. partia po 40 spraw: 55 338 partii z 552 304) wyznaczono czas pracy wątku na jedną sprawę dla każdej pary warstwa–typ. Wielkość sprawy opisano dwiema miarami z bazy po imporcie: rozmiarem wiersza w `igo_da_cases` (próbka 1% stron tabeli) i średnią liczbą podspraw na sprawę danego typu (`igo_da_case2subs`).

### Podsprawy decydują o czasie

![Koszt a podsprawy](img/import-22m-koszt-a-referencje.png)

Dopasowanie ważone liczbą partii daje **czas ≈ 9,1 ms + 7,9 ms × (liczba podspraw)**, R² = 0,90 (56 par warstwa–typ). Sprawa bez podspraw kosztuje ok. 9 ms, a `FSMServiceOrder` (średnio 7,5 podspraw) ok. 89 ms. Ten typ ma duży wpływ na dopasowanie, ale bez niego wynik jest podobny (9,2 ms + 6,5 ms na podsprawę, R² = 0,92). Pozostałe typy z podsprawami: `FsmAgreement` (6,3 podspraw) ma 29–54 ms, `FsmAcceptanceProtocol` (3,7) 47 ms, typy z jedną podsprawą 12–20 ms.

Czas dla warstw: `L0` 8,4 ms (10.–90. percentyl: 6,7–9,9), `R` 9,5 ms (8,8–10,9), `L1` 46,0 ms (15,0–63,3), `L2` 51,9 ms (37,7–62,5). Warstwy `L1` i `L2` zawierają sprawy, które same mają podsprawy, stąd 5-krotny koszt.

### Rozmiar samej sprawy prawie nie ma znaczenia

![Koszt a rozmiar](img/import-22m-koszt-a-rozmiar.png)

Dla 33 typów bez podspraw (315–887 B na wiersz, 19–38 niepustych kolumn) czas wynosi 7,4–14,4 ms, a nachylenie to **+0,09 ms na 100 B**. Trzykrotnie większy wiersz kosztuje mniej niż 1 ms więcej.

### Czas nie rósł z rozmiarem bazy

![Koszt w czasie](img/import-22m-koszt-w-czasie.png)

Dwa najliczniejsze typy korzeni (`FsmGpsPosition`, `CrsService`) miały stały koszt w całej fazie `R`: mediana pierwszych 300 partii 9,25 ms, ostatnich 300 partii 9,5 ms (+3%), choć tabela `igo_da_cases` urosła w tym czasie z ok. 6 do 22 mln wierszy.

### Gdzie idzie praca

| Warstwa | Spraw | Udział spraw | Praca wątków (spraw × czas) | Udział pracy |
|---|---|---|---|---|
| `L0` | 5 174 360 | 23,5% | 43,5 tys. s | 18,5% |
| `L1` | 786 185 | 3,6% | 36,2 tys. s | 15,4% |
| `L2` | 73 876 | 0,3% | 3,8 tys. s | 1,6% |
| `R` | 15 958 178 | 72,6% | 151,2 tys. s | 64,4% |
| **Razem** | **21 992 599** | | **234,7 tys. s** | |

Przy pełnym obciążeniu 9 wątków całość zajęłaby 234,7 tys. s / 9 ≈ **7,2 h**. Rzeczywisty czas pracy to 10,05 h (72% teoretycznej wydajności). Różnicę tłumaczy faza `L0`, w której ładowarki czekały na konwerter (3,26 h zamiast 1,3 h).

## 3. Szacowanie czasu do końca

Dotychczasowe `lu2hgdb-full.sh status` liczy: (oczekiwana liczba spraw – załadowane) / tempo z ostatnich 15 minut. W tym imporcie tempo zmieniało się ponad czterokrotnie zależnie od fazy (441 → 196 → 801 spraw/s), a w przestojach spadało do zera. Szacunek wynosił więc od 10 h do kilkudziesięciu godzin (m.in. 29 h 10 min, które pokazał `status`).

### Model kosztu i przepustowości

1. **Koszt pozostałej pracy** `C` = suma po pozostałych sprawach: liczba spraw × koszt pary (warstwa, typ). Koszt pary liczy się z logów ładowarek tego samego przebiegu (średnia z partii, dla nieznanego typu średnia warstwy).
2. **Czas konwersji** `Tk` = liczba nieskonwertowanych fragmentów × mediana czasu ostatnich pięciu fragmentów.
3. **Przepustowość pełna** `Rmax` = max(0,9 × liczba węzłów × liczba wątków × 1000 ms/s, największe tempo kosztu z ostatnich 2 h).
4. **Tempo bieżące** `Rb` = średnie tempo kosztu z ostatnich 2 h, tylko z okien 5-minutowych, w których był postęp (przestoje nie wchodzą do średniej).
5. **Szacunek:** jeśli konwersja trwa, `Tk + max(0, C – Rb × Tk) / Rmax`, w przeciwnym razie `C / Rmax`.

Model uwzględnia, że ładowanie w czasie konwersji idzie w tempie `Rb`, a po jej końcu z pełną przepustowością, oraz że faza `L1` jest wolniejsza niż `R`.

### Test wsteczny na tym imporcie

![Szacowanie czasu](img/import-22m-szacowanie-czasu.png)

Dla 32 punktów (co 15 minut, poza przestojami) porównano szacunki z rzeczywistym czasem pracy do końca. Pozostały koszt wzięto z logów, czyli model ma w teście dokładną wiedzę o strukturze pozostałych spraw.

| Metoda | Średni błąd bezwzględny | Błąd względny | przed przestojem | po przestoju |
|---|---|---|---|---|
| Dotychczasowa (spraw / tempo z 15 min) | 5,3 h | 104% | 8,5 h | 3,3 h |
| Model kosztu, tempo z 2 h | 2,1 h | 37% | 4,0 h | 0,9 h |
| Model kosztu i przepustowości | **1,0 h** | **18%** | **1,8 h** | **0,5 h** |

Pierwszy szacunek (28.11 16:39) to 6,6 h przy rzeczywistych 8,6 h. Niedoszacowanie o 2 h to przypuszczalnie czas, w którym ładowarki w fazie `L0` czekały na konwerter dłużej, niż zakłada model (nie sprawdzono tego osobnym pomiarem). Po przestoju błąd jest mniejszy niż pół godziny.

Tuż przed zatorem i tuż po nim, gdy tempo z ostatnich 15 minut jest bliskie zera, dotychczasowy szacunek rośnie do kilkudziesięciu godzin (na wykresie poza skalą). Model tego nie robi, bo pomija okna bez postępu.

### Wdrożenie: `eta.py` w `lu2hgdb-full.sh status`

Model działa jako skrypt `mercury-lu2hgdb/cluster/eta.py` (Python 3, biblioteka standardowa; pod runnera ma Pythona 3.9). `status` kopiuje go do poda i wypisuje wynik zamiast starego wzoru. Skrypt czyta logi ładowarek (`/work/logs/load-*.log`), `pipeline.log` (czasy konwersji fragmentów) i kolejkę ZIP (`/work/zip/queue`, grupy w toku `/work/zip/work-*` z plikami `.progress`; liczbę spraw w części bierze z `count=` w manifeście).

Prawdziwy skrypt sprawdzono na odtworzonym stanie poda z tego importu (logi zakończone przed momentem T, grupy po T jako części w kolejce, `--now T`). Test obejmuje momenty po końcu konwersji, bo wtedy cała kolejka jest znana.

| Moment (UTC) | Rzeczywisty czas pracy do końca | Dotychczasowy szacunek | `eta.py` |
|---|---|---|---|
| 28.11 18:30 (`L1` w toku) | 6,70 h | 13,55 h | 6,57 h |
| 29.11 09:40 (tuż po zatorze) | 5,60 h | 99,82 h | 5,28 h |
| 29.11 11:00 | 4,27 h | 3,57 h | 3,92 h |
| 29.11 13:00 | 3,15 h | 3,70 h | 4,05 h |
| 29.11 14:30 | 1,65 h | 1,51 h | 1,65 h |
| 29.11 16:20 | 0,27 h | 0,36 h | 0,14 h |

Średni błąd bezwzględny `eta.py`: 0,3 h, dotychczasowego szacunku: 17 h (mediana 0,6 h). Największy błąd `eta.py` to 29.11 13:00: skrypt policzył pracę pozostałych spraw na 36,7 h wątków, a prosta suma spraw razy 9,5 ms daje 26,4 h; typy z podsprawami (z kosztem 29–89 ms na sprawę) stoją w kolejce na końcu i model je lekko przeszacował. Etapu z trwającą konwersją nie sprawdzono na odtworzonej kolejce (kolejka dla nieskonwertowanych fragmentów jest wtedy tylko szacowana).

## Wnioski

1. **Najważniejszy czynnik czasu ładowania to liczba podspraw sprawy, nie jej rozmiar.** Planując import, liczbę podspraw na sprawę (z `igo_da_case2subs` albo z konwertera) warto traktować jak miarę kosztu.
2. **Przepustowość ładowania to liczba wątków ładowarek podzielona przez koszt sprawy.** Przy dziewięciu wątkach i 9,5 ms osiągnęliśmy 950 spraw/s. Przyspieszenie wymaga więcej wątków lub węzłów (nie sprawdzono, czy baza to wytrzyma; nie mierzono jej obciążenia).
3. **Warstwy `L1` i `L2` są drogie** (46–52 ms na sprawę). Ich spowolnienie jest naturalne i nie jest błędem.
4. **Faza `L0` była ograniczona konwerterem.** Gdyby konwersja nadążała za ładowarkami, faza `L0` skróciłaby się teoretycznie o ok. 2 h.
5. **Zatory w bazie nie należą do czasu importu.** Cztery zatory zatrzymały ładowanie łącznie na 15,4 h zegarowych, ale to błąd serwera (zadanie 263), a po jego usunięciu czas zegarowy zbliży się do czasu pracy (ok. 10 h przy tym samym sprzęcie i konfiguracji). Wnioski o tempie dotyczą wyłącznie czasu pracy.
6. **Szacowanie czasu do końca** powinno uwzględniać warstwy, koszt par (warstwa, typ), koniec konwersji i pomijać okna bez postępu. Wdrożenie: `eta.py` w `lu2hgdb-full.sh status` (zadanie 257, `mercury-cmd`).

## Ograniczenia

- Logi ładowarek zawierają co 10. partię (55 338 z 552 304 po odfiltrowaniu partii dłuższych niż 30 s). Koszt par typów rzadkich (poniżej 10 partii) pominięto, dlatego dopasowanie ma 56 par.
- Rozmiar wiersza i liczbę podspraw policzono po imporcie na stanie końcowym bazy (próbka 1% stron). Liczba podspraw jest średnią dla typu, a nie dla konkretnej warstwy; w warstwie `L0` przyjęto 0.
- Przestoje wyznaczono z najdłuższej partii każdej grupy, więc początek i koniec okien jest przybliżony (±kilka minut). Pierwsza nieudana próba (34 min) nie jest w tym zestawieniu.
- Model „ładowarki czekały na konwerter” opiera się na zgodności liczb (117 tys. spraw `L0` na fragment, 4,4 min na fragment, 440 spraw/s), a nie na osobnym pomiarze wykorzystania wątków.
- Test szacowania ma 32 punkty z jednego importu. Wynik pokazuje kierunek, a nie gwarantuje błędu 1 h na innym zbiorze.

## Dane i skrypty

Skrypty `parse.py`, `analyze257.py` i `test_eta.py`, dane źródłowe (`groups.csv`, `batches.csv.gz`, `db-*.csv`, `pipeline.log`) i wyniki liczbowe (`metrics.json`, `model-params.json`) leżą w `tasks/hgdb/257-Test-porównawczy-dla-indeksu-Lucene-9/analiza-importu/`. Wykresy powstają poleceniem `python analyze257.py` (wymaga `matplotlib` i `numpy`; opis w `README.txt` w tym katalogu).
