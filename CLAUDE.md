# hitohudehituzi

Pyxel(Python用レトロゲームエンジン)で作るゲームのプロジェクト。

## ゲームの概要

「ひとふでひつじ」。犬と柵の配置を見て、羊の群れの動きを逆算し、一筆で正解の形を作るパズル。

- **操作:** 押して、なぞって、離す(マウスとタッチ)
- **画面:** 240×320、60FPS

仕様は [docs/spec.md](docs/spec.md) にまとめている。仕様を変えたら、こちらも更新する。

## コマンド

よく使う操作は `make` にまとめている。一覧は `make help` で表示する。操作を増やしたら `Makefile` にも加える。

## 構成

- `hitohudehituzi/`: ゲーム本体。`.pyxapp` に入るので、テストやツールを置かない
  - `config.py`: 調整用の数値。値は開発者が決める
  - `flock.py`: 羊の動きと判定。Pyxelに依存させず、問題作成ツールと共用する
  - `title.py`: タイトル画面の「ひつじ」の文字の形
  - `stages.json`: 問題。`target`(正解の形)は `tools/bake_stages.py` が書き込む
- `tools/`: 開発用のスクリプト
  - `maker.py`: 問題作成ツール。試遊して評価すると `puzzles/` に保存する
  - `sandbox.py`: 犬と柵を自由に置いて問題を作るツール。編集内容と履歴は `sandbox_model.py`
  - `generator.py`: 問題のランダム生成と、外れの除外
  - `adopt.py`: 選んだ問題をステージに加える
  - `make_sheets.py`: `puzzles/` のJSONから画像を作る
  - `desktop.sh`: 画面のないcodespaceで、ツールのウィンドウをブラウザから操作できるようにする
- `puzzles/`: 試遊した問題。画像は `評価_番号.png`、データは `番号.json`。サンドボックスで作った問題の画像は `m_番号.png`。コミットするのはJSONだけで、画像は `make sheets` でJSONから作る
- `tests/`: 画面なしのテスト

`config.py` か問題の配置を変えたら `make bake` で正解の形を作り直し、`make test` を実行する。

画面の確認は `make check-play` で行う。全問題を実際のマウス操作で遊び、途中の画面をPNGで一時フォルダに保存する(場所は最後に表示される)。問題作成ツールは `make check-maker` と `make check-sandbox` で確認する。`make -j4 check` で、テストを含めてすべて実行する。

## 問題を増やす手順

1. 次のどちらかで問題を作る。
   - `make sandbox`: 自分で配置して線を描き、「問題作成」で保存する。作成済みの問題や、「ランダム」で作った問題を直すこともできる。数の絞り方は `make maker` と同じ。
   - `make maker`: ランダムな問題を試遊し、1〜5で評価する。`make maker ARGS="--dogs 1-3 --fences 1-2 --runners 1"` のように数を絞れる。
2. `puzzles/` の画像を見比べて選ぶ。クローンした直後など、画像がないときは `make sheets` で作る。
3. `make adopt N="12 15"` のように番号を指定して、ステージに加える。
4. 羊の動きを変えた後は、`make adopt-check` で、保存した問題がまだ使えるかを調べる。

## スキルの使い分け

Pyxelの作業では、次の2つを参照する。

- **pyxel-knowhow:** 実際の開発で得たノウハウ。作り方の方針はこちらに従う。
- **pyxel:** 公式スキル。APIの使い方や基本的な作り方を調べるときに使う。

**両者の内容が食い違うときは、pyxel-knowhowを優先する。** たとえば、公式スキルはBotの結果を難易度の目安として扱うが、このプロジェクトではBotの結果を根拠に難易度を調整しない。難易度は開発者が調整する。

`.claude/skills/` の中は配布元からのコピーで、このリポジトリでは管理しない(`.gitignore` で除外)。直接編集しない。新しい環境では、使う前に配布元から入れ直す。このプロジェクト固有のルールは、このファイルに書く。

## 開発環境

- Python 3.11以上、Pyxel 3.0.8以上を使う。devcontainerの作成時に `~/.venvs/pyxel` へ入る。
- `python` でPyxelを読み込めないときは、`~/.venvs/pyxel/bin/python` を使う。
- パッケージを追加するときは、`.devcontainer/devcontainer.json` の `postCreateCommand` と、`.github/workflows/test.yml` にも加える。

### codespaceでウィンドウを開く

codespaceには画面がないので、`maker.py` と `sandbox.py` を直接実行しても、エラーは出ないが何も表示されない。`make sandbox`、`make maker`、`make game` は、画面のないcodespaceでだけ、自動で仮想画面(`tools/desktop.sh`)を使う。手元の環境では、ふつうのウィンドウで開く。

```sh
make sandbox            # 自動で選ぶ
make sandbox DESKTOP=0  # 仮想画面を使わない
make sandbox DESKTOP=1  # 仮想画面を使う(codespaceだけ)
make stop               # 使い終わったら仮想画面を止める
```

1. VS Codeの「ポート」タブで6080番を開き、URLの末尾に `/vnc.html` を付ける。
2. 「接続」を押し、ターミナルに表示されたパスワードを入れる。

- 6080番のポートは必ずPrivateのまま使う。仮想画面はこのプロジェクトの開発だけに使う。
- ツールは1つずつ開く。ウィンドウを動かせないので、2つ開くと重なる。
- 映像を転送するため操作が少し遅れ、音は出ない。ゲームの手触りは `index.html` で確認する。

## 動作確認

- 変更したら、まず画面なし(headless)で実行し、エラーがないことと、変更した動作を確認する。
- GitHubにpushすると、GitHub Actionsが `make check` を実行する。
- `v1.0.0` のようなタグをpushすると、GitHub Pagesで公開される(`release.yml`)。開発者の指示なしにタグをpushしない。
- 開発者に確認を依頼する前に、`.pyxapp` をビルドし直す。手順は pyxel-knowhow の `references/testing.md` に従う。
