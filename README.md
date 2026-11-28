# Number Place

GitHub Universe 2026 バッジ（[badger/home](https://github.com/badger/home)）で動くナンバープレース（9×9 の数字パズル）アプリ「Number Place」です。

## 構成

```text
badge/apps/number_place/  バッジに入れるアプリ本体（badger/home と同じ配置）
├── __init__.py           画面・操作・保存（エントリポイント）
├── board.py              盤面ロジック（メモ・矛盾判定・Undo/Redo）
├── puzzles.py            問題の読込と対称変換
├── store.py              保存データの検証と統計
├── icon.png / README.md
└── assets/*.txt          難易度別の問題データ（各 300 問）
tools/gen_puzzles.py      問題生成・難易度判定（PC 用、CPython）
tests/test_number_place.py 単体テスト（pytest）
docs/SPEC.md              仕様書
```

## バッジへのインストール

1. バッジを USB 接続し、RESET をダブルタップするなどして USB ディスクモード（`BADGER` ボリューム）にします。
2. `badge/apps/number_place` フォルダを、ボリューム内の `apps/` にフォルダごとコピーします。
3. 取り出して再起動すると、メニューに「Number Place」が表示されます。

詳しい手順は badger/home の `hardware/USB_SERIAL.md` を参照してください。ブラウザシミュレータ（https://badger.github.io/editor ）でも試せます。

## 開発

```bash
python3 -m pytest tests                         # 単体テスト
python3 tools/gen_puzzles.py --verify           # 収録問題の検証
python3 tools/gen_puzzles.py --count 300        # 問題の再生成（数分）
```
