# Podsumowanie 2026-12-02

Dzień upłynął na zadaniu **263** („Blokada `TypeCaseLogic.update`”): ocena pełnego importu 22 mln po poprawkach (noc z 1 na 2.12), kolejne poprawki w `mercury` i `mercury-cmd`, eksperymenty na próbce 1 mln spraw i start pełnego importu na ustawieniach z tych eksperymentów. Commity robi autor. Raport z importu: `docs/2026-12-01-przebieg-importu-22-mln.md` (stary raport: `docs/2026-11-28-przebieg-importu-22-mln.md`).

## Zrobione

- **Ocena importu 22 mln na 3.0.4.63** (start 1.12 18:35 UTC, koniec ładowania 2.12 05:26):
  - 21 992 599 spraw, 684 odrzucone (`CrsInitCase`, reguła `bpmProcessId`, te same co poprzednio), czas ładowania 10,45 h zegarowych. **Zatory: 0** (poprzednio 4, łącznie 15,4 h). Błędów `igo_da_case2subs_pkey`: 0.
  - **Wersje typów: 756 wobec 1994** (−62%) w 92 typach. Wyjątek: `FSMServiceOrderExtendedDetails` ma 454 wersje (424 w warstwie `L2`), co tłumaczy też droższą warstwę `L2` (69 wobec 51 ms na sprawę).
  - Indeks z bazy: 61 min, 21 992 555 dokumentów. **45 spraw jest w bazie, a nie ma ich w indeksie** (lista: `analiza-importu-2026-12-01/indeks-brakujace-id.txt`; typy: `CrsService` 21, `FsmGpsPosition` 8, `FsmService` 6, `Offer` 3, `FsmAgreement`, `FsmNotification`, `FsmOrderForward` po 2, `FSMServiceOrderExtendedDetails` 1). Wspólnej cechy nie znaleziono.
  - `bench-lucene.sh calibrate`: nadal **41 z 41 `DIFFERENT_RESULTS`** (te same zapytania co przed poprawkami), więc poprawki tego wskaźnika nie zmieniły.
- **Przyczyna 454 wersji i poprawka (zasada 17, `mercury`):** to samo pole bywało przesłane raz jako pojedyncza wartość, raz jako lista, a definicja przełączała się między `SUBCASE` a `SELECT/SUBCASE`. Pojedyncza niepusta wartość dla pola, które jest już listą, jest teraz listą jednoelementową (`SingleValueListNormalizer`, dla wszystkich rodzajów wartości); lista poszerza pole pojedyncze, zawężenia nie ma. Dokumentacja: zasada 17 w `TASK.md`, sekcja w `docs/macierz-identyfikacji-typu-atrybutu.md`. Test w `DeclaredTypeScenario`.
- **Koszt odwołania do podsprawy (`mercury`):** profil JFR wskazał `Case.fullCopyTo` (57% czasu zapisu z odwołaniami, ładował leniwie m.in. historię, komentarze, uczestników). Kopia samego identyfikatora i typu: zapis z 8 odwołaniami 305 → 180 ms lokalnie (−41%). Pozostało: `SubTypeDAO.findByTypeAndFieldName` przy każdym odwołaniu (ok. 20% zapisu), nie ruszone.
- **`getOrCreate` dla słowników (`mercury`):** wyścigi o ten sam wpis (`igo_di_sources_pkey` dwa razy) rozwiązane w `MDictLogicSupport` (interfejs `MDictGetOrCreate`, wszystkie encje `entities.dict`): blokada lokalna, wstawienie w autonomicznej transakcji, odczyt zwycięzcy po przegranej. Użyte w `CaseDependencySaverCallable`, `ReportImportDataInitializerCallable`, `BpmDataTransformationHelperService`. Test współbieżny. Na klastrze grupy zakładają się bez błędu i bez wznowienia.
- **Wydania lokalne:** `mercury` 3.0.4.64 (zasada 17, kopia odwołań) i 3.0.4.65 (`getOrCreate`), obrazy w Nexusie; `mercury-cmd` 3.1.4.42–3.1.4.46; `mercury-docker` podbity do 3.0.4.65 (niezacommitowane).
- **`mercury-cmd`:**
  - Bezpiecznik `ensureSource` w ładowarce.
  - **Konwerter wielowątkowy** (`--convert-threads`, klasa `ParallelRefsConverter`, `CONVERT_THREADS` w `pipeline.sh` i `lu2hgdb-full.sh`): na fragmencie 515 026 spraw 290 s → 108 s, **zawartość identyczna** (te same pary warstwa-id, 0 różnic MD5). Stały koszt fragmentu to przegląd nagłówków 22 mln dokumentów (ok. 91 s), więc większe fragmenty (11 zamiast 44) zdejmują go prawie całkiem.
  - `restore_server_config` (odtwarza konfigurację serwera w podzie po jego restarcie, także w pętli `wait_node`).
- **Eksperymenty na próbce 1 mln (przedział haszu [0,01; 0,056)):**

  | Konfiguracja | Czas od grup do końca | Uwagi |
  |---|---|---|
  | 3.0.4.64, 3 wątki | ok. 31–32 min | 150 wersji typów, `FSMServiceOrderExtendedDetails` 7 wersji na 5 891 spraw |
  | 3.0.4.65, PostgreSQL dostrojony, 3 wątki | 30 min 53 s | koszt sprawy bez zmian względem poprzedniej (`L0` 9,5, `L1` 35,0, `L2` 70,6, `R` 11,8 ms) |
  | 3.0.4.65, 6 wątków | **23 min 2 s** | przepustowość grupy ×1,32 (`L0`), ×1,16 (`L1`), ×1,05 (`L2`), ×1,42 (`R`) |

  Parametry PostgreSQL (`synchronous_commit=off`, `shared_buffers` 2 GB, `max_wal_size` 16 GB i in.) nie zmieniły kosztu sprawy. Szacunek pełnego importu przy 6 wątkach i szybszej konwersji: ok. 6,5–7 h zamiast 10,45 h (wyliczenie, nie zmierzone na całości).
- **Analiza kosztu sprawy:** ok. 13 „odczytów” `igo_adm_users` na sprawę to dołączenia `EAGER` (`createdBy`, `lastModifiedBy`) i kontrole kluczy obcych, każde za ułamek milisekundy (ok. 1% czasu), a nie zapytania aplikacji; `getOrCreateUser` działa przez cache. Większym składnikiem są powtarzane odczyty słowników na każdą sprawę (typ, magazyn, magazyn–typ, `Source`, grupa; hipoteza do zmierzenia).
- **Awaria hosta (ok. 17:50 UTC):** uruchomienie kopii zapasowej zabiło Proxmox, host klastra się zrestartował. Pody wstały, dane bazy i katalog roboczy runnera były nienaruszone, próbka nie zdążyła niczego załadować. Skutki uboczne naprawione: kontener runnera wrócił do konfiguracji z obrazu (puste dane klienta REST), więc `rest_token` nie działał, a `wait_node` czytał dane klienta raz przed pętlą (do 15 min oczekiwania); `/tmp` na masterze został wyczyszczony.
- **Pamięć (Claude):** z `nexus-rejestr-obrazow.md` usunięte hasło (zostało „login `claude`, hasło podaje autor”).
- **Pełny import 22 mln** wystartowany wieczorem na 3.0.4.65: `THREADS=6`, `CONVERT_THREADS=8`, `CHUNKS=11`, `DO_INDEX=1`, narzędzia 3.1.4.46, `screen lu2hgdb-full`, zapis pamięci węzłów co 5 min do `~/lu2hgdb-run/mem-full.log`.

## Otwarte

- **Pamięć węzłów:** po próbce 1 mln wszystkie trzy stoją na 5,5–5,6 GB z limitu 6 GiB (86%); autor nie ma więcej pamięci. Ryzyko `OOMKilled` w pełnym imporcie nieznane.
- **45 spraw poza indeksem** i brak skonfigurowanego logowania narzędzia budującego indeks (błędy pominiętych dokumentów mogły zniknąć). Nie wiadomo, czy poprzedni indeks miał te same braki.
- **`DIFFERENT_RESULTS` 41/41:** przyczyna (semantyka lub limity planów) niezbadana.
- **Pola z kilkoma wersjami definicji w innych typach** (48 typów, 69 pól, np. `CrsClaim.bsCrsClientAddress`, `BskQuestionnaireQA.answerText`): inny mechanizm niż lista kontra pole pojedyncze, niezbadany.
- **Koszt odwołań:** `SubTypeDAO.findByTypeAndFieldName` przy każdym odwołaniu i powtarzane odczyty słowników na sprawę (cache na czas zapisu) niewdrożone.
- Wspólna podsprawa dostaje magazyn korzenia, który ją wyemitował pierwszy (przy wielu wątkach wybór nieokreślony; semantycznie dowolny, ale niepowtarzalny między przebiegami).
- Parametry PostgreSQL zostały w nowych wartościach (`synchronous_commit=off` itd.); wynik pomiaru: bez wpływu. Do decyzji, czy wracać do domyślnych.
- **Hasło konta `claude` w Nexusie** (`claude01`) pojawiło się w zapisie rozmowy. Zmienić, jeśli konto ma wartość poza testowym Nexusem.
- Niezacommitowane: `mercury-docker` (podbicie do 3.0.4.65), dokumentacja w tym repozytorium (`TASK.md`, raport importu i wykresy, `macierz-identyfikacji-typu-atrybutu.md`, `analiza-importu-2026-12-01/`, to podsumowanie i plan).
- Cache L2 Hibernate na węzłach nadal nie jest wyłączony (uwaga z `preflight`).

Źródło: rozmowa z 2026-12-02, `tasks/hgdb/263-Bloakada-TypeCaseLogic.update/TASK.md`, `docs/2026-12-01-przebieg-importu-22-mln.md`.
