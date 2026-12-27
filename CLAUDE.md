# hitohudehituzi

Pyxel(Python用レトロゲームエンジン)で作るゲームのプロジェクト。

## ゲームの概要

「ひとふでひつじ」。犬と柵の配置を見て、羊の群れの動きを逆算し、一筆で正解の形を作るパズル。

- **操作:** 押して、なぞって、離す(マウスとタッチ)
- **画面:** 240×320、60FPS

仕様は [docs/spec.md](docs/spec.md) にまとめている。仕様を変えたら、こちらも更新する。

## 構成

- `hitohudehituzi/`: ゲーム本体。`.pyxapp` に入るので、テストやツールを置かない
  - `config.py`: 調整用の数値。値は開発者が決める
  - `flock.py`: 羊の動きと判定。Pyxelに依存させず、問題作成ツールと共用する
  - `stages.json`: 問題。`target`(正解の形)は `tools/bake_stages.py` が書き込む
- `tools/`: 開発用のスクリプト
  - `maker.py`: 問題作成ツール。試遊して評価すると `puzzles/` に保存する
  - `sandbox.py`: 犬と柵を自由に置いて問題を作るツール。編集内容と履歴は `sandbox_model.py`
  - `generator.py`: 問題のランダム生成と、外れの除外
  - `adopt.py`: 選んだ問題をステージに加える
  - `desktop.sh`: 画面のないcodespaceで、ツールのウィンドウをブラウザから操作できるようにする
- `puzzles/`: 試遊した問題。画像は `評価_番号.png`、データは `番号.json`。サンドボックスで作った問題の画像は `m_番号.png`
- `tests/`: 画面なしのテスト

`config.py` か問題の配置を変えたら `python tools/bake_stages.py` で正解の形を作り直し、`python -m unittest discover tests` を実行する。

画面の確認は `python tests/play_check.py 出力フォルダ` で行う。全問題を実際のマウス操作で遊び、途中の画面をPNGで保存する。問題作成ツールは `python tests/maker_check.py 空のフォルダ` と `python tests/sandbox_check.py 空のフォルダ` で確認する。

## 問題を増やす手順

1. 次のどちらかで問題を作る。
   - `python tools/sandbox.py`: 自分で配置して線を描き、「問題作成」で保存する。作成済みの問題を読み込んで直すこともできる。
   - `python tools/maker.py`: ランダムな問題を試遊し、1〜5で評価する。`--dogs 1-3 --fences 1-2 --runners 1` のように数を絞れる。
2. `puzzles/` の画像を見比べて選ぶ。
3. `python tools/adopt.py 12 15` のように番号を指定して、ステージに加える。
4. 羊の動きを変えた後は、`python tools/adopt.py --check` で、保存した問題がまだ使えるかを調べる。

## スキルの使い分け

Pyxelの作業では、次の2つを参照する。

- **pyxel-knowhow:** 実際の開発で得たノウハウ。作り方の方針はこちらに従う。
- **pyxel:** 公式スキル。APIの使い方や基本的な作り方を調べるときに使う。

**両者の内容が食い違うときは、pyxel-knowhowを優先する。** たとえば、公式スキルはBotの結果を難易度の目安として扱うが、このプロジェクトではBotの結果を根拠に難易度を調整しない。難易度は開発者が調整する。

`.claude/skills/` の中は配布元からのコピーなので、直接編集しない。このプロジェクト固有のルールは、このファイルに書く。

## 開発環境

- Python 3.11以上、Pyxel 3.0.8以上を使う。devcontainerの作成時に `~/.venvs/pyxel` へ入る。
- `python` でPyxelを読み込めないときは、`~/.venvs/pyxel/bin/python` を使う。
- パッケージを追加するときは、`.devcontainer/devcontainer.json` の `postCreateCommand` にも加える。

### codespaceでウィンドウを開く

codespaceには画面がないので、`maker.py` と `sandbox.py` をそのまま実行しても、エラーは出ないが何も表示されない。`tools/desktop.sh` を付けて実行する。

```sh
tools/desktop.sh python tools/sandbox.py
tools/desktop.sh stop  # 使い終わったら仮想画面を止める
```

1. VS Codeの「ポート」タブで6080番を開き、URLの末尾に `/vnc.html` を付ける。
2. 「接続」を押し、ターミナルに表示されたパスワードを入れる。

- 6080番のポートは必ずPrivateのまま使う。仮想画面はこのプロジェクトの開発だけに使う。
- ツールは1つずつ開く。ウィンドウを動かせないので、2つ開くと重なる。
- 映像を転送するため操作が少し遅れ、音は出ない。ゲームの手触りは `index.html` で確認する。

## 動作確認

- 変更したら、まず画面なし(headless)で実行し、エラーがないことと、変更した動作を確認する。
- 開発者に確認を依頼する前に、`.pyxapp` をビルドし直す。手順は pyxel-knowhow の `references/testing.md` に従う。
