#!/usr/bin/env python3
"""
优化版 NHK 11/19 新闻 N3+ 核心词汇课程构建器 (第 2 ~ 5 课)：
1. 单词：日文朗读 2 遍 + 中文释义朗读
2. 例句 1（简单日常例句，仅日文语音，页面保留中文翻译）：
   - 18 个 Tatoeba 命中词：直接下载使用日本母语者真人录音 (🎙️)
   - 54 个新闻专有词：使用简短日常日文例句纯日语朗读 (△)
3. 例句 2（本篇 NHK 广播原声例句，仅日文原声，页面保留中文翻译）：
   - 全部 72 词 100% 从 lessons/2026-nhk-1119-radio.mp3 精准截取 NHK 播音员真人原声 (📻)
4. 音量自动均衡 (-18 dBFS)，无中文例句 TTS，同步更新第 2~5 课音频与 JSON。
"""
import os
import re
import json
import asyncio
import requests
from pydub import AudioSegment
from pydub.silence import detect_nonsilent
from furigana import to_ruby
from tts_lesson_builder import (
    extract_full_word_kana,
    prepare_tts_ja_sentence,
    synth_segment,
)
from reorganize_nhk_1119_lessons import RADIO_1119_SENTENCES

RADIO_MP3_PATH = "lessons/2026-nhk-1119-radio.mp3"
TATOEBA_CACHE_DIR = "vocab_bank/tatoeba_audio"
WORD_AUDIO_V2_DIR = "vocab_bank/audio_nhk1119_v2"
TEMP_DIR = "temp_tts"

os.makedirs(TATOEBA_CACHE_DIR, exist_ok=True)
os.makedirs(WORD_AUDIO_V2_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)
os.makedirs("lessons", exist_ok=True)

TARGET_DBFS = -18.0

# 格式: (wid, head_line, ex1_jp, ex1_cn, tatoeba_audio_id_or_None, radio_sent_idx)
NEWS1_V2 = [
    ("N1-1", "開発[かいはつ] ⓪ [名・他動3] 开发，研制",
     "現場[げんば]は開発[かいはつ]に積極的[せっきょくてき]だった。", "现场对开发持积极态度。", 1055063, 1),
    ("N1-2", "企業[きぎょう] ① [名] 企业，公司",
     "彼[かれ]の父親[ちちおや]は中小企業[ちゅうしょうきぎょう]の経営者[けいえいしゃ]でした。", "他的父亲曾是中小企业的经营者。", 1049074, 1),
    ("N1-3", "上場[じょうじょう] ⓪ [名・自他動3] （股票）上市，挂牌交易",
     "その会社[かいしゃ]は来年[らいねん]株式市場[かぶしきしじょう]に上場[じょうじょう]する。", "那家公司明年将在股市上市。", None, 9),
    ("N1-4", "売り出す[うりだす] ③ [他動1] 出售，发售，发行",
     "来月[らいげつ]から新[あたら]しい商品[しょうひん]を売[う]り出[だ]す。", "从下个月开始发售新商品。", None, 1),
    ("N1-5", "株式[かぶしき] ⓪ [名] 股份，股票",
     "会社[かいしゃ]の株式[かぶしき]を買[か]って投資[とうし]する。", "购买公司股票进行投资。", None, 3),
    ("N1-6", "公開価格[こうかいかかく] ⑤ [名] 发行价，公开价格",
     "新株[しんかぶ]の公開価格[こうかいかかく]が決[き]まった。", "新股的发行价确定了。", None, 3),
    ("N1-7", "引き上げる[ひきあげる] ④ [他動2] 提高，上调（价格等）",
     "店[みせ]は来月[らいげつ]から価格[かかく]を引[ひ]き上[あ]げる。", "商店将从下个月起上调价格。", None, 1),
    ("N1-8", "調達[ちょうたつ] ⓪ [名・他動3] 筹措（资金），筹集，采购",
     "ラーメン屋[や]の店主[てんしゅ]が近[ちか]くのスーパーで食材[しょくざい]を調達[ちょうたつ]してた。", "拉面店老板在附近的超市采购食材。", 1058355, 1),
    ("N1-9", "上る[のぼる] ⓪ [自動1] 达到（很大数量或金额）",
     "被害額[ひがいがく]は1億円[いちおくえん]にのぼる。", "损失金额高达 1 亿日元。", None, 1),
    ("N1-10", "手がける[てがける] ③ [他動2] 从事，经手，经营",
     "彼[かれ]は多[おお]くの映画[えいが]を手[て]がけている。", "他执导/制作了许多部电影。", None, 2),
    ("N1-11", "匹敵[ひってき] ⓪ [名・自動3] 匹敌，比得上，不相上下",
     "彼[かれ]の実力[じつりょく]はプロに匹敵[ひってき]する。", "他的实力堪比职业选手。", None, 2),
    ("N1-12", "規模[きぼ] ① [名] 规模",
     "知[し]らぬ間[ま]に大規模[だいきぼ]な施設[しせつ]ができあがっていた。", "不知不觉间一座大规模设施已经建成了。", 1053960, 2),
    ("N1-13", "設定[せってい] ⓪ [名・他動3] 设定，制定",
     "価格設定[かかくせってい]がおかしいと思[おも]うほど安[やす]いな。", "便宜得简直让人觉得定价出问题了。", 1052591, 3),
    ("N1-14", "新規[しんき] ① [名・ナ形] 新，首次，新近",
     "新規事業[しんきじぎょう]に大[おお]きな期待[きたい]を寄[よ]せている。", "对新业务寄予厚望。", 1052465, 5),
    ("N1-15", "大手[おおて] ⓪ [名] 大企业，大型公司，巨头",
     "大学卒業後[だいがくそつぎょうご]、大手[おおて]の銀行[ぎんこう]に入社[にゅうしゃ]した。", "大学毕业后进入了大型银行工作。", None, 6),
    ("N1-16", "引き受け先[ひきうけさき] ⓪ [名] 承接方，认购方",
     "新[あたら]しい株[かぶ]の引[ひ]き受[う]け先[さき]を探[さが]している。", "正在寻找新股的认购方。", None, 6),
    ("N1-17", "増資[ぞうし] ⓪ [名・自他動3] 增资，增加资本",
     "事業[じぎょう]を広[ひろ]げるために増資[ぞうし]を行[おこな]った。", "为了扩大业务进行了增资。", None, 6),
    ("N1-18", "中間選挙[ちゅうかんせんきょ] ⑤ [名] 中期选举",
     "今年[ことし]の秋[あき]にアメリカで中間選挙[ちゅうかんせんきょ]がある。", "今年秋天美国将举行中期选举。", None, 7),
    ("N1-19", "大勝[たいしょう] ⓪ [名・自動3] 大胜，压倒性胜利",
     "我[わ]がチームは試合[しあい]で大勝[たいしょう]した。", "我们队在比赛中大获全胜。", None, 7),
    ("N1-20", "規制[きせい] ⓪ [名・他動3] 限制，管制，规制",
     "トムは銃規制[じゅうきせい]に賛成[さんせい]だ。", "汤姆赞成枪支管制。", 101864, 7),
    ("N1-21", "警戒感[けいかいかん] ③ [名] 警惕感，戒备感",
     "物価[ぶっか]の上昇[じょうしょう]に対[たい]して警戒感[けいかいかん]が強[つよ]まっている。", "对物价上涨的警惕感正在增强。", None, 7),
    ("N1-22", "安全性[あんぜんせい] ⓪ [名] 安全性",
     "新[あたら]しい薬[くすり]の安全性[あんぜんせい]を確認[かくにん]する。", "确认新药的安全性。", None, 7),
    ("N1-23", "懸念[けねん] ① [名・他動3] 担忧，顾虑，挂念",
     "経済[けいざい]の先行[さきゆ]きに対[たい]する懸念[けねん]が広[ひろ]がっている。", "对经济前景的担忧正在蔓延。", None, 7),
    ("N1-24", "募集[ぼしゅう] ⓪ [名・他動3] 募集，招募，认购",
     "新卒募集[しんそつぼしゅう]してたけど、取[と]りやめたみたいだ。", "之前还在招应届生，但好像取消了。", 1055047, 8),
    ("N1-25", "上回る[うわまわる] ④ [他動1] 超过，超出，高于",
     "今年[ことし]の売上[うりあ]げは去年[きょねん]を上回[うわまわ]った。", "今年的销售额超过了去年。", None, 8),
    ("N1-26", "需要[じゅよう] ⓪ [名] 需求",
     "夏[なつ]になるとエアコンの需要[じゅよう]が増[ふ]える。", "一到夏天空调的需求就会增加。", None, 8),
]

NEWS2_V2 = [
    ("N2-1", "対象[たいしょう] ⓪ [名] 对象，目标",
     "この割引[わりびき]は学生[がくせい]を対象[たいしょう]としている。", "这项折扣面向学生群体。", None, 12),
    ("N2-2", "来年度[らいねんど] ③ [名] 下年度，明年度",
     "来年度[らいねんど]から新[あたら]しい制度[せいど]が始[はじ]まる。", "从明年度起将开始实施新制度。", None, 12),
    ("N2-3", "補助金[ほじょきん] ② [名] 补贴，补助金",
     "国[くに]から補助金[ほじょきん]をもらって設備[せつび]を買[か]った。", "领取国家补贴购买了设备。", None, 12),
    ("N2-4", "主食用[しゅしょくよう] ⓪ [名] 主食用",
     "主食用[しゅしょくよう]のコメの値段[ねだん]が上[あ]がっている。", "主食用大米的价格正在上涨。", None, 11),
    ("N2-5", "条件付き[じょうけんつき] ⓪ [名] 附带条件",
     "その計画[けいかく]は条件付[じょうけんつ]きで認[みと]められた。", "那个计划获得了有条件的批准。", None, 10),
    ("N2-6", "増額[ぞうがく] ⓪ [名・自他動3] 增加金额，提高额度",
     "今年[ことし]は教育予算[きょういくよさん]を増額[ぞうがく]する。", "今年将增加教育预算。", None, 10),
    ("N2-7", "盛り込む[もりこむ] ③ [他動1] 纳入，写入，包含进（方案等）",
     "市民[しみん]の意見[いけん]を計画[けいかく]に盛[も]り込[こ]んだ。", "把市民的意见纳入了计划中。", None, 10),
    ("N2-8", "会合[かいごう] ⓪ [名・自動3] 会议，集会，会合",
     "週末[しゅうまつ]に地域[ちいき]の会合[かいごう]に参加[さんか]する。", "周末参加地区的会议。", None, 12),
    ("N2-9", "了承[りょうしょう] ⓪ [名・他動3] 同意，认可，批准",
     "変更[へんこう]について社長[しゃちょう]の了承[りょうしょう]を得[え]た。", "关于变更事宜获得了社长的同意。", None, 15),
    ("N2-10", "生産性[せいさんせい] ⓪ [名] 生产率，生产力",
     "彼[かれ]らが来[き]てから生産性[せいさんせい]が上[あ]がった。", "自从他们来了之后，生产效率提高了。", 1054775, 11),
    ("N2-11", "抑える[おさえる] ③ [他動2] 抑制，控制，压低",
     "セファドールはめまいを抑[おさ]える薬[くすり]です。", "塞法多尔是一种抑制头晕的药。", 1085538, 11),
    ("N2-12", "見直す[みなおす] ⓪ [他動1] 重新审视，修改，调整",
     "生活習慣[せいかつしゅうかん]をもう一度見直[いちどみなお]す。", "重新审视一下自己的生活习惯。", None, 11),
    ("N2-13", "狙い[ねらい] ⓪ [名] 目的，意图，目标",
     "狙[ねら]い通[どお]りに決[き]まって気持[きも]ちいい。", "如愿以偿达成目标，真痛快。", 1056244, 11),
    ("N2-14", "全体像[ぜんたいぞう] ③ [名] 整体面貌，全貌，总体方案",
     "まず問題[もんだい]の全体像[ぜんたいぞう]を把握[はあく]しよう。", "先把握问题的全貌吧。", None, 12),
    ("N2-15", "収穫量[しゅうかくりょう] ③ [名] 收获量，产量",
     "今年[ことし]は天気[てんき]がよくて収穫量[しゅうかくりょう]が増[ふ]えた。", "今年天气好，农作物产量增加了。", None, 13),
    ("N2-16", "家畜[かちく] ① [名] 家畜，牲畜",
     "農場[のうじょう]で牛[うし]や豚[ぶた]などの家畜[かちく]を飼[か]っている。", "在农场里饲养着牛和猪等家畜。", None, 13),
    ("N2-17", "作付け[さくづけ] ⓪ [名・自他動3] 种植，耕种（农作物）",
     "春[はる]になると田[た]んぼの作付[さくづ]けが始[はじ]まる。", "一到春天水田的耕种就开始了。", None, 14),
    ("N2-18", "取り組む[とりくむ] ③ [自動1] 致力于，努力从事，着手处理",
     "誰[だれ]もが二[に]の足[あし]を踏[ふ]むような厳[きび]しい仕事[しごと]だが、果敢[かかん]に取[と]り組[く]んでいた。", "虽然是令所有人都望而却步的艰苦工作，但他依然果敢地投入其中。", 1054555, 14),
    ("N2-19", "効率的[こうりつてき] ⓪ [ナ形] 高效的，有效率的",
     "やっぱりデスクトップの方[ほう]が効率的[こうりつてき]。", "果然还是台式机更有效率。", 1062885, 14),
    ("N2-20", "肥料[ひりょう] ① [名] 肥料，化肥",
     "花[はな]がよく育[そだ]つように肥料[ひりょう]をあげる。", "为了让花长得更好，给它施些肥料。", None, 14),
    ("N2-21", "促す[うながす] ③ [他動1] 促进，推动，敦促",
     "早[はや]めの避難[ひなん]を促[うなが]す放送[ほうそう]が流[なが]れた。", "响起了敦促大家尽早避难的广播。", None, 14),
    ("N2-22", "相次ぐ[あいつぐ] ③ [自動1] 接连不断，相继发生",
     "最近[さいきん]、大[おお]きな地震[じしん]が相次[あいつ]いでいる。", "最近接连发生大地震。", None, 15),
    ("N2-23", "過剰[かじょう] ⓪ [名・ナ形] 过剩，过多",
     "塩分[えんぶん]の過剰[かじょう]な摂取[せっしゅ]は体[からだ]によくない。", "过量摄入盐分对身体不好。", None, 16),
    ("N2-24", "手厚い[てあつい] ③ [イ形] 优厚的，丰厚的；周到的",
     "病院[びょういん]で手厚[てあつ]い看護[かんご]を受[う]けた。", "在医院接受了无微不至的护理。", None, 16),
    ("N2-25", "支給[しきゅう] ⓪ [名・他動3] 发放，发给，供给",
     "会社[かいしゃ]から交通費[こうつうひ]が支給[しきゅう]される。", "公司会发放交通费补贴。", None, 16),
    ("N2-26", "誘導[ゆうどう] ⓪ [名・他動3] 引导，诱导",
     "警備員[けいびいん]が車[くるま]を駐車場[ちゅうしゃじょう]へ誘導[ゆうどう]した。", "保安将车辆引导至停车场。", None, 16),
]

NEWS3_V2 = [
    ("N3-1", "演習場[えんしゅうじょう] ⓪ [名] 演习场，训练场",
     "広[ひろ]い演習場[えんしゅうじょう]で訓練[くんれん]が行[おこな]われた。", "在宽阔的演习场举行了训练。", None, 17),
    ("N3-2", "射撃[しゃげき] ⓪ [名・他動3] 射击",
     "オリンピックの射撃[しゃげき]の試合[しあい]を見[み]た。", "观看了奥运会的射击比赛。", None, 17),
    ("N3-3", "砲弾[ほうだん] ⓪ [名] 炮弹",
     "古[ふる]い砲弾[ほうだん]が工事現場[こうじげんば]で見[み]つかった。", "在施工现场发现了旧炮弹。", None, 17),
    ("N3-4", "破裂[はれつ] ⓪ [名・自動3] 破裂，爆裂，炸裂",
     "寒[さむ]さで水道管[すいどうかん]が破裂[はれつ]した。", "因为天气寒冷，水管冻裂了。", None, 20),
    ("N3-5", "所属[しょぞく] ⓪ [名・自動3] 所属，归属",
     "私[わたし]は、大学[だいがく]で社交[しゃこう]クラブに所属[しょぞく]していました。", "我在大学时曾加入过社交俱乐部。", 1051583, 17),
    ("N3-6", "幕僚長[ばくりょうちょう] ③ [名] 幕僚长（自卫队最高军事长官）",
     "幕僚長[ばくりょうちょう]が記者会見[きしゃかいけん]を開[ひら]いた。", "幕僚长召开了记者发布会。", None, 18),
    ("N3-7", "公表[こうひょう] ⓪ [名・他動3] 公布，公开发表",
     "調査[ちょうさ]の結果[けっか]は明日[あした]公表[こうひょう]される。", "调查结果将于明天公布。", None, 18),
    ("N3-8", "装填[そうてん] ⓪ [名・他動3] 装填（子弹、炮弹等）",
     "機械[きかい]が自動的[じどうてき]に弾[たま]を装填[そうてん]する。", "机器会自动装填弹药。", None, 19),
    ("N3-9", "仕組み[しくみ] ⓪ [名] 构造，机制，原理",
     "この機械[きかい]の仕組[しく]みはとても簡単[かんたん]だ。", "这台机器的构造非常简单。", None, 19),
    ("N3-10", "異常[いじょう] ⓪ [名・ナ形] 异常，反常",
     "やっぱり異常[いじょう]だよ。", "果然很反常啊。", 1043790, 19),
    ("N3-11", "装着[そうちゃく] ⓪ [名・他動3] 安装，装配，佩戴",
     "車[くるま]に乗[の]ったらシートベルトを装着[そうちゃく]する。", "一上车就系好安全带。", None, 19),
    ("N3-12", "異物[いぶつ] ① [名] 异物，杂质",
     "食品[しょくひん]の中[なか]に異物[いぶつ]が入[はい]っていた。", "食品里面混入了异物。", None, 20),
    ("N3-13", "高温[こうおん] ⓪ [名] 高温",
     "高温[こうおん]の場所[ばしょ]に薬[くすり]を置[お]かないでください。", "请不要把药放在高温处。", None, 20),
    ("N3-14", "塗装[とそう] ⓪ [名・他動3] 涂装，喷漆，涂层",
     "古[ふる]くなった家[いえ]の壁[かべ]を再塗装[さいとそう]した。", "给老旧的房屋墙壁重新刷了漆。", None, 20),
    ("N3-15", "剥がれる[はがれる] ③ [自動2] 剥落，脱落，掉皮",
     "表面[ひょうめん]も角[かど]も剥[は]がれていて、綺麗[きれい]だった菱形[ひしがた]は見[み]る影[かげ]もない。", "表面和棱角都剥落了，曾经漂亮的菱形如今面目全非。", 1053609, 20),
    ("N3-16", "接触[せっしょく] ⓪ [名・自他動3] 接触，触碰",
     "交差点[こうさてん]で車[くるま]と自転車[じてんしゃ]が接触[せっしょく]した。", "在十字路口汽车与自行车发生了擦碰。", None, 20),
    ("N3-17", "ずれる ⓪ [自動2] 偏离，错位，移位",
     "会議[かいぎ]の時間[じかん]が少[すこ]しずれた。", "会议的时间稍微错后了一点。", None, 21),
    ("N3-18", "閉鎖[へいさ] ⓪ [名・自他動3] 关闭，封闭，闭锁",
     "アットホームな雰囲気[ふんいき]ですと言[い]いながら、実際[じっさい]は閉鎖的[へいさてき]だったりする。", "嘴上说着像家一样的氛围，实际上却相当封闭。", 1056289, 21),
    ("N3-19", "不完全[ふかんぜん] ② [名・ナ形] 不完全，不彻底，不完善",
     "準備[じゅんび]が不完全[ふかんぜん]なまま出発[しゅっぱつ]してしまった。", "在准备尚不充分的情况下就出发了。", None, 21),
    ("N3-20", "及ぶ[およぶ] ⓪ [自動1] 波及，达到，涉及",
     "それは、たいてい一時間[いちじかん]にも及[およ]ぶ。", "那通常会长达一个小时之久。", 1047251, 21),
]


def normalize_audio(seg: AudioSegment, target_dbfs: float = TARGET_DBFS) -> AudioSegment:
    if seg.dBFS == float("-inf"):
        return seg
    change = target_dbfs - seg.dBFS
    # Cap extreme gain boost
    change = max(-15.0, min(15.0, change))
    return seg.apply_gain(change)


def trim_silence(seg: AudioSegment, pad_ms: int = 80) -> AudioSegment:
    if len(seg) < 200:
        return seg
    thresh = min(-35.0, seg.dBFS - 18.0) if seg.dBFS != float("-inf") else -40.0
    nonsilent = detect_nonsilent(seg, min_silence_len=150, silence_thresh=thresh, seek_step=10)
    if not nonsilent:
        return seg
    st = max(0, nonsilent[0][0] - pad_ms)
    ed = min(len(seg), nonsilent[-1][1] + pad_ms)
    return seg[st:ed]


def get_tatoeba_audio(audio_id: int) -> AudioSegment:
    cache_path = os.path.join(TATOEBA_CACHE_DIR, f"{audio_id}.mp3")
    if not os.path.exists(cache_path) or os.path.getsize(cache_path) < 1000:
        url = f"https://tatoeba.org/audio/download/{audio_id}"
        r = requests.get(url, timeout=20, headers={"User-Agent": "jp-reader-study-tool/1.0"})
        r.raise_for_status()
        with open(cache_path, "wb") as f:
            f.write(r.content)
    seg = AudioSegment.from_file(cache_path)
    return normalize_audio(trim_silence(seg, pad_ms=60))


def get_nhk_radio_slice(radio_full: AudioSegment, radio_idx: int) -> AudioSegment:
    sent = RADIO_1119_SENTENCES[radio_idx]
    st_ms = int(sent["start"] * 1000)
    ed_ms = int(sent["end"] * 1000)
    seg = radio_full[st_ms:ed_ms]
    return normalize_audio(trim_silence(seg, pad_ms=80))


async def build_word_v2(item: tuple, radio_full: AudioSegment) -> tuple[AudioSegment, dict]:
    wid, head, ex1_jp, ex1_cn, tatoeba_id, radio_idx = item
    nhk_sent = RADIO_1119_SENTENCES[radio_idx]
    ex2_jp = nhk_sent["raw_jp"]
    ex2_cn = nhk_sent["cn"]

    # 页面展示文本（保留完整 <ruby> 注音与例句中文翻译）
    ex1_icon = "① 🎙️" if tatoeba_id else "① △"
    raw_display = (
        f"{head}\n"
        f"{ex1_icon} {ex1_jp} / {ex1_cn}\n"
        f"② 📻 {ex2_jp} / {ex2_cn}"
    )
    jp_html = to_ruby(f"【{wid}】 {raw_display}")

    cached_mp3 = os.path.join(WORD_AUDIO_V2_DIR, f"{wid}.mp3")
    if os.path.exists(cached_mp3) and os.path.getsize(cached_mp3) > 2000:
        word_audio = AudioSegment.from_mp3(cached_mp3)
    else:
        # 1. 单词日文读音 (2 遍)
        word_kana = extract_full_word_kana(head)
        tmp_w_ja = os.path.join(TEMP_DIR, f"{wid}_v2_wja.mp3")
        await synth_segment("ja", f"{word_kana}。{word_kana}。", tmp_w_ja)
        seg_w_ja = normalize_audio(AudioSegment.from_mp3(tmp_w_ja))
        os.remove(tmp_w_ja)

        # 2. 单词中文释义
        last_bracket = head.rfind("]")
        meaning_zh = head[last_bracket + 1:].strip() if last_bracket != -1 else ""
        meaning_zh_clean = re.sub(r"（.*?）|\(.*?\)", "", meaning_zh).strip() or meaning_zh
        tmp_w_zh = os.path.join(TEMP_DIR, f"{wid}_v2_wzh.mp3")
        await synth_segment("zh", f"{meaning_zh_clean}。", tmp_w_zh)
        seg_w_zh = normalize_audio(AudioSegment.from_mp3(tmp_w_zh))
        os.remove(tmp_w_zh)

        # 3. 例句 1（仅日文语音，无中文语音）
        if tatoeba_id:
            src_tag = f"Tatoeba真人({tatoeba_id})"
            seg_ex1 = get_tatoeba_audio(tatoeba_id)
        else:
            src_tag = "简单例句(纯日文)"
            ex1_tts_text = prepare_tts_ja_sentence(ex1_jp, head)
            tmp_ex1 = os.path.join(TEMP_DIR, f"{wid}_v2_ex1.mp3")
            await synth_segment("ja", ex1_tts_text, tmp_ex1)
            seg_ex1 = normalize_audio(AudioSegment.from_mp3(tmp_ex1))
            os.remove(tmp_ex1)

        # 4. 例句 2（本篇 NHK 真人广播原声切片，无中文语音）
        seg_ex2 = get_nhk_radio_slice(radio_full, radio_idx)

        print(
            f"  ✅ 【{wid:5s}】 {word_kana} | 例句1: {src_tag} ({len(seg_ex1)/1000:.1f}s) | 例句2: NHK真人原声句#{radio_idx} ({len(seg_ex2)/1000:.1f}s)",
            flush=True,
        )

        word_audio = (
            seg_w_ja
            + AudioSegment.silent(duration=300)
            + seg_w_zh
            + AudioSegment.silent(duration=450)
            + seg_ex1
            + AudioSegment.silent(duration=500)
            + seg_ex2
            + AudioSegment.silent(duration=650)
        )
        word_audio.export(cached_mp3, format="mp3", bitrate="128k")

    rec = {
        "word_id": wid,
        "raw": raw_display,
        "jp_ruby": jp_html,
    }
    return word_audio, rec


async def assemble_lesson(lesson_id: str, items: list, radio_full: AudioSegment):
    print(f"\n📦 正在构建优化版课程 {lesson_id} (共 {len(items)} 词)...", flush=True)
    full_audio = AudioSegment.silent(duration=200)
    sentences = []
    recs = []

    for idx, item in enumerate(items, 1):
        start_sec = round(len(full_audio) / 1000.0, 2)
        word_audio, rec = await build_word_v2(item, radio_full)
        full_audio += word_audio
        end_sec = round(len(full_audio) / 1000.0, 2)

        sentences.append({
            "id": idx,
            "word_id": rec["word_id"],
            "start": start_sec,
            "end": end_sec,
            "jp": rec["jp_ruby"],
            "cn": "",
        })
        recs.append(rec)

    # 追加 1.0s 结尾缓冲避免切课截断
    full_audio += AudioSegment.silent(duration=1000)
    sentences[-1]["end"] = round(len(full_audio) / 1000.0, 2)

    mp3_out = f"lessons/{lesson_id}.mp3"
    json_out = f"lessons/{lesson_id}.json"
    full_audio.export(mp3_out, format="mp3", bitrate="128k")
    with open(json_out, "w", encoding="utf-8") as f:
        json.dump(sentences, f, ensure_ascii=False, indent=2)
    print(f"✅ 课程 {lesson_id} 构建完成！总时长: {len(full_audio)/1000.0:.2f}s", flush=True)
    return recs


async def main():
    radio_full = AudioSegment.from_file(RADIO_MP3_PATH)
    print(f"📻 已加载 NHK 真人广播母带: {RADIO_MP3_PATH} ({len(radio_full)/1000.0:.2f}s)", flush=True)

    r1 = await assemble_lesson("2026-nhk-vocab-1", NEWS1_V2, radio_full)
    r2 = await assemble_lesson("2026-nhk-vocab-2", NEWS2_V2, radio_full)
    r3 = await assemble_lesson("2026-nhk-vocab-3", NEWS3_V2, radio_full)

    all_items = NEWS1_V2 + NEWS2_V2 + NEWS3_V2
    all_recs = await assemble_lesson("2026-nhk-vocab-all", all_items, radio_full)

    # 同步更新词库 JSON 与 NotebookLM 闪卡 Markdown
    with open("vocab_bank/nhk_20261119_vocab.json", "w", encoding="utf-8") as f:
        json.dump(all_recs, f, ensure_ascii=False, indent=2)

    md_lines = [
        "# 🇯🇵 NHKラジオニュース (2026/11/19 20:00) 三条新闻 N3+ 核心词汇闪卡库 (双例句原声版·共72词)\n",
        "| 编号 | 日语词条 (带假名) | 词性与中文释义 | 双例句对照 (①简单例句 / ②NHK广播原声) |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for rec in all_recs:
        wid = rec["word_id"]
        lines = rec["raw"].split("\n")
        head = lines[0]
        exs = "<br>".join(lines[1:])
        md_lines.append(
            f"| **【{wid}】** | {head.split()[0]} | {' '.join(head.split()[1:])} | {exs} |"
        )
    with open("NHK_20261119_NotebookLM_Flashcards.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md_lines) + "\n")

    # 更新 app.js 中的 MP3_VER 防止浏览器缓存旧音频
    with open("app.js", "r", encoding="utf-8") as f:
        app_js = f.read()
    app_js = re.sub(r"const MP3_VER = '[^']+';", "const MP3_VER = '20261211_nhk_v2';", app_js)
    with open("app.js", "w", encoding="utf-8") as f:
        f.write(app_js)
    print("✅ 已更新 app.js MP3_VER 缓存版本号与闪卡词库！")


if __name__ == "__main__":
    asyncio.run(main())
