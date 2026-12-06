# Lietotāja ceļvedis

Latvian-Dictationapp pārvērš latviešu runu tekstā tieši jūsu datorā. Internets nav vajadzīgs, un ne audio,
ne teksts netiek nekur sūtīts.

## Pirmā palaišana

1. Palaidiet **Latvian-Dictationapp** no izvēlnes Start (vai Ubuntu lietotņu saraksta).
2. Apakšējā joslā redzams statuss. Pēc dažām sekundēm parādās **„Gatavs · GPU (…)”**.
   Ja redzams **„CPU”**, programma strādā arī bez videokartes, tikai lēnāk.
3. Ja tiek piedāvāts **„Atjaunot diktātu?”**, programma iepriekš tika aizvērta negaidīti (piem., strāvas zudums).
   Izvēlieties **Jā**, lai atgūtu tekstu.

## Diktēšana programmas logā

1. Nospiediet **● Ierakstīt** (vai **F9**) un runājiet dabiskā tempā.
2. Teksts parādās pēc katras īsas pauzes (apmēram 0,7 s).
3. Nospiediet **■ Apturēt**. Tekstu var labot logā tāpat kā jebkurā redaktorā.
4. **Kopēt** (Ctrl+Shift+C) ieliek tekstu starpliktuvē. **Ievietot** (Ctrl+Enter) to ielīmē programmā,
   kas bija aktīva pirms šī loga (piem., slimnīcas informācijas sistēmā).
5. **Jauns diktāts** saglabā pašreizējo tekstu sarakstā **Pēdējie** un notīra logu.

Zem pogām ir plāna **mikrofona skaļuma josla**. Ierakstot tā rāda:

| Krāsa | Nozīme |
|---|---|
| zaļa | skaļums labs |
| dzeltena | par klusu – runājiet tuvāk mikrofonam vai palieliniet tā skaļumu |
| sarkana | par skaļu – skaņa kropļojas, attāliniet mikrofonu |
| pelēka | ieraksts nenotiek |

Joslu var paslēpt: *Skats → Mikrofona skaļuma josla* (noņemiet ķeksīti).

Ierakstot apakšējā joslā labajā pusē redzams arī īss vērtējums, piem., **„Mikrofons: labi”** vai
**„Mikrofons: trokšņains fons”**.

**Trokšņu slāpēšana** (*Rīki → Iestatījumi*) noņem dūkoņu un pastāvīgu fona troksni (ventilators,
kondicionieris, dators). Runu tā nemaina. Iespējas: *Izslēgta*, *Viegla (ieteicama)*, *Stipra (trokšņainā
telpā)*. Pēc noklusējuma tā ir izslēgta: ieslēdziet to tikai tad, ja telpā ir pastāvīgs fona troksnis.
Ja pēc ieslēgšanas atpazīšana kļūst sliktāka, izvēlieties *Izslēgta*.

## Diktēšana teksta vidū un vārda aizstāšana

- **Ievietot teikumu vidū:** noklikšķiniet vietā, kur jāparādās tekstam, un nospiediet **● Ierakstīt**.
  Teksts tiek ievietots tur, atstarpes un lielie burti tiek salikti automātiski.
- **Aizstāt vārdu ar balsi:** iezīmējiet vārdu (dubultklikšķis) un nospiediet **● Ierakstīt**. Pasakiet pareizo
  vārdu un nospiediet **■ Apturēt**. Ja neko nepasakāt, iezīmētais vārds paliek.
- **Aizstāt vārdu ar tastatūru:** iezīmējiet vārdu un ierakstiet pareizo.

### „Atcerēties?”

Pēc vārda aizstāšanas virs teksta var parādīties josla, piem., **Atcerēties? „sveno” → „sfeno”**:

- **Atcerēties labojumu** – turpmāk programma šo vārdu labos automātiski.
- **Pievienot vārdnīcai** – pareizais vārds tiek pievienots jūsu vārdnīcai.
- **Nē** – nekas netiek saglabāts. Josla pazūd arī pati pēc 20 sekundēm.

Nekas netiek saglabāts bez jūsu klikšķa. Josla netiek rādīta, ja vārds nomainīts pret pavisam citu
(piem., „kreisā” → „labā”), jo tas nav atpazīšanas kļūdas labojums. Saglabāto var izdzēst
*Rīki → Medicīniskā vārdnīca*.

## Neskaidri vārdi (dzeltens / sarkans fons)

Vārdi, par kuriem runas modelis nebija pārliecināts, tiek iezīmēti ar ļoti gaišu fonu:

| Fons | Nozīme |
|---|---|
| nav | parasts vārds |
| gaiši dzeltens | modelis nebija drošs – pārbaudiet |
| gaiši sarkans | iespējama kļūda – noteikti pārbaudiet |

Iezīmējums pazūd, tiklīdz vārdu labojat. Tas netiek kopēts vai ielīmēts citās programmās. Turiet peli virs
vārda, lai redzētu paskaidrojumu. Izslēgt: *Skats → Iezīmēt neskaidros vārdus*.

Svarīgi: modelis dažreiz kļūdās arī pārliecināti, tāpēc vārds bez fona nav garantēti pareizs.
Teksts vienmēr jāizlasa.

## Pēdējie diktāti

Nospiediet pogu **Pēdējie** (vai *Fails → Pēdējie diktāti*). Labajā pusē parādās:

- **Pēdējie diktāti** – pēdējie 5 teksti. Tie tiek saglabāti automātiski, kad nospiežat **Jauns diktāts**,
  aizverat programmu vai pēc avārijas.
- **Saglabātie** – teksti, kurus paturat ilgāk.

| Darbība | Kā |
|---|---|
| Turpināt diktātu | dubultklikšķis vai **Atvērt**. Pašreizējais teksts vispirms tiek saglabāts pēdējos. |
| Paturēt ilgāk | **Saglabāt** (pārvieto uz „Saglabātie”) |
| Dzēst vienu | **Dzēst** |
| Dzēst visus | **Dzēst visus…** |

Pēdējie diktāti pēc noklusējuma tiek automātiski izdzēsti pēc 7 dienām; saglabātie paliek, līdz tos izdzēšat.
Skaitu un termiņu var mainīt *Rīki → Iestatījumi*. Visi teksti glabājas tikai šajā datorā.

## Diktēšana jebkurā programmā (Ctrl+Alt+Space)

1. Novietojiet kursoru vietā, kur jāparādās tekstam (piem., atzinuma laukā).
2. Nospiediet **Ctrl+Alt+Space** un diktējiet. Programma ieraksta fonā.
3. Vēlreiz nospiediet **Ctrl+Alt+Space**. Teksts tiek ielīmēts kursora vietā.

Latviešu tastatūras izkārtojumā Ctrl+Alt darbojas kā AltGr. Ja īsinājumtaustiņš traucē rakstīt garumzīmes,
nomainiet to sadaļā *Rīki → Iestatījumi* (piem., uz `<f9>`).

Ubuntu ar Wayland: īsinājumtaustiņš tiek iestatīts GNOME iestatījumos instalēšanas laikā. Ja automātiskā
ielīmēšana nav pieejama, teksts paliek starpliktuvē, un to ielīmē ar Ctrl+V.

## Balss komandas

| Sakiet | Rezultāts |
|---|---|
| punkts | . |
| komats | , |
| jautājuma zīme / izsaukuma zīme | ? / ! |
| kols / semikols | : / ; |
| domuzīme / defise / slīpsvītra | – / - / / |
| atvērt iekavas / aizvērt iekavas | ( / ) |
| atvērt pēdiņas / aizvērt pēdiņas | " |
| jauna rindiņa | jauna rinda |
| jauna rindkopa | tukša rinda starp rindkopām |
| dzēst pēdējo vārdu | izdzēš pēdējo vārdu |
| dzēst pēdējo teikumu | izdzēš pēdējo teikumu |
| atsaukt | atceļ pēdējo atpazīto fragmentu |

Pēc punkta, jautājuma vai izsaukuma zīmes un jaunas rindas nākamais vārds sākas ar lielo burtu.
Pēc noklusējuma pieturzīmes liek tikai jūsu komandas. To var mainīt *Iestatījumos*.

Piemērs. Sakiet: *„plaušu lauki bez svaigām infiltratīvām izmaiņām punkts sirds ēna normas robežās punkts”*.
Rezultāts: „Plaušu lauki bez svaigām infiltratīvām izmaiņām. Sirds ēna normas robežās.”

## Skaitļi un mērvienības

Skaitļus ar mērvienībām programma raksta ciparos:

| Sakiet | Rezultāts |
|---|---|
| trīs komats pieci centimetri | 3,5 cm |
| trīs reiz divi milimetri | 3 x 2 mm |
| divi līdz trīs centimetri | 2–3 cm |
| divdesmit pieci procenti | 25 % |
| L četri L pieci | L4-L5 |
| Th divpadsmit | Th12 |

Skaitlis starp diviem skaitļiem pateiktais „komats” ir decimālkomats. Mazi skaitļi bez mērvienības paliek vārdos
(„divi mezgli”). To var izslēgt *Iestatījumos*.

## Veidnes

Sakiet, piemēram, **„veidne krūškurvis norma”**, un tiek ievietots viss normas atradnes teksts.
Veidnes var rediģēt un pievienot: *Rīki → Medicīniskā vārdnīca → Veidnes*. Katra veidne sākas ar rindu
`## frāze`, zem tās ir ievietojamais teksts.

## Runāt, turot taustiņu (vai kājas pedāli)

*Iestatījumos* laukā „Runāt, turot taustiņu” ierakstiet, piem., `<f8>`. Turiet F8 nospiestu un runājiet;
atlaižot teksts tiek ievietots aktīvajā programmā. USB kājas pedāļi parasti darbojas kā šāds taustiņš.

## Medicīniskā vārdnīca (mani vārdi un labojumi)

*Rīki → Medicīniskā vārdnīca* vai *Rīki → Iestatījumi → Mani vārdi un labojumi…*:

- **Mani vārdi:** ierakstiet terminu augšējā lodziņā un nospiediet **Pievienot** (vai Enter). Atzīmējiet
  ķeksīti pie svarīgākajiem (tos modelis „dzird” vispirms). Lai dzēstu, iezīmējiet un nospiediet
  **Dzēst iezīmēto**. Termini palīdz arī atjaunot garumzīmes (piem., „skembains” → „šķembains”).
- **Labojumi:** ja programma regulāri kļūdās vienā vārdā, nospiediet **Pievienot rindu** un ierakstiet
  kreisajā kolonnā, ko programma raksta, labajā – kā jābūt.
- **Balss komandas:** saraksts un faila atrašanās vieta.

Beigās nospiediet **Save**. Failus rediģēt nav vajadzīgs.

*Rīki → Iestatījumi → Vārdnīcas* ieslēdz specialitāšu vārdnīcas (pēc noklusējuma: radioloģija).

## Iestatījumi

| Iestatījums | Ieteikums |
|---|---|
| Runas modelis | **Precīzs (q8_0)**. „Mazāk atmiņas (q5_0)” tikai tad, ja videokartē ir mazāk par 4 GB atmiņas. |
| Izmantot videokarti | Ieslēgts. Ja GPU nav pieejams, programma pati pārslēdzas uz CPU. |
| Mikrofons | Izvēlieties galvas mikrofonu vai diktēšanas mikrofonu, ja tāds ir. |
| Pauze teksta izvadei | 700 ms. Palieliniet, ja teikumi tiek sadalīti pārāk bieži. |
| Ekrāns | Skaļuma josla un neskaidro vārdu iezīmēšana; abus var izslēgt. |
| Pēdējo diktātu skaits / automātiski dzēst | 5 / pēc 7 dienām. |

## Padomi labākai precizitātei

- Runājiet skaidri, tuvu mikrofonam, klusā telpā.
- Starp teikumiem ieturiet īsu pauzi; teksts parādīsies ātrāk.
- Retus terminus pievienojiet vārdnīcai ar `*`.
- Atkārtotas kļūdas labojiet ar tabulu *Labojumi*.

## Problēmu novēršana

| Problēma | Risinājums |
|---|---|
| Statusā „CPU”, lai gan ir NVIDIA karte | Atjauniniet NVIDIA draiveri un restartējiet programmu. |
| Nekas netiek atpazīts | Pārbaudiet mikrofonu *Iestatījumos*; skaļuma josla zem pogām kustas, kad runājat. |
| Ctrl+Alt+Space nedarbojas | Iespējams, cita programma to izmanto. Nomainiet īsinājumtaustiņu *Iestatījumos*. |
| Teksts netiek ielīmēts | Teksts vienmēr ir starpliktuvē: ielīmējiet ar Ctrl+V. |
| Ātruma un atmiņas pārbaude | *Palīdzība → Sistēmas pārbaude*. Rezultātu nokopējiet ar „Kopēt rezultātu”. |

Žurnālfaili: `%APPDATA%\Latvian-Dictationapp\logs` (Windows) vai `~/.local/share/Latvian-Dictationapp/logs` (Ubuntu).

## Privātums

- Programma nesazinās ar internetu.
- Audio fragmenti tiek īslaicīgi saglabāti diskā tikai līdz to atpazīšanai (avārijas gadījumam) un pēc tam izdzēsti.
- Pēdējo diktātu (pēc noklusējuma 5) un saglabāto diktātu teksti glabājas tikai jūsu lietotāja mapē.
  Pēdējie tiek izdzēsti automātiski (pēc noklusējuma pēc 7 dienām). **Pēdējie → Dzēst visus…** izdzēš visus.
- Izdzēstie teksti datubāzes failā tiek pārrakstīti, tos nevar atgūt.
