---
name: ppt-translate
description: 日本語の PowerPoint（.pptx）を英語に翻訳し、元のレイアウト・図形・書式を保ったまま英語版 .pptx を作る。訳文がはみ出さないよう PowerPoint で実測しながら文字サイズを自動調整し、画像で目視確認まで行う。「pptを英語に翻訳して」「このスライドを英訳して」「英語版の資料を作って」等の指示で使う。
---

# PowerPoint 日本語→英語翻訳

元の .pptx の XML を直接書き換えて翻訳する。スライドを作り直さないため、図形・画像・配置・色はそのまま残る。

## 前提

- Windows に PowerPoint がインストールされていること（画像化と文字サイズの実測に COM を使う。LibreOffice は不要）
- Python に `lxml` が入っていること
- 一時ファイルは scratchpad に作る（以下 `$W`）。元ファイルは変更しない
- スクリプトは `.claude/skills/ppt-translate/scripts/` にある（以下 `$S`）

## 手順

### 1. 抽出

```bash
python "$S/extract.py" "<元>.pptx" "$W"
```

- `$W/unpacked/` に展開し、日本語を含む段落の重複なし一覧を `$W/src.json` に出力する
- ノート・SmartArt・グラフに日本語があれば WARNING が出る。apply.py はスライド本文しか扱わない。ノートは手順 7、SmartArt は手順 5 の smartart.py で訳す。グラフは個別に対応する

### 2. 元スライドを画像で確認

```powershell
& "$S\render.ps1" -Deck "<元>.pptx" -OutDir "$W\orig" -Prefix o
```

日本語を含むスライドの画像を見て、枠の大きさ、縦書きの有無、ラベルの狭さを把握する。訳の長さを決める判断材料にする。

### 3. 翻訳辞書の作成

`$W/tr.json` に `{"原文段落": "訳文", ...}` を書く。キーは src.json の文字列と完全に一致させる。

翻訳方針:
- 英語は日本語より長くなる。特に図中のラベル・見出し・吹き出しは簡潔に訳す（例: 静脈産業 → "Recycling"、自動車部品 → "Auto parts"）
- タイトルは Title Case にする。文末に句点は付けない
- 年度は "FY2024"、期間は "FY2026–" のように書く
- 全角記号を残さない。「・」は "• " か "- "、「①」はそのままでもよいが全角括弧・全角コロンは半角にする
- 2段落に分かれたラベル（例: 「蓄電池の」「CFP/DD」）は、段落ごとに訳を割り振って自然な英語になるようにする
- 組織名・固有名詞は公式英語名を使う（自工会 → JAMA、経産省 → METI、ウラノス・エコシステム → Ouranos Ecosystem）
- 社内メモのスライドがあっても、指示がなければ翻訳対象に含める

### 4. 適用と再パック

```bash
python "$S/apply.py" "$W" "$W/out.pptx"            # 欧文フォントは既定で Arial
```

- 段落ごとに、訳文を最初の run に入れて書式を引き継ぎ、残りの run と改行は削除する
- 欧文フォントを Arial に変える。Meiryo UI の英字は幅が広く、はみ出しの主な原因になる。`--latin-font ""` で変えずに残せる
- 縦書き（eaVert）は英字を 90° 回した縦書き（vert）に変える
- 辞書に無い段落があればエラーで一覧を出すので、tr.json に追加して再実行する

### 5. はみ出しの自動調整

```powershell
& "$S\fit.ps1" -Orig "<元>.pptx" -In "$W\out.pptx" -Out "$W\fit.pptx"
```

- 図形ごとに、訳文の高さが元の図形（または元の文字）の高さに収まるまで 1pt ずつ縮める（下限 7pt）。最初に小数のサイズを切り下げるので、結果は必ず整数の pt になる
- 縮める量は図形ごとに違うので、同じ役割の文字（タイトル、冒頭の本文、カード見出しなど）がスライド間でばらつく。手順 6 で必ずそろえる
- 「図形をテキストに合わせる」の枠は下の要素に食い込むため、元のサイズに固定する
- 縮めた図形と縮小幅が出力される

続けて、fit.ps1 が扱わない横方向の問題を順に直す（入出力のファイル名は前の出力を次の入力にする）:

```powershell
& "$S\fixwrap.ps1"  -In "$W\fit.pptx"  -Out "$W\fit2.pptx"                    # 単語の途中の改行がなくなるまで縮める
& "$S\fitwidth.ps1" -Orig "<元>.pptx" -In "$W\fit2.pptx" -Out "$W\fit3.pptx"  # 元より 25% 超広い／スライド外に出る文字を縮める（元の 70% まで）。収まらない折り返しなしの枠は折り返しを有効にする
& "$S\fitbox.ps1"   -Orig "<元>.pptx" -In "$W\fit3.pptx" -Out "$W\fit4.pptx"  # 元が枠内に収まっていた折り返しなしの文字を、枠内に戻るまで縮める（元の 60% まで）
```

- 最後にもう一度 fixwrap.ps1 をかける。`STILL BROKEN` と出た図形は極小ラベルなので `WordWrap = 0` に戻す
- SmartArt に日本語があるときは `python smartart.py in.pptx out.pptx smartart.json` で訳す（`{"断片": "訳"}`。SmartArt は run 単位の断片なので、つなげて英文になるよう割り振る）

### 6. 文字サイズの統一

```powershell
& "$S\roles.ps1"    -Orig "<元>.pptx" -In "$W\fit4.pptx" -Csv "$W\roles.csv"   # タイトルと冒頭の本文（タイトル下の幅広いボックス）の元／現在のサイズ
& "$S\unify.ps1"    -Orig "<元>.pptx" -In "$W\fit4.pptx" -Out "$W\u1.pptx" -Csv "$W\roles.csv" [-Titles titles.json]
& "$S\siblings.ps1" -Orig "<元>.pptx" -In "$W\u1.pptx"   -Out "$W\u2.pptx"     # スライド内の同じ種類の図形をそろえる
```

- unify.ps1 はタイトルを 22pt（元 28pt は 24pt）、冒頭の本文を 15pt（元 24pt は 21pt）にそろえる。収まらない冒頭の本文だけ個別に縮めて例外として出力するので、訳を短くして 15pt に収める
- タイトルが 22pt に収まらないものは、訳を短くした版を titles.json（`{"スライド番号": "短いタイトル"}`）に書いて渡す。短くしたタイトルは報告に表で載せる
- siblings.ps1 は、元の文字サイズ・図形の種類・大きさが同じ図形の組を、組の最小サイズにそろえる。ただし最大の 75% より小さくはしない（外れ値に引きずられないため）

### 7. マスター・レイアウト・ノートの翻訳

```bash
python "$S/apply_extra.py" in.pptx out.pptx tr_extra.json
```

- スライドマスター・レイアウト・ノートの日本語段落を tr_extra.json で置き換える（フッターの法人名、秘密度ラベル、「目次」「ありがとうございました」など）。辞書に無い段落は missing として出る
- 「マスター タイトルの書式設定」などのプレースホルダー文は PowerPoint 英語版の標準表記にする（Click to edit Master title style など）

### 8. 画像内の日本語

- 画像に埋め込まれた日本語（他資料の図、新聞記事、書籍の表紙など）は書き換えられないので、英語の注記を重ねる
- `imgnotes.ps1 -In in.pptx -Out out.pptx -Json notes.json`（`{"スライド番号": "[EN] 要旨"}`）。注記は画像の下端に重ね、下に余白があれば画像の下へ移す
- 注記には画像の要旨と主なラベルの訳を書く。同じ内容の英語版の図が他スライドにあれば「see slide N」と書く

### 9. 目視確認と個別調整

```powershell
& "$S\render.ps1" -Deck "$W\u2.pptx" -OutDir "$W\r" -Prefix t
python -I "$S\sheet.py" "$W\r" t "$W\sheets" <スライド数>   # 4枚ずつの一覧画像
```

翻訳したスライドを全部見る。自動調整では直らない、よくある問題と対処:

| 症状 | 対処 |
|---|---|
| 狭いラベルで単語の途中で改行（"Semicond uctors"） | `WordWrap = 0` にして、BoundWidth が枠内に収まるまで縮める。または訳を短くする |
| 幅の狭いテキストボックスで行数が増え、下のロゴなどに重なる | 中心を保ったまま幅を広げる（`WordWrap = 0`、`Width = BoundWidth + 20`） |
| 同じ種類の要素（カード見出し・キャプション）の文字サイズがばらつく | グループ内の最小サイズにそろえる |
| タイトルや冒頭の本文のサイズがスライドごとに違う | 全スライドのタイトルを最小サイズにそろえる。冒頭の本文も同じ役割のものは最小サイズにそろえる |
| 訳が長すぎて 7pt でも収まらない | tr.json の訳を短くし、手順 4 からやり直す |
| 表がスライドの下にはみ出す | 全セルを 1pt ずつ縮め、行の高さを 1 にして詰め直す。人名は「名 / 姓」の2行にすると写真と重ならない |
| 日本語の語句の下に引いた赤線（コネクタ）が英文の位置とずれる | コネクタを消し、該当する英語の語句に文字の下線（赤）を付ける |
| 左に縦に並んだロゴと、リスト本文の各項目の行がずれる | 元と同じ行数になるまで縮め、行間（SpaceWithin）を広げて元の高さに合わせる |
| 本文の行の右にある小さな注記と、伸びた本文が重なる | 注記を本文の行末の右へ移す |
| 表の中の文字（理事一覧など）は Find で置き換わらない | `Table.Cell(r,c).Shape.TextFrame.TextRange` を個別に処理する |

個別調整は PowerShell の COM で書く。次のヘルパーを使うと書きやすい:

```powershell
$app = New-Object -ComObject PowerPoint.Application
$p = $app.Presentations.Open("$W\fit.pptx", $false, $false, $false)
function Flat($shapes) { foreach ($s in $shapes) { if ($s.Type -eq 6) { Flat $s.GroupItems } else { $s } } }
function Find($slide, $prefix) { foreach ($s in (Flat $p.Slides.Item($slide).Shapes)) { if ($s.HasTextFrame -and $s.TextFrame2.HasText -and $s.TextFrame2.TextRange.Text.StartsWith($prefix)) { return $s } } }
function MinSize($shape) { ($shape.TextFrame2.TextRange.Runs() | ForEach-Object { $_.Font.Size } | Measure-Object -Minimum).Minimum }
function SetSize($shape, $sz) { foreach ($r in $shape.TextFrame2.TextRange.Runs()) { $r.Font.Size = $sz } }
# ... adjustments ...
$p.SaveAs("$W\final.pptx"); $p.Close(); $app.Quit()
```

調整したスライドだけを `render.ps1 -Slides 4,7` で描き直して確認する。図形の名前・位置・サイズを調べるには `dump.ps1 -In deck.pptx -Slides 4,7` を使う。

### 10. 最終チェックと保存

```bash
python "$S/check.py" "$W/final.pptx"     # 日本語の残りを確認
```

- 構造の検証には、anthropic-skills:pptx スキルの `scripts/office/validate.py <final> --original <元>` を使う
- 元ファイルと同じフォルダに、英語のファイル名に `_EN` を付けて保存する（例: `261203_G7_Critical_Minerals_Traceability_Workshop_EN.pptx`）

## 注意

- `slide_text.py` などを Windows のコンソールに出力すると cp932 で文字化けする。`PYTHONIOENCODING=utf-8` を付けてファイルに書き出す
- fit.ps1 は図形を順番で対応付ける。apply.py の後でスライドや図形を追加・削除すると対応がずれる
- render.ps1 は日本語を含むパスのファイルを開けないことがある。ASCII 名のコピー（例: `$W\orig.pptx`）を作ってそれを使う
- ロゴ（経済産業省、デジタル庁など）の文字は注記の対象にしない
- 大量の段落（数百以上）は src.json を 300 件ずつに分けて訳し、最後にマージする。キーに特殊な空白（U+2003、U+00A0）を含む段落は、空白を正規化して照合し直す
- 報告には次を含める: 出力ファイルのパス、文字サイズを縮めた主な箇所、確認してほしい訳語（業界用語の意訳など）、翻訳していない箇所
