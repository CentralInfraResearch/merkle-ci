# Tulajdonosi döntési rekord — CIR-01-EXP-001 v1.2.0

**Állapot:** DÖNTÉSRE ELŐKÉSZÍTVE — NINCS JÓVÁHAGYVA  
**Cél:** hiteles, ellenőrizhető tulajdonosi döntés rögzítése az EXP-001 v1.2.0 protokoll elfogadásáról.  
**Nem döntés:** ez a dokumentum nem állítja, hogy a tulajdonos már jóváhagyta a protokollt.

## A döntés tárgya

- Protokoll: `experiments/protocols/CIR-01-EXP-001-v1.2.md`
- Verzió: `1.2.0`
- Forrásrevízió: `1b848a77b0d19265e0bc80fad84e755895f6d878`
- SHA-256: `647c73dc608fc572137f76420078266ee0ad1e6423de60da4cf9da71733b45c6`
- Kapcsolódó algoritmus: CIR-01-DC-001 v1.1.0; SHA-256 `10b126a7e63552640f6218ba49d9796458afe0f269ef6cb89e662205745c2e43`
- Regisztráció: merkle-ci #4 és az EXP-001 regisztrációs hivatkozásai.

## Feloldandó forráseltérés

Az exact v1.2.0 fájl fejléce „owner acceptance pending” státuszt rögzít. Ezzel szemben a merkle-ci #4 issue törzse „accepted” protokollt nevez meg, az `experiments/README.md` és az implementációs státuszfájl elfogadást állít, a `PROTOCOL-REVIEW-003` pedig kifejezetten transcriptből származtatott, nem GitHub-reviewként hitelesített reviewrekordként van megjelölve. Ez a lap azért készül, hogy a tulajdonos a pontos digestre hivatkozva egyértelműen feloldja az eltérést.

## Tulajdonosi döntés — kitöltendő

- Döntés (egy választandó): `ACCEPT` / `REJECT` / `RETURN FOR REVISION`
- Döntéshozó teljes neve és CIC/GitHub-azonosítója: **NINCS RÖGZÍTVE**
- Döntés időpontja UTC-ben: **NINCS RÖGZÍTVE**
- A döntés azonosított felülete (pl. hiteles GitHub review vagy aláírt commit): **NINCS RÖGZÍTVE**
- Indoklás / feltétel: **NINCS RÖGZÍTVE**
- Hiteles döntési hivatkozás vagy aláírási bizonyíték: **NINCS RÖGZÍTVE**

## Hatás elfogadás esetén

Az `ACCEPT` csak a fent megjelölt pontos protokoll- és algoritmusrevízióra vonatkozna. Nem jelentené az implementáció vagy a mérési készenlét elfogadását, nem engedélyezné automatikusan a külső jelöltadatok vizsgálatát, nem változtatná meg a regisztrált mintát vagy a CIR-01-C001 `proposed` státuszát, és nem oldaná fel a Factory HOLD állapotát. A P2.5 NO-GO eredményét sem változtatná meg.

## Hitelességi követelmény

A rekord csak akkor válik hiteles tulajdonosi döntéssé, ha a döntéshozó azonosítható és a választott döntést az exact digesthez köthető, hitelesített GitHub review-val vagy a projekt által elfogadott v4-aláírt döntési commitban rögzíti. E mezők kitöltése nélkül ez a fájl előkészítő sablon marad.

