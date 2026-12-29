# 運用メモ

## ライセンスのテスト

`license_id` には `accepted_values` のテストを掛けてあります。Japan Food Facilities が商用利用を認めないライセンスの取得元を追加すると、未知の表記として NULL になり、ビルドが止まります。

## 取り下げ

`permit_i2fas` は、これだけを公開カタログから外せるように別のテーブルにしてあります。

1. `dbt_project.yml` の `publish_i2fas` を `false` にし、`models/food/mart/permit_i2fas.fdl.yml` と
   `models/food/raw/raw_permit_i2fas.fdl.yml` を消して main に入れる（無効にしたモデルの説明が残ると
   説明の検査が止まる）。Sync のビルドが冒頭で `raw_permit_i2fas` と
   `permit_i2fas` をカタログから落とし（`macros/drop_withdrawn_i2fas.sql`）、落とした状態で公開する
2. 1 の Sync が終わったら、`permit_i2fas` を含むバージョンのデータを消す。`datapackage.json` に公開先（`fdl:publish`）を
   書いたフォルダで、[fdl v2](https://github.com/queria-io/fdl/releases) を使う

   ```bash
   fdl log                                              # バージョンの一覧
   fdl withdraw <バージョン>... -m "<理由>"             # 消すファイルの一覧だけを出す
   fdl withdraw <バージョン>... -m "<理由>" --yes       # 消す
   ```

   v1 の形式のファイル（`refs/` と `versions/`、そこからだけ参照されるデータファイル）は残るので、公開先で別に消す。

1 の Sync が終わる前に 2 を流すと、公開中のカタログが参照するファイルを消して読めない時間ができます。
順番を入れ替えないでください。
