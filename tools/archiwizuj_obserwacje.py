#!/usr/bin/env python3
"""Archiwizacja obserwacji: wykonane (✅) i odrzucone (❌) wiersze z docs/obserwacje.md trafiają do nowego pliku
docs/obserwacje_poprawione_stan_na_<data>.md, a w obserwacje.md zostają tylko te, które wymagają uwagi.

Zasady (zob. CLAUDE.md, „Dokumentacja – konwencje”):
  - wiersz jest archiwizowany, gdy ostatnia kolumna („Propozycja”) zaczyna się od ✅ albo ❌;
  - numery nie zmieniają się, numeracja jest ciągła w obserwacje.md i we wszystkich archiwach;
  - rozwiązanie częściowe zostaje w obserwacje.md: wskaż je opcją --keep (lista numerów) albo sprawdź listę
    „do oceny” wypisywaną przez skrypt (wiersze ✅ ze słowami częściowo/pozostałe/reszta/otwarte w ostatniej kolumnie);
  - sekcja, z której wyszły wszystkie wiersze, znika z obserwacje.md (cała trafia do archiwum);
  - nic nie jest usuwane: skrypt sprawdza, że każdy numer występuje dokładnie raz w obserwacje.md i archiwach.

Użycie (z katalogu głównego repozytorium):
  python -I tools/archiwizuj_obserwacje.py [--date RRRR-MM-DD] [--keep 6,65,157] [--apply]
Bez --apply skrypt tylko raportuje (tryb próbny). Niczego nie commituje.
"""
import argparse
import datetime
import glob
import os
import re
import sys

DOCS = "docs"
MAIN = os.path.join(DOCS, "obserwacje.md")
ROW = re.compile(r"^\| (\d+) \|")
PARTIAL = re.compile(r"częściow|pozosta|reszta|otwart|do rozważenia|ewentualnie", re.IGNORECASE)
ARCHIVE_PATTERN = "obserwacje_poprawione_stan_na_*.md"
ARCHIVES_LINE = "Archiwa wykonanych (✅) i odrzuconych (❌) obserwacji:"


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def last_cell(row):
    cells = row.split("|")
    return cells[-2].strip() if len(cells) > 2 else ""


def split_sections(lines):
    """Zwraca (nagłówek pliku, [sekcje]); sekcja to lista wierszy od linii '## ' do następnej."""
    header, sections, cur = [], [], None
    for line in lines:
        if line.startswith("## "):
            cur = [line]
            sections.append(cur)
        elif cur is None:
            header.append(line)
        else:
            cur.append(line)
    return header, sections


def numbers_of(lines):
    return [int(m.group(1)) for m in (ROW.match(l) for l in lines) if m]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--keep", default="", help="numery wierszy z rozwiązaniem częściowym, które zostają")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    keep = {int(x) for x in re.split(r"[,\s]+", args.keep) if x}

    text = read(MAIN)
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.replace("\r\n", "\n").split("\n")
    trailing_newline = lines and lines[-1] == ""
    if trailing_newline:
        lines = lines[:-1]
    header, sections = split_sections(lines)

    archived_sections, kept_sections = [], []
    moved, review, stay_partial, elsewhere = [], [], [], []
    for sec in sections:
        rows = [l for l in sec if ROW.match(l)]
        if not rows:
            kept_sections.append(sec)
            continue
        done = []
        for l in rows:
            n = int(ROW.match(l).group(1))
            marker = last_cell(l)[:1]
            if marker not in ("✅", "❌") and ("✅" in l or "❌" in l):
                elsewhere.append(n)
            if marker in ("✅", "❌"):
                if n in keep:
                    stay_partial.append(n)
                    continue
                done.append(l)
                if marker == "✅" and PARTIAL.search(last_cell(l)):
                    review.append(n)
        # opis (wiersze poza tabelą) i nagłówek tabeli
        table_start = next(i for i, l in enumerate(sec) if l.startswith("| #"))
        pre = sec[:table_start]
        table_head = sec[table_start:table_start + 2]
        if done:
            archived_sections.append(pre + table_head + done + [""])
            moved += numbers_of(done)
        remaining = [l for l in sec if not (l in done)]
        if numbers_of(remaining):
            kept_sections.append(remaining)
        # sekcja bez żadnego wiersza po archiwizacji znika z obserwacje.md

    archive_name = "obserwacje_poprawione_stan_na_%s.md" % args.date
    archive_path = os.path.join(DOCS, archive_name)
    existing = sorted(os.path.basename(p) for p in glob.glob(os.path.join(DOCS, ARCHIVE_PATTERN)))
    if archive_name in existing and moved:
        print("Archiwum %s już istnieje: podaj inną datę (--date), żeby go nie nadpisać." % archive_name)
        return 2

    total_before = sorted(numbers_of(lines))
    print("Wierszy w obserwacje.md: %d, do archiwum: %d, zostaje: %d" % (len(total_before), len(moved), len(total_before) - len(moved)))
    if stay_partial:
        print("Zostają jako rozwiązane częściowo (--keep): %s" % ", ".join(map(str, sorted(stay_partial))))
    if review:
        print("Do oceny (✅ ze słowami o niedokończonej części), trafiły do archiwum: %s" % ", ".join(map(str, sorted(set(review)))))
        print("  Jeśli któraś jest rozwiązana częściowo, uruchom ponownie z --keep <numery>.")
    if elsewhere:
        print("Znacznik ✅/❌ poza początkiem ostatniej kolumny (zostają w obserwacje.md, do poprawy ręcznej): %s" % ", ".join(map(str, sorted(set(elsewhere)))))
    if not args.apply:
        print("Tryb próbny: nic nie zapisano (dodaj --apply).")
        return 0
    if not moved:
        print("Brak wierszy do archiwizacji.")
        return 0

    # --- archiwum
    arch_lines = [
        "# Obserwacje poprawione i odrzucone, stan na %s" % args.date,
        "",
        "Archiwum wierszy z [obserwacje.md](obserwacje.md) oznaczonych ✅ (wykonane) albo ❌ (odrzucone) w dniu %s. Numery są"
        % args.date,
        "te same co w obserwacje.md (numeracja jest ciągła w obserwacje.md i we wszystkich archiwach). Treść wierszy bez zmian.",
        "",
    ]
    for sec in archived_sections:
        arch_lines += sec
    arch_text = eol.join(arch_lines).rstrip("\n") + eol

    # --- obserwacje.md
    all_archives = sorted(existing + [archive_name])
    links = ", ".join("[%s](%s)" % (a, a) for a in all_archives)
    info = [
        "%s %s. Numeracja jest ciągła: nowy numer to największy numer z tego pliku i z archiwów plus 1. Szukając obserwacji"
        % (ARCHIVES_LINE, links),
        "po numerze, której tu nie ma, zajrzyj do archiwów.",
    ]
    new_header = []
    skip_next_info = False
    for l in header:
        if l.startswith(ARCHIVES_LINE):
            skip_next_info = True
            continue
        if skip_next_info and l.startswith("po numerze, której tu nie ma"):
            skip_next_info = False
            continue
        new_header.append(l)
    while new_header and new_header[-1] == "":
        new_header.pop()
    new_header += [""] + info + [""]
    out = list(new_header)
    for sec in kept_sections:
        out += sec
        if out and out[-1] != "":
            out.append("")
    main_text = eol.join(out).rstrip("\n") + eol

    # --- kontrola: każdy numer dokładnie raz
    after = sorted(numbers_of(main_text.split("\n")) + numbers_of(arch_text.split("\n")))
    for p in existing:
        after += numbers_of(read(os.path.join(DOCS, p)).split("\n"))
    expected = sorted(total_before + [n for p in existing for n in numbers_of(read(os.path.join(DOCS, p)).split("\n"))])
    after.sort()
    if after != expected:
        print("BŁĄD kontroli: numery po archiwizacji nie zgadzają się z numerami sprzed. Nic nie zapisano.")
        return 3
    write(archive_path, arch_text)
    write(MAIN, main_text)
    print("Zapisano %s i %s. Największy numer: %d." % (archive_path, MAIN, max(expected)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
