# 移植ノート（開発者向け・日本語）

Fortran90版（Ver18_00）と本パッケージ（`seasadj`）の対応、移植規約、回帰テストの回し方の記録。1.xはVer16_00の移植だった。2.0では、X-13ARIMA-SEATSとの違いをなくす変更（[changes-in-2.0.md](changes-in-2.0.md)）をPython版に先に入れ、X-13と照合してから、同じ仕様でFortran版をVer17_00にした。2.1.0で加えた0以下のトレンドの補正とI/C比の計算式の選択も、同じ順で進めてVer18_00にした。利用者向けの使い方は [README.ja.md](../README.ja.md) を参照。

| 項目 | 内容 |
|---|---|
| 対応する版 | Fortran Ver18_00 ＝ `seasadj` 2.1（2.0はVer17_00、1.xはVer16_00） |
| 要件 | Python 3.10以上。**コアは標準ライブラリのみ**（依存ゼロ）。テスト実行のみ pytest |

## 検証の全体

| 照合 | 相手 | 何が分かるか | テスト |
|---|---|---|---|
| X-13ARIMA-SEATSとの照合 | X-13 Version 1.1 Build 62（独立したプログラム） | 周期12・4で、計算がX-13のX-11と同じこと | `tests/test_x13_reference.py` |
| 公開ゴールデンケース | Fortran Ver17_00の出力（Ver18_00でも全値が同じ） | どの周期でも、二つの版が同じ計算をしていること | `tests/test_golden_public.py` |
| 非公開ゴールデンケース（G1〜G7） | 同上 | 同上（実データ） | `tests/test_golden.py` |
| 人工データのテスト | なし（恒等式・同値性・エラー処理） | 下記 | そのほかの`tests/test_*.py` |

Fortran版とPython版は同じ仕様から作っているので、両者の一致は、仕様が正しいことの独立した証拠にはならない。計算の正しさの根拠はX-13との照合に置く。周期7・24などはX-13が受け付けないので、直接は比べられない。

人工データのテスト：`test_api.py`（分解の恒等式・API/ファイルモード同値性）・`test_steps.py`（10周期未満の3x9、B・C・D段階、MSRがない場合）・`test_trend_ma.py`（`trend_ma`・項目N・`--trend-ma`）・`test_nonpositive_trend.py`（0以下のトレンドの補正と`ic_ratio_method`）・`test_trend_warning.py`（ファイルモードとCSVモードの警告、項目O・`--ic-ratio-method`）・`test_cli.py`（ファイルモードとCSVモード）・`test_periods.py`（偶数・奇数周期と3モデル）・`test_boundaries.py`（最小・最大データ長と入力検証の順序）・`test_validation.py`（不正な入力の拒否）。

## X-13ARIMA-SEATSとの照合

`tests/x13_reference/` の10系列（人工の月次・四半期データと、X-13が保存した表）を照合する。系列・設定・合否基準は [tests/x13_reference/README.md](../tests/x13_reference/README.md)。

実測（2026年12月27日、Windows）：60表・6,468値のすべてが1e-10以内。最大の差は、D10〜D13が2.8e-14、重み（B17・C17）が3.7e-13。フィルターの選択・I/C比・MSRと、X7〜X10で値を置き換えたトレンド（C7・D7・D12）もすべて一致。

## 公開ゴールデンケース

`tests/golden_public/` の8ケース（人工系列とFortran Ver17_00の出力）を `tests/test_golden_public.py` が照合する。ケースの構成・期待出力の作り方・合否基準は [tests/golden_public/README.md](../tests/golden_public/README.md)。

実測（2026年12月27日、CI。`run()` 83,711値と `decompose()` 18,210値の合計101,921値）：

| OS | Python 3.10〜3.14 | 一致しない値 | 最大相対差 |
|---|---|---|---|
| windows-latest | 5セルすべて同じ | 0 | 0 |
| ubuntu-latest | 5セルすべて同じ | 567（`run()` 399、`decompose()` 168） | 2.7e-13 |

10セルすべてで、全値が1e-10以内、離散判定は一致。不一致は対数モデルの2ケース（P2・P5）だけなので、原因はOSの数学ライブラリの `exp`・`log` と推定している。

## 非公開ゴールデンケース

G1〜G7の入出力は、この公開リポジトリには**含まれない**。`tests/test_golden.py` は、そのデータが見つからない環境では自動的に skip される（`pytest.skip(..., allow_module_level=True)`）。データを持っている開発者は、それを置いた開発用のフォルダーで `python -m pytest tests/ -v` を実行する。

- G1〜G7 それぞれ：一時ディレクトリに入力をコピー → 実行 → 期待出力と比較（**参照元は読み取り専用**）
- 合否基準：数値系列は `|a−b| ≤ 1e-10 + 1e-10|b|`、埋め値（0.0／−999.0／重みの1.0）と o21 整数項目・コンソール離散値は完全一致、o20_SUM は行数のみ
- 実測（2026年12月27日、Python 3.14.2 / Windows）：7ケース全合格。Fortran Ver17_00の出力とは全値がビット単位で一致

## モジュール対応（Fortranと1:1）

| Python | Fortran | 内容 |
|---|---|---|
| `main.py` | 01_main.f90 | 処理フロー（`run()`＝ファイルI/O、`_pipeline()`＝計算本体。両方とも呼出順はFortranと同一） |
| `main.py` の `_first_half`・`_second_half` | 10_prt.f90 | B・C・D段階の前半（トレンドまで）と、B・C段階の後半（不規則変動の極端値を除き、次の段階の入力を作る） |
| `var.py` | 02_var.f90 | 定数（max_t=7300, min_t=23, rwm_term, 項目Nの値, pad_val, 警告に示す位置の上限max_pos）・ファイル名・同梱para解決（`bundled_para_dir`） |
| `reg.py` | 03_reg.f90 | read_para/read_data/det_hol・det_ao・det_ls（ファイル層＋`*_core`計算層）/check_inputs/adj_org/week |
| `wma.py` | 04_wma.f90 | wm_ave（3x3/3x5/3x9 季節加重移動平均。10周期未満の3x9の扱いを含む） |
| `st1.py` | 05_st1.f90 | mov_ave/cen_ave/Ini_SI/Ini_S/std_sf |
| `st2.py` | 06_st2.f90 | hmv_ave/fix_trend（0以下のトレンドの補正）/dev_dat/det_het（ヘンダーソンの項数）/msr_w・glb_msr・det_swm（MSR） |
| `out.py` | 07_out.f90 | o01〜o30 出力（o20/o21はラベル・桁揃えもFortranに一致）と、補正の警告（`trend_warning`はFortranでは`output_warning`） |
| `rep.py` | 08_rep.f90 | sigma_windows/judge/rep_ext（極端値の判定とSI比の置換。`judge`は不規則変動の重みにも使う）。`replace` はFortranでは `replace_ext` |
| `trb.py` | 09_trb.f90 | hend_w/hend_e/trb_cor/exp_dat（対数変換モードのバイアス補正） |
| `api.py` | — | `decompose()`／`Decomposition`（`_pipeline()` をメモリ入力で呼ぶ） |
| `cli.py` | — | コマンドライン（CSVモードとファイルモード） |
| `ftn.py` | — | Fortran意味論ヘルパー（idiv/imod/1始まり配列/重み行列読込） |

## 移植規約（厳守。変更時は必ずゴールデンテスト再実行）

1. **1始まり添字**：系列配列は長さ `max_t+1`（index 0 未使用）。Fortranの添字式を無変換で保持
2. **整数演算**：生の `//`・`%` は禁止。`ftn.idiv`（0方向切捨て）・`ftn.imod`（被除数の符号）を使う
3. **累積和の順序**：Fortranのループ順のまま、`for` で1つずつ足す。実数に `sum()`・`math.fsum()`・`statistics` を使わない。Python 3.12以降の `sum()` は浮動小数点の誤差を補正するので、3.10・3.11やFortranと最後の桁が変わる
4. **2乗は `x*x`**：`x ** 2` はOSの `pow` を呼ぶので使わない。足す順、掛ける順、かっこの位置もFortranとそろえる
5. **重みファイル**：パッケージ同梱の表（`src/seasadj/para/` の8ファイル、17桁）だけを読む。`decompose()` もファイルモードも同じで、作業ディレクトリの `para/` は無視する。Fortran版は、同じ内容の表を実行フォルダーの `para/` から読む。対数型のトレンドの補正に使う重み（`hend_w`・`hend_e`）だけは、両版とも閉形式で計算する
6. 出力の**バイト一致は仕様外**（実数は `repr` の17桁往復精度で出力、比較は数値パース）

## API層とファイルモードの分け方

- `run()`（ファイルモード）と `api.decompose()`（メモリモード）は、同じ `_pipeline()` を呼ぶ
- `reg.py` の `det_hol`・`det_ao`・`det_ls` は、ファイル読み層と計算層（`det_hol_core` など）に分けている。例外は `SeasadjError`（`AbortRun` は互換のための別名）
- パッケージング：`pyproject.toml`（PEP 639 license式・`para/*.dat` 同梱・`seasadj` コンソールスクリプト）。sdistには `tests/golden_public/` と `tests/x13_reference/` も入る
