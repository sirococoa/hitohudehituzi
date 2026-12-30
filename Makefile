# 使い方は make help で表示する。

PYTHON ?= $(or $(wildcard $(HOME)/.venvs/pyxel/bin/python),python3)

# ウィンドウの出し方。auto: 画面のないcodespaceでだけ仮想画面を使う / 1: 使う / 0: 使わない
DESKTOP ?= auto
ifeq ($(DESKTOP),auto)
  USE_DESKTOP := $(if $(DISPLAY)$(WAYLAND_DISPLAY),0,$(if $(filter true,$(CODESPACES)),1,0))
else ifneq ($(filter 0 1,$(DESKTOP)),)
  USE_DESKTOP := $(DESKTOP)
else
  $(error DESKTOP は auto、1、0 のどれかにする)
endif
WINDOW := $(if $(filter 1,$(USE_DESKTOP)),tools/desktop.sh )

.DEFAULT_GOAL := help
.PHONY: help sandbox maker game stop adopt adopt-check sheets bake sprites package site release \
        test check check-play check-maker check-sandbox

help: ## この一覧を表示する
	@awk -F ':.*## ' '/^[a-z-]+:.*## / { printf "  make %-14s %s\n", $$1, $$2 }' Makefile
	@echo
	@echo '  ツールへの指定: make maker ARGS="--dogs 1-3 --fences 1-2"'
	@echo '  仮想画面:       DESKTOP=1 で使う、DESKTOP=0 で使わない(指定なしなら自動。今は$(if $(WINDOW),使う,使わない))'

sandbox: ## 犬と柵を自由に置いて問題を作る
	$(WINDOW)$(PYTHON) tools/sandbox.py $(ARGS)

maker: ## ランダムな問題を試遊して評価する
	$(WINDOW)$(PYTHON) tools/maker.py $(ARGS)

game: ## ゲーム本体をウィンドウで遊ぶ
	$(WINDOW)$(PYTHON) hitohudehituzi/main.py

stop: ## 仮想画面を止める
	tools/desktop.sh stop

adopt: ## 問題をステージに加える (例: make adopt N="12 15")
	$(if $(strip $(N)),,$(error 問題の番号を指定する。例: make adopt N="12 15"))
	$(PYTHON) tools/adopt.py $(N) $(ARGS)

adopt-check: ## 保存した問題がまだ使えるかを調べる
	$(PYTHON) tools/adopt.py --check

sheets: ## 問題の画像をJSONから作る (全部作り直すなら ARGS=--all)
	$(PYTHON) tools/make_sheets.py $(ARGS)

bake: ## 正解の形を作り直す
	$(PYTHON) tools/bake_stages.py

sprites: ## 絵のPNGを作り直す
	$(PYTHON) tools/make_sprites.py

package: ## ブラウザで遊ぶための .pyxapp を作る
	$(PYTHON) -m pyxel package hitohudehituzi hitohudehituzi/main.py

site: package ## 公開するファイルを _site/ にまとめる
	mkdir -p _site
	cp index.html hitohudehituzi.pyxapp _site/

release: ## タグを付けてGitHub Pagesに公開する (例: make release V=v1.0.0)
	@echo '$(V)' | grep -qxE 'v[0-9]+\.[0-9]+\.[0-9]+' || { echo "バージョンを指定する。例: make release V=v1.0.0"; exit 1; }
	@test "$$(git branch --show-current)" = main || { echo "mainで実行する"; exit 1; }
	@test -z "$$(git status --porcelain)" || { echo "コミットしていない変更がある"; exit 1; }
	git fetch origin main
	@test "$$(git rev-parse HEAD)" = "$$(git rev-parse FETCH_HEAD)" || { echo "GitHubのmainと違う。先にpushかpullをする"; exit 1; }
	git tag $(V)
	git push origin $(V)

test: ## ユニットテストを実行する
	$(PYTHON) -m unittest discover tests

check: test check-play check-maker check-sandbox ## 画面なしの確認をすべて実行する (-j4 で並列)

check-play check-maker check-sandbox: check-%:
	$(PYTHON) tests/$*_check.py "$$(mktemp -d)"
