# Tulajdonosi döntési rekord — CIR-01-EXP-001 v1.2.0

**Állapot:** DÖNTÉSRE ELŐKÉSZÍTVE — NINCS JÓVÁHAGYVA  
**Cél:** hiteles, ellenőrizhető tulajdonosi döntés rögzítése az EXP-001 v1.2.0 protokoll elfogadásáról.  
**Nem döntés:** ez a dokumentum nem állítja, hogy a tulajdonos már jóváhagyta a protokollt.

## A döntés tárgya

- Protokoll: `experiments/protocols/CIR-01-EXP-001-v1.2.md`
- Verzió: `1.2.0`
- Forrásrevízió: `1b848a77b0d19265e0bc80fad84e755895f6d878`
- SHA-256: `647c73dc608fc572137f76420078266ee0ad1e6423de60da4cf9da71733b45c6`
- Kapcsolódó algoritmus: `experiments/protocols/CIR-01-DC-001-v1.1.md`, CIR-01-DC-001 v1.1.0; SHA-256 `10b126a7e63552640f6218ba49d9796458afe0f269ef6cb89e662205745c2e43`
- Algoritmus-objektum a P2.5 forrásbaseline-on: repository `CentralInfraResearch/merkle-ci`, revízió `0ddf1cafafd0e899b24b22c18cfdeb5b380ffd35`; Git blob `5706733c1ac3b03059a203f11cb34c0ccc1ec6b0`; utolsó tartalommódosító commit `199d2ad94307c2612e13cc3e606cd2b214898f50`.
- Regisztráció: merkle-ci #4 és az EXP-001 regisztrációs hivatkozásai.

## Feloldandó forráseltérés

Az exact v1.2.0 fájl fejléce „owner acceptance pending” státuszt rögzít. Ezzel szemben a merkle-ci #4 issue törzse „accepted” protokollt nevez meg, az `experiments/README.md` és az implementációs státuszfájl elfogadást állít, a `PROTOCOL-REVIEW-003` pedig kifejezetten transcriptből származtatott, nem GitHub-reviewként hitelesített reviewrekordként van megjelölve. Ez a lap azért készül, hogy a tulajdonos a pontos digestre hivatkozva egyértelműen feloldja az eltérést.

### A DC-001 digestelt objektumának útvonal- és revíziókorrekciója

Az előző változat a v1.1.0 algoritmust a régi, verziószám nélküli `experiments/protocols/CIR-01-DC-001.md` útvonalhoz rendelte. Ez pontatlan. A v1.1.0 objektum tényleges útvonala `experiments/protocols/CIR-01-DC-001-v1.1.md`; a P2.5 alapul vett `0ddf1cafafd0e899b24b22c18cfdeb5b380ffd35` revízióban a nyers Git-bájtok SHA-256 értéke `10b126a7e63552640f6218ba49d9796458afe0f269ef6cb89e662205745c2e43`, Git blobja `5706733c1ac3b03059a203f11cb34c0ccc1ec6b0`, a fájlt utoljára a `199d2ad94307c2612e13cc3e606cd2b214898f50` commit módosította.

A `experiments/protocols/CIR-01-DC-001.md` ettől különálló, v1.0.0 dokumentum. Ugyanazon `0ddf1cafafd0e899b24b22c18cfdeb5b380ffd35` revízióban ennek nyers Git-bájtjai SHA-256 `a81384ada6c65fd1f31a2e6a832cfff5e755c8c53b48b3ce7519f5553c559c07`, Git blobja `8d663d5f81c242228cca3ddbeb11c03698b6ebb3`; utolsó tartalommódosító commitja `0c885b54f286eb6fde987a7a038b01628d49e63c`. A korábbi `10b126…` digest nem ehhez a v1.0.0 fájlhoz tartozik.

Ez a korrekció kizárólag a döntési rekord hivatkozási pontosságát javítja. Egyik protokollfájl vagy algoritmusobjektum sem módosul.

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

