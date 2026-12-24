# 無料クラウド試験公開 (Render)

無料枠は15分無通信で休止し、再開に約1分かかる場合がある。休止・再起動・再デプロイでSQLiteの内容が失われる。永続保存を保証する正式公開ではなく試験公開として扱う。ゲーム中も予告なしの再起動があり得る。従来の永続DB構成は維持する。

1. https://github.com/new で非公開リポジトリを作成し、ZIPの展開内容（隠しファイルを含む）を登録する。DB・認証情報は登録しない。
2. https://dashboard.render.com/ にログインし、New > Blueprint でリポジトリを接続する。render.yaml を使用し、Freeであることを確認して作成する。有料リソースは作成しない。
3. 発行されたHTTPS URLを確認し、Environmentで KOKORO_PUBLIC_ORIGIN にそのURLを末尾スラッシュなしで設定する。PORTはRenderが設定する。Caddyは不要。
4. デプロイ完了後 /health を確認し、2端末で協力モード、4端末以上で裏切り者モードを確認する。休止後は新しい部屋を作成する。
5. GitHub ActionsのRelease checksを実行し結果を確認する。無料枠での永続保存保証は満たさないため正式公開判定は保留。

公式資料: https://render.com/docs/free / https://render.com/docs/your-first-deploy
