# 食品営業許可・届出の施設一覧

全国の食品営業許可・届出の施設一覧（飲食店・喫茶店・菓子製造業・食肉販売業など約 147 万件）を、SQL で検索・集計・地図表示できるテーブルにしたデータセットです。

## 出典と利用条件

[Japan Food Facilities](https://food.japan-facilities.com/) が配布している全件 CSV を毎週取得し直しています。Japan Food Facilities は、自治体・都道府県・厚生労働省が公開する食品営業許可・届出のオープンデータを集め、共通の列に統一して配布しています。

- データ全体に 1 つのライセンスがあるのではなく、取得元ごとにライセンスが違います。各行の `source` 列が取得元、`license` 列がそのライセンス、`license_id` 列がライセンス ID です（版の表記が無い CC BY は `CC-BY`）
- Japan Food Facilities の提供条件では、商用・非商用を問わず、アプリ・Web サービス・分析・再配布に利用できます。取得元のライセンスはすべて CC BY・公共データ利用規約・CC0 で、非商用に限るものはありません
- 全件 CSV から取得した行の出典表示は [Japan Food Facilities の出典・ライセンス表示](https://food.japan-facilities.com/attribution.html)にあります。使うときは、使った取得元の出典と、Japan Food Facilities と Queria が加工したものであることを書いてください
- `permit_i2fas` の出典は「[食品衛生申請等システム](https://i2fas.mhlw.go.jp/faspub/IO_S010303.do)」（厚生労働省）です
- Queria は、全件 CSV を取得元によって 2 つのテーブルに分け、業種名の番号の除去、ライセンス表記の正規化、日本の範囲外の座標の除去、ジオメトリの付与を行っています

## 自治体から直接取得する台帳

次の 27 自治体から CSV・Excel を直接取得します。全件 CSV に同じ取得元の行があれば除外します。出典は各自治体の台帳で、Queria が加工しています。`food.permit` の `source_url` は取得したファイルの URL、`fetched_at` は日本時間の取得日です。全件 CSV 由来の行では全件 CSV の URL と取得日が入ります。

| 掲載ページ | ライセンス |
|---|---|
| [福井県](https://www.pref.fukui.lg.jp/doc/dx-suishin/opendata/list_11.html)（[利用条件](https://www.pref.fukui.lg.jp/doc/dx-suishin/opendata/index.html#odl2)） | CC BY 4.0 |
| [沖縄県](https://data.bodik.jp/dataset/470007_syokuhin) | CC BY 4.0 |
| [岐阜県](https://gifu-opendata.pref.gifu.lg.jp/dataset/c11222-058)（[利用条件](https://www.pref.gifu.lg.jp/page/75247.html)） | CC BY 4.0 |
| [川崎市](https://www.city.kawasaki.jp/350/page/0000093741.html) | CC BY 4.0 |
| [横須賀市](https://data.bodik.jp/dataset/142018_00_18_syokuhin_all) | CC BY 4.0 |
| [秋田市](https://www.city.akita.lg.jp/kurashi/kenko/1005368/1010019/1017339.html) | CC BY 4.0 |
| [大津市](https://www.city.otsu.lg.jp/soshiki/021/1441/od/02594.html)（[利用条件](https://odcs.bodik.jp/252018/tos/)） | CC BY 4.0 |
| [長崎県](https://data.bodik.jp/dataset/420000_foodbusinesslicense) | CC BY 4.0 |
| [渋谷区](https://city-shibuya-data.opendata.arcgis.com/items/e68f41ebfa5f4ea490ca9af701d44e02)（[利用条件](https://www.arcgis.com/sharing/rest/content/items/e68f41ebfa5f4ea490ca9af701d44e02?f=json)） | CC BY |
| [富山県](https://ckan.tdcp.pref.toyama.jp/dataset/syokuhin) | CC0 1.0 |
| [高松市](https://opendata.smartcity-takamatsu.jp/ckan/dataset/licensed_food_business_facility_list)（[利用規約](https://opendata.smartcity-takamatsu.jp/odp/tos/)） | CC BY 4.0 |
| [大分市](https://www.city.oita.oita.jp/o095/kenko/hoken/20220908.html) | CC BY 2.1 JP |
| [福山市](https://data.city.fukuyama.hiroshima.jp/dataset/licensed_food) | CC BY |
| [富山市](https://opdt.city.toyama.lg.jp/dataset/seikatsu-eisei01)（[利用規約](https://opdt.city.toyama.lg.jp/pages/terms)） | CC BY 4.0 |
| [青森市](https://www.city.aomori.aomori.jp/shisei/jouhokoukai/opendata/1006170/1006184.html) | CC BY 4.0 |
| [岐阜市](https://gifu-opendata.pref.gifu.lg.jp/dataset/c212016-072) | CC BY 2.0 |
| [吹田市](https://www.city.suita.osaka.jp/shisei/1018811/1017120/1017164/1017170.html) | CC BY 4.0 |
| [枚方市](https://www.city.hirakata.osaka.jp/0000023479.html) | CC BY 2.1 JP |
| [奈良市](https://www.city.nara.lg.jp/soshiki/97/10411.html) | CC BY 2.1 JP |
| [宇都宮市](https://catalog.city.utsunomiya.tochigi.jp/dataset/4b5cae93-4640-4b4e-87bb-a5e18042366c) | CC BY |
| [静岡市](https://data.bodik.jp/dataset/86a8d652-beb2-41b7-8da6-f9245e04217d) | CC BY |
| [三重県](https://data.bodik.jp/dataset/796b84b4-c197-44bd-b852-664a8a423676) | CC BY 4.0 |
| [佐世保市](https://data.bodik.jp/dataset/571df2fc-f781-4a2c-b9d7-09e1637b15fe) | CC BY 4.0 |
| [大分県](https://data.bodik.jp/dataset/440001_food_business) | CC BY 4.0 |
| [埼玉県](https://portal-pref-saitama.hub.arcgis.com/pages/opendatacatalog)（新法・旧法、[利用規約](https://opendata.pref.saitama.lg.jp/pages/terms)） | 公共データ利用規約 1.0 |
| [越谷市](https://www.city.koshigaya.saitama.jp/kurashi_shisei/fukushi/hokenjo/shokuhin/20160401.html)（[利用条件](https://opendata.pref.saitama.lg.jp/resources/2715)） | 公共データ利用規約 1.0 |
| [藤沢市](https://www.city.fujisawa.kanagawa.jp/seiei/shokuhineisei/opendatabase.html)（法人・個人、[利用規約第 3 項](https://www.city.fujisawa.kanagawa.jp/documents/13230/riyoukiyaku20250401.pdf)） | CC BY 4.0 |

- 取得には curl を使います。ファイルの選び方と列の対応は [pipelines/facilities.py](pipelines/facilities.py) にあります
- 施設名・屋号と施設所在地は台帳の施設欄から読み、空欄は NULL にします。営業者名や営業者住所は使いません
- Japan Food Facilities の全件 CSV のうち、鹿児島県・鹿児島市・高崎市・福島市・豊田市の 5 つの取得元は、施設名の欄に営業者の氏名・法人名が入っています。`name` と `name_kana` を NULL にしています
- `food.permit` の `permit_type` は大分県と藤沢市で「許可」です。埼玉県と越谷市は区分の明示がないため、終了年月日があれば「許可」、空欄なら許可番号欄に値があっても「届出」と推定します。他の取得元は NULL です
- 許可番号がない場合、施設番号や届出管理番号は代入しません。許可年月日がない台帳では許可開始日、三重県では初許可日、藤沢市では施行日、横須賀市では初施行日、大分市の届出では届出日を使います
- 施設の市区町村列があれば `city_raw` に残します。`city` はこの列を優先し、次に所在地の先頭を都道府県別の市区町村名と照合します。郡名の有無にかかわらず町村名を返します。所在地に別の都道府県が明記されていれば、所在地の都道府県を使います。市区の台帳で市区名が省略された場合は公開元の市区名を使い、判別できない場合は「不明」にします
- 市区町村名の照合には、Queria の [address_br](https://queria.io/datasets/queria/address_br) の `addresses.cities`（デジタル庁の[アドレス・ベース・レジストリ](https://dataset.address-br.digital.go.jp/)、[利用規約](https://www.digital.go.jp/policies/base_registry_address_tos)）を取得時に読みます。政令指定都市は市単位です。埼玉県の旧台帳にある北埼玉郡川里村は[合併後の鴻巣市](https://www.city.kounosu.saitama.jp/uploaded/attachment/7751.pdf)として扱います

## テーブル

1 行が許可・届出 1 件で、同じ施設が複数の業種で許可を持つと複数行になります。

| テーブル | 内容 | 行数 |
| --- | --- | ---: |
| `food.permit` | 自治体・都道府県が公開した分（83 の取得元） | 753,350 |
| `food.permit_i2fas` | 厚生労働省 食品衛生申請等システムのオープンデータ由来 | 719,811 |

行数は 2026 年 12 月 26 日に取得したファイルの集計値です。

## 使い方

日野市の許可・届出を業種ごとに数える:

```sql
SELECT business_type, count(*) AS permits
FROM (
  SELECT prefecture, city, business_type FROM japan_facilities.food.permit
  UNION ALL
  SELECT prefecture, city, business_type FROM japan_facilities.food.permit_i2fas
)
WHERE prefecture = '東京都' AND city = '日野市'
GROUP BY business_type
ORDER BY permits DESC;
```

## 収録範囲の注意

- 自前で施設一覧を公開していない自治体の区域は `permit_i2fas` にしかありません。千葉・岡山・高知・和歌山・茨城・宮城・島根の各県は `permit` に行が無く、新潟・佐賀・宮崎の各県も `permit` には他県の取得元に入っている数十行以下しかありません。全国を見るときは 2 つのテーブルを `UNION ALL` してください
- `permit_i2fas` には、掲載に賛同した事業者の施設だけが含まれます
- 取得元ごとに収録の範囲が違います。`source` が「東京都（保健医療局）食品関係営業許可台帳」の行は許可だけで届出を含まず、許可番号・許可日・有効期限も空です。都の台帳を届出や許可日まで含めて使うときは `metro_tokyo.public_health_centers.food_establishments` を使ってください
- [埼玉県の一覧](https://www.pref.saitama.lg.jp/a0708/syokuhini-ichiran/ichiran-top.html)は、さいたま市・川越市・川口市・越谷市を除きます。越谷市は市の一覧から取得します。藤沢市の一覧は自動車営業を含み、短期許可を除きます
- 許可日は一部の取得元で全行が空です（行の多いものは大阪市、東京都の台帳、神戸市、鹿児島県）。値があるのは `permit` で約半数、`permit_i2fas` で半分強の行なので、許可日で絞ると多くの行が落ちます
- 許可番号は、`permit` では一部の取得元で全行が空、`permit_i2fas` では 4 割強の行が空です
- 業種名の表記は取得元ごとに違います（「飲食店営業」「飲食店営業(一般飲食店)」など）。業種で絞るときは `LIKE '飲食店営業%'` のように前方一致にしてください
- 沖縄県・長崎県・渋谷区の全件表には届出も含まれます。沖縄県では営業届にも許可番号があり、長崎県では施設名や所在地が非公開の行もあります。富山県の許可開始日・終了日には原表どおり 2999 年の値があります
- 廃業した施設や許可期限の切れた施設も残っています。廃業日の列がある台帳（沖縄県・長崎県・渋谷区・富山県・大分県）は、記載のある廃業日を `closed_date` に入れています。営業中の施設に絞るときは `closed_date IS NULL` を条件に加えてください
- 全件 CSV 由来の市区町村名は Japan Food Facilities が正規化したもので、政令指定都市の区は市にまとめ、郡名は外しています。都道府県・市区町村を特定できなかった行は「不明」です

## 値の修正

| 修正日 | 対象 | 原因 | 影響件数 |
| --- | --- | --- | ---: |
| 2026-12-27 | `food.permit` の `name`（鹿児島県・鹿児島市・高崎市・福島市・豊田市の 5 つの取得元） | 全件 CSV の施設名の欄に、営業者の氏名・法人名が入っていた。NULL に直した | 37,652 |

## 座標の注意

- 緯度経度の多くは Japan Food Facilities が住所から付与した参考値で、各自治体が提供したものではありません
- 大分県の緯度経度は、県が所在地から機械的に変換した値です
- `geocoding_level` は住所から座標を付与したときの正規化レベルで、3 は町字の代表点、8 は街区・住居番号・地番（親番を含む）の代表点です。`lat` が入っていて `geocoding_level` が NULL の行は、元データの座標をそのまま使っています。`lat` が NULL の行は座標がありません
- 日本の範囲外の座標は NULL にしています

`food.permit` で緯度経度がそろわず所在地がある場合、[Queria の geocoder](https://geocoder.queria.io/) で補います。必要に応じて都道府県・市区町村を補った所在地だけを重複なく 25 件ずつ送ります。元の座標がそろっている行と `permit_i2fas` は対象外です。

返された座標の精度（`coordinates_level`）が町・丁目・小字なら 3、街区・住居番号・地番・親番なら 8 にします。都道府県や市区町村の代表点、精度不明の点は使いません。代表点は建物の位置を保証しません。

補完座標は「アドレス・ベース・レジストリ」（デジタル庁）などを加工したものです。[座標の出典と利用条件](https://github.com/queria-io/geocoder)も確認してください。

## ライセンス

このリポジトリのコードのライセンスは [MIT](LICENSE.md) です。データには適用されません。データの利用条件は、出典の説明を確認してください。

## 住所の座標変換に使う認証

main の Sync は GitHub OIDC で geocoder 専用の短期トークンを取得します。ローカルで座標を補うときだけ `QUERIA_API_KEY` を設定してください。公開しない Build では住所を外部に送らず、元データにない座標は空欄のままにします。
