# [269] Implementacja CCRTO dla usług CaseBusinessExtRest

https://github.com/slawascichy/hgdb/issues/269
D:\workspace\git\ccrto-openapi

Niech powstanie:
- CaseBusinessCcrtoRest
- CaseBusinessCcrtoSoap

Opisać standard CCRTO i dołączyć go do dokumentacji docusaurus-hgdb jako kolejna kategoria

**Status (2026-12-07): not now.** Decyzja autora: zadanie wraca po wydaniu 3.0.5.1. W 3.0.5.1 nie ma typów `CCRTO_*` w panelu Testera zapytań (zostają „nieobsługiwane”).

## Zakres przejęty z 268 (2026-12-07)

Do 269 przechodzą wyjścia `CCRTO_OPENAPI_XML` i `CCRTO_OPENAPI_JSON` w `searchByQuery` i w panelu Testera zapytań (zadanie 268). Konwersja `MrcObject` → `CcrtoPropertyCase` powstaje **raz** i jest używana przez `CaseBusinessCcrtoRest/Soap` oraz przez te wyjścia. Rozpoznanie, stan kodu i szacunek (2–3 dni): `tasks/hgdb/268-[GUI]-Panel-Query-executor/TASK.md`, sekcja „CCRTO w 268: rozpoznanie przed wdrożeniem”.

Do zrobienia w 269 dodatkowo:
- poprawka `ccrto-openapi` (`CaseHeader.previousVersionId` na `String`), nowa wersja i podbicie `ccrto-openapi.version` w `mercury`,
- koperta stronicowanego wyniku (`data`, informacja o stronie, `resultSize`) w `ccrto-openapi` albo `mercury`,
- konwerter w `org.mercury.ccrto`,
- ponowne dodanie `CCRTO_OPENAPI_*` do listy `outputType` w `query-tester.jsp` (`OUTPUT_TYPES`), uzupełnienie tłumaczeń (klucze `admin.querytester.outputTypes.CCRTO_*` są) i opisu OpenAPI (`ICaseSearchExtRest`),
- decyzje z 268: `resultTypeName` aktywny dla obu typów, kształt odpowiedzi to stronicowany zbiór `CcrtoPropertyCase`.
