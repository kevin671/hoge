# 進み具合

最終更新:2026-12-03 18:50 ごろ(日本時間)。実験計画は `docs/PLAN.md` にあります。

## いまの状態

| 段階 | 内容 | 状態 |
|---|---|---|
| 0 | 環境の構築、公開の方策の再現 | 完了 |
| 1 | 公開の方策を、すき間だけ変えて評価 | 完了 |
| 2 | 公開のすき間(約 0.1 mm)で BC・重みづけ BC・DAgger | 完了 |
| 3 | すき間 × 方法の表 | 0.5 mm と 1.0 mm を予約済み |

## 段階 0:再現できました

公開の方策を、公開のすき間でそのまま評価しました(1024 エピソード)。

| 方策 | 論文の値 | こちらの値 |
|---|---|---|
| 残差 RL(教師) | 約 99% | 99.2% |
| BC(人のデモ 50 本) | 約 5% | 2.6% |

環境について分かったこと:

- GPU は A40、OS は Ubuntu 24.04。Python 3.8 の環境を `/workspace/pil` に作りました。
- このコンテナでは Vulkan(描画)が使えません。描画なしでシミュレータを作るようにしました(`pil/common.py` の `make_env`)。状態だけを使う実験には影響しません。画像を使う実験は、このままではできません。
- 速さ:1024 個の環境を並べて、200 ステップのエピソード 1 回に約 2 分。

## 段階 1:すき間だけを変えた評価

学習はせず、公開の 2 つの方策を、ペグを細くした環境で動かしました(各 1024 エピソード)。

| 片側のすき間 | 教師の成功率 | BC(50 本)の成功率 | BC が穴の上面に届いた割合 |
|---|---|---|---|
| 約 0.1 mm(公開) | 99.2% | 2.6% | 40% |
| 0.10 mm | 99.3% | 2.2% | 40% |
| 0.25 mm | 99.9% | 3.7% | 37% |
| 0.50 mm | 99.8% | 5.0% | 33% |
| 1.00 mm | 99.7% | 6.7% | 26% |
| 2.00 mm | 97.5% | 2.9% | 8% |

分かったこと:

1. **ペグの差し替えは正しく動きます。** 教師は 1 mm まで 99% 台を保ちます。「教師は同じで、すき間だけ変える」比較が成り立ちます。2 mm は、ペグが細くなりすぎて教師の成功率が落ちるので、比較から外します。
2. **人のデモ 50 本の BC は、すき間を 10 倍に広げても、ほとんど成功しません。** この方策の失敗は、精度の問題ではありません。穴の上面にペグを運ぶことが、そもそも 4 割しかできていません。届いたときの横ずれも、中央値で約 8 mm あります。
   - つまり、ResiP の「ペグの挿入は BC だと 5%」という数字は、「精密だから失敗する」ことの証拠としては使えません。論文の導入でこの数字を引くときは、注意が要ります。
   - 精度の話ができるのは、教師のデモを大量に使った蒸留(ResiP の Fig. 25、頭打ちが約 40%)のほうです。段階 2 で、これを再現します。

### 教師の挿入の仕方

軌道を見ると、教師は「正確に位置を合わせてから下ろす」動きをしていません(`results/042_dump/log_tail.txt`)。

- ペグを約 4 度傾けたまま、穴の上面に下ろします。このときの横ずれは、中央値で約 1 mm、9 割点で約 2 mm。回転のずれは、9 割点で約 14 度あります。
- 上面に触れたまま数ステップ動かし、角が入ると、横ずれが 0.3 mm 以下、回転のずれが 1 度以下にそろって、落ちます。

すき間が 0.1 mm なのに、到着の時点では 1〜2 mm ずれています。精度は、接触しながら毎ステップ直すことで出ています。

これは、理論の見方に合います。

- 急所は「穴の上面に触れて探っている数ステップ」です。ここでは、正しい行動が状態に強く依存します(L が大きい)。
- デモが覆っているのは、教師の到着のばらつき(1〜2 mm)の範囲です。生徒がこれより広くずれて到着すると、デモにない状態になります。

同時に、気をつける点でもあります。生徒は 8 ステップをまとめて出すので、「触れたまま毎ステップ直す」動きを、そのままでは表現できません。頭打ちの原因に、この制約が混ざっている可能性が高いです。段階 4 で、実行するステップ数を減らした生徒を試します。

## 段階 2:公開のすき間での比較(完了)

教師、生徒の構造(900 万個のパラメータ、32 ステップ予測して 8 ステップ実行)、更新回数(4 万回)、エピソードの総数(1000 本)は、3 つとも同じです。成功率は 512 エピソードの値です。

| 更新回数 | BC | 重みづけ BC(11 倍) | DAgger |
|---|---|---|---|
| 1 万 | 14.5% | 0.2% | 12.7% |
| 2 万 | 45.3% | 4.9% | 45.9%(ここまでは BC と同じ手順。デモ 500 本) |
| 3 万 | 52.1% | 13.1% | 61.3%(5 回追加、750 本) |
| 4 万 | **59.6%** | **12.9%** | **65.6%**(10 回追加、1000 本) |

最終の時点での内訳:

| 量 | BC | 重みづけ BC |
|---|---|---|
| 穴の上面に届いた割合 | 100% | 75% |
| 到着時の横ずれ(中央値 / 9 割点) | 2.8 / 5.2 mm | 7.0 / 12.1 mm |
| デモの状態での誤差:急所 | 12.7 mm | 12.8 mm |
| デモの状態での誤差:急所以外 | 9.8 mm | 13.4 mm |
| 生徒が通った状態での誤差 | 26.0 mm | 54.9 mm |

参考:教師の到着時の横ずれは、中央値 1.0 mm、9 割点 2.1 mm です。

### 読み取れること

1. **重みづけは、助けになりませんでした。むしろ大きく悪化しました(59.6% → 12.9%)。**
   - 急所でのデモ上の誤差は、重みづけをしても下がっていません(12.7 と 12.8 mm)。
   - 急所以外の誤差は増えました(9.8 → 13.4 mm)。その結果、穴の上面に届く割合が落ち、届いても大きくずれています。
   - 「重みづけだけでは解決しない」には合います。「重みが手前の誤差を増やして逆効果になる」という、追加で言えたら良いと話していた形にも合います。
   - ただし、まだ言い切れません。重みづけ BC は学習の進みが遅いだけで、もっと回せば追いつく可能性があります。重みの強さも 1 通り(11 倍)しか試していません。
2. **BC は 60% まで上がり、まだ頭打ちとは言えません。** ResiP の Fig. 25 の水準(約 40%)より高いです。成功率は最後まで少しずつ伸びています。学習率を最後に 0 まで下げる設定なので、ここから先は、回数を増やした別の実行で確かめる必要があります。
3. **DAgger は BC より少し上です**(最終で 65.6% 対 59.6%。後半の 4 回は 62〜66% の間を上下)。差は 6 ポイントほどで、512 エピソードの評価の誤差(±2 ポイント程度)よりは大きいですが、ResiP の図(40% 対 80%)のような大きな差は、まだ出ていません。
4. **生徒が通った状態での誤差は、デモの状態での誤差の 2 倍以上です**(26 対 11 mm)。生徒はデモにない状態を通っています。到着時の横ずれも、教師の 2.5 倍あります。覆いの話の前提は、数字で確認できました。

### デモの上の誤差が 11〜13 mm から下がらない理由

最初は「教師の行動がばらついているから」と考えましたが、測ってみると違いました(作業 055)。教師の複製を 2 つ用意して、同じ状態で行動を比べた結果です。

| 場面 | 2 つの教師の行動の差(平均) |
|---|---|
| 急所(穴の上面の近く) | 0.38 mm |
| それ以外 | 2.8 mm |

- 急所では、教師の行動は 0.4 mm ほどしかばらつきません。生徒の誤差(約 12.7 mm)は、教師のばらつきでは説明できません。**この仮説は誤りでした。**
- ただし、0.4 mm は、すき間(0.1 mm)より大きいです。教師自身の行動のばらつきが許容幅を超えていて、それでも教師は 99% 成功します。毎ステップ直しているからです。

次の仮説は、チャンクです。

- 生徒の誤差は「いまの状態から、8 ステップ先までの教師の行動を当てる」誤差です。
- 教師は毎ステップ、そのときの状態を見て行動を変えます。急所では、教師の目標位置は 1 ステップで約 6.5 mm 動きます。
- 先の状態は接触の結果で決まるので、いまの状態からは当てられません。誤差が 12 mm 残るのは、そのためかもしれません。

そうだとすると、0.1 mm での頭打ちの主な原因は「デモが覆っていない状態」より前に、「生徒が 8 ステップを見ずに動くこと」である可能性があります。重みづけが効かないことも、これで説明がつきます(当てられないものに重みを置いても、当たるようにはならない)。

確かめるために、学習済みの生徒を、8 ステップではなく 4、2、1 ステップごとに予測し直して動かす評価を置きました(作業 056。学習のやり直しは不要)。1 ステップごとにすると成功率が大きく上がるなら、チャンクが主な原因です。

論文にとっての意味:

- チャンクが主な原因なら、「重みづけでは直らない」理由が、理論の想定(デモの外の状態)とは別のものになります。主張を実験で支えるには、毎ステップ動く生徒で、同じ比較をやり直す必要があります。
- 一方で、「見ずに動く長さ」は、理論の言葉では「状態への感度 L が大きい所で、状態を見ない」ことなので、同じ枠組みで扱える可能性もあります。ここは相談したい点です。

## 追加の結果(12 月 3 日 午前)

### 0.5 mm、チャンクあり(作業 060)

| すき間 | BC | DAgger |
|---|---|---|
| 約 0.1 mm | 59.6% | 65.6% |
| 0.5 mm | 83.0% | 87.5% |

- すき間を 5 倍にすると、BC は 60% から 83% に上がります。精度が効いていることは確認できました。
- DAgger と BC の差は、どちらのすき間でも 5 ポイント前後です。0.1 mm で差が開く、という形にはなっていません。
- 重みづけ BC は、起動時の失敗で結果がありません(同時に起動したときに IsaacGym の初期化が失敗。以後は起動をずらしています)。

### 予測し直す間隔を変えた評価(作業 056、途中)

0.1 mm で学習済みの BC の生徒を、学習し直さずに、8、4、2、1 ステップごとに予測し直して動かしました。

| 予測し直す間隔 | 8 | 4 | 2 | 1 |
|---|---|---|---|---|
| 成功率 | 58.6% | 60.0% | 55.3% | 52.5% |

- 間隔を短くしても、成功率は上がりません。**「8 ステップを見ずに動くことが頭打ちの主な原因」という仮説は、この測定では支持されませんでした。**
- ただし、この生徒は 32 ステップ先までをまとめて予測するように学習したもので、毎回ノイズから行動を作ります。毎ステップ作り直すと、動きが細かくぶれる可能性があります。チャンクの影響を最終的に切り分けるには、最初から 1 ステップずつ出す生徒(作業 070)の結果が要ります。

### 方針の変更(12 月 3 日 朝の相談)

- 生徒は、チャンクなし(状態を 1 つ見て行動を 1 つ出す、決定的な MLP)に切り替えます。
- 目標は「十分なデータがあるときに、頭打ちになるか、改善し続けるか」。デモの本数を増やしたときの伸び方を、方法ごとに比べます。
- SCRIM の論文を PDF で確認しました:PegInsertion では、均等な BC が 26.0%、SCRIM の重みづけが 25.0%(5.1 節、Table 1、Figure 4)。著者は、土台の方策が急所ですでに正確な場合は改善できない、と説明しています。
- 候補として、(B) SCRIM のペグの挿入でオンポリシーなら上がることを示す、(C) ResiP の lamp などで重みづけ(またはオフライン)だけで足りることを示す、の 2 つを加えます。

## SCRIM の再現(12 月 3 日 11 時から、最優先)

目的:重みづけが効く場面(StackCube)と効かない場面(PegInsertionSide)を、同じ実装で両方出すこと。SCRIM のコードは公開されていないので、論文の記述から実装しています(`ms/`)。Factory のペグの実験は止めてあります。

| 段階 | 内容 | 状態 |
|---|---|---|
| 1 | ManiSkill2 の環境、公式のデモの取得と変換 | 完了。Peg は 986 本で論文と一致。StackCube は 1000 本(論文は 974 本) |
| 2 | 土台の方策 | Peg:履歴 20 の MLP で 39%(論文 26%)。StackCube:最良で 14%(論文 68%)、学習を延ばして再挑戦中 |
| 3 | 急所の推定(`ms/scrim.py`) | Peg で実行中(作業 081、100 万ステップ、約 3.5 時間) |
| 4 | 均等な BC と重みづけ BC の比較 | Peg は 3 のあと自動で実行。StackCube は土台待ち |

### StackCube:重みづけの比較(作業 120、完了)

土台:履歴 20 ステップ、16 ステップ分をまとめて出す MLP。成功率 58%(論文の土台は 68%)。チャンクなしでは 4〜16% でした。

| 種 | 均等な BC | SCRIM の重みづけ BC(ESS 44.7%) |
|---|---|---|
| 0 | 58.3% | 54.3% |
| 1 | 54.3% | 52.0% |
| 2 | 57.3% | 58.7% |
| 平均 | 56.6% | 55.0% |

(学習 10 万回、各 300 回の評価)

- 差はありません。論文の「68% → 91%」は再現できていません。
- 急所の推定そのものは、それらしく動いています:乱れなしで 67%、敵対的な乱れ(上限 0.005)の下で 13〜32%。急所度はデモの時間の 40〜60% で山になります。
- 評価器の値は −3.4 前後で、報酬から決まる範囲(−1〜0)の外です。探索の項を除いた評価器を別に学習する版(作業 121)は、値が +15 まで発散して使えませんでした。採点の信頼性には、疑問が残っています。

見立て:こちらの土台は、デモの上の損失がほぼ 0 です。デモの状態では、急所でも正確に真似できていて、重みづけで減らせる誤差が残っていない可能性があります(論文が PegInsertion について述べている説明と同じ)。作業 122 で、(1) デモの上の行動誤差と急所度の関係を測り、(2) デモを覚えきれない土台(小さいネットワーク、短い学習、デモ 200 本)で均等と重みづけを比べます。

### StackCube:なぜ重みづけが効かないか(作業 122)

デモの上での、土台の行動誤差と急所度の関係を測りました(論文の Figure 4 と同じ分析)。

| | 順位相関 | 急所度が上位 10% の状態での誤差 | それ以外での誤差 |
|---|---|---|---|
| こちらの均等な BC(種 3 つ) | −0.13 | 0.0047 | 0.0060 |
| こちらの重みづけ BC(種 3 つ) | −0.20 | 0.0044 | 0.0062 |
| 論文の均等な BC(Figure 4) | +0.18 | (急所ほど誤差が大きい) | |

- こちらの土台は、急所のほうが誤差が小さいです。重みづけで減らせる誤差が、急所に残っていません。論文の StackCube とは逆で、論文の PegInsertion と同じ状況です。
- 重みづけは、急所の誤差をさらに少し下げ(0.0047 → 0.0044)、それ以外を少し上げています。重みづけ自体は働いていますが、成功率には効きません。
- デモ 200 本の土台でも、差はありませんでした(均等 28.0%・25.3%、重みづけ 31.3%・23.3%)。

結論:こちらの自作の土台では、「重みづけが効く場面」は作れませんでした。原因は土台の方策の違いと見ています。

### 方針の変更:Policy Decorator のコードに載せ替える(12 月 3 日 18 時)

Policy Decorator(Yuan ら、ICLR 2025、MIT ライセンス、https://github.com/tongzhoumu/policy_decorator)は、SCRIM が残差 RL の比較対象として引用しているコードです。ManiSkill2 の同じ作業(StackCube、PegInsertionSide、TurnFaucet)、Behavior Transformer(文脈 20 ステップ)、SAC の残差、という構成が SCRIM の記述と一致します。学習済みの土台とデモも配布されています。

こちらの自作との主な違い:行動の型の数が 8 個(こちらは 24・64)、標本 2048〜4096(こちらは 256)、学習 20 万回、StackCube は位置だけの制御。

次の手順:(1) コード・土台・デモを取得(作業 130)、(2) 配布の土台を評価、(3) 残差 RL を敵対者に作り替えて急所を推定、(4) Behavior Transformer の学習に重みづけを足して均等と比べる。

### PegInsertionSide:急所の推定(作業 081)

100 万ステップが完了。乱れなしで 40%、敵対的な乱れ(上限 0.002)の下で 0〜1%。評価器の値は −0.43 で、範囲内です。均等と重みづけの比較が実行中です。

分かったこと:

- StackCube は「つかむ」までは 6〜7 割で届きますが、「載せる」が 1〜3 割で、成功はさらに少ないです。履歴が長いほど先まで進めます。
- こちらで実装した Behavior Transformer は、同じ学習量で MLP より良くありませんでした(4 万回で StackCube 5〜8%、Peg 11〜15%)。設定が論文に書かれていないので、実装の差の可能性があります。
- 急所の推定の確認:乱れなしで同じ手順を回すと成功率 40%(土台の 39% と一致)。上限 0.002 の乱れを敵対的に学習させると、10 万ステップで成功率が 7% まで下がりました。

論文にない設定で、こちらが選んだもの:割引率 0.99、敵対者と評価器は幅 256 の 2 層、学習率 3e-4、環境 16 個を並列、環境 4 歩につき学習 1 回、標本 512 個。

## 次にやること

| 作業 | 内容 | 状態 |
|---|---|---|
| 056 | 予測し直す間隔の評価(DAgger と重みづけ BC の生徒の分) | 実行中 |
| 058 | ほかの作業(lamp、one_leg など)の教師の一覧と取得 | 予約済み |
| 070 | 0.1 mm、チャンクなし:BC、重みづけ BC(4 倍と 11 倍)、DAgger | 予約済み |
| 071 | 0.5 mm、チャンクなし:同じ 4 つ | 予約済み |
| 未定 | デモの本数を増やす実験(1000、4000、16000 本) | 070 の結果を見て設定 |
| 未定 | lamp で同じ比較 | 058 の結果次第 |

そのあとの候補(結果を見て決めます):

- 0.1 mm で、BC の更新回数とデモの本数を増やす(頭打ちがあるかの確認)。
- 重みの強さを変える(3 倍、30 倍)。
- 実行するステップ数を 8 から 1〜2 に減らした生徒(チャンクの影響の切り分け)。

## 朝に見ていただきたいこと

- 「段階 2」の結果と、「新しく気づいた問題」を読んでください。実験の設計に関わります。
- ポッドは動かしたままです。止める場合は、運用担当のエージェントに伝えるか、`agent/STOP` というファイルをリポジトリに置いてください。

## 論文への影響(現時点)

- 導入で「ペグの挿入は BC だと 5%」を精度の例として引くのは、避けたほうが安全です(上の 2)。
- 「精密な作業では、正確に合わせてから入れるのではなく、触れながら直している」という観察は、設定(2.3 節の許容幅と、2.4 節の覆い)の説明に使えます。許容幅を「到着時のずれの上限」として定義すると、この作業には合いません。「探っている間に、正しい行動からどれだけ外れてよいか」として定義するほうが合います。

## 2026-12-03 22:55 JST: SCRIM on the Policy Decorator code (StackCube)

- Released Behavior Transformer, 200 episodes: StackCube 75.0% (paper 68), PegInsertionSide 18.0% (paper 26).
- StackCube adversary (residual scale 0.005, 200k steps): success under the adversary 12-16%.
- Criticality by time decile peaks at 80-90% of the demonstration (before placing), about 3-10% of the peak
  before 70%. The paper's Fig. 6 (one demonstration, read by eye) peaks at step 102 of 123 (83%). Consistent.
- Weights: ESS 44.7% as in the paper (temperature 2.138).
- Uniform vs weighted training is NOT done. The A40 gives about 400 BeT iterations/min in total at batch 4096
  (GPU-bound, N023), so four runs of 200k need 33 h. Jobs 131(c) and 090 were stopped; job 093 runs one seed each
  (about 17 h), evaluation every 10k, and first measures action error vs criticality for the released policy.
- PegInsertionSide adversary: stopped at 350k of 1M (it would have been cut by the time limit before saving);
  job 132 runs it again.
- Job 083 re-evaluations (own implementation): short_w_s1 27.7%.

## 2026-12-04 03:50 JST

- Released StackCube policy, action error vs criticality (paper Fig. 4): Spearman 0.188 (paper 0.18); mean error
  0.0057 at the top-10% critical states vs 0.0030 elsewhere (122,361 states).
- Job 093, from scratch, one seed, 100 evaluation episodes, success % at 10k..60k iterations:
  uniform 0, 1, 23, 59, 58, 53; weighted 2, 0, 46, 30, 69, 66. Not conclusive yet (paper: 68 vs 91 at the end).
- Peg adversary (132): 2% success under the adversary from 400k steps on; at 700k of 1M.

## 2026-12-04 06:25 JST

- Job 093 (StackCube, from scratch, one seed, 100 episodes), success % at 10k..100k:
  uniform 0, 1, 23, 59, 58, 53, 59, 66, 48, 40; weighted 2, 0, 46, 30, 69, 66, 70, 76, 71, 66.
  Mean over 50k-100k: uniform 54.0, weighted 69.7 (weighted higher at 6 of 6). Half-way; paper 68 vs 91.
- Peg adversary (132) finished: 0% success under the adversary at 1M steps. Criticality by time decile peaks in the
  last decile (0.0191) and the one before (0.0104).
- Released peg policy, action error vs criticality (133): Spearman -0.25 (paper -0.07); mean error 0.0048 at the
  top-10% critical states vs 0.0068 elsewhere (133,076 states). Same sign as the paper: accurate where it matters.
- Queued 094: peg uniform vs weighted from scratch, after 093.

## 2026-12-04 09:25 JST

- Job 093 (StackCube), success % at 110k..140k: uniform 63, 52, 59, 55; weighted 58, 69, 58, 69.
  Mean over 50k-140k: uniform 55.3, weighted 67.2 (weighted higher at 8 of 10 checkpoints); over 110k-140k: 57.2 vs 63.5.
  The gap has narrowed in the second half. One seed, 100 episodes per point.

## 2026-12-04 12:30 JST

- Job 093 (StackCube) at 190k of 200k, success % at 150k..190k: uniform 65, 65, 64, 47, 46; weighted 59, 60, 55, 62, 46.
  Means: 50k-100k uniform 54.0 vs weighted 69.7 (weighted higher at 6 of 6); 110k-190k 57.3 vs 59.6 (higher at 3,
  lower at 5 of 9). The early advantage of weighting disappears in the second half. Paper: 68 vs 91. Not reproduced.
- Queued 134: re-evaluate checkpoints (80k, 140k, 200k, best) with 500 episodes.

## 2026-12-04 14:35 JST

- Job 093 finished. StackCube final (200k, 100 episodes): uniform 58%, weighted 57%. Best over training: 66% vs 76%.
  The paper's Table 1 (68 vs 91) is NOT reproduced; only an early advantage of weighting (50k-100k) was seen, one seed.
- 134 failed to find the checkpoints (wrong folder pattern); 135 repeats it.
- 094 (peg) stopped via R009 in favour of 095: StackCube seeds 2 and 3, 100k iterations, both arms.

## 2026-12-04 16:30 JST

- 135, StackCube checkpoints of job 093 re-evaluated over 500 episodes (uniform vs weighted):
  80k 68.6 vs 70.8; 140k 60.0 vs 61.6; 200k 54.6 vs 54.6. Differences +2.2, +1.6, 0.0 with standard error about 3.
  No effect of weighting. The "early advantage" seen in the 100-episode evaluations was mostly noise.
  Both policies get worse from 80k to 200k (68.6 -> 54.6 for uniform).
- Balance 23.05 USD at 05:40 UTC (N027). 095 (seeds 2, 3) running; 136 queued (where each policy is accurate).

## 2026-12-04 18:00 JST

- 136, StackCube, action error on demonstration states (top-10% critical / rest) and 500-episode success:
  uniform 80k 0.00556 / 0.00301, 68.6%; weighted 80k 0.00480 / 0.00290, 70.8%;
  uniform 200k 0.00306 / 0.00209, 54.6%; weighted 200k 0.00317 / 0.00217, 54.6%; released 0.0057 / 0.0030, 75.0%.
  (a) Weighting changed the fit at critical states only a little (-14% at 80k, +4% at 200k).
  (b) From 80k to 200k the uniform policy's error at critical demonstration states fell by 45% while success fell by
  14 points. Lower error on the demonstration states did not mean higher success. One seed.

## 2026-12-05 01:00 JST

- 095 (StackCube seeds 2, 3; 100 episodes) at 50k/60k/70k: uniform s2 12, 35, 60; s3 61, 65, 76;
  weighted s2 47, 73, 71; s3 47, 69, 73. Queued 137: 500-episode re-evaluation at 60k, 80k, 100k once 095 ends.

## 2026-12-05 06:10 JST: StackCube, three seeds, 500-episode re-evaluations (uniform / weighted, %)

- seed 1: 80k 68.6 / 70.8; 140k 60.0 / 61.6; 200k 54.6 / 54.6
- seed 2: 60k 33.6 / 61.8; 80k 54.4 / 71.0; 100k 18.6 / 67.2
- seed 3: 60k 59.8 / 68.6; 80k 57.4 / 40.2; 100k 59.6 / 71.0
- Mean difference (weighted - uniform) per seed: +1.3, +31.1, +1.0; mean +11.1, standard error 10.0 over 3 seeds
  (t = 1.1). Weighted higher at 7 of 9 checkpoints. At 80k, mean over seeds: 60.1 vs 60.7.
- Success varies by tens of points between checkpoints of one run (uniform seed 2: 54.4 at 80k, 18.6 at 100k;
  weighted seed 3: 68.6, 40.2, 71.0). This variation is far larger than the evaluation error (about 2 points).
- Not conclusive. The paper's 68 -> 91 is not reproduced; a smaller benefit of weighting is not excluded.
- Queued 138: seed 1 at 60k and 100k, to compare all seeds at the same checkpoints.

## 2026-12-05 08:40 JST: StackCube, three seeds at the SAME checkpoints (60k / 80k / 100k), 500 episodes

- uniform:  seed 1 60.0, 68.6, 55.2; seed 2 33.6, 54.4, 18.6; seed 3 59.8, 57.4, 59.6  (mean 51.9)
- weighted: seed 1 73.6, 70.8, 66.4; seed 2 61.8, 71.0, 67.2; seed 3 68.6, 40.2, 71.0  (mean 65.6)
- Difference per seed: +9.0, +31.1, +1.0; mean +13.7, standard error over seeds 9.0, paired t-test p = 0.27.
  Weighted higher at 8 of 9 checkpoints (not independent). Best checkpoint per run, mean: 60.9 vs 71.9.
- This supersedes the 06:10 entry, which mixed different checkpoints for seed 1. Reading: a benefit of roughly
  10 points is plausible but not established with three seeds; the paper's 68 -> 91 is larger than anything seen.
- No job is queued. The pod is idle.
