# デジタル百葉箱

Raspberry Pi Zero 2 W で SwitchBot の温湿度計2台(屋内・屋外)の Bluetooth(BLE)広告を受信し、5分ごとの平均値を SQLite に記録して、ブラウザでグラフ表示するプログラムです。

技術同人誌『デジタル百葉箱を作ってみた』で解説しているコードを公開しています。

## 構成

```
.
├── logger.py                 # BLE受信 → 5分平均 → SQLiteへ記録
├── app.py                    # FastAPI。グラフ用のデータ窓口と画面を返す
├── templates/
│   └── index.html            # グラフ画面(Chart.js)。気温・湿度・VPD、生データ/日別集計
├── tools/
│   └── dump_raw_data.py      # 指定した機器の広告データを解析せずに60秒間表示する調査用
├── systemd/
│   ├── switchbot_logger.service   # logger.py を常駐させる設定
│   └── cultivation-web.service    # app.py(uvicorn)を常駐させる設定
├── docs/
│   └── known-issues.md       # 既知の不具合・注意点
└── requirements.txt
```

## 動作環境(作者の実機、2026-12-07 確認)

| 項目 | 内容 |
| --- | --- |
| 本体 | Raspberry Pi Zero 2 W |
| OS | Raspberry Pi OS(Debian GNU/Linux 13 trixie、arm64) |
| Python | 3.13.5 |
| BlueZ | 5.82 |
| 主なパッケージ | bleak 2.1.1、fastapi 0.136.1、uvicorn 0.46.0 |
| 屋内用センサー | SwitchBot 温湿度計 |
| 屋外用センサー | SwitchBot 防水温湿度計 |

ほかの機種・版での動作は確認していません。

## 使い方

### 1. 取得とインストール

systemd の設定ファイルは `/home/pi/digital-hyakuyobako` に置く前提で書いています。

本と同じ版を使う場合は、`git clone` に `--branch book-v1.0` を付けてください。付けない場合は最新版を取ってきます。

```sh
git clone https://github.com/Yo4taka-S/digital-hyakuyobako.git /home/pi/digital-hyakuyobako
cd /home/pi/digital-hyakuyobako
python3 -m venv env
env/bin/pip install -r requirements.txt
```

### 2. MACアドレスを書き換える

公開用に MAC アドレスを `XX:XX:XX:XX:XX:XX` と `YY:YY:YY:YY:YY:YY` に伏せています。`logger.py` の `DEVICES` と `tools/dump_raw_data.py` の `TARGET_MAC` を、自分の温湿度計の MAC アドレスに書き換えてください(英字は大文字)。MAC アドレスは SwitchBot アプリの機器情報で確認できます。

```python
DEVICES = {
    "XX:XX:XX:XX:XX:XX": {"name": "Indoor", "type": "meter"},
    "YY:YY:YY:YY:YY:YY": {"name": "Outdoor", "type": "outdoor"}
}
```

- `type: "meter"`:サービスデータ(UUID `fd3d`)から読みます(屋内用)。
- `type: "outdoor"`:メーカー固有データ(会社ID 2409 = 0x0969)から読みます(屋外用)。

### 3. 手動で動かす

```sh
env/bin/python logger.py          # 記録(Ctrl+C で停止)
env/bin/uvicorn app:app --host 0.0.0.0 --port 8000   # 画面
```

ブラウザで `http://<ラズパイのホスト名またはIPアドレス>:8000/` を開きます。

### 4. 常駐させる(systemd)

ユーザー名やパスが違う場合は、先に `systemd/` の2ファイルを書き換えてください。

```sh
sudo cp systemd/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now switchbot_logger.service cultivation-web.service
```

## データベース

`cultivation_log.db`(SQLite、WALモード)に縦持ちで記録します。

| 列 | 内容 |
| --- | --- |
| timestamp | 記録時刻(`YYYY-MM-DD HH:MM:SS`、ラズパイのローカル時刻) |
| device_name | `Indoor` / `Outdoor` |
| sensor_type | `temp`(℃)/ `hum`(%RH) |
| value | 5分間の平均値(小数1桁) |

## 注意

- **認証はありません。** `--host 0.0.0.0` で起動するため、同じLANのどの機器からでも画面を開けます。インターネットに公開しないでください。
- グラフの部品(Chart.js と日付アダプタ)は jsDelivr から読み込みます。閲覧する端末がインターネットに出られないとグラフが描かれません(記録には影響しません)。
- 屋外用(防水温湿度計)の温度・湿度のバイト位置は、SwitchBot の公式仕様ではなく、[SwitchBotAPI-BLE](https://github.com/OpenWonderLabs/SwitchBotAPI-BLE/blob/latest/devicetypes/meter.md) 内の非公式・コミュニティ提供の情報によります。作者の個体ではアプリの表示と一致しましたが、比較は1回だけで、0℃未満の値は未確認です。
- VPD は気温と相対湿度から画面側で計算しています(テテンスの式。FAO-56 の式と同じ定数)。画面の目安ゾーン(0.4 / 1.2 / 1.6 kPa)は出典未確認の値です。
- そのほかの既知の不具合は [docs/known-issues.md](docs/known-issues.md) を参照してください。本の記述と合わせるため、コードは執筆時点のまま公開しています(MAC アドレスを伏せた以外は変更していません)。

## ライセンス

[MIT License](LICENSE)
