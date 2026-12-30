# ひとふでひつじ

犬と柵の配置を見て羊の群れの動きを逆算し、一筆で正解の形を作るパズルゲームです。[Pyxel](https://github.com/kitao/pyxel)(Python用レトロゲームエンジン)で作っています。

ゲームのルールと仕様は [docs/spec.md](docs/spec.md) にあります。

## 環境の設定

### GitHub Codespaces

1. GitHubのリポジトリのページで「Code」→「Codespaces」から作成します。必要なものは自動で入ります。
2. ターミナルで確認します。
   ```sh
   make test
   ```

codespaceには画面がないので、ツールのウィンドウはブラウザに表示します。手順は[ブラウザでウィンドウを開く](#ブラウザでウィンドウを開くcodespace)を見てください。

### 手元のPC

`make` とPython 3.11以上が必要です。Pyxelを次の場所に入れると、`make` が自動で使います。

```sh
python3 -m venv ~/.venvs/pyxel
~/.venvs/pyxel/bin/pip install 'pyxel>=3.0.8' 'Pillow>=10'
make test
```

別の場所のPythonを使うときは、`make test PYTHON=/path/to/python` のように指定します。

### クローンした後に

- **問題の画像:** リポジトリにはJSONだけを入れています。画像は `make sheets` で作ります。
- **Claude Codeのスキル:** `.claude/skills/` はリポジトリに含めていません。使う場合は配布元から入れます。

## 開発の流れ

### 問題を増やす

1. **作る:** どちらかのツールで作ります。結果は `puzzles/` に保存されます。
   ```sh
   make sandbox   # 自分で配置する。ランダムに作って手直しもできる
   make maker     # ランダムな問題を試遊して、1〜5で評価する
   ```
2. **選ぶ:** `puzzles/` の画像を見比べます。左から配置、正解、回答です。
   - `評価_番号.png`: `make maker` で作った問題
   - `m_番号.png`: `make sandbox` で作った問題
3. **ステージに加える:** 番号を指定します。
   ```sh
   make adopt N="12 15"
   ```
4. **遊んで確認する:** [ゲームを遊ぶ](#ゲームを遊ぶ)の手順で確かめます。
5. **コミットする:** `puzzles/` のJSONと `hitohudehituzi/stages.json` をコミットします。

### ゲームを変更する

1. コードや数値を変えます。変えたものによって、続けて次を実行します。

   | 変えたもの | 実行すること |
   |---|---|
   | `hitohudehituzi/config.py` の数値、羊の動き(`flock.py`) | `make bake` の後に `make adopt-check` |
   | `stages.json` の配置や `answer`(想定する描き方) | `make bake` |
   | `tools/make_sprites.py` の絵 | `make sprites` |

2. 画面なしで確認します。
   ```sh
   make -j4 check
   ```
3. 実際に遊んで確認し、コミットします。仕様が変わったら `docs/spec.md` も直します。

### ゲームを遊ぶ

1. `make package` で `hitohudehituzi.pyxapp` を作ります。コードを変えるたびに作り直します。
2. VS CodeのLive Previewなど、サーバー経由で `index.html` を開きます。ファイルを直接開くと、ブラウザの制限で動きません。

`make game` でもウィンドウで遊べます。codespaceでは映像の転送で操作が少し遅れるので、手触りは `index.html` で確かめてください。

### リリースする

ゲームはGitHub Pagesの https://sirococoa.github.io/hitohudehituzi/ で公開します。`main` にpushしただけでは、公開中のゲームは変わりません。

1. 変更を `main` にコミットしてpushし、テストの成功を確かめます。
2. バージョンを決めて実行します。
   ```sh
   make release V=v1.0.0
   ```
3. タグがpushされ、GitHub Actionsがテスト、ビルド、公開を順に行います。テストに失敗すると公開しません。進み具合は「Actions」タブで見られます。
4. 公開されたページで遊んで確かめます。

バージョンは、毎回新しい番号にします。問題のある版を公開したときは、`git revert` で変更を取り消し、次の番号でもう一度リリースします。

最初の公開の前に、GitHubのリポジトリの「Settings」で次の2つを設定します(一度だけ)。

- 「Pages」の「Source」を「GitHub Actions」にする。
- 「Environments」の「github-pages」で、「Deployment branches and tags」に、タグの規則 `v*` を加える。初期設定では `main` からしか公開できないためです。

## makeの使い方

`make` だけを実行すると、一覧が出ます。

### ウィンドウを開くもの

| コマンド | 内容 |
|---|---|
| `make sandbox` | 犬と柵を自由に置いて問題を作る |
| `make maker` | ランダムな問題を試遊して評価する |
| `make game` | ゲーム本体を遊ぶ |
| `make stop` | 仮想画面を止める(codespaceだけ) |

`make sandbox` と `make maker` は、ランダムに作る問題の犬と柵の数を絞れます。範囲(`1-3`)でも、1つの数(`1`)でも指定できます。

```sh
make maker ARGS="--dogs 1-3 --fences 1-2 --runners 1"
```

| 指定 | 内容 | 指定しないとき |
|---|---|---|
| `--dogs` | 動かない犬の数 | `1-3` |
| `--fences` | 柵の数 | `0-2` |
| `--runners` | 動く犬の数 | `0-1` |
| `--seed` | 同じ問題を同じ順に出すための番号 | 毎回変わる |
| `--out` | 保存先のフォルダ | `puzzles/` |

### 問題とデータ

| コマンド | 内容 |
|---|---|
| `make adopt N="12 15"` | `puzzles/` の問題をステージの末尾に加える。なぞるだけで解けるなどの注意点がある問題は加えない(`ARGS=--force` を付けると加える) |
| `make adopt-check` | 保存した全問題が、今の羊の動きでも使えるかを調べる |
| `make sheets` | 画像がない問題の画像を、JSONから作る。`ARGS=--all` で全部作り直す |
| `make bake` | 全ステージの正解の形とインクの上限を計算し直し、`stages.json` に書き込む |
| `make sprites` | `tools/make_sprites.py` から絵を作り直す。`assets/` のPNGを直接直した内容は上書きされる |
| `make package` | ブラウザで遊ぶための `.pyxapp` を作る |
| `make site` | 公開するファイルを `_site/` にまとめる |
| `make release V=v1.0.0` | タグを付けてGitHub Pagesに公開する |

### 確認

| コマンド | 内容 |
|---|---|
| `make test` | ユニットテスト |
| `make check-play` | 全ステージを自動で操作して遊ぶ |
| `make check-maker` | `make maker` のツールを自動で操作する |
| `make check-sandbox` | `make sandbox` のツールを自動で操作する |
| `make check` | 上の4つをすべて実行する。`make -j4 check` で並列に実行する |

GitHubにpushすると、GitHub Actionsが `make check` を自動で実行します。結果はリポジトリの「Actions」タブで見られます。

`check-` の付くものは、途中の画面を一時フォルダにPNGで保存します。場所は最後に表示されます。

`ALSA` や `Failed to initialize audio device` は、音声デバイスがない環境で出るメッセージです。無視して構いません。

## ブラウザでウィンドウを開く(codespace)

1. `make sandbox` などを実行します。ターミナルにパスワードが表示されます。
2. VS Codeの「ポート」タブで6080番を開きます。一覧になければ追加します。
3. URLの末尾に `/vnc.html` を付け、「接続」を押してパスワードを入れます。
4. 使い終わったら、ターミナルで `Ctrl+C` を押してツールを止め、`make stop` で仮想画面を止めます。

- **ポートは必ずPrivateのまま使ってください。** Publicにすると、URLを知っている人が接続を試せるようになります。
- ツールは1つずつ開いてください。2つ開くと、ウィンドウが重なります。
- 音は出ません。

仮想画面は、画面のないcodespaceでだけ自動で使います。手元のPCでは、ふつうのウィンドウで開きます。`make sandbox DESKTOP=0` で使わない、`DESKTOP=1` で使うように指定もできます(`DESKTOP=1` はcodespaceだけ)。

## フォルダの構成

| 場所 | 内容 |
|---|---|
| `hitohudehituzi/` | ゲーム本体。`.pyxapp` に入る |
| `tools/` | 問題作成などの開発用ツール |
| `puzzles/` | 作った問題 |
| `tests/` | 画面なしのテスト |
| `docs/spec.md` | 仕様書 |
