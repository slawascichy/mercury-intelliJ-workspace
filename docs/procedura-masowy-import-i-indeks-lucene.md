# Procedura: masowy import spraw i budowa indeksu Lucene z bazy

Opis dotyczy klastra Mercury DB (kilka węzłów, wspólna baza PostgreSQL, indeks Lucene na wolumenie każdego węzła). Powstał przy zadaniu **257** (test porównawczy dla indeksu Lucene 9) na klastrze testowym `mercury-cluster` w Kubernetes i opisuje to, co **sprawdziliśmy w praktyce**. Fragmenty niesprawdzone są oznaczone.

Powiązane dokumenty:

- [Instrukcja krok po kroku: ładowanie danych z indeksu Lucene do bazy narzędziem `lu2hgdb`](lu2hgdb-instrukcja.md) (krok 2 poniżej),
- artykuł docusaurus „Backup and restore of the Lucene index” (sekcja „Holding the indexing during a mass import”),
- `tasks/hgdb/257-*/TASK.md` (przebieg, pomiary), `tasks/hgdb/podsumowanie-2026-11-26.md`.
- [2026-11-28-przebieg-importu-22-mln.md](2026-11-28-przebieg-importu-22-mln.md): statystyki pełnego importu 22 mln spraw (tempo w czasie, koszt sprawy, warstwy `L0`, `L1`, `L2`, `R`, szacowanie czasu do końca).
- [2026-12-01-przebieg-importu-22-mln.md](2026-12-01-przebieg-importu-22-mln.md): ponowny import po poprawkach zadania 263 (zatory, wersje typów, koszt sprawy, porównanie z importem z 28–29.11).
- [2026-12-03-przebieg-importu-22-mln.md](2026-12-03-przebieg-importu-22-mln.md): trzeci import po wszystkich poprawkach zadania 263 (konwerter wielowątkowy, 6 wątków ładowarek, awaria PostgreSQL, indeks).

## Po co ta procedura

Zwykły import przez serwer rejestruje każdą zmianę sprawy w buforze indeksu (`igo_luc_save_buffer`), a sekretarz indeksu przetwarza bufor paczkami i rozsyła zmiany między węzłami. Przy milionach spraw to dodatkowa praca zapisu i długa kolejka. Szybciej jest:

1. **wstrzymać indeksowanie** na węzłach (zapisy nie trafiają do bufora),
2. załadować dane do bazy,
3. **zbudować indeks z bazy** jednym przebiegiem (`generate-lucene Case`),
4. skopiować gotowy indeks na wszystkie węzły,
5. wznowić normalną pracę.

Na zbiorze 318 865 spraw budowa indeksu z bazy trwała ok. 2,5–3 minuty (lokalny dysk poda).

## Wariant zautomatyzowany na klastrze (dla pełnego importu)

Kroki 1–6 poniżej da się wykonać ręcznie. Dla pełnego importu indeksu INEA (ok. 22 mln spraw) jest skrypt `lu2hgdb-full.sh` (repozytorium `mercury-cmd`,
`mercury-lu2hgdb/cluster`), który robi to w `screen` na masterze bez udziału stacji roboczej i jest wznawialny. **Dokładny opis z parametrami, czyszczeniem przed
przebiegiem, monitorowaniem i rozwiązywaniem problemów: `mercury-cmd/mercury-lu2hgdb/cluster/README.md`.** Skrót:

```bash
# wszystkie polecenia na masterze klastra: ssh <użytkownik>@k8s-master (kubectl właściwego klastra jest tylko tam)
bash ~/lu2hgdb-run/bin/lu2hgdb-full.sh preflight   # lista kontrolna (węzły, baza, narzędzia, miejsce, parametry)
screen -S lu2hgdb
bash ~/lu2hgdb-run/bin/lu2hgdb-full.sh run         # konwersja, ładowanie, (DO_INDEX=1) budowa indeksu i podmiana na węzłach, weryfikacja
bash ~/lu2hgdb-run/bin/lu2hgdb-full.sh status      # postęp, tempo, czas do końca, odrzucone sprawy
```

**`JAVA_OPTS` węzłów na czas importu.** Przed `run` ustaw na każdym węźle `JAVA_OPTS=-Dhibernate.cache.use_second_level_cache=false -Dhibernate.cache.use_query_cache=false` (wyłącza cache drugiego poziomu i cache zapytań Hibernate: mniej zapisów do Terracotty). `preflight` ostrzega, gdy ich brakuje. Chart `mercury-three-node-cluster` tej zmiennej nie ma, więc w klastrze ustawia się ją ręcznie, np. `kubectl -n mercury-cluster set env deploy/mercury-nodeN JAVA_OPTS="..."` (każda zmiana restartuje pod węzła; rób to przed czyszczeniem i startem importu). **Po imporcie zdejmij ją** (`kubectl -n mercury-cluster set env deploy/mercury-nodeN JAVA_OPTS-`, po jednym węźle, po każdym sprawdź liczbę trafień), bo do normalnej pracy jest niepotrzebna i odbiega od chartu. W imporcie 3.0.4.74 (5–6.12.2026) razem ze zmianami zadania 267 skróciła ładowanie o 15,5%; udział samej opcji nie jest zmierzony (zob. [2026-12-06-przebieg-importu-22-mln.md](2026-12-06-przebieg-importu-22-mln.md)).

Co wiemy o tym wariancie: przebieg 1 mln spraw (2026-11-28) trwał 44 min 50 s, bez nieudanych partii, z 10 odrzuconymi sprawami. **Pełny import 21 992 599 spraw (28–29.11.2026)** miał czas pracy 10,05 h, średnio 608 spraw/s, do 950/s przy trzech ładowarkach po trzy wątki. Statystyki nie uwzględniają przestojów wywołanych blokadą w bazie (cztery zatory, sekcja „Zatory w bazie” niżej): to wada serwera, a nie cecha importu, więc czas zegarowy tego przebiegu nie opisuje importu. Wynik: 0 nieudanych partii i 684 sprawy odrzucone (wszystkie `CrsInitCase`: serwer dopuszcza jedną aktywną sprawę na proces BPM, a w danych źródłowych kilka aktywnych spraw ma ten sam `bpmProcessId`). Bilans był zgodny co do sztuki: konwerter wytworzył 21 993 283 sprawy, załadowano 21 992 599, odrzucono 684. Budowa indeksu z bazy dla tego zbioru: sekcja „Budowa indeksu dla 22 mln spraw” niżej. Import używa układu `refs` (sprawy podrzędne jako osobne sprawy, ładowane warstwami przed rodzicami: `L0`, `L1`, `L2`, na końcu korzenie `R`), zakłada magazyny i grupy przez API, zachowuje daty z nagłówka (`--keep-dates`) i pomija bufor ostatnich zmian (`--skip-last-modification`). Opis modelu zaufania i parametrów zapisu:
[bezpieczenstwo-zaufanie-do-kontekstu-i-rol.md](bezpieczenstwo-zaufanie-do-kontekstu-i-rol.md).

## Wymagania

- Serwer **3.0.4.47 lub nowszy** (polecenia wstrzymania w `mercury`) i `mercury-cmd` **3.1.4.23 lub nowszy** (`index-hold`, `index-release`). Dla wariantu zautomatyzowanego:
  serwer **3.0.4.53 lub nowszy** (próg LOB, daty z nagłówka, pominięcie bufora zmian) i `mercury-cmd` **3.1.4.28 lub nowszy**.
- Java 17 w obrazach i na stanowisku (od zadania 191 serwer, `mercury-cmd` i obrazy działają na Javie 17).
- Konto z rolą `mrc-sysadmin` (polecenia `index-hold` i `index-release` wymagają zakresu tokenu OAuth `mrc-sysadmin`).
- Dostęp do klastra (`kubectl`), do wolumenów indeksu węzłów i do bazy (`psql`).
- Wolne miejsce na lokalnym dysku poda, w którym budujesz indeks: indeks dla 318 865 spraw ma 91 MB (dla 22 mln spraw to przypuszczenie rzędu kilku GB, **nie sprawdzone**).

## Tokeny klientów usług (serwer 3.0.4.58 i nowszy, zadanie 260)

Od zadania 260 usługi zdalne (`/remoting`) i SOAP wymagają **klienta z własnym tokenem** albo tokenu klastra; wartości domyślne (`cxf`/`secret`) nie istnieją. Dla importu oznacza to:

- **Ładowarka `lu2hgdb-load`** woła serwer jako klienta usług `lu2hgdb-load` z kontem `lu2hgdb` i rolami `mrc-user`, `mrc-admin` (opcje ładowarki `--user` i `--roles`; potok ustawia je z `LOAD_CLIENT_ACCOUNT` i `LOAD_CLIENT_ROLES`). W `secret.env` runnera i w `run.env` na masterze muszą być `LOAD_CLIENT_NAME` (`lu2hgdb-load`) i `LOAD_CLIENT_TOKEN`. Bez roli `mrc-admin` serwer nie honoruje `--keep-dates`, a kontekst spoza konta klienta jest odrzucany (`The context was rejected`).
- **Skąd wziąć token.** Klienci startowi `admin` i `lu2hgdb-load` powstają przy **pierwszym starcie na bazie, w której ich jeszcze nie ma**, a ich tokeny są zapisywane **jeden raz** w pliku węzła `MASTER`. W bazie jest tylko skrót SHA-256, a w logu tokenów nie ma, więc odczytaj je zaraz po starcie i zapisz:

  ```bash
  kubectl -n mercury-cluster exec deploy/mercury-node1 -c mercury-node1 -- cat /opt/mercury-3.0/config/ws-clients-bootstrap.txt
  kubectl -n mercury-cluster exec deploy/mercury-node1 -c mercury-node1 -- rm /opt/mercury-3.0/config/ws-clients-bootstrap.txt
  ```

  Plik leży w systemie plików kontenera i **znika przy odtworzeniu poda** (np. po zmianie obrazu lub zmiennej środowiskowej węzła). Utracony token zastępujesz nowym na stronie „Klienci usług” aplikacji uwierzytelniania (`/mercury-gui-auth/ui/ws-clients`, rola `mrc-sysadmin`, przycisk „Nowy token”) albo przez `POST /admin/ws-clients/<nazwa>/token`.
- **Istniejąca baza** (zainstalowana przed 3.0.4.58) nie ma konta `lu2hgdb` w realmie ani wiersza SystemUser: uruchom raz idempotentny skrypt `mercury-docker/postgresql/upgrade/260-ws-clients-realm-postgresql.sh` (tabelę klientów tworzy serwer sam).
- **Token klastra** (`SECURITY_TOKEN` w ConfigMapie `mercury-hgdb`) nie może być przykładem z README (`3e67…`, był publicznie znany). Jego zmiana wymaga restartu **wszystkich** węzłów (z różnymi tokenami SLAVE-y nie łączą się z MASTER-em do chwili wymiany ostatniego). Na klastrze testowym wymieniono go przy wdrożeniu 3.0.4.58.
- Narzędzie `lu2hgdb-full.sh` w wersjach z zadania 260 odmawia startu bez `LOAD_CLIENT_TOKEN` (`preflight` to sprawdza).

## Zatory w bazie podczas importu i ich zdejmowanie (obserwacja 230, zadanie 263; [archiwum](obserwacje_poprawione_stan_na_2026-12-06.md))

W pełnym imporcie wystąpiły **cztery zatory**, które zatrzymały ładowanie na 14 h 04 min, 53, 14 i 12 min (razem 15,4 h). Ten czas nie jest wliczony do żadnych statystyk importu. Zator nie zgłasza błędu: ładowarki czekają, a baza nie wykrywa zakleszczenia, bo część czekania jest w JVM.

**Objaw.** W `pipeline.log` nie pojawiają się nowe grupy dłużej niż 10 minut, a licznik załadowanych spraw (`pipeline.sh progress`) stoi. `lu2hgdb-full.sh status` (z `eta.py`) ostrzega, że ostatnia grupa zakończyła się dawno temu.

**Diagnoza** (na bazie `mercury-db`): kilka sesji `active` z `wait_event_type = Lock` (`update IGO_DA_TYPES ...`) i jedna sesja `idle in transaction` od wielu minut, która je blokuje i sama na nic w bazie nie czeka:

```sql
-- stan sesji
select state, wait_event_type, count(*) from pg_stat_activity where datname = 'mercury-db' group by 1, 2 order by 3 desc;
-- korzeń łańcucha blokad: idle in transaction dłużej niż 5 min, blokuje inne sesje i sam nie jest blokowany
select b.pid, now() - b.xact_start as w_transakcji, left(replace(b.query, E'\n', ' '), 80) as ostatnie_zapytanie
from pg_stat_activity b
where b.datname = 'mercury-db' and b.state = 'idle in transaction' and now() - b.xact_start > interval '5 minutes'
  and exists (select 1 from pg_stat_activity w where w.datname = 'mercury-db' and b.pid = any(pg_blocking_pids(w.pid)))
  and cardinality(pg_blocking_pids(b.pid)) = 0;
```

**Zdjęcie.** Przerwij korzeń łańcucha: `select pg_terminate_backend(<pid>);`. Po kilkunastu sekundach liczba sesji czekających na blokadę spada do zera, a licznik spraw rusza. Powtórz, jeśli powstanie kolejny korzeń (u nas zdarzało się to kilka razy w ciągu godzin). Przerwanie nie kosztowało spraw: bilans końcowy był zgodny co do sztuki, a wszystkie grupy zakończyły się z `failed batches 0`.

**Przyczyna** (kod serwera do 3.0.4.57). Transakcja zapisu sprawy robi flush kolekcji typu (`update IGO_DA_TYPESUBS` albo `IGO_DA_TYPEPARAMETERS`) i trzyma blokady wierszy `IGO_DA_TYPES`, po czym czeka na monitor JVM w `TypeCaseLogic.update` (`synchronized`), który trzyma inna transakcja czekająca na te same wiersze. PostgreSQL nie widzi monitora JVM, więc nie ma wyjątku o zakleszczeniu. Mechanizm potwierdza zrzut wątków węzła 2 (`jcmd Thread.print`, zadanie 263): wątek `MercuryPool-3-Th-74` stał w stanie `BLOCKED` na monitorze w `TypeCaseLogic.update` (linia 449), a wątek trzymający ten monitor był w tej samej metodzie (linia 450) i zapisywał do bazy, czekając na blokadę wiersza. Pełnego cyklu nie odtworzono na prawdziwej bazie pod obciążeniem.

**Obejście w serwerze 3.0.4.58.** `TypeCaseLogic.update` używa `ReentrantLock.tryLock` z limitem `mercury.typeCase.update.lockTimeoutSeconds` (domyślnie 30 s): zamiast wisieć w nieskończoność, transakcja kończy się błędem i zwalnia blokady. To obejście, a nie naprawa (właściwa jest w zadaniu 263: spójna kolejność blokad i brak monitora JVM na czas dostępu do bazy; zator dotknął także `IGO_DA_TYPEPARAMETERS`, więc audyt obejmuje inne miejsca z `synchronized` wokół operacji na bazie). Czy zatory znikają na 3.0.4.58 przy pełnym imporcie, **nie sprawdzono** (obraz 3.0.4.58 wdrożono po imporcie).

**Zalecenia na kolejny import:** miej monitoring przerwy w postępie (próg 10 min), przygotuj zapytania diagnostyczne powyżej, a po wdrożeniu 3.0.4.58 obserwuj, czy w logu serwera pojawiają się błędy limitu blokady `TypeCaseLogic.update` zamiast zatorów. Przed importem warto mieć gotowy zrzut wątków (`jcmd <pid> Thread.print` w podzie węzła, `/opt/mercury-3.0/java/bin/jcmd`), uruchamiany od razu po wykryciu zatoru, przed jego zdjęciem.

## Budowa indeksu dla 22 mln spraw

Budowa indeksu z bazy dla pełnego zbioru (21 992 600 wierszy w `igo_da_cases`) przez `lu2hgdb-full.sh run` z `DO_INDEX=1`: `generate-lucene Case` w podzie runnera na jego lokalnym dysku (`/work/gen`), 12 wątków, `-Xmx3g`, serwer 3.0.4.58 (Lucene 9.12.3), baza PostgreSQL w tym samym klastrze, węzły bezczynne z wstrzymanym indeksowaniem.

| Co | Wynik |
| :--- | :--- |
| Czas budowy | **4 802 s (1 h 20 min)**, 29.11.2026 17:49–19:09 UTC |
| Tempo | ok. **4 580 dokumentów/s** (21 992 600 / 4 802 s), szybciej niż 2 700/s z pomiaru na 328 tys. spraw |
| Liczba dokumentów | 21 992 600 (równa liczbie wierszy w `igo_da_cases`), 0 usuniętych |
| Rozmiar indeksu | **5 384 MB (ok. 5,3 GB)**, 25 segmentów (dla porównania indeks źródłowy INEA w Lucene 7 miał 6 953 MB, ale zawierał pola tylko zindeksowane) |
| Kontrola `CheckIndex` | 25 s, „No problems were detected with this index” |
| Wzrost katalogu w czasie | ok. 60–80 MB/min, bez przerw |
| Pamięć | `-Xmx3g` wystarczyło (`BUILD_XMX=6g` w `run.env` nie zadziałało, bo `config.env` poda powstał w `setup` wcześniej niż zmiana; budowa i tak przeszła na 3 GB) |

Tempo na tym zbiorze było więc dwa razy większe niż szacunek z małego zbioru. Przypuszczalnie przyczyną są dane (krótkie dokumenty, tylko pola `stored`) i 12 wątków przy lokalnym dysku; nie sprawdzano, co jest wąskim gardłem.

Po zbudowaniu skrypt obciął bufory, zatrzymał węzły, podmienił katalog `Case` na wolumenach NFS (stary indeks jako `Case.old-full`) i uruchomił węzły ponownie.

| Co | Wynik |
| :--- | :--- |
| Kopia indeksu na trzy wolumeny NFS (3 x 5 384 MB, 167 plików) | **70 s** (19:09:57–19:11:07 UTC), przez `kubectl exec ... tar` w podzie runnera |
| Start węzłów po podmianie | po restarcie maszyn wirtualnych węzły wstały w kilka minut; przed nim pody czekały w `Init` na dostępność bazy (problem sieci między podami, nie indeksu) |
| Weryfikacja (`pipeline.sh verify`, zapytanie zakresowe `CaseSearchExtRest/searchByQuery`, `mainCollExecCount`) | node1 **21 992 600**, node2 **21 992 600**, node3 **21 992 600**, czyli tyle, ile wierszy w `igo_da_cases` |
| Blokada zapisu | każdy serwer trzyma `write.lock` w swoim katalogu `Case`, więc indeks jest otwarty przez serwer (`CheckIndex` na działającym węźle kończy się `Lock held by another program`) |


## Procedura

Poniższe komendy pochodzą z klastra testowego: `kubectl` działa na masterze (`ssh <użytkownik>@k8s-master`), wolumeny indeksu leżą na NFS w `/srv/nfs/kubedata/three-node/mercury-lucene-N`. Na innym klastrze zmień nazwy przestrzeni nazw, wdrożeń i ścieżki.

### Krok 0: stan wyjściowy

- Węzły działają (`1/1 Running`), baza jest dostępna.
- Sprawdź bufory: powinny być puste albo możliwie krótkie (`igo_luc_save_buffer`, `igo_luc_save_buffer_bulk`).
- Jeśli baza ma już sprawy, a indeks jest do nich dopasowany, zapamiętaj liczbę spraw (`select count(*) from igo_da_cases`).

### Krok 1: wstrzymanie indeksowania na każdym węźle przyjmującym zapisy

Wykonaj `index-hold` **na każdym węźle**, na który trafią zapisy importu (w naszym teście na wszystkich trzech). Polecenie uruchamiasz z poda któregokolwiek węzła albo ze stanowiska z `mercury-cmd`:

```bash
cd /opt/mercury-3.0/bin
./mercury-cmd.sh --lang en index-hold --node node1 --url http://mercury-node1:8080/mercury-ws-app --user <sysadmin> --passwd <hasło>
./mercury-cmd.sh --lang en index-hold --node node2 --url http://mercury-node2:8080/mercury-ws-app --user <sysadmin> --passwd <hasło>
./mercury-cmd.sh --lang en index-hold --node node3 --url http://mercury-node3:8080/mercury-ws-app --user <sysadmin> --passwd <hasło>
```

Wynik: `The indexing of cases is held on the node.` Co robi serwer:

- wyłącza integrację z Lucene na węźle (jak parametr `mercury.lucene.integration`): zapisy nie rejestrują zmian w buforze i nie budzą sekretarza,
- przerywa bieżącą pracę sekretarza i czeka, aż ją skończy (zmierzone: ok. 1 s, gdy sekretarz właśnie przetwarzał paczkę),
- wpisy, które były już w buforze, zostają i czekają.

Ważne:

- Wstrzymanie jest **lokalne dla węzła i tylko w pamięci**. **Restart węzła je zdejmuje.** Jeśli węzeł wstał ponownie w trakcie importu, wykonaj `index-hold` jeszcze raz.
- Gdy trwa kopia albo odtwarzanie indeksu, `index-hold` zwraca błąd.
- Stan pokazuje pole `indexingHeld` w odpowiedzi `getBackupState` (REST `LuceneIndexBackupExtRest`).

### Krok 2: import danych

Załaduj dane do bazy przez węzły. W teście użyliśmy narzędzia `lu2hgdb` (konwerter indeksu Lucene INEA do XML i ładowarka `lu2hgdb-load`), opisanego w osobnej instrukcji: [lu2hgdb-instrukcja.md](lu2hgdb-instrukcja.md). Ładowarki można uruchamiać równolegle, każdą na inny węzeł i inny, rozłączny podzbiór danych.

Po imporcie sprawdź bazę:

```bash
kubectl -n mercury-cluster exec deploy/postgres-db -- psql -U postgres -d mercury-db -At -c "select count(*) from igo_da_cases"
kubectl -n mercury-cluster exec deploy/postgres-db -- psql -U postgres -d mercury-db -At -c "select count(*) from igo_luc_save_buffer"
```

Przy wstrzymanym indeksowaniu bufor nie rośnie (sprawdzone: stała wartość przez cały import).

### Krok 3: budowa indeksu z bazy na lokalnym dysku poda

Budowę wykonuje `mercury-cmd generate-lucene Case` w podzie jednego węzła (u nas node1). **Indeks zapisuj na lokalnym dysku poda (`/tmp/gen`), nie na wolumenie NFS.** Powód: na NFS budowa miała ok. 160–176 spraw/s niezależnie od liczby wątków (wątki czekają na jeden zamek `IndexWriter` przy synchronizacji małych segmentów), a na dysku lokalnym ok. 2 700 spraw/s.

Przygotowanie (te pliki znikają, gdy pod zostanie odtworzony, więc po każdym odtworzeniu poda zrób je od nowa):

```bash
cd /opt/mercury-3.0/bin
# kopia skryptu z większą pamięcią (oryginał ma na sztywno -Xmx512m)
sed 's/-Xmx512m -Xms512m/-Xmx1536m -Xms512m/' mercury-cmd.sh > mercury-cmd-gl.sh; chmod +x mercury-cmd-gl.sh
# alternatywna konfiguracja Lucene z lokalnym katalogiem
sed -e 's#^lucene.base.indexDir=.*#lucene.base.indexDir=/tmp/gen#' \
    -e 's#^lucene.base.indexDir2=.*#lucene.base.indexDir2=/tmp/gen2#' \
    -e 's#^lucene.backup.base.indexDir=.*#lucene.backup.base.indexDir=/tmp/genbackup#' \
    -e 's#^lucene.backup.index.desc.file.dir=.*#lucene.backup.index.desc.file.dir=/tmp/genbackup/backupDesc#' \
    ../config/lucene.properties > /tmp/lucene-gen.properties
rm -rf /tmp/gen /tmp/gen2; mkdir -p /tmp/gen
```

Start (w tle, bo narzędzie po zakończeniu czeka na Ctrl+C):

```bash
nohup ./mercury-cmd-gl.sh --lang en generate-lucene Case --threads 16 \
  -Dmercury.lucene.config.file=/tmp/lucene-gen.properties > /tmp/gen.out 2>&1 < /dev/null &
```

Postęp: `du -sm /tmp/gen` rośnie (dla 328 039 spraw do 91 MB); koniec: w `/tmp/gen.out` jest `Operation finished without errors.` i `Indeks Lucene o nazwie Case został poprawnie zamknięty.`, rozmiar przestaje rosnąć. Gdy indeks jest gotowy, zatrzymaj proces narzędzia (`kill -9` po numerze procesu `java ... MercuryCmd`), bo sam się nie kończy.

Kontrola indeksu (`CheckIndex` z jara Lucene w pakiecie):

```bash
/opt/mercury-3.0/java/bin/java -cp /opt/mercury-3.0/lib/lucene-core-9.12.3.jar \
  org.apache.lucene.index.CheckIndex /tmp/gen/Case
```

Oczekiwane: `No problems were detected with this index.` i liczba dokumentów równa liczbie spraw w `igo_da_cases` (u nas 328 039 = 328 039, bez usuniętych).

Uwaga na skalę (**nie sprawdzone dla 22 mln**): `-Xmx1536m` wystarczyło dla ok. 330 tys. spraw; dla pełnego zbioru zmierz zużycie pamięci i miejsca na dysku poda (`df -h /tmp`) na próbie, np. 1 mln spraw.

### Krok 4: obcięcie bufora i archiwum

Indeks zbudowany z bazy zawiera już wszystko, więc wpisy bufora (`igo_luc_save_buffer`, `igo_luc_save_buffer_bulk`) i archiwum (`igo_luc_arch_save_buffer`) z okresu importu nie są do niczego potrzebne. Obetnij je **przed** wznowieniem indeksowania, żeby sekretarz nie przetwarzał ich po `index-release`:

```sql
truncate table igo_luc_save_buffer, igo_luc_save_buffer_bulk, igo_luc_arch_save_buffer;
```

Konsekwencja: archiwum jest podstawą odtwarzania z kopii (numer SCN kopii), więc po obcięciu nie ma kopii indeksu sprzed tej chwili. Robisz to świadomie tylko wtedy, gdy indeks jest budowany od nowa i kopii wcześniejszego stanu nie potrzebujesz (tak ustaliliśmy dla klastra testowego).

### Krok 5: kopia indeksu na wszystkie węzły

Wariant sprawdzony (ręczna podmiana katalogu `Case` na wolumenach):

```bash
NS=mercury-cluster
# 1. tar z poda, w którym zbudowano indeks (na masterze)
kubectl -n $NS exec deploy/mercury-node1 -c mercury-node1 -- tar cf - -C /tmp/gen Case < /dev/null > /tmp/case-new.tar
# 2. zatrzymanie węzłów (bez tego JVM trzyma otwarty stary indeks)
for n in 1 2 3; do kubectl -n $NS scale deploy/mercury-node$n --replicas=0; done
# poczekaj, aż znikną pody mercury-node*
# 3. podmiana katalogu na wolumenach NFS (stary zostaje jako Case.old257)
for n in 1 2 3; do
  D=/srv/nfs/kubedata/three-node/mercury-lucene-$n/index
  rm -rf $D/Case.old257; mv $D/Case $D/Case.old257 && tar xf /tmp/case-new.tar -C $D
done
# 4. start węzłów
for n in 1 2 3; do kubectl -n $NS scale deploy/mercury-node$n --replicas=1; done
```

Uwagi:

- Pod z zbudowanym indeksem (u nas node1) musi działać do chwili utworzenia pliku tar. Potem skalujesz wszystkie węzły do zera, bo indeks jest już na masterze.
- Katalogi na NFS należą do użytkownika `scichy`; kopiowanie wykonujemy jako ten użytkownik.
- Restart węzłów **zdejmuje wstrzymanie indeksowania**, więc osobne `index-release` nie jest potrzebne. Gdyby węzły nie były restartowane, wykonaj `index-release` na każdym.
- Kolejność startu: node1 najpierw (od niego zależą pozostałe); u nas wszystkie trzy były `1/1` po ok. 1,5 minuty.
- **Niesprawdzony wariant:** skrypt `bin/copy-lucene-index.sh` w `mercury-docker` (przez `index-backup` i `index-restore` ze wspólnego wolumenu `mercury-lucene-backup`). Wymaga wdrożenia wspólnego wolumenu (`helm upgrade`) i nie był uruchomiony na klastrze.

### Krok 6: weryfikacja

Sprawdź na **każdym** węźle liczbę trafień zapytania obejmującego wszystkie sprawy, np. `mrc_createDate:[0 TO 9999999999999]`, przez REST `CaseSearchExtRest/searchByQuery` (pole `queryStats.mainCollExecCount`). Powinna równać się liczbie spraw w `igo_da_cases`.

Pułapki:

- **Pamięć podręczna zapytań.** Po podmianie indeksu pierwsze zapytanie na jednym z węzłów zwróciło starą liczbę (319 265), bo identyczne zapytanie wykonano przed podmianą. Kolejne wywołania tego samego zapytania zwracają zerowe statystyki. Zmieniaj treść zapytania (np. górną granicę zakresu), gdy porównujesz liczby po zmianie indeksu (obserwacja 223 w `docs/obserwacje.md`).
- Zapytanie `*:*` jest odrzucane (`Pole '*' nie jest polem wyszukiwania`).
- Strona wyniku musi spełniać ograniczenia: rozmiar 10 i numer 1 działają, rozmiar 1 i numer 0 kończą się `PaginigParamsException`.
- Do zapytań REST potrzebny jest token OAuth z zakresem `mrc-sysadmin` (grant `password`, `client_id` i `client_secret` z `commandLine.properties`, klucze `mercury.cmd.rest.clientId` i `mercury.cmd.rest.clientSecret`).

### Krok 7: sprzątanie

- Usuń `Case.old257` z wolumenów, gdy nowy indeks jest zweryfikowany.
- Usuń `/tmp/case-new.tar` na masterze i `/tmp/gen` w podzie (znika z podem).
- Jeśli podczas eksperymentu zmieniałeś ustawienia bazy (hostPath, `synchronous_commit`), przywróć je przed `helm upgrade`; w trakcie eksperymentów **nie rób `helm upgrade`**, tylko `kubectl set image` na `mercury-nodeX`.

## Zmierzone wartości (klaster testowy, orientacyjne)

| Co | Wynik |
| :--- | :--- |
| Zapis do bazy, PostgreSQL na NFS, 1 / 2 / 3 węzły | ok. 200 / 270 / 294 spraw/s |
| Zapis, PostgreSQL na dysku lokalnym, 2 węzły | 337 spraw/s (`synchronous_commit=on`), 358 (`off`) |
| Zapis, 3 węzły, dysk lokalny, `synchronous_commit=off` | 384 spraw/s (362 przy wstrzymanym indeksowaniu) |
| Budowa indeksu na NFS | ok. 160–176 spraw/s (4 lub 16 wątków) |
| Budowa indeksu na lokalnym dysku poda | ok. 2 700 spraw/s (328 039 spraw w ok. 3 min); dla 22 mln spraw ok. 4 580 spraw/s (1 h 20 min) |
| Rozmiar indeksu | 79 MB dla 318 865 spraw, 91 MB dla 328 039, 5 384 MB dla 21 992 600 (Lucene 9.12.3) |
| Pełny import 21 992 599 spraw, 3 ładowarki po 3 wątki (28–29.11) | 608 spraw/s w czasie pracy (10,05 h), do 950/s; wg warstw: `L0` 441/s, `L1` 196/s, `L2` 148/s, `R` 801/s (bez przestojów blokady) |
| Koszt załadowania sprawy | ok. 9 ms pracy wątku plus ok. 8 ms na każdą podsprawę; rozmiar samej sprawy prawie bez znaczenia |
| `index-hold` w czasie pracy sekretarza | ok. 1 s |

Zapis ogranicza latencja (CPU PostgreSQL i węzłów było w większości wolne), więc więcej węzłów prawie nie przyspiesza. Pomiary są pojedynczymi przebiegami bez izolacji zasobów hosta.

## Pułapki środowiska (Windows, Cygwin, Kubernetes)

- Lokalny `kubectl` może wskazywać inny klaster. Na klaster testowy wchodzimy przez `ssh <użytkownik>@k8s-master` i tam uruchamiamy `kubectl`.
- `kubectl exec` w skryptach `bash -s` wymaga `< /dev/null` (inaczej połyka dalszą część skryptu).
- Skrypty tworzone w Windows mają końce linii CRLF, które psują `bash`: usuń `\r` (`sed -i 's/\r$//' skrypt.sh`).
- Pody po zmianie obrazu są tworzone od nowa i mogą trafić na innego workera; pliki w `/tmp` poda znikają.
- Restart kontenera odrzuca zmiany w jego systemie plików (nie łataj jarów w działającym podzie).
- **`verify` pokazuje `brak` na każdym węźle, a skrypt i tak pisze `GOTOWE`.** To nie jest potwierdzenie indeksu. Przyczyna u nas: plik `commandLine.properties` w podzie runnera nie miał ustawionych `mercury.cmd.rest.clientId` i `mercury.cmd.rest.clientSecret` (konfigurację serwera kopiuje `setup` z `mercury-node1`, a w momencie kopiowania węzeł nie miał tych właściwości; serwer ustawia je przy starcie z `REST_CLIENT_ID` i `REST_CLIENT_SECRET`), więc logowanie OAuth admina dawało `internal_error:Wrong credentials!`. Naprawa: ponownie `lu2hgdb-full.sh setup` (kopiuje aktualną konfigurację z węzła; pod jest tylko konfigurowany, nie odtwarzany) i `pipeline.sh verify`. Wynik `brak` zawsze sprawdzaj ręcznie: `grep rest.client /opt/mercury-3.0/config/commandLine.properties` w podzie.

## Czego nie sprawdziliśmy

- Pełna skala zapisu i budowy indeksu została sprawdzona dla 22 mln spraw (sekcje wyżej).
- Zachowania pełnego importu na serwerze 3.0.4.58 (zatory z `tryLock`): import wykonano na starszym serwerze.
- Wpływu liczby wątków ładowarek i węzłów na tempo powyżej 950 spraw/s oraz obciążenia bazy przy większej liczbie wątków.
- Skryptu `copy-lucene-index.sh` na klastrze.
- Wpływu wstrzymania indeksowania na import prowadzony innymi narzędziami niż `lu2hgdb-load`.
- Sprawdzenia poprawności zawartości indeksu poza liczbą dokumentów (np. wyników zapytań po polach).
