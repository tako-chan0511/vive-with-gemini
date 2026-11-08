# AI開発事例共有会：スライド

発表タイトル：**AIは「道具」でなく「相棒」― アジャイルなAI駆動開発の実践事例 ―**

- 発表者：原 桂介
- 想定枠：20分
- 本編：およそ18分
- 残り：切り替え・質疑・時間調整用におよそ2分
- 対象本文：第5章〜5.3章

## ファイル

PowerPoint本体は容量対策のため、Gitの通常履歴には保存せず、
GitHub Release `agile-ai-partnership` で公開します。
`presentation` 配下の `.pptx` はローカル作業・生成ファイルです。
新しいcloneで作業版を用意する場合は、次を実行してください。

```bash
python3 scripts/publish_agile_ai_partnership.py init
```

- `ai-developer-meeting-vive-with-gemini-10slides.pptx`：10枚のPowerPoint。各スライドに発表者ノートを収録
- `ai-developer-meeting-vive-with-gemini-presenterstop-24slides.pptx`：PresenterStopごとの24枚版（元ファイル）
- `ai-developer-meeting-vive-with-gemini-presenterstop-25slides.pptx`：各ページの公開参照リンクと「今回、伝えたかったこと」を追加した25枚版
- `speaker-notes.md`：時間配分、話す要点、注意点、本文との対応
- `public-links.md`：25枚版に収録した公開参照リンクの対応表

## 10枚版の構成

1. 表紙・自己紹介
2. 相棒の定義とROI
3. 仕様とテンプレートを確実に適用するAIの強み
4. 動くものと顧客フィードバックが生む価値
5. 閉域MaaS活動の4本柱と現在地
6. AI利用領域と閉域領域の分離
7. GuideLLM／vLLMの評価ループ
8. Copilot Agentによる評価ブック作成
9. AIとの分単位の対話と1週間スプリント
10. AIへの任せ方3 Tips

## 25枚版で追加した内容

- 2〜25枚目のフッターに、表示内容と対応する公開HPのURLを配置
- URLのクリック先は、公開ページ内の該当見出しへ設定
- 技術スライドの発表者ノートに公式資料を補足
- 25枚目に「今回、伝えたかったこと」を追加し、本文QRコードを再掲

## 再生成

10枚版PowerPointは `scripts/build_ai_developer_meeting_deck.py` から再生成できます。

```bash
python3 -m pip install --target /tmp/vive_ppt_deps \
  -r scripts/requirements-presentation.txt
PYTHONPATH=/tmp/vive_ppt_deps python3 scripts/build_ai_developer_meeting_deck.py
```

PowerPointを修正した場合は、再生成で上書きされるため注意してください。

## Agile AI Partnershipの公開と3世代管理

編集対象は `presentation/Agile_AI_Partnership.pptx`、正式公開先は固定タグ
`agile-ai-partnership` のGitHub Releaseです。公開前にPowerPointを閉じ、
GitHub CLIで認証した状態で次を実行します。

10ページ直後の「Gemini 3.1 Agentへ規約とLambda仕様を渡す具体例」は、
次のスクリプトでプレビュー画像を再生成し、11ページとして挿入できます。
同じスライドが存在する場合は画像だけを更新し、重複して挿入しません。

```bash
python3 scripts/insert_agile_ai_partnership_lambda_example.py
```

```bash
python3 scripts/publish_agile_ai_partnership.py status
python3 scripts/publish_agile_ai_partnership.py publish --dry-run
python3 scripts/publish_agile_ai_partnership.py publish
```

スライド枚数を意図的に増減した場合だけ、確認後に
`--allow-slide-count-change` を付けて公開します。

Releaseには `Agile_AI_Partnership.pptx`（現行版）と
`Agile_AI_Partnership_previous-1.pptx`、
`Agile_AI_Partnership_previous-2.pptx` の最大3世代を維持します。
旧版はローカルの `presentation/history/Agile_AI_Partnership/` にも復旧用として
保存され、Gitには追加されません。直前版を作業ファイルへ戻す場合は次を
実行します。

```bash
python3 scripts/publish_agile_ai_partnership.py restore 1
```

公開URLは常に次のままです。

<https://github.com/tako-chan0511/vive-with-gemini/releases/download/agile-ai-partnership/Agile_AI_Partnership.pptx>

Release移行は今後のPPTX更新によるGit容量増加を止めますが、過去にcommit済みの
PPTX blobを履歴から削除するものではありません。小さな修正はレビュー後に
Releaseへ公開し、PPTXそのものはcommitしません。

## 読み取り専用で開く場合

PowerPoint／LibreOfficeをすべて終了してから、`presentation` 内に
`~$` で始まる同名ファイルや `.~lock.` で始まるファイルが残っていないか
確認してください。これらは編集中だけ作られるロックファイルです。本体と一緒に
Desktopからコピーすると、PowerPointが「別のユーザーが編集中」と判断して
読み取り専用で開くことがあります。

- コピーするのは実体の `.pptx` だけにする
- 同じ `.pptx` をPowerPointとLibreOfficeで同時に開かない
- スクリプトは `sudo` を付けず、通常ユーザーで実行する
- PowerPointが起動中のロックファイルは削除しない

24枚版を元に25枚版を再生成する場合は、次を実行します。元の24枚版は上書きしません。

```bash
PYTHONPATH=/tmp/vive_ppt_deps \
  python3 scripts/enhance_presenterstop_deck.py
```

## 公開URL

<https://tako-chan0511.github.io/vive-with-gemini/ai-agile-vive-with-gemini-5.html>

第5章のQRコードは1ページ目に配置しています。発表当日にも、会場回線とスマートフォンで到達確認をしてください。
