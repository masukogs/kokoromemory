# 公開前チェックリスト (0.36)

## 起動
Python 3.12 を推奨。`python -m pip install -r requirements.txt`、`python server.py`。ローカルでは http://127.0.0.1:8080/ 。これは公開URLではない。
Docker 利用時は `docker build -t kokoromemory:0.34 .`、`docker run -d --name kokoromemory --restart unless-stopped -p 127.0.0.1:8080:8080 -v kokoromemory-data:/data -e KOKORO_PUBLIC_ORIGIN=https://game.example.com kokoromemory:0.34`。例示ドメインを実際のHTTPSオリジンに置換する。HTTPSリバースプロキシから接続し、単一インスタンスで運用する。

## 運用
- `/health` のHTTP 200とJSON status=okを監視。公開前にHTTPS経由で確認する。
- DBには秘密数字・認証トークンが含まれる。公開ディレクトリに置かず、アクセスを制限する。
- バックアップは正常停止後に永続ボリュームをコピーする。復元は停止中に行い、旧データを退避してから起動する。
- 公開前にプロキシ側でリクエスト頻度・接続数を制限する。共有回線の複数参加者を考慮して調整する。
- 更新前にDBをバックアップし、旧イメージを保持する。障害時は停止して旧イメージと対応するDBを復元する。

## リリース判定（未実施項目）
- Docker実ビルドと永続ボリュームでの再起動。
- PCとiOS/Androidで2〜8人の参加、回答、並べ替え、複数投票、再戦、再接続。
- 320px幅で横スクロール、入力時のキーボード、タッチドラッグ、効果音、動きの低減設定を確認。
- HTTPS公開先で複数端末から接続し、数時間以上の連続稼働とメモリ・DB容量を観測。
- 以上を通過してから公開URLを案内する。

## 0.20 RC
期限切れの部屋への参加・再接続を拒否する。公開判定は上記未実施項目の完了まで保留。

期限切れルームは起動時および60秒間隔でも削除される。

## 0.26 検証環境
リポジトリのルートに展開し、GitHub Actionsを有効にすると `.github/workflows/verify.yml` からサーバー、Docker、ブラウザ試験を実行できる。公開は自動実行しない。耐久試験は `python endurance.py --seconds 3600`（隔離DB、8人、既定1.2秒間隔）。実機・公開環境の試験とは別扱い。ブラウザ単独試験は `pip install playwright`、`python -m playwright install chromium`、`python -m unittest -v test_browser`。既存Chromiumを使う場合は CHROMIUM_PATH を指定する。

## 0.27
耐久試験例: `python endurance.py --seconds 3600 --players 8 --traitors 3`、`python endurance.py --seconds 60 --players 2 --mode coop`。CIは1時間耐久試験を含むが未実行。ブラウザ試験の追加項目は実行結果取得まで未検証。

Ver.0.28: GitHub Actions の browser-results 成果物でブラウザ試験ログを確認する。タッチ試験はChromiumの模擬入力であり、実機試験を代替しない。

## 0.30 リリース判定
全回帰試験成功（TEST_LOG_030.txt）。20秒耐久予備試験成功（TEST_LOG_030_SHORT.txt）。75秒試験中断。外部CIの1時間耐久、Docker、ブラウザ試験結果および実機確認が揃うまで正式公開判定は保留。公開先の決定が必要。

## 0.31
非有限数への変換と不明な文字コードを拒否。全45件のPython回帰試験およびJS単体試験成功（TEST_LOG_031.txt）。外部CI・実機・公開先は未検証。

## 0.32
重複・空Originと矛盾するSec-Fetch-Siteを拒否。全46件回帰成功。外部CI・実機・1時間耐久・公開は未実施。

## 0.33
Docker CIは再起動前に2人の進行中ゲームを作成し、再起動後に両者のセッション・秘密数字・回答・フェーズを照合する。正式公開条件は RELEASE_GATE.md。

## 0.34 公開構成
Docker Compose を利用する場合は `.env.example` を `.env` にコピーし、実際のHTTPSオリジンを設定して `docker compose up -d --build` を実行する。既存の手動Docker運用から移行する場合は別ボリュームが作成されるため、停止・バックアップ・データ移行を先に行う。ホスト側8080はループバック限定。別途HTTPSリバースプロキシが必要。`docker compose down -v` は保存データを削除するため通常運用では使用しない。Compose YAML構造は検査済み、実Dockerは未検証。

## 0.35 HTTPS構成（任意）
公開用DNS名をサーバーのIPに向け、TCP 80/443（HTTP/3利用時はUDP 443も）を許可する。`.env` の KOKORO_PUBLIC_ORIGIN に実際の `https://ホスト名` を設定する（末尾スラッシュ・パスなし）。既存プロキシが80/443を使用する場合はこの構成を併用しない。
`docker compose -f compose.yaml -f compose.https.yaml up -d --build` でゲームとCaddyを起動する。Caddyが証明書を取得・更新するにはDNS・外部通信・認証局の条件を満たす必要がある。証明書用ボリュームも保持する。HTTPS経由で `/health` を確認し、複数端末でゲームを試験する。プロキシ側のレート制限は公開前に別途設定すること。実Docker・証明書発行は未検証。

## 0.36 稼働中バックアップ（任意）
SQLiteのコミット済み状態を保存する。通常の停止後バックアップも引き続き利用可能。
Docker Composeの場合（保存先は毎回異なる名前にする）:

```sh
docker compose exec -T game python backup_db.py /data/rooms.sqlite3 /data/backup-001.sqlite3
docker compose cp game:/data/backup-001.sqlite3 ./backup-001.sqlite3
chmod 600 ./backup-001.sqlite3
```

ホスト側で直接稼働している場合は `python backup_db.py rooms.sqlite3 backup-001.sqlite3`。
既存ファイルは上書きしない。バックアップには認証トークンと秘密数字が含まれるため非公開の暗号化ストレージへ退避し、コピー確認後にコンテナ側の余分なコピーを削除する。復元は必ず停止中に行い、旧DBと関連するジャーナルファイルを退避する。実Dockerでの手順検証は未実施。
