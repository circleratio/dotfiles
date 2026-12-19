# dirbackup

ディレクトリのバックアップを、daily / weekly / monthly のタイプ別に世代管理するコマンド。
変更のないファイルは前回のバックアップとハードリンクで共有するため、世代を増やしても容量をあまり使わない。

## 必要環境

- Linux（WSLを含む）または macOS
- Python 3（標準ライブラリのみ。3.13 で動作確認済み）

インストールは不要。`bin/dirbackup.py` を直接実行する。

## 使いかた

```console
$ dirbackup.py ~/work /mnt/backup/work daily
作成しました: /mnt/backup/work/daily-2026-12-19

$ dirbackup.py ~/work /mnt/backup/work daily
作成済みです: /mnt/backup/work/daily-2026-12-19 (次回は 2026-12-20 以降)
```

- 同じタイプの前回のバックアップから、daily は1日、weekly は1週間、monthly は1か月たつまでは作成しない。前回の日付は、保存先にあるバックアップの名前で判断する。
- タイプごとに判断するので、別のタイプなら同じ日にも作成できる。
- 保持数を超えた古い世代は自動で削除する。既定は daily 7、weekly 4、monthly 12で、`--keep N` で変更できる。
- 終了コードは、成功と作成済みが0、失敗または一部を保存できなかった場合が1、指定の誤りが2。

定期実行は cron に登録する。期間内は何もしないので、weekly と monthly も毎日起動してよい。PCの停止などで実行できなかった日があっても、次に起動した日に作成される。

```
0 1 * * * /path/to/bin/dirbackup.py ~/work /mnt/backup/work daily
0 2 * * * /path/to/bin/dirbackup.py ~/work /mnt/backup/work weekly
0 3 * * * /path/to/bin/dirbackup.py ~/work /mnt/backup/work monthly
```

## 復元

各世代は完全なディレクトリなので、必要なものを通常のコピーで戻す。

```console
$ cp -a /mnt/backup/work/daily-2026-12-19/report.txt ~/work/
```

## 注意

- **バックアップ内のファイルを直接編集しない。** 実体を共有する他の世代の内容も変わる。
- 保存先は、元とは別のディスクにする。
- 1つの保存先に、複数のバックアップ元を混ぜない。世代管理が混ざり、別の元のバックアップが削除される。
- 保存先がWSLの `/mnt/c` の場合、パーミッションは保持されない。また、同じ秒の中でサイズを変えずに書き換えたファイルは、変更を検出できない。

## 開発

リポジトリのルートでテストを実行する。

```console
$ python3 -B -m unittest discover -s tests -v
```

- [要求仕様](requirement.md)
- [設計](spec.md)
- [実装計画](plan.md)
