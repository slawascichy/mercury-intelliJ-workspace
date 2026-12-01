---
description: Archiwizacja obserwacji: wykonane (✅) i odrzucone (❌) wiersze z docs/obserwacje.md do nowego pliku obserwacje_poprawione_stan_na_<data>.md
---

Wykonaj archiwizację obserwacji w `docs/obserwacje.md` według zasad z `CLAUDE.md` („Dokumentacja – konwencje”).

1. Uruchom tryb próbny: `python -I tools/archiwizuj_obserwacje.py` (opcjonalnie `--date RRRR-MM-DD`; domyślnie dzisiaj).
   Skrypt pokazuje liczbę wierszy do archiwum i listę „do oceny” (wiersze ✅, których ostatnia kolumna zawiera słowa o
   niedokończonej części: częściowo, pozostałe, reszta, otwarte, do rozważenia, ewentualnie).
2. Oceń każdy wiersz z listy „do oceny”, czytając jego ostatnią kolumnę. Rozwiązanie **częściowe zostaje** w `obserwacje.md`
   (wiersz ma otwartą część: wariant „zostaje otwarty”, „do rozważenia”, nierozwiązana przyczyna). Opis domknięty zostaje w
   archiwum, nawet jeśli zawiera słowo „pozostałe” w innym sensie. Wiersze, w których znacznik ✅/❌ stoi poza początkiem
   ostatniej kolumny, skrypt zgłasza osobno: popraw je ręcznie, zanim je zarchiwizujesz.
3. Uruchom ponownie z `--keep <numery częściowych>` i `--apply`. Skrypt tworzy `docs/obserwacje_poprawione_stan_na_<data>.md`,
   usuwa przeniesione wiersze (i sekcje bez wierszy) z `obserwacje.md`, dopisuje na górze odnośniki do wszystkich archiwów
   i sprawdza, że każdy numer występuje dokładnie raz w `obserwacje.md` i w archiwach. Numery i treść wierszy się nie zmieniają.
4. Dodaj link do nowego archiwum w `README.md` (sekcja „Dokumentacja”, obok obserwacji) i popraw odwołania do przeniesionych
   numerów w bieżących dokumentach `docs/` (pliki `tasks/` są historyczne, ich nie poprawiaj).
5. Nie commituj. Podsumuj: ile wierszy przeniesiono, ile zostało i które zostały jako częściowe.

Jeśli archiwum z daną datą już istnieje, skrypt odmawia nadpisania: podaj inną datę.
