# hitohudehituzi

Pyxel(Python用レトロゲームエンジン)で作るゲームのプロジェクト。

## ゲームの概要

未定。決まったら、ここに次の内容を書く。

- どんなゲームか(1〜2文)
- 操作方法
- 画面サイズとFPS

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

## 動作確認

- 変更したら、まず画面なし(headless)で実行し、エラーがないことと、変更した動作を確認する。
- 開発者に確認を依頼する前に、`.pyxapp` をビルドし直す。手順は pyxel-knowhow の `references/testing.md` に従う。
