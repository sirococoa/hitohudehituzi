"""調整用の数値。変えたら tools/bake_stages.py で正解の形を作り直す。"""

import dataclasses


@dataclasses.dataclass
class FlockConfig:
    version: int = 1            # 羊の動きの計算方法を変えたら増やす
    spacing: float = 4.0        # 描いた直後の羊の間隔(px)
    slack: float = 5.0          # 間隔がこれを超えると隣を引っ張る(px)
    fill_gap: float = 8.0       # 間隔がこれを超えると羊が増える(px)。上げると引っ張りが強く残る
    pull: float = 0.15          # 引っ張る強さ。上げると範囲外の羊もつられて動く
    flee_speed: float = 1.6     # 犬の中心での逃げる速さ(px/フレーム)
    max_step: float = 2.0       # 1フレームに動ける上限(px)。fence_radiusより小さくする
    dog_speed: float = 0.8      # 動く犬の速さ(px/フレーム)
    fence_radius: float = 3.0   # 柵の太さの半分(px)
    cut_angle: float = 60.0     # 柵の端でこの角度より鋭く折れると切れる(度)。上げると切れやすい
    settle_frames: int = 30     # このフレーム数の間、群れの形が変わらなければ判定する
    settle_shift: float = 1.5   # 形が変わっていないとみなすずれ(px)
    time_limit: int = 600       # 打ち切るまでのフレーム数
    max_sheep: int = 400        # 羊の数の上限(処理落ちを防ぐ保険)


@dataclasses.dataclass
class JudgeConfig:
    tolerance: float = 9.0      # 許容するずれ(px)。上げると易しい
    cover: float = 0.92         # 正解の線を覆う割合。下げると易しい
    inside: float = 0.92        # 正解の線の近くにいる羊の割合。下げると易しい


FLOCK = FlockConfig()
JUDGE = JudgeConfig()
