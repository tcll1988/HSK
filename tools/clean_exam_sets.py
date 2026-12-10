#!/usr/bin/env python3
"""Clean and repair OCR, footer, punctuation, cloze-blank, and token artifacts
across all 54 HSK exam sets in exam/data/sets/*.js."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETS_DIR = ROOT / "exam/data/sets"
MANIFEST_PATH = ROOT / "exam/data/manifest.js"
VERSION = "20261210-cues1"

# Exact restoration map for the 15 OCR-corrupted blanks in 2013 scanned HSK 5 sets
HSK5_BLANK_FIXES = {
    ("H51327", "R-P1-49_52"): [
        ("人生也是如此，1  ，也不是人", "人生也是如此，（51），也不是人"),
        ("一点点信心、一点点1  ，你就有可能", "一点点信心、一点点（52），你就有可能"),
    ],
    ("H51327", "R-P1-53_56"): [
        ("判罚规则有关。1  比赛规定", "判罚规则有关。（54）比赛规定"),
        ("示意队员的1  。所以", "示意队员的（55）。所以"),
        ("三号队员的话，____  。", "三号队员的话，（56）。"),
    ],
    ("H51328", "R-P1-49_52"): [
        ("表现得很出色，j 〇_，他会很自然地", "表现得很出色，（50），他会很自然地"),
    ],
    ("H51328", "R-P1-53_56"): [
        ("更强调向阳，1  。南方则不同", "更强调向阳，（55）。南方则不同"),
    ],
    ("H51328", "R-P1-57_60"): [
        ("如果没有强壮的身体，_J 8_，所以", "如果没有强壮的身体，（58），所以"),
    ],
    ("H51329", "R-P1-49_52"): [
        ("有“失败综合征”的人，1  、没有失败压力的工作", "有“失败综合征”的人，（50）、没有失败压力的工作"),
    ],
    ("H51329", "R-P1-53_56"): [
        ("水土流失和沙漠化，1  。尤其是", "水土流失和沙漠化，（55）。尤其是"),
    ],
    ("H51329", "R-P1-57_60"): [
        ("品尝的蛋糕一样，都是1  。生命也有", "品尝的蛋糕一样，都是（58）。生命也有"),
    ],
    ("H51330", "R-P1-49_52"): [
        ("感到眼部疲劳，  。当然", "感到眼部疲劳，（50）。当然"),
    ],
    ("H51330", "R-P1-53_56"): [
        ("不露\n头的动作非常____  。", "不露\n头的动作非常（56）。"),
    ],
    ("H51330", "R-P1-57_60"): [
        ("大家听了都沉默不语，  ，只有李方膺", "大家听了都沉默不语，（58），只有李方膺"),
    ],
    ("H51332", "R-P1-46_48"): [
        ("是一种洞察力和i\n力。", "是一种洞察力和（46）\n力。"),
    ],
    ("H51332", "R-P1-49_52"): [
        ("它们虽不会说话，i  ，这能给孩子", "它们虽不会说话，（49），这能给孩子"),
        ("还能培养孩子的1  。", "还能培养孩子的（51）。"),
    ],
    ("H51332", "R-P1-53_56"): [
        ("婴儿不需母亲教导，1  。其二是用刀叉", "婴儿不需母亲教导，（53）。其二是用刀叉"),
    ],
    ("H51332", "R-P1-57_60"): [
        ("会见了 10位顾客，1  。", "会见了10位顾客，（58）。"),
    ],
}

WORD_TYPOS = [
    ("为米访做准备", "为采访做准备"),
    ("不肩于", "不屑于"),
    ("不肩与", "不屑与"),
    ("美好的牛活", "美好的生活"),
    ("太难写了丨”", "太难写了！”"),
    ("大暈", "大量"),
    ("反.射", "反射"),
    ("乂屯:新弹了 •曲", "又重新弹了一曲"),
    ("不可克月艮", "不可克服"),
    ("促讲", "促进"),
    ("松茸己经", "松茸已经"),
    ("讲宄", "讲究"),
    ("— —", "——"),
]


def strip_footers_and_typos(text: str, level: int, is_Ruby_level: bool = False) -> str:
    if not text:
        return text
    s = text

    # 1. Known OCR word/phrase typos
    for bad, good in WORD_TYPOS:
        if bad in s:
            s = s.replace(bad, good)

    # 2. Single em-dash '—' directly before a CJK char (where not '——') -> '一'
    s = re.sub(r"(?<!—)—(?=[\u4e00-\u9fff])", "一", s)

    # 3. Strip page footer / sidebar leaks (including mid-passage page breaks in 2-page stories/transcripts)
    s = re.sub(r"HSK\s*[（(][一二三四五六]级[）)]\s*样卷[-—\s]*(?:下面是[^\n]*?作答[-—\s]*)?", "", s)
    s = re.sub(r"\s*\d+\s*[-—]\s*\d+\s*H\s*\d+\s*[-—]\s*\d+\s*", "", s)
    s = re.sub(r"[ \t]*\n?[ \t]*H\s*\d{4,5}\s*(?:[-—]\s*\d*|力)?[ \t]*\n?", lambda m: "\n" if "\n" in m.group(0) else "", s)
    s = re.sub(r"\s*H\s+\d+\s*[-—]\s*\d+\s*$", "", s)
    s = re.sub(r"(?<=[\u4e00-\u9fff。！？）】”0-9])\s*H(?:\s*[-—]\s*\d*)?\s*$", "", s)
    s = re.sub(r"(?<=[\u4e00-\u9fff。！？？”）])\s*-\s*$", "", s)
    s = re.sub(r"\n{3,}", "\n\n", s)

    # 4. Strip trailing exam-end announcement from final listening transcript if attached
    s = re.sub(r"\n*(?:一共\s*\d+\s*个题，每题听[一两]次。|听力考试\s*现在\s*结束。)\s*$", "", s)

    # 5. HSK 1 & 2 ruby Pinyin punctuation leaks & intra-word spacing
    if is_Ruby_level:
        # Collapse leaked Pinyin punctuation sequences after Chinese sentence-final punctuation
        s = re.sub(r"([。！？])[。．！？，,\s]+(?=\n|$|[男女AB][：:])", r"\1", s)
        s = re.sub(r"？[，,]\s*[？．.]?", "？", s)
        s = re.sub(r"。[．.，,]\s*[？．.]?", "。", s)
        s = re.sub(r"？？+", "？", s)
        s = re.sub(r"。。+", "。", s)
        # Collapse horizontal spaces inside Chinese text (preserving blanks （　　） and newlines)
        s = re.sub(r"(?<=[\u4e00-\u9fff])[ \t]+(?=[\u4e00-\u9fff，。！？、；：“”（）])", "", s)
        s = re.sub(r"(?<=[，。！？：])[ \t]+(?=[\u4e00-\u9fff])", "", s)
        s = re.sub(r"(?<=\d)[ \t]+(?=[\u4e00-\u9fff])", "", s)
        s = re.sub(r"(?<=[\u4e00-\u9fff])[ \t]+(?=\d)", "", s)

    # 6. Normalize dialogue speaker colons ("A :..." -> "A：...") and place speaker turns on clean lines
    s = re.sub(r"(^|\n|(?<=[。！？？”）]))[ \t]*([AB男女]|问)[ \t]*:[ \t]*", r"\1\2：", s)
    s = re.sub(r"(?<=[。！？？”）])[ \t]*(?=(?:[男女AB]|问)：)", "\n", s)

    return s.strip()


def wrap_hsk5_cloze_blanks(passage: str, r0: int, r1: int) -> str:
    s = passage
    # Special case in H51003: "把577天" -> "把（57）7天"
    if r0 <= 57 <= r1:
        s = s.replace("把577天", "把（57）7天")
    for qn in range(r0, r1 + 1):
        # Replace _47 _ or （47） or bare 47 with clean （47）
        s = re.sub(rf"[_\s]*[（(]\s*{qn}\s*[）)][_\s]*", f"（{qn}）", s)
        if f"（{qn}）" not in s:
            s = re.sub(rf"[_\s]* (?<!\d){qn}(?!\d)[_\s]*|(?<!\d)_*{qn}_*(?!\d)", f"（{qn}）", s)
    # Clean spaces immediately around （NN） inside Chinese sentences
    s = re.sub(r"(?<=[\u4e00-\u9fff，：、“])[ \t]+(?=（\d{2}）)", "", s)
    s = re.sub(r"(?<=（\d{2}）)[ \t]+(?=[\u4e00-\u9fff，。！？、；：”])", "", s)
    s = re.sub(r"[ \t]+,", "，", s)
    return s


def fix_leading_number_pinyin(zh: str, py: str) -> str:
    if not zh or not py:
        return py
    m = re.match(r"^(\d+)", zh.strip())
    if m and not re.match(r"^\d+", py.strip()):
        return f"{m.group(1)} {py.strip()}"
    return py.strip()


GROUP_PASSAGE_RE = re.compile(r"\n第\s*(\d+)\s*[到至]\s*(\d+)\s*题是根据下面一段(?:对话|话|采访)[：:]\s*\n")
TRAILING_ANNOUNCEMENT_RE = re.compile(r"\n现在开始第\s*\d+\s*[到至]\s*\d+\s*题[：:]?\s*$")


def move_listening_group_passages(d):
    """Give each shared-passage listening question its own passage.

    In a few sets the passage of 第31到32题 etc. was attached to the end of the
    previous question's transcript, and the later questions only had their
    question sentence. The audio plays the passage right before those
    questions, so the passage belongs to them (format: passage + 问（n）：…).
    Running this again changes nothing.
    """
    pending = {}
    for q in sorted((q for q in d["questions"] if q["section"] == "listening"), key=lambda q: q["n"]):
        t = q.get("transcript") or ""
        t = TRAILING_ANNOUNCEMENT_RE.sub("", t)
        m = GROUP_PASSAGE_RE.search(t)
        if m:
            passage = t[m.end():].strip()
            for n in range(int(m.group(1)), int(m.group(2)) + 1):
                pending[n] = passage
            t = t[: m.start()].rstrip()
        if q["n"] in pending and pending[q["n"]] not in t:
            t = f"{pending[q['n']]}\n\n问（{q['n']}）：{t.strip()}"
        q["transcript"] = t


def main():
    updated_files = 0
    for sf in sorted(SETS_DIR.glob("*.js")):
        raw = sf.read_text(encoding="utf-8")
        d = json.loads(raw.split("] =", 1)[1].strip().rstrip(";"))
        sid = d["id"]
        lvl = d["level"]
        is_ruby = lvl <= 2

        for sec in d["sections"]:
            for pt in sec["parts"]:
                pnum = pt["part"]
                for g in pt.get("groups", []):
                    # 1. Remove bogus duplicate empty 'A' pool item in HSK 1 R-P3-G1
                    if g.get("poolType") == "text" and g.get("pool"):
                        cleaned_pool = []
                        seen_keys = set()
                        # Filter out pure-punctuation bogus entries first
                        candidates = [
                            p for p in g["pool"]
                            if not re.fullmatch(r"[.．,，。！？\s]+", p.get("text", ""))
                        ]
                        for p in candidates:
                            if p["key"] in seen_keys:
                                continue
                            seen_keys.add(p["key"])
                            p["text"] = strip_footers_and_typos(p.get("text", ""), lvl, is_ruby)
                            if is_ruby and p.get("pinyin"):
                                p["pinyin"] = fix_leading_number_pinyin(p["text"], p["pinyin"])
                            cleaned_pool.append(p)
                        g["pool"] = cleaned_pool

                    # 2. Clean group passages & HSK 5 Reading Part 1 cloze blanks
                    if g.get("passage"):
                        pas = g["passage"]
                        if (sid, g["id"]) in HSK5_BLANK_FIXES:
                            for old, new in HSK5_BLANK_FIXES[(sid, g["id"])]:
                                pas = pas.replace(old, new)
                        pas = strip_footers_and_typos(pas, lvl, is_ruby)
                        if lvl == 5 and sec["key"] == "reading" and pnum == 1:
                            r0, r1 = g["range"]
                            pas = wrap_hsk5_cloze_blanks(pas, r0, r1)
                        g["passage"] = pas

        for q in d["questions"]:
            qn = q["n"]
            for fn in ("prompt", "question", "transcript", "passage"):
                if q.get(fn):
                    q[fn] = strip_footers_and_typos(q[fn], lvl, is_ruby)
            if is_ruby and q.get("promptPinyin"):
                q["promptPinyin"] = fix_leading_number_pinyin(q.get("prompt", ""), q["promptPinyin"])

            # Clean options
            for o in q.get("options", []):
                if o.get("text"):
                    o["text"] = strip_footers_and_typos(o["text"], lvl, is_ruby)
                    if is_ruby and o.get("pinyin"):
                        o["pinyin"] = fix_leading_number_pinyin(o["text"], o["pinyin"])

            # Specific clipped options in H20000 & H21112
            if sid == "H20000" and qn == 26:
                for o in q["options"]:
                    if o["key"] == "C" and o["text"] == "非常":
                        o["text"] = "非常小"
            elif sid == "H20000" and qn == 35:
                for o in q["options"]:
                    if o["key"] == "C" and o["text"] == "说得太":
                        o["text"] = "说得太快"
            elif sid == "H21112" and qn == 31:
                for o in q["options"]:
                    if o["key"] == "B" and o["text"] == "回答得不":
                        o["text"] = "回答得不对"
            elif sid == "H21112" and qn == 35:
                for o in q["options"]:
                    if o["key"] == "C" and o["text"] == "女的很":
                        o["text"] = "女的很忙"

            # Clean answers & writing tokens/keywords
            if q["type"] == "scramble":
                ans = strip_footers_and_typos(q.get("answer", ""), lvl, False)
                ans = re.sub(r"\s*[（(]参考答案[）)]\s*$", "", ans)
                q["answer"] = ans

                # Specific scramble token repairs
                if sid == "H41001" and qn == 90:
                    q["tokens"] = ["已经", "报名人数", "900", "超过了"]
                elif sid == "H41332" and qn == 87:
                    q["tokens"] = ["著名的", "是", "她丈夫", "京剧演员"]
                elif sid == "H51328" and qn == 92:
                    q["tokens"] = ["牛仔裤", "这条", "一点儿", "都不结实"]
                elif sid == "H51332" and qn == 95:
                    q["tokens"] = ["基础设施", "那个城市的", "不够", "还", "完善"]
                else:
                    new_toks = []
                    for tk in q.get("tokens", []):
                        tk = strip_footers_and_typos(tk, lvl, False)
                        tk = re.sub(r"^['’‘\"“”丨|:：]+|['’‘\"“”丨|:：]+$", "", tk)
                        if sid == "H51332" and qn == 94 and tk == "我不小心1":
                            tk = "我不小心"
                        if tk:
                            new_toks.append(tk)
                    q["tokens"] = new_toks

            elif q["type"] == "essay":
                ans = strip_footers_and_typos(q.get("answer", ""), lvl, False)
                if re.fullmatch(r"[（(ď]?\s*略\s*[）)Đ]?", ans):
                    ans = ""
                q["answer"] = ans
                if sid == "H51327" and qn == 99:
                    q["keywords"] = ["博物馆", "保存", "讲解员", "丰富", "值得"]

        move_listening_group_passages(d)

        out_js = (
            "window.HSK_EXAM_SETS = window.HSK_EXAM_SETS || {};\n"
            f"window.HSK_EXAM_SETS[{json.dumps(sid)}] = "
            + json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            + ";\n"
        )
        if out_js != raw:
            sf.write_text(out_js, encoding="utf-8")
            updated_files += 1

    # Bump manifest version
    m_raw = MANIFEST_PATH.read_text(encoding="utf-8")
    m_data = json.loads(m_raw.split("=", 1)[1].strip().rstrip(";"))
    m_data["version"] = VERSION
    MANIFEST_PATH.write_text(
        "window.HSK_EXAM_MANIFEST = "
        + json.dumps(m_data, ensure_ascii=False, indent=2)
        + ";\n",
        encoding="utf-8",
    )
    print(f"Cleaned {updated_files}/54 set files; manifest version={VERSION}.")


if __name__ == "__main__":
    main()
