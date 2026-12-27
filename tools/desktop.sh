#!/usr/bin/env bash
# 画面のないcodespaceで、Pyxelのウィンドウをブラウザから操作できるようにする。codespace専用。
# ふだんは make sandbox や make maker から使う。
#
# 使い方: tools/desktop.sh python tools/sandbox.py  仮想画面を用意して、コマンドを実行する
#         tools/desktop.sh start                    仮想画面だけを起動する
#         tools/desktop.sh stop                     仮想画面を止める
#
# VS Codeの「ポート」タブで6080番を開き、URLの末尾に /vnc.html を付けて接続する。
# ポートは必ずPrivateのまま使う。

set -euo pipefail

SCREEN=:99
SIZE=1280x960x24
VNC_PORT=5900
WEB_PORT=6080
STATE="$HOME/.local/state/pyxel-desktop"
PASSWORD="$STATE/password"

running() {  # 記録したPIDが、今もそのプログラムか
    local pid
    pid=$(cat "$STATE/$1.pid" 2>/dev/null) || return 1
    [[ $(tr '\0' ' ' 2>/dev/null < "/proc/$pid/cmdline") == *"$1"* ]]
}

launch() {  # launch 名前 コマンド...
    local name=$1
    shift
    running "$name" && return
    setsid "$@" > "$STATE/$name.log" 2>&1 < /dev/null &
    echo $! > "$STATE/$name.pid"
}

wait_for() {  # wait_for 名前 条件のコマンド...
    local name=$1
    shift
    for _ in {1..50}; do
        "$@" 2>/dev/null && running "$name" && return
        sleep 0.1
    done
    echo "$name を起動できない。$STATE/$name.log を確認する" >&2
    stop
    exit 1
}

port_open() { (: < "/dev/tcp/127.0.0.1/$1"); }

start() {
    if [[ ${CODESPACES:-} != true ]]; then
        echo "仮想画面はcodespace専用。手元の環境では make sandbox DESKTOP=0 のように直接開く" >&2
        exit 1
    fi
    for program in Xvfb x11vnc websockify; do
        command -v "$program" > /dev/null || {
            echo "$program がない。sudo apt-get install -y --no-install-recommends xvfb x11vnc novnc websockify" >&2
            exit 1
        }
    done
    mkdir -p "$STATE"
    chmod 700 "$STATE"
    # VNCのパスワードは8文字まで有効。最初の起動時に作る
    [[ -s $PASSWORD ]] || (umask 077; python3 -c \
        'import secrets, string; print("".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(8)))' > "$PASSWORD")
    launch Xvfb Xvfb "$SCREEN" -screen 0 "$SIZE" -nolisten tcp
    wait_for Xvfb test -S "/tmp/.X11-unix/X${SCREEN#:}"
    # どちらもcodespaceの中からの接続だけを受け付ける
    launch x11vnc x11vnc -display "$SCREEN" -localhost -no6 -rfbport "$VNC_PORT" \
        -forever -shared -passwdfile "$PASSWORD"
    wait_for x11vnc port_open "$VNC_PORT"
    launch websockify websockify --web /usr/share/novnc "127.0.0.1:$WEB_PORT" "127.0.0.1:$VNC_PORT"
    wait_for websockify port_open "$WEB_PORT"
    echo "ポート $WEB_PORT の /vnc.html を開く。パスワード: $(cat "$PASSWORD")"
}

stop() {
    for name in websockify x11vnc Xvfb; do
        if running "$name"; then
            kill "$(cat "$STATE/$name.pid")"
        fi
        rm -f "$STATE/$name.pid"
    done
}

case "${1:-}" in
    "" | -h | --help) sed -n '2,10s/^# \{0,1\}//p' "$0" ;;
    start) start ;;
    stop) stop ;;
    *)
        start
        DISPLAY=$SCREEN exec "$@"
        ;;
esac
