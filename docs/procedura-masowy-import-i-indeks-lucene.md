# Procedura: masowy import spraw i budowa indeksu Lucene z bazy

Opis dotyczy klastra Mercury DB (kilka węzłów, wspólna baza PostgreSQL, indeks Lucene na wolumenie każdego węzła). Powstał przy zadaniu **257** (test porównawczy dla indeksu Lucene 9) na klastrze testowym `mercury-cluster` w Kubernetes i opisuje to, co **sprawdziliśmy w praktyce**. Fragmenty niesprawdzone są oznaczone.

Powiązane dokumenty:

- [Instrukcja krok po kroku: ładowanie danych z indeksu Lucene do bazy narzędziem `lu2hgdb`](lu2hgdb-instrukcja.md) (krok 2 poniżej),
- artykuł docusaurus „Backup and restore of the Lucene index” (sekcja „Holding the indexing during a mass import”),
- `tasks/hgdb/257-*/TASK.md` (przebieg, pomiary), `tasks/hgdb/podsumowanie-2026-11-26.md`.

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

Co wiemy o tym wariancie: przebieg 1 mln spraw (2026-11-28) trwał 44 min 50 s, bez nieudanych partii, z 10 odrzuconymi sprawami; pełny import i budowa indeksu z 22 mln
spraw **nie były jeszcze wykonane**. Import używa układu `refs` (sprawy podrzędne jako osobne sprawy, ładowane warstwami przed rodzicami), zakłada magazyny i grupy przez API,
zachowuje daty z nagłówka (`--keep-dates`) i pomija bufor ostatnich zmian (`--skip-last-modification`). Opis modelu zaufania i parametrów zapisu:
[bezpieczenstwo-zaufanie-do-kontekstu-i-rol.md](bezpieczenstwo-zaufanie-do-kontekstu-i-rol.md).

## Wymagania

- Serwer **3.0.4.47 lub nowszy** (polecenia wstrzymania w `mercury`) i `mercury-cmd` **3.1.4.23 lub nowszy** (`index-hold`, `index-release`). Dla wariantu zautomatyzowanego:
  serwer **3.0.4.53 lub nowszy** (próg LOB, daty z nagłówka, pominięcie bufora zmian) i `mercury-cmd` **3.1.4.28 lub nowszy**.
- Java 17 w obrazach i na stanowisku (od zadania 191 serwer, `mercury-cmd` i obrazy działają na Javie 17).
- Konto z rolą `mrc-sysadmin` (polecenia `index-hold` i `index-release` wymagają zakresu tokenu OAuth `mrc-sysadmin`).
- Dostęp do klastra (`kubectl`), do wolumenów indeksu węzłów i do bazy (`psql`).
- Wolne miejsce na lokalnym dysku poda, w którym budujesz indeks: indeks dla 318 865 spraw ma 91 MB (dla 22 mln spraw to przypuszczenie rzędu kilku GB, **nie sprawdzone**).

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
| Budowa indeksu na lokalnym dysku poda | ok. 2 700 spraw/s (328 039 spraw w ok. 3 min) |
| Rozmiar indeksu | 79 MB dla 318 865 spraw, 91 MB dla 328 039 (Lucene 9.12.3) |
| `index-hold` w czasie pracy sekretarza | ok. 1 s |

Zapis ogranicza latencja (CPU PostgreSQL i węzłów było w większości wolne), więc więcej węzłów prawie nie przyspiesza. Pomiary są pojedynczymi przebiegami bez izolacji zasobów hosta.

## Pułapki środowiska (Windows, Cygwin, Kubernetes)

- Lokalny `kubectl` może wskazywać inny klaster. Na klaster testowy wchodzimy przez `ssh <użytkownik>@k8s-master` i tam uruchamiamy `kubectl`.
- `kubectl exec` w skryptach `bash -s` wymaga `< /dev/null` (inaczej połyka dalszą część skryptu).
- Skrypty tworzone w Windows mają końce linii CRLF, które psują `bash`: usuń `\r` (`sed -i 's/\r$//' skrypt.sh`).
- Pody po zmianie obrazu są tworzone od nowa i mogą trafić na innego workera; pliki w `/tmp` poda znikają.
- Restart kontenera odrzuca zmiany w jego systemie plików (nie łataj jarów w działającym podzie).

## Czego nie sprawdziliśmy

- Pełnej skali (ok. 22 mln spraw): czas zapisu (szacunek ok. 16 h przy 360–380 spraw/s) i czas budowy indeksu (szacunek 2–3 h przy 2 700 spraw/s) to **przypuszczenia z pomiarów na małym zbiorze**.
- Skryptu `copy-lucene-index.sh` na klastrze.
- Wpływu wstrzymania indeksowania na import prowadzony innymi narzędziami niż `lu2hgdb-load`.
- Sprawdzenia poprawności zawartości indeksu poza liczbą dokumentów (np. wyników zapytań po polach).
