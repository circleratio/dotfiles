# dirbackup 実装計画

設計は [spec.md](spec.md) を参照。ステップ1から順に進める。2と3は互いに依存しないが、4は両方に依存する。

| # | やること | 完了条件 |
|---|---|---|
| 1 | 引数の解析、パスの検証、終了コード | 引数とパスの異常系テストが通る |
| 2 | 保存先の能力の調査、変更判定、ファイルとツリーの保存 | 保存と能力差のテストが通る |
| 3 | バックアップの列挙、ローテーション、ツリーの削除 | ローテーションのテストが通る |
| 4 | ロック、実行間隔の判定、一時名からの確定、失敗時の後始末 | 実行間隔、排他、書き込み失敗のテストが通る |
| 5 | 手動動作確認 | 下記のコマンドが期待どおりに動く |
| 6 | README の作成 | 使いかたの例が実際の出力と一致する |
| 7 | 最終確認 | テストが全件成功し、要求仕様の各項目を満たす |

## テストの実行

```console
$ python3 -B -m unittest discover -s tests -v
```

## 手動動作確認

保存先をLinux側のディスクと `/mnt/c` の両方にして、次を確認する。

```console
$ bin/dirbackup.py SRC DEST daily     # 作成、終了コード0
$ bin/dirbackup.py SRC DEST daily     # 作成済み、終了コード0
$ bin/dirbackup.py SRC DEST weekly    # 作成、変更のないファイルは daily と同じ i ノード
$ mv DEST/weekly-<今日> DEST/weekly-<6日前>
$ bin/dirbackup.py SRC DEST weekly    # 作成済み、終了コード0
$ mv DEST/weekly-<6日前> DEST/weekly-<7日前>
$ bin/dirbackup.py SRC DEST weekly    # 作成、終了コード0
$ bin/dirbackup.py SRC SRC/sub daily  # エラー、終了コード2
$ bin/dirbackup.py --keep 0 SRC DEST daily  # エラー、終了コード2
```
