# CIR-01 — A tesztbizonyítékok érvényessége: előrejelző függőségi lezárás a teszteredmények újrafelhasználásához

**Munkakézirat v0.15 · 2026-12-14**  
**Állítás:** CIR-01-C001 — javasolt  
**A vizsgálat állapota:** a megerősítő Click-mérés nem kezdődött meg  
**Review-státusz:** draft; szakmai lektorálás még nem történt

## Absztrakt

A tanulmány azt vizsgálja, hogy a tartalomcímzett függőségi lezárás alapján eldönthető-e egy teszt futtatása előtt, hogy a korábbi tesztbizonyíték érvényes marad-e egy forrásmódosítás után. Az elfogadott protokoll összeveti a teljes tesztkészlet újrafuttatását, a teljes repositoryt figyelembe vevő tartalomcímzett referenciát (CC-001), valamint a tesztenkénti, előrejelző lezárási módszert (DC-001). Elkülöníti a futtatás előtt rögzített előrejelzést, az utólagos bizonyíték-érvényességi értékelést és az empirikus eredményegyezést, továbbá figyelembe veszi a döntéshozatal teljes költségét.

Egy korlátozott, szintetikus CI-kontroll a döntési mechanizmuson keresztül vizsgálta a pozitív `REUSE` és a függőségváltozás miatti `RERUN` döntést. A kontroll bájtszinten ellenőrzött statikus lezárást és teszt által megadott, zárt világot feltételező nyugtát használt; nem igazolja a valós futásidejű tracer teljességét vagy hitelességét. Click-jelölt commitpárok, megerősítő eredmények vagy állításszintű mérések nem szerepelnek. A CIR-01-C001 állítás státusza továbbra is proposed.

## 1. Bevezetés

A regressziós tesztkiválasztás célja a szükségtelen tesztfuttatások elkerülése úgy, hogy közben a releváns hibák felderítésébe vetett bizalom megmaradjon. A tesztkiválasztási döntés csak akkor hasznos, ha a függőségek kellőképpen ismertek, és a döntés költsége kisebb, mint az általa elkerült futtatásé. Egy sikeres újrafuttatás önmagában nem bizonyítja, hogy a korábbi eredmény jogosan volt újrafelhasználható: ehhez az újrafelhasználási döntést még a gyermekrevízió tesztjeinek futása előtt kell megalapozni.

A vizsgálat kérdése:

**A tartalomcímzett, tesztenkénti függőségi lezárás konzervatív módon meg tudja-e állapítani, hogy a korábbi tesztbizonyíték érvényes marad-e egy forrásrevízió után, miközben teljes költsége kisebb a konfigurált tesztkészlet teljes újrafuttatásáénál?**

A CIR-01-C001 javasolt állítás, nem igazolt eredmény. A releváns hibamódok közé tartozik a téves újrafelhasználás, a szükségtelen újrafuttatás, a hiányos vagy nem hitelesített függőségi evidencia, valamint az elkerült futtatási költséget meghaladó döntési többletköltség.

## 2. Kapcsolódó kutatások

A regressziós tesztkiválasztásnak jelentős szakirodalma van. Rothermel és Harrold a módszerek biztonságosságának és hatékonyságának értékelési szempontjait tárgyalja ([1996-os tanulmány](https://userweb.cs.txstate.edu/~rp31/papersSQ/RothermelHarroldtse96.pdf)). Az Ekstazi dinamikus fájlfüggőségeket követ; empirikus értékelése 32 nyílt forrású Java-projekt 615 revízióját fedi le ([Gligoric, Eloussi és Marinov, ISSTA 2015](https://doi.org/10.1145/2771783.2771784)). Egy külön ICSE 2015 eszköz-/demonstrációs tanulmány írja le a könnyű tesztkiválasztást; az ISSTA empirikus eredmény nem abból a közleményből származik. Négy Java-alapú regressziósteszteszköz későbbi összehasonlítása az átfutási idő csökkenéséről, ugyanakkor a teljes tesztkészlethez képest gyengébb hibafelderítési képességről számol be; ez indokolja a költség és az érvényesség együttes mérését ([Shin, Ghosh és Vijayasarathy, 2022](https://doi.org/10.1016/j.jss.2021.111174)).

Ezek a munkák releváns előzményeket jelentenek, de a DC-001-et nem validálják. A jelen vizsgálati terv a gyermektesztek előtti, rögzített előrejelzésre, az ettől elkülönített utólagos bizonyíték-érvényességi értékelésre, az explicit `UNVERIFIABLE` kimenetre és a teljes döntési költségre helyezi a hangsúlyt. A szakirodalmi keresés előzetes, nem szisztematikus áttekintés; újdonsági vagy fölényre vonatkozó állítást nem teszünk.

### Formális újrafelhasználás és biztonság: a korábbi munka szűkíti az állítást

A feltételezett különbséget a build-eredmények újrafelhasználásáról és a regressziós tesztkiválasztásról szóló formális munkákhoz kell mérni. A *Build Systems à la Carte* a függőségi, ütemezési, újraépítési és perzisztencia-döntésekre bontja a buildrendszereket, majd végrehajtható keretet ad a helyességük elemzéséhez (Mokhov, Mitchell és Peyton Jones, 2018, 2–4. §, [DOI 10.1145/3236774](https://doi.org/10.1145/3236774); [szerzői teljes szöveg](https://www.microsoft.com/en-us/research/wp-content/uploads/2018/03/build-systems.pdf)). Ez közvetlen előzmény annak formalizálására, mikor használható fel korábbi számítás, bár itt buildfeladatokról, nem teszteredmény-evidenciáról van szó.

Mansky és Gunter bizonyítja egy osztályhasználaton alapuló RTS-algoritmus biztonságosságát: a biztonság azt jelenti, hogy minden kihagyott teszt eredménye változatlan maradna. Isabelle/JinjaDCI-formalizációjuk a motiváló Ekstazi-implementáció egyik nem biztonságos megfigyelési pontját is azonosítja, és javított változatot ad (2020, 2–5. §, [DOI 10.1016/j.entcs.2020.08.004](https://doi.org/10.1016/j.entcs.2020.08.004); [nyílt konferenciaanyag](https://lsfa2020.ufba.br/lsfa2020-preproc.pdf)). Az önmódosító számítások kutatása szintén formalizálja a memoizálást és a változáspropagációt, és konzisztenciaeredményeket bizonyít (Acar, Blume és Donham, [DOI 10.1017/S0956796813000099](https://doi.org/10.1017/S0956796813000099); [teljes szöveg](https://arxiv.org/abs/1106.0478)).

Ezért a CIC hozzájárulása nem lehet „a korábbi számítás biztonságos újrafelhasználása” vagy „az első függőség-alapú regressziós kiválasztás”. A fennmaradó lehetséges különbség szűkebb: teszteredmény-gyorsítótár, amelynek előzetes újrafelhasználási döntését explicit, vizsgálható érvényességi evidencia támasztja alá, és amely UNVERIFIABLE eredménnyel tartózkodhat; ezt külön kell mérni az utólagos eredményegyezéstől és a költségtől. A hivatkozott formalizmusok már lefedhetik e szemantika egy részét vagy egészét, ezért közvetlen definíciós összevetés szükséges. A történeti CIC-eredmények egy rögzített implementációra és mutánspopulációra vonatkozó retrospektív evidenciák, nem független bizonyítások és nem Click-teljesítménymérések.


### Gap-closure megállapítás: a dinamikus buildfüggőségek formális kezelése már ismert

Különösen közeli ellenpélda a Pluto: újrafelhasználható builderek dinamikusan közlik a szükséges és előállított fájlokat. Az újraépítési algoritmus összefonja a függőségfeltárást a végrehajtással, ellenőrzi a függőségi gráf invariánsait, és az előző függőségi gráfhoz viszonyítva bizonyítottan helyes és optimális; a cikk több mint 25 builder implementációját és egy Ant-folyamat migrációját is bemutatja (Erdweg, Lichter és Weiel, OOPSLA 2015, 1. és 4–6. §, [DOI 10.1145/2814270.2814316](https://doi.org/10.1145/2814270.2814316); [szerzői teljes szöveg](https://www.mathematik.uni-marburg.de/~seba/publications/pluto-incremental-build.pdf)). Ez erősebb előzmény, mint az általános build-cache párhuzam: a dinamikus függőségfeltárást már a helyességi érv részeként kezeli. A vizsgálat tárgya azonban buildkimenet és builder-végrehajtás, nem tesztverdikt és annak végrehajtás előtti, tesztspecifikus evidenciaérvényességi döntése. Ez a különbség önmagában nem bizonyít újdonságot. A definíciók közvetlen összevetésének kell megállapítania, hogy a DC-001 rögzített előrejelzése, explicit tartózkodása és elkülönített utólagos eredményellenőrzése ad-e új szemantikát a Pluto és a formális RTS-biztonsági eredmények mellett. A történeti adatok retrospektívek; nem igazolják a tracer általános teljességét vagy külső teljesítményét.

## 3. Módszer és vizsgálati terv

Az elfogadott, prospektív CIR-01-EXP-001 v1.2.0 protokoll három módszert vet össze:

1. **Teljes újrafuttatás:** a jelölt rögzített Linux/CPython 3.13 profilja és a konfiguráció által kiválasztott alapértelmezett pytest-készlet. A verziózott konfiguráció által kizárt stresszjelölésű tesztek nem részei a vizsgálatnak, és számukat külön rögzíteni kell.
2. **CC-001:** konzervatív, teljes repositoryra kiterjedő tartalomcímzett referencia.
3. **DC-001:** előrejelző, tesztenkénti függőségi lezárás; az előrejelzést a gyermekteszt futtatása előtt rögzíteni kell, és az utólagos validációt külön kell kezelni.

A protokoll az eredmények megismerése előtt rögzíti a jelöltek körét és az egymást követő szülő–gyermek revíziópárok kiválasztását. Minden revízióhoz külön, commitolt futásidejű lock és pontos build-lock tartozik.

Minden élhez külön rögzítjük:

- a futtatás előtti döntést (`REUSE`, `RERUN` vagy `UNVERIFIABLE`);
- az empirikus egyezést három gyermek-tesztkészlet-futtatás alapján;
- az evidencia érvényességét (`VALID`, `INVALID` vagy `UNVERIFIABLE`);
- a lezárási és teljes döntési költséget, beleértve a szükséges gyűjtést, buildet, trace-feldolgozást és lezárásszámítást.

A későbbi gyermek-trace megkérdőjelezheti az előrejelzést, de utólag nem kerülhet be a lezárt bemeneti csomagba. Hiányzó lock, hiányos trace, fel nem térképezett csomagtartalom, ismeretlen dinamikus bemenet vagy profilváltozás kizárja a pozitív érvényességi minősítést. A hasznosság feltétele legalább három különálló, empirikusan értékelhető, `VALID` újrafelhasználási él, nulla téves vagy érvénytelen újrafelhasználás, valamint pozitív összesített nettó megtakarítás az összes szükséges előzetes költség levonása után. Ez a protokoll jogosultsági feltétele, nem kutatási eredmény.

## 4. Implementáció és forrásalap

A rögzített CIC-Relay-revízióban (`42c1b2b510028ccc1e286071ff584c0ae639fa75`) a `BuildVerificationRoot` hat, rögzített sorrendű részfát hash-el, amelyek a forrást, a buildkörnyezetet, a deklarált bemeneteket, az artifactot, a validációt és az auditadatokat fedik le ([manifest implementációja](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go)). A gyökér a deklarált buildszintű adatokat köti össze. Nem azonosítja az egyes tesztek függőségeit, és nem bizonyítja, hogy egy korábbi teszteredmény újrafelhasználható egy forrásmódosítás után.

Ugyanezen revízió `ProofTrace` megoldása verziózott hashkonstrukcióval láncolja össze a forrásdigestet, a workflow-azonosítót és a rendezett lépéseket ([ProofTrace implementáció](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go)). A megadott végrehajtási adatokat rögzíti; a hashkonstrukció önmagában nem hitelesíti a forrásazonosságot, és nem bizonyítja, hogy a megfigyelés igaz.

A meglévő CIC-mechanizmusok ezért eredet- és integritási kontextust adnak, nem pedig a tesztenkénti, előrejelző lezárás implementációját. A Merkle-manifest teljes buildre vonatkozó kötelezettségvállalása szintén eltér a DC-001 futtatás előtti döntési egységétől.

## 5. Eredmények és rendelkezésre álló evidencia

### 5.1 Történeti laboratóriumi evidencia: visszajátszás és injektált változások

A forrás a CentralInfraCore/cic-primitive-forms repository lab/verification ága, az [5531111278ec6cf78a2c5446a46b1f9c1d210524 revízióhoz](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md) kötve. Ez laborág, nem a main CI-kapuja. A jelentés szerint a CI egyetlen eredményt sem hagyott ki és használt újra. A közvetlenül ellenőrzött gépi kimenetek: a [megfigyelt kernel-döntések](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/kernel-backtest-both-observed-314475ab14e0.json), a [gyermekeredmények összevetése](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/shadow-check-both-314475ab14e0.json), a [Go](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-fixed-c70bea9.json.gz) és [Rust](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/mutant-shadow-rust-fixed-c70bea9.json.gz) mutációs kimenetek, valamint ellenpélda-kontrolljaik. Az [evidenciarekord](../experiments/evidence/CIR-01-HISTORICAL-LAB-RECORD-001.md) felsorolja a kimenetek azonosítóit, a döntési kategóriákat, kizárásokat és értelmezési korlátokat. Az alábbi adatok repository-előzmény-elemzésekből és kontrollált mutációs vizsgálatokból származnak, nem mért CI-gyorsulások.

#### Korábbi szerkezeti, adat- és mutációs kontrollok (a jelentés 3–9. fejezete)

A későbbi kernel-elemzések előtti, a 8b0ccc1 fára végzett lefedettségi összevetés szerint egyetlen Go- vagy Rust-teszt sem futtatott a típusozott lezáráson kívüli függvényt; a lezárás átlagos pontossága viszont 0,59/0,58 volt. Egy termékfüggvény változásakor a medián újrafuttatási arány Go esetén a gráf/lefedettség módszerrel 13%/6%, Rust esetén 16%/6% volt. A korábbi CIC navigációs gráf 248 Go-tesztet (261 külön függvényt) nem látott. Ez korlátozott szerkezeti összevetés, nem kialakult szelektív tesztelési eszközzel végzett teljes összehasonlítás.

Az adatkontrollok bemeneteket rontottak el, majd összevetették a tényleges hibákat a rögzített olvasásokkal: a 36 rontásból 15 okozott teszthibát, és egyetlen hibázó tesztnél sem hiányzott a módosított fájl a rögzített olvasások közül. Ha a corpus/patch/vectors.yaml fájlt minden adatrekordból kihagyták, 37 eltérés keletkezett. Egy könyvtár-fájlazonosítóhoz viszonyított openat eset megmutatta, miért kell azonosíthatatlan olvasásokat átlátszatlanként visszatartani. A későbbi, javított tracerrel végzett 38 szülőrevíziós visszajátszás ugyanazt a 24 973 jogosult futtatást, 205 megváltozott olvasáskészletű futtatást és nulla átlátszatlan olvasást jelentett. Ezek a rögzített labor viselkedését jellemzik, nem bizonyítják a nem megfigyelt bemenetek teljességét.

Egy külön, 92 párra kiterjedő mutációs ítélet-visszajátszás 280 589 verdiktvégrehajtást tartalmazott (183 219 Go, 97 370 Rust); ez nem az egyedi mutánsok száma. A szigorú átvitel Go esetén 56%, Rust esetén 59% volt; a lazább kill-szabály 82%/81%-os felső korlátot adott. A Rust költséggel súlyozott értéke 53%, de a költségtábla a mutánsoknak csak 43%-át fedte le. Az átvitt verdiktek becslésére használt minták egy commitpárból származtak; a jelentés körülbelül 73% Go és 79% Rust értéket becsült erre a mintára, nem általános rátaként.

Az éldobási, dispatch-, kihagyottadat-, ismeretlen tesztcsomópont- és relatív fájlmegnyitási kontrollok előre megadott hiányosságokat tártak fel, amelyeket az ellenőrzések jeleztek. A laborjelentés szerint egy 2026-11-01-i review azonosította az ismeretlen lezárás elfogadását és a könyvtár-fájlazonosítós útvonalvesztést, amelyeket később javítottak. A megőrzött elsődleges rekord nem igazolja a reviewer személyét vagy függetlenségét; ezek dokumentált labor-korrekciók, nem független biztonsági tanúsítás.

Az iota-elemzés az idősebb szabály által újrafelhasználhatónak minősített Go-futtatások közül 12 284-et talált kitettségben a 13 073-ból (94,0%). Nulla szemantikai változásjelöltet és nulla igazolt történeti hibát talált; négy releváns változáskor a lezárás más kódja is megváltozott, ezért az előzmény nem izolálta az iota okozta téves újrafelhasználást. A const-group szabályt három próbán minősítették, majd ugyanazt a 24 973 jogosult futtatásból álló előzménylistát kapták újra. A mesterséges régi-modell próbák ettől még demonstrálnak hiányosságot. Ez az adott előzményről és próbákról szól, nem a konstrukció egyetemes biztonságának bizonyítéka.

#### Szabályok és minősítési szakaszok

A jelentés több szakaszt közöl ugyanazon, névlegesen 29 096 Go/Rust tesztvégrehajtásos történeti nevezővel. A függőségi szabályok és az evidenciafeltételek eltérnek; ezek nem ugyanannak a rögzített szabálynak felcserélhető becslései.

| Történeti szabály vagy szakasz | REUSE_ELIGIBLE | Értelmezés |
|---|---:|---|
| Durva szabály: bármely adatváltozás újrafuttatást kényszerít ki | 16 110 / 29 096 (55,4%) | Korábbi feltáró visszajátszás |
| Kezdeti adatél-szabály | 24 973 / 29 096 (85,8%) | Az akkori lezárás szerinti lehetséges újrafelhasználás; ismert iota-hiány |
| Konzervatív iota-kizárás | 12 689 / 29 096 (43,6%) | Az érintett Go-futtatások visszatartása; konstrukcióból adódó alsó korlát, nem megfigyelt veszteség |
| Első minősített kernel | 18 733 / 29 096 (64,4%) | A nem támogatott konstrukciók visszatartva |
| Alias-próbák után | 19 361 / 29 096 (66,5%) | Három vizsgált alias-mechanizmus minősítve; a generikus próba még hibázott |
| Dispatch-korrekció után | 23 372 / 29 096 (80,3%) | Tizenegy dispatch-eset támasztotta alá a korrekciót |
| Megfigyelt eredményekkel számoló kernel | 23 168 / 29 096 (79,6%) | Végső jelentett jogosultság a megfigyelt verdiktek és minősítés után |

A kezdeti 85,8% és 55,4% egy korábbi cache-ből származik. A 10.6. szakasz hibajegyzete szerint a kulcsok több, eltérő PYTHONHASHSEED értékű folyamatban készülhettek; ezt a két számot a determinisztikus kulcsképzés után nem mérték újra, és alulbecslés lehet. Az iota-kitettségi futás ugyanazt a cache-listát reprodukálta, ami belső konzisztenciát mutat, nem determinisztikus reprodukciót. A későbbi minősített kernel-szakaszok külön elemzések, nem egyetlen, monoton validációs görbe pontjai.

A végső, megfigyelt eredményeket tartalmazó gépi kimenet Go esetén 12 782 REUSE_ELIGIBLE, 1 995 RERUN_REQUIRED és 126 UNVERIFIABLE döntést, Rust esetén 10 386, 1 520 és 1 770 döntést rögzít. A shadow-check kimenete 23 168 konzisztens, újrafelhasználásra jogosult döntést, nulla FALSE_REUSE esetet és 12 Rust NO_STABLE_OUTCOME esetet mutat. A nevezőegyeztetés a két rögzített JSON-fájlból közvetlenül reprodukálható. A 113 commitazonosító egyedi, azonos sorrendben egyezik; nincs hiányzó, duplikált vagy eltérő azonosító. Minden párnál egyezik a `new` értéke. Az eredeti visszajátszás minden sora teljesíti a `tests = new + reusable + code + data + env + unreadable` egyenletet. Az observed-kernel sorok döntést tartalmazó soraiban megtalálható a hat külön Go/Rust kategóriamező; a hiányzó kategóriamezők értéke nulla. Minden sorra teljesül a `tests = new + go_REUSE_ELIGIBLE + go_RERUN_REQUIRED + go_UNVERIFIABLE + rust_REUSE_ELIGIBLE + rust_RERUN_REQUIRED + rust_UNVERIFIABLE` egyenlet. A 20 nulla tesztes sorban nincs döntési mező; a fennmaradó, csak új tesztet tartalmazó sor az új tesztek számával járul hozzá. A soronkénti partícióeltérések száma nulla. Az összesítés: 29 096 teszt, 517 új teszt és 28 579 döntés; utóbbi 23 168 REUSE_ELIGIBLE + 3 515 RERUN_REQUIRED + 1 896 UNVERIFIABLE. Így 23 168/29 096 = 79,63% a teljes történeti teszthalmazra vetítve, míg 23 168/28 579 = 81,07% a döntést kapott esetek között. A két arány eltérő kérdésre válaszol. Ez a meglévő kimenetek determinisztikus konzisztencia-ellenőrzése, nem labor-visszajátszás vagy új kísérlet.

A nulla téves újrafelhasználás ebben a történeti visszajátszásban gyenge cáfolati próba: a Go-előzmény zöld, és nincs stabil szülői siker–gyermekkori bukás eset. Egy nem biztonságos döntéseket hozó modell is nulla téves újrafelhasználást mutathat ilyen előzményen. A Rust-előzményben egy időzítésérzékeny teszt instabil eredményeit szintén visszatartják UNVERIFIABLE státusszal.

#### Injektált szemantikai változások

A labor termékkód-mutációkkal hozott létre hibás kimeneteket, majd a szülő- és mutánsállapot tesztjeit futtatta. A javított modell kimenetei:

| Mért evidenciafeltétel melletti eredmény | Go | Rust |
|---|---:|---:|
| Létrehozott / értékelt / eldobott mutáns | 329 / 316 / 13 | 106 / 106 / 0 |
| Megölt / túlélő mutáns | 268 / 48 | 94 / 12 |
| Stabilan hibázó mutáns–teszt párok | 2 714 | 1 454 |
| RERUN_REQUIRED a stabil hibák között | 2 685 | 1 415 |
| UNVERIFIABLE a stabil hibák között | 29 | 39 |
| Téves REUSE_ELIGIBLE a stabil hibák között | 0 | 0 |
| Instabil pár | 9 | 2 |
| Többszöri vagy izolált futtatás után is eredménytelen | 554 pár négy mutánsban | 0 |

Go esetén 13 mutánst fordítási hiba vagy időtúllépés miatt eldobtak; 48 túlélte a tesztkészletet, és négy mutánsban 554 teszt–mutáns párnak a 120 másodperces limit után sem volt eredménye. Az első futás csak 1 819 hibázó tesztet figyelt meg, mert a panic vagy végzetes hiba megszakította a tesztbinárist, így a későbbi tesztek nem futottak le; a javított ismétlések 2 714 stabil hibát észleltek. A 48 túlélő — köztük 18 célzott iota-mutációból 12 — a tesztérzékenység hiányát mutatja ezekre a változásokra, nem biztonságos újrafelhasználási döntést.

Rust esetén csak hat mutáns érintett trait-implementációt, ezért a célzott osztály kicsi volt. A minta szöveges mutánsokból áll, és nem fedi le az adatfájl- vagy környezeti változásokat. A jelentés 1 435 proptest futást hiányos elemzés miatt UNVERIFIABLE-ként, 73 időzítési tesztet pedig az előző szabály szerint nemdeterminisztikusként azonosít.

A régi modell „mindent igazoltnak tekintő” kontrolljai ellenpéldaként szolgáló kontrollok; nem a mért evidenciaútvonal viselkedését mutatják. A Go-kontroll 12 téves újrafelhasználást adott három iota-mutánson; a Rust-kontroll 17-et, 17 mutánson. A célzott, becsületes evidenciafeltételt használó kontrollok ezzel szemben minden megfigyelt hibás esetet visszatartottak: Go esetén 35 UNVERIFIABLE hiba volt (12 változatlan kulccsal), Rust esetén hét (négy változatlan kulcsú esettel). Ezek különböző minták, ezért nem tekinthetők párosított összehasonlításnak.

#### Determinisztikus kulcsképzési hibajegy és az evidencia határa

A 10.6. szakasz megállapította, hogy a cikluson belüli éleket a Python-halmaz bejárási sorrendjében hashelték. Ugyanaz a gráf különböző folyamatokban eltérő kulcsot kaphatott, ami fölösleges újrafuttatást, nem téves újrafelhasználást okozhatott. A rendezett feldolgozás és egy nyolc hash-seeddel futó teszt javította, illetve kimutatta az eltérést. A determinisztikus kulcsokkal végzett kernel-visszajátszás döntéskategóriái változatlanok maradtak (Go: 12 782 / 1 995 / 126; Rust: 10 386 / 1 520 / 1 770). A régebbi, 55,4%-os és 85,8%-os cache-alapú visszajátszást nem építették újra függetlenül.

Ezek verziózott forrásból származó, géppel olvasható eredmények, de e tanulmány nem játszotta vissza őket függetlenül. A mutációs kísérletek a mintába vett változásokra és rögzített build-ekre vonatkozó, korlátozott cáfolati evidenciát adnak; nem bizonyítják a függőségek teljességét, a Click viselkedését, a CI gyorsulását vagy más projektekre való általánosíthatóságot. A jelentés maga sem vetette össze az elemzés költségét a megtakarított futtatási idővel. A visszajátszás környezete is eltért a rögzített CI-toolchaintől (Go 1.26.9 és Rust 1.99.1, míg a CI Go 1.27.2-t használt).

### 5.2 Korlátozott szintetikus előrejelzési kontroll

Egy szintetikus CI-kontroll bájtszinten ellenőrzött statikus lezárást és kifejezetten kikötött, zárt világot feltételező teszt-nyugtát adott át a DC-001-nek. Változatlan gyermekre `REUSE`, majd egy importált forrás módosulása után, a gyermek futtatása előtt `RERUN` döntést hozott; a későbbi gyermekteszt az elvártnak megfelelően megbukott. Az eredmény a [CIR-01 evidenciarekordban](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md) található.

Ez a kontroll a döntési útvonal működését igazolja a fixture zártvilág-feltételezése mellett. Nem igazolja a valós futásidejű függőségi evidencia teljességét vagy hitelességét, és nem mutatja be a Click viselkedését. A valódi OS-tracer kijelölt eseményeket figyel meg, de lefedettsége továbbra is hiányos; a döntési híd ezért az evidenciát `UNVERIFIABLE` minősítésűnek és előrejelzésre alkalmatlannak tekinti.

A fejlesztési rekord a sikertelen próbálkozásokat is megőrzi, köztük egy olyan esetet, amikor a függőségváltozás ellenére a gyermekteszt váratlanul átment, mielőtt a bytecode-cache viselkedését szabályozták volna. A végleges kontroll ellenőrzi az importált forrás útvonalát, és kikapcsolja a Python bytecode-cache-t. Ezek a korrekciók javítják a szintetikus karakterizáció érvényességét, de a valós tracer teljességét nem oldják meg.

### 5.3 A teljes repositoryra kiterjedő referencia és a tesztspecifikus lezárás

Egy kizárólag dokumentációs változás szemlélteti a módszerek eltérő felbontását: a CC-001 minden repositorytartalom-változás esetén megváltozik, míg a DC-001 csak akkor használhatná újra a tesztet, ha bizonyítható, hogy a módosított fájl nem része a teszt végrehajtási bemeneteinek. A dokumentációt generált fixture, csomagolási lépés, segédprogram vagy teszt is felhasználhatja, ezért a példa fogalmi, nem megfigyelt Click-eredmény.

## Történeti evidencia integrálása

A rögzített CIC-labor története 113 commitpár 29 096 tesztdöntési egységét tartalmazza. A szigorúbb, megfigyelt eredményekkel számoló kernel 23 168 `REUSE_ELIGIBLE` döntést rögzít (az összes egység 79,63%-a; az 517 új tesztet kizáró 28 579 döntés 81,07%-a), 3 515 `RERUN_REQUIRED` és 1 896 `UNVERIFIABLE` eredmény mellett. Külön Go- és Rust-hibainjektálásos mintákban a korrigált szabály az észlelt, stabilan hibás tesztek között nem mutatott téves újrafelhasználást; a régi, feltétel nélkül megbízható kontroll 12 Go- és 17 Rust-esetet adott. A minták nem teljesen párosítottak. Ez korlátozott történeti jellemzés, nem független reprodukció, általános biztonsági garancia vagy mért CI-gyorsulás. A determinisztikus hash-képzési hibát és a javított visszajátszást is megőrizzük a forrástörténetben.

A tételenkénti eredet, hatókör, kapcsolat, forrásrevízió, deduplikációs család és korlát a [történeti evidencia-dossziéban](../../artifacts/CIR-01-E001-dossier.json) található. A dosszié evidenciaindex, nem helyettesíti a rögzített upstream forrásokat. Az ebben a körben nem ellenőrzött nyers upstream SHA-256 értékek UNKNOWN státuszban maradnak.

## 6. Diszkusszió

A rendelkezésre álló evidencia szűk implementációs karakterizációt támaszt alá: a szintetikus döntési útvonal a fixture explicit feltételezése mellett képes újrafelhasználási és újrafuttatási döntést is kiadni, miközben a hiányos valós tracer-evidenciát elutasítja. Ez pozitív evidencia arra, hogy a prototípus nem minden esetben elutasító döntési szabály. Nem bizonyítja azonban, hogy a valós függőségek teljesek, hogy egy valós újrafelhasználás érvényes, vagy hogy a módszer gazdaságos.

Az eredményegyezés, az evidencia érvényessége és a költség közötti különbség alapvető. Egy gyermekfuttatás véletlen sikere nem igazolhatja visszamenőleg a futtatás előtti újrafelhasználási döntést. Hasonlóképpen egy empirikusan egyező eredmény, amelyhez `UNVERIFIABLE` evidencia tartozik, nem minősül érvényes újrafelhasználásnak. A megerősítő vizsgálatnak mindhárom dimenziót külön kell jelentenie.

## 7. Korlátok

Megerősítő mérés nem kezdődött. Click-commitpárt nem választottunk ki és nem értékeltünk. A szintetikus nyugta zárt világot tételez fel, ezért nem képes validálni a valós tracer teljességét vagy hitelességét. A futásidejű gyűjtés, a csomag és a forrás közötti leképezés, valamint a dinamikus függőségek továbbra is mérési alkalmassági kérdések.

A megtalált történeti artifactok javítják a visszakövethetőséget, de független újrafuttatás nem történt. A commitpár- és végrehajtásszámok egyetlen repository előzményeit írják le, nem becslik meg a módszer több projekten várható viselkedését. A Click-protokoll a teljes újrafuttatást, a CC-001-et és a DC-001-et hasonlítja össze; bevált szelektív módszerrel végzett, tényleges összehasonlító mérési ága még nincs. Az Ekstazi releváns előzmény, nem mért összehasonlító módszer, és Java-eredményei nem vihetők át közvetlenül a rögzített Python/pytest-jelöltre. Bármilyen összehasonlító vagy fölényállítás előtt a jelölt nyelvéhez és tesztprofiljához illő módszert kell kiválasztani és előre rögzíteni.

A v1.2-es költségszabály a vizsgálat közvetlen döntési költségeit méri, de nem becsüli meg a tracer/collector fejlesztésének teljes életciklusköltségét, illetve az evidencia hosszú távú tárolását és ellenőrzését. Ezeket külön kell jelenteni vagy felülvizsgált protokollmódosításban kifejezetten amortizálni; nem tekinthetők hallgatólagosan nullának. A szakirodalmi áttekintés szelektív és nem szisztematikus. Az evidencia nem igazol oksági előnyt, általánosíthatóságot vagy meglévő módszerekkel szembeni fölényt.

## 8. Következtetés

A történeti labor kimenetei szerint a végső, megfigyelt eredményeken alapuló kernel 29 096 tesztvégrehajtásból 23 168-at `REUSE_ELIGIBLE` kategóriába sorolt, a javított modell pedig a jelentett stabilan hibázó teszt–mutáns párok között nulla téves újrafelhasználást adott. Ezek egy repository-történetből és meghatározott hibainjektálási populációkból származó retrospektív eredmények; a régi kontroll és a javított modell mintái eltérnek, ezért nem alkotnak párosított összehasonlítást. Nem bizonyítanak elkerült CI-időt, külső reprodukciót vagy általánosan teljes tracert. Ettől elkülönülten, egy korlátozott szintetikus kontroll a teszt által megadott, zárt világú receipt mellett `REUSE` és függőségváltozáskor `RERUN` döntést is bemutat; ez nem igazolja a valós tracer teljességét vagy a függőségi evidencia hitelesítését. A kézirat ezért korlátozott történeti karakterizációt és prototípusműködést dokumentál, nem általános biztonsági vagy hatékonysági eredményt. A Click megerősítő mérés továbbra is HOLD.

A CIR-01-C001 státusza proposed. Claim promotion vagy megerősítő eredmény nincs.

## Reprodukálhatóság

A történeti laborjelentés forrása a rögzített `cic-primitive-forms@5531111278ec6cf78a2c5446a46b1f9c1d210524` revízió. A 113 párt tartalmazó observed-kernel JSON, valamint a Go/Rust observed és legacy kontroll gzip-kimenetek ennek a repository-revíziónak az elsődleges artifactjai; a `lab/RESULTS.md` tartalmazza a történeti parancsokat, eszközláncokat, kizárásokat és az erratumot. A két JSON-fájl 113 egyedi commitazonosítója azonos sorrendben egyezik. A `new` mező mind a 113 sorban azonos. A kihagyott nulla kategóriákat nullának kezelve minden sorban teljesül a `tests = new + go_RERUN_REQUIRED + go_REUSE_ELIGIBLE + go_UNVERIFIABLE + rust_RERUN_REQUIRED + rust_REUSE_ELIGIBLE + rust_UNVERIFIABLE` egyenlet; hiányzó, duplikált vagy eltérő sor nincs. Az összesítés 29 096 teszt, 517 új teszt és 28 579 döntés: 23 168 REUSE_ELIGIBLE, 3 515 RERUN_REQUIRED és 1 896 UNVERIFIABLE. A 79,63% a teljes nevezőt, a 81,07% a döntést tartalmazó eseteket használja. Ez meglévő kimenetek konzisztencia-ellenőrzése, nem a labor újrafuttatása vagy új kísérlet.

A letöltött fájlokon helyi bájtszintű SHA-256-, gzip- és JSON-ellenőrzés történt. Ezek a digestek a letöltött bájtokat azonosítják; nem aláírt forráshitelesítések. A történeti futásokat itt nem futtattuk újra. A mutáns- és kontrollpopulációk nem párosítottak, Go esetén 554 párnak timeout után sincs eredménye, az instabil párok pedig kimaradnak a stabil hibás esetek összehasonlításából. Ezért az adatok korlátozott történeti karakterizációt támasztanak alá, nem független reprodukciót, ténylegesen kihagyott tesztekre vagy futásidő-megtakarításra vonatkozó állítást, illetve általános biztonsági garanciát.

A helyi archívum 25 gépi kimeneti fájlt őriz a rögzített fából. A fájlonkénti nyers SHA-256- és Git-blobazonosítókat a [manifest](../supplementary/CIR-01-lab-results-manifest.json) tartalmazza. A manifest része ennek a draftnak; a bináris archívum helyi munkapéldány, nem külső, változtathatatlan letét.

## Kiegészítő artifactok

Az alábbi SHA-256 értékek a rögzített forrásrevízióból letöltött fájlok pontos bájtjaira vonatkoznak. A gzip-digestek a tömörített fájlokat azonosítják; a kibontott JSON-t külön is beolvastuk és ellenőriztük. Ezek a hash-ek a letöltött bájtokat azonosítják, nem aláírt forráshitelesítések.

| Artifact | Rögzített forrás / tartalom | Bájtméret | SHA-256 |
|---|---|---:|---|
| Történeti laborjelentés | `lab/RESULTS.md`, 10–10.6. fejezet | 37 178 | `d5ab8184c0531c6019cb2127d85fe0a57dc47848695a063e2378e89e1ebd42a5` |
| Durva backtest | `lab/results/backtest-314475ab14e0.json`; 113 pár | 31 091 | `5c78271c1d4e9c075d5c31b5a820d6341f6356a7bcfd77e8d54b4d4dd95e36b6` |
| Megfigyelt kernel | `lab/results/kernel-backtest-both-observed-314475ab14e0.json`; 113 sor | 32 656 | `09b120e403a17fa1da75aa04b04ee1d5f9b15a48f656f993319996479430f349` |
| Megfigyelt shadow-ellenőrzés | `lab/results/shadow-check-both-314475ab14e0.json` | 423 | `239fe68563448b37d21f6113bd27278a38ec2c68e887d92c239adfadf58a9677` |
| Go, javított kernel mutáns-shadow | `lab/results/mutant-shadow-fixed-c70bea9.json.gz`; 329 mutáns | 264 236 | `bac2ab17f7b0b7f374217d9b835ba93aa59156f14f468ceb435fcb5bf40a3ea6` |
| Go, legacy kontroll mutáns-shadow | `lab/results/mutant-shadow-control-c70bea9.json.gz` | 262 922 | `026471d0ac04a5ca8846d61667ceaa26f8fb7705cf82a8fee9f773861d8217e1` |
| Rust, javított kernel mutáns-shadow | `lab/results/mutant-shadow-rust-fixed-c70bea9.json.gz`; 106 mutáns | 145 340 | `39d8a75d389dd4aab6ff47940adf52f9ac5cec54d415895bf81193797328c110` |
| Rust, legacy kontroll mutáns-shadow | `lab/results/mutant-shadow-rust-control-c70bea9.json.gz` | 64 282 | `b157af95ade6d91d513ea58e3216f87b806b25c859fc61709415068e4b7292e9` |

Minden fájl a `CentralInfraCore/cic-primitive-forms@5531111278ec6cf78a2c5446a46b1f9c1d210524` revízióhoz van kötve. A két commitpár-JSON-t soronként egyeztettük (113/113; partíciós eltérés nélkül). A gzip-kimenetek digestje a tömörített bájtokra vonatkozik; a kibontott tartalmat külön is ellenőriztük.
A reprodukcióhoz szükséges a rögzített forrásfa, a jelentésben megadott történeti Go/Rust eszközlánc és extractor-verzió, valamint az eredeti szkriptek. Egy történeti adatfájl visszajátszása nem azonos a laborvizsgálat újrafuttatásával. A Click-kísérlet nem történt meg.

## Hivatkozások

- [CIR-01-EXP-001 v1.2.0 protokoll és vizsgálati anyagok](https://github.com/CentralInfraResearch/merkle-ci/tree/1b848a77b0d19265e0bc80fad84e755895f6d878/experiments).
- [CIC-Relay manifest, rögzített revízió](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/pkg/merkle/manifest.go).
- [CIC-Relay ProofTrace, rögzített revízió](https://github.com/CentralInfraCore/CIC_Relay/blob/42c1b2b510028ccc1e286071ff584c0ae639fa75/core/cabinet/proof_trace.go).
- [CIR-01 szintetikus evidenciarekord](https://github.com/CentralInfraResearch/merkle-ci/blob/cdfb653dbfdd1d927a1a639d77475a7e0bc80301/experiments/evidence/CIR-01-TRACER-ELIGIBILITY-001.md).
- [A CIC-verifikációs labor történeti jelentése, rögzített forrásrevízió](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/RESULTS.md).
- [Történeti teszt-visszajátszási kimenet](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-314475ab14e0.json) és [adat-élek kimenete](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-data-314475ab14e0.json).
- [Történeti mutációs visszajátszási kimenet](https://github.com/CentralInfraCore/cic-primitive-forms/blob/5531111278ec6cf78a2c5446a46b1f9c1d210524/lab/results/backtest-mutants-314475ab14e0.json).

### További feldolgozott szakirodalom

- Mokhov, A., Mitchell, N., & Peyton Jones, S. (2018). Build Systems à la Carte. *Proceedings of the ACM on Programming Languages*, 2(ICFP), Article 79. https://doi.org/10.1145/3236774.
- Mansky, S., & Gunter, E. L. (2020). Safety of a Smart Classes-Used Regression Test Selection Algorithm. *Electronic Notes in Theoretical Computer Science*, 351, 51–73. https://doi.org/10.1016/j.entcs.2020.08.004.
- Acar, U. A., Blume, M., & Donham, J. (2013). A Consistent Semantics of Self-Adjusting Computation. *Journal of Functional Programming*. https://doi.org/10.1017/S0956796813000099.
- Erdweg, S., Lichter, M., & Weiel, M. (2015). A Sound and Optimal Incremental Build System with Dynamic Dependencies. *Proceedings of OOPSLA 2015*, 89–106. https://doi.org/10.1145/2814270.2814316.

