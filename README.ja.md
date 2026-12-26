# seasadj

X-11の手順を任意周期に一般化した季節調整（周期変動分離）パッケージ。日次データの
曜日周期なら `period=7`、時次データの日周期なら `period=24`、その他任意の周期長を指定
できる — X-13ARIMA-SEATSのX-11コアは周期12と4（月次・四半期データ）しか受け付け
ないが、本パッケージはそのすき間を埋める。

[English README](README.md)

**感想を募集しています：** 手元のデータで試したら、結果を教えてください（[試行した結果や改善点を教えてもらえませんか](#試行した結果や改善点を教えてもらえませんか)）。

## なぜこのパッケージが必要か

季節調整の標準ツールはX-13ARIMA-SEATSだが、そのX-11コア部分は月次（周期12）・
四半期（周期4）専用にハードコードされている。日次データの週周期、時次データの
日周期など、その型に収まらない実データが増えている。

本パッケージはX-11の手順を分解する：外れ値調整・休日調整・水準シフト調整・予測延長部分は、X-13ARIMA-SEATSなどのRegARIMA事前調整に任せる（すでに十分な実績がある）。周期に縛られるX-11コア部分——移動平均・季節フィルターの自動選択・極端値の置換——を本パッケージで再実装し、周期長をパラメータとして扱う。X-11の判定規則の一部は月次の値のまま使っている（[アルゴリズム](#アルゴリズム)参照）。

## 関連ソフトウェア

| ツール | 扱える周期 | 備考 |
|---|---|---|
| X-13ARIMA-SEATS（およびR言語の `seasonal` などのラッパー） | X-11コアは12と4 | 月次・四半期データの標準。`seasadj` は事前調整にこれを利用する |
| JDemetra+ 3.x の修正X-11（Rパッケージ `rjd3highfreq`） | 任意（365.25のような非整数を含む）。複数の季節パターンも可 | 月次より細かいデータ向けの修正X-11。RとJavaが必要。古典的な、トレンド・季節フィルターのデータに基づく自動選択は持たない |
| STL／MSTL（例：`statsmodels`） | 任意。MSTLは複数周期を同時に扱える | Loess平滑化に基づく、別の分解方式 |
| Rパッケージ `dsa` | 日次データ | 日次系列の季節・曜日調整（OllechのDSA手法） |
| `seasadj` | 1回の実行で整数の周期1つ | 周期をパラメータにした古典的X-11の手順。純Python |

`seasadj` は、12や4以外の周期で、古典的なX-11の手順——季節・トレンドフィルターの
自動選択を含む——を、追加の依存なしにPythonだけで使いたい人向けである。非整数の
周期や複数の季節パターンを同時に持つデータには、JDemetra+ 3.x や MSTL のほうが
適している。なお `seasadj` は、フィルター選択の規則を月次の閾値のまま全周期に
適用している（[アルゴリズム](#アルゴリズム)参照）。
周期12での結果はX-13ARIMA-SEATSに近いが、完全には一致しない。違いは
[docs/api.md](docs/api.md#differences-from-x-11-as-implemented-in-x-13arima-seats)（英語）にまとめている。

参考文献：Webel, K. and Smyk, A. (2024), "Seasonal Adjustment of
Infra-Monthly Time Series with JDemetra+", *Journal of Official Statistics*
40(4), 783–828；Webel, K. (2026), "Some thoughts on modified X-11 seasonal
adjustments for time series with complex seasonality", Deutsche Bundesbank
Discussion Paper 32/2026；Ollech, D. (2021), "Seasonal Adjustment of Daily
Time Series", *Journal of Time Series Econometrics* 13(2), 235–264；
Cleveland, R. B., Cleveland, W. S., McRae, J. E. and Terpenning, I. (1990),
"STL: A Seasonal-Trend Decomposition Procedure Based on Loess", *Journal of
Official Statistics* 6(1), 3–73；Bandara, K., Hyndman, R. J. and Bergmeir, C.
(2025), "MSTL: A Seasonal-Trend Decomposition Algorithm for Time Series with
Multiple Seasonal Patterns", *International Journal of Operational Research*
52(1), 79–98.

## 特徴

- 乗法型・加法型・対数変換型の3つの分解モード
- 対数変換型は Thomson & Ozaki (2002) のトレンドバイアス補正を内蔵
- SI比を用いた異常値対応（X-11 extreme value replacement）
- MSR（moving seasonality ratio）による季節フィルター（3x3/3x5/3x9）の自動選択
- ヘンダーソン移動平均の項数自動選択（9・13・23項）
- 依存ゼロ（標準ライブラリのみ）

## インストール

Python 3.10以降が必要。

```bash
pip install seasadj
```

新しいWindows PCでは、`python` コマンドがMicrosoft Storeへのショートカットに
すぎない場合がある。`python --version` が `Python 3.12.x` のような版番号を表示
しなければ、先に <https://www.python.org/downloads/> からPythonを入れる。

`pip install seasadj` で入るのはプログラム本体だけである。README・チュートリアル・
APIリファレンスはGitHub（<https://github.com/seasadj-project/seasadj>）で読む。

## クイックスタート

系列をCSVファイル（観測値の列が1つ。ヘッダ・日付列はあってもなくてもよい）に
入れて、次を実行する：

```bash
pip install seasadj
seasadj data.csv --period 7
```

入力と同じ場所に `data_seasadj.csv` が書き出される。列は
`date,observed,prior_adjusted,trend,seasonal,irregular,adjusted`（`date` は
入力に日付列があればそのまま写す。見出しとしてのみ使い、解釈も計算への利用も
しない）。あわせて実行の要約が表示される。`--period` は季節周期の長さ（日次
データの曜日周期なら7）。オプション：

| オプション | 既定値 | 内容 |
|---|---|---|
| `--period N` | 必須 | 季節周期の長さ |
| `--column NAME\|INDEX` | 最終列 | 観測値の列（ヘッダ名または0始まりの列番号） |
| `--date-column NAME\|INDEX` | 先頭列 | ラベル列。出力の見出しにのみ使う |
| `--no-header` | | 先頭行をヘッダではなくデータとして扱う |
| `--first-position N` | `1` | 先頭値の周期内位置 |
| `--model {multiplicative,additive,log}` | `multiplicative` | 分解モデル |
| `--seasonal-ma {3,5,9}` | `3` | 初期の季節移動平均の項数 |
| `--sigma LOW UPPER` | `1.5 2.5` | 極端値置換のシグマ限界 |
| `--no-replace-extreme` | | 極端値置換をオフにする |
| `-o, --output PATH` | `<入力>_seasadj.csv` | 出力先（`-` で標準出力） |
| `--quiet` | | 標準エラー出力への要約を抑止する |

予測延長や休日・外れ値・水準シフトの調整はCSVモードでは使えない。これらが必要
な場合は、Python APIか下記のファイルモードを使う。

入力できるのは予測延長を含めて最大7,300点。時次データ（`--period 24`）なら304日分
（7,296点）が目安で、それより長い系列は短く切ってから実行する。

`--first-position` は、変える理由がなければ既定値の1のままでよい。日付列は見出しと
してコピーされるだけで、周期内の位置（曜日など）をそこから推定することはなく、
`--first-position` は通常、分解結果を変えない（まれな例外は下記APIリファレンスの
`first_position` を参照）。

## 3つの使い方

| インターフェース | こんなとき |
|---|---|
| **CSVモード** — `seasadj data.csv --period 7` | CSVファイルがあり、結果もCSVで欲しい。最も手軽 |
| **Python API** — `decompose(data, period)` | Pythonで作業している。または予測延長・休日／外れ値／水準シフトの調整・診断値が必要 |
| **ファイルモード** — `seasadj <作業ディレクトリ>` | Fortran版からの移行。またはFortran版の中間出力ファイルが必要 |

初めて使う場合は、1つの系列を最初から最後まで扱う[チュートリアル](docs/tutorial.md)（英語）
を参照。3つのインターフェースすべての完全なリファレンスは
[docs/api.md](docs/api.md)（英語）にある。

## Python API

```python
import math
from seasadj import decompose

# 周期7の仮想系列
data = [100 + 0.05 * i + 20 * math.sin(2 * math.pi * i / 7) for i in range(400)]

result = decompose(data, period=7)

print(result.trend[:5])      # 傾向循環変動
print(result.seasonal[:5])   # 季節変動
print(result.adjusted[:5])   # 季節調整済み系列
print(result.irregular[:5])  # 不規則変動
```

`decompose()` は `trend`・`seasonal`・`adjusted`・`irregular` の各系列（すべて
普通のlist）と、元の `observed` 系列・診断値をまとめた `Decomposition` を返す。
乗法型・対数変換型では `prior_adjusted ≈ trend * seasonal * irregular`、
加法型では `prior_adjusted ≈ trend + seasonal + irregular` が成り立つ。

乗法型・対数変換型は `data`（および渡す場合は `forecast`）が正値であることを
要求する。満たさない場合は `decompose()` が `SeasadjError` を送出する。加法型
はゼロ・負値を受け付ける。

## Examples

[examples/](examples/) には、Arita (2022)（下記Citation参照）の曜日周期
季節調整分析を、公開データのみを使って再現する例がある。合成データで手順を
一つずつ説明したものは[チュートリアル](docs/tutorial.md)（英語）を参照。

## 試行した結果や改善点を教えてもらえませんか

seasadjは公開して間もないパッケージです。使った方からの報告が何よりの助けになります。特に次の報告を歓迎します。

- **月次・四半期以外の周期をもつ手元の系列**：曜日周期の日次データ、日周期の時次データなど、X-13ARIMA-SEATSでは扱えない系列で利用した結果。動いたか、分解の結果は妥当に見えるか教えて頂けると助かります。
- **他のツールとの比較**：月次・四半期ならX-13ARIMA-SEATS、ほかにSTL・MSTL、JDemetra+など、今使っているものとの比較を頂けると嬉しいです。違いがある情報は、一致と同様に、今後の改善の参考になります。
- **インストールと文書**：`pip install`と[クイックスタート](#クイックスタート)が手元の環境で動いたか教えてください。分かりにくい箇所はなかったか、教えて頂けると改善につながります。

**報告の方法：** GitHubのIssueを開き、テンプレートを選んでください——[不具合報告](https://github.com/seasadj-project/seasadj/issues/new?template=bug_report.yml)、[比較・利用の報告](https://github.com/seasadj-project/seasadj/issues/new?template=usage_report.yml)、[質問](https://github.com/seasadj-project/seasadj/issues/new?template=question.yml)。連絡先はIssueだけです。日本語でも英語でも構いません。

データそのものを出す必要はないです。系列の説明と主な数値だけでも十分です。機密データは投稿しないでください。コードの変更を提案する方法などは[CONTRIBUTING.md](CONTRIBUTING.md)を参照してください。

## X-13ARIMA-SEATSによる入力の準備

`decompose()` は、休日・外れ値・水準シフトの調整が済んだデータ（またはこれらの
要因を直接引数として渡す。下記API仕様を参照）と、任意で予測延長系列を想定して
いる。これらを得る通常の方法は、X-13ARIMA-SEATSでのRegARIMA実行である。X-13の
`transform` はRegARIMAモデルの推定にだけ使われる変換で、保存される表は系列の元の
尺度で出力される。その指定によって、保存される回帰効果の形が決まる：

- **乗法型・対数変換型の場合**：X-13を `transform{function=log}` で実行する。保存
  される回帰効果は比の形（1.0近傍）になるので、`holiday_effect`／`ao_effect`／
  `ls_effect` として渡す。そのうえで `model="multiplicative"` と `model="log"` の
  どちらを使うかは利用者が選ぶ（どちらも要因を「割る係数」として受け取る）
- **加法型の場合**：X-13を変換なし（既定）で実行する。保存される回帰効果は系列と
  同じ尺度（0.0近傍＝「引く量」）になるので、同じ引数として `model="additive"` で
  渡す

どちらの場合も、X-13が保存する予測値（`forecast{save=(forecasts)}`）は元の尺度な
ので、そのまま `forecast` に渡せる。手順全体は
[チュートリアル](docs/tutorial.md#7-prior-adjustment-with-x-13arima-seats)（英語）を参照。

この2つを混同する——例えば `model="additive"` に乗法用の要因係数をそのまま
渡す——と、加法モードは要因引数を「割る係数」ではなく「引く量」として扱うため、
誤った調整が黙って行われる点に注意。

## ファイルモード（Fortran互換CLI）

オリジナルのFortranプログラムとの互換性のため、`seasadj` には `in_data/` を
持つ作業ディレクトリを読み `out_data/` を書き出すファイルベースのモードもある
（`para/` は省略可能。ウェイトファイルはパッケージに同梱されている）：

```bash
seasadj <作業ディレクトリ>
# または
python -m seasadj <作業ディレクトリ>
```

ファイル形式は [docs/file-formats.md](docs/file-formats.md)（英語）を参照。
Fortranソースとのモジュール対応表は
[docs/porting-notes.ja.md](docs/porting-notes.ja.md)（開発者向け）にある。
新規の利用にはCSVモードかPython APIを推奨する。

## API仕様

完全版：[docs/api.md](docs/api.md)（英語）

### `decompose(data, period, **kwargs) -> Decomposition`

| 引数 | 既定値 | 内容 |
|---|---|---|
| `data` | 必須 | 観測値（list/tuple/`np.ndarray`/`pd.Series`のいずれか） |
| `period` | 必須 | 季節周期の長さ（2以上）。例：日次データの曜日周期なら7 |
| `first_position` | `1` | `data[0]` の周期内位置の宣言（1..period）。X-11のフィルタは系列先頭からの相対位置で動くため、通常この値を変えても分解結果は変わらない。影響するのはファイルモードの要約出力の位置列と、季節フィルタ長の選択（移動季節性比）で完全な周期だけを使うトリム位置で、後者を通じて結果がまれに変わることがある |
| `model` | `"multiplicative"` | `"multiplicative"`・`"additive"`・`"log"` のいずれか |
| `forecast` | `None` | 予測延長系列（X-13ARIMA-SEATS等の出力） |
| `holiday_effect` | `None` | 休日要因の事前調整係数（周期ごと） |
| `holiday_regressor` | `None` | 休日回帰変数。`holiday_effect` と `forecast` を両方与える場合は必須 |
| `holiday_coef` | `0.0` | 休日回帰係数 |
| `ao_effect` | `None` | 外れ値（AO）の事前調整係数 |
| `ls_effect` | `None` | 水準シフト（LS）の事前調整係数 |
| `seasonal_ma` | `3` | 初期季節移動平均の項数：3・5・9（3x3/3x5/3x9） |
| `replace_extreme` | `True` | 異常値置換（X-11 extreme value replacement） |
| `sigma` | `(1.5, 2.5)` | 異常値置換の（下限、上限）シグマ |
| `ft_o` | `1` | 先頭観測の通し位置（通常変更不要） |
| `verbose` | `False` | `True` なら進捗行を表示。既定では `diagnostics["log"]` に格納 |

データ長：観測値20点以上、かつ `period` に応じた最小長（既定の設定で `period=7`
なら56点。[docs/api.md](docs/api.md#13-data-length)参照）が必要。上限は
**予測延長を含めた合計で7,300点**。

不正な入力に対しては `SeasadjError` を送出する。検証は最初に見つかった
不備を報告する仕様で、データ長のチェックが正値チェック（乗法型・対数
変換型で該当）より先に行われる。欠損値（NaN）・無限大、および変動のない
系列（定数系列など）も拒否される。

### `Decomposition`

すべての系列は0始まりの普通のlist。`n_total = n_observed + n_forecast`。
index `n_observed` 以降は予測延長期間。

| フィールド | 長さ | 内容 |
|---|---|---|
| `observed` | n_observed | 入力データ |
| `prior_adjusted` | n_total | 休日・外れ値・水準シフト調整後（対数変換型は元スケールに逆変換済み） |
| `trend` | n_total | 傾向循環変動 |
| `seasonal` | n_total | 季節変動 |
| `irregular` | n_total | 不規則変動 |
| `adjusted` | n_total | 季節調整済み系列 |
| `holiday_effect` / `ao_effect` / `ls_effect` | n_total | 実際に適用された要因系列 |
| `n_observed` / `n_forecast` | int | 観測数／予測延長数 |
| `period` | int | `period` 引数のエコーバック |
| `model` | str | `model` 引数のエコーバック |
| `diagnostics` | dict | `h_terms`・`sum_ratios`・`swm_term`・`msr_ratio`・`msr_count`・`si_replaced`・`bias_sig`・`log` |
| `internals` | dict | 中間系列（`TC1`・`SI1`・`w1`・`SI1r`・`S1p`・`S1`・`A1`・`TC2`・`SI2`・`w2`・`SI2r`・`S2p`）と `ft_SI1`。系列端の埋め値（0.0／−999.0／重み1.0）はファイル出力と同じ規約 |

## アルゴリズム

X-11の手順は、傾向循環・季節・不規則の各変動を3段階（初期推定→中間推定→
最終推定）で推定し、各段で前段の季節要因とヘンダーソン・フィルター済みの
トレンドを精緻化する。

本パッケージが周期をパラメータとして扱うのは、初期トレンドの中心化移動平均、
SI比と季節移動平均（同じ周期位置の値どうしに適用）、MSR（moving seasonality
ratio）、極端値の置換である。一方、判定規則の一部は周期によらず月次X-11の値の
まま使っている：トレンドのヘンダーソン・フィルターは閾値1.0と3.5で9・13・23項
から選び、季節移動平均はMSRの閾値2.5・3.5・5.5・6.5で選ぶ。フィルターの重みは
固定の表から読む。これはv1.xの設計上の選択であり、周期に応じた規則は将来の版で
検討しうる（数値結果が変わるためv1.xの範囲外）。詳細は
[docs/api.md](docs/api.md#6-what-is-generalized-to-any-period-and-what-is-not)（英語）。

参考文献：Dagum, E. B. (1988), *The X-11-ARIMA/88 Seasonal Adjustment
Method*；[JDemetra+ の X-11理論ドキュメント](https://jdemetradocumentation.github.io/JDemetra-documentation/pages/theory/SA_X11.html)；
Thomson, P. and Ozaki, T. (2002)（対数変換型のトレンドバイアス補正）。

## 開発・テスト

本パッケージはオリジナルのFortran90実装（Ver16_00）からの移植であり、
非公開の凍結ゴールデンテスト7ケース（本パッケージには同梱されない。
[docs/porting-notes.ja.md](docs/porting-notes.ja.md) 参照）でWindows上のビット単位
一致を検証済み。

Fortran版との一致を誰でも確かめられるように、リポジトリとソース配布物（sdist）には
[公開ゴールデンケース6本](https://github.com/seasadj-project/seasadj/blob/main/tests/golden_public/README.md)
（人工系列と、それに対するFortranプログラムの出力。Fortranのソースは公開していない）
を同梱している。出力を作成したWindowsでは結果がビット単位で一致し、テストもそれを
求める。他の環境では、`exp`・`log`・`pow` がOSの数学ライブラリによるため最後の数ビット
が違うことがある（Linuxでは対数モデルの2ケースで生じる）。テストは全値が1e-10以内で
一致し、離散的な判定が完全に一致することを求める。

```bash
python -m pytest tests/test_golden_public.py -v   # 合否
python tests/test_golden_public.py                # ケースごとのビット一致の報告
```

ほかのテストは人工の決定的なデータで、3つのモデルすべてでの分解の恒等式、Python APIと
ファイルモードの結果の一致、偶数・奇数の周期、最小・最大のデータ長と入力検証の順序、
コマンドラインのCSVモードを検証する。`tests/test_golden.py` は非公開のゴールデンデータが
ある環境でのみ走り、無ければスキップされる。

```bash
pip install -e . pytest
python -m pytest tests/ -v
```

## 引用

研究で本パッケージを使う場合は、以下を引用してください：

> Arita, Tetsuma (2022). "Assessment of the spread of COVID-19 in seven
> countries using a seasonal adjustment method." *Statistical Journal of
> the IAOS*, 38(2), 363-383. https://doi.org/10.3233/SJI-220932

## ライセンス・商用利用について

`seasadj` は GNU Affero General Public License v3.0 以降
（AGPL-3.0-or-later）で提供される — [LICENSE](LICENSE) 参照。

AGPLの条件で利用できない場合（プロプライエタリ製品への組込み等）や共同研究・カスタマイズの相談も歓迎する。連絡はGitHubのIssueから行ってほしい。
