#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 public/data/questions.json 导出为单文件交互式挖空练习版。

生成物：
  挖空完整版/829挖空完整版.html                单文件网页，双击即可用，点击空显示答案
  挖空完整版/829挖空完整版-空白练习版.pdf      （--pdf 时生成）答案全部遮住，适合打印
  挖空完整版/829挖空完整版-答案对照版.pdf      （--pdf 时生成）答案全部显示，适合对照
  挖空完整版/使用说明.txt

用法：
  python tools/export_cloze_html.py
  python tools/export_cloze_html.py --pdf
  python tools/export_cloze_html.py --pdf --browser "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
"""

from __future__ import annotations

import argparse
import base64
import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_QUESTIONS = ROOT / "public" / "data" / "questions.json"
DEFAULT_PUBLIC = ROOT / "public"
DEFAULT_OUT_DIR = ROOT / "挖空完整版"

HTML_NAME = "829挖空完整版.html"
PDF_BLANK_NAME = "829挖空完整版-空白练习版.pdf"
PDF_ANSWER_NAME = "829挖空完整版-答案对照版.pdf"
README_NAME = "使用说明.txt"

TYPE_LABELS = {
    "definition": "定义",
    "classification": "分类",
    "condition": "条件",
    "mechanism": "机理",
    "effect": "作用",
    "result": "结果",
    "formula": "公式",
    "value": "数值",
    "mnemonic": "口诀",
    "list": "条目",
    "example": "例子",
}

CLOZE_HINTS = {
    "keyword": "关键词",
    "formula": "公式",
    "value": "数值",
    "mnemonic": "口诀",
}


# --------------------------------------------------------------------------- 数据


def esc(value: object) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def load_questions(path: Path) -> list[dict]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    questions = raw.get("questions")
    if not isinstance(questions, list) or not questions:
        raise SystemExit(f"题库文件里没有 questions 数组：{path}")
    return questions


def count_blanks(question: dict) -> int:
    return sum(
        len(block.get("clozes") or [])
        for block in question.get("blocks") or []
        if block.get("type") == "paragraph"
    )


def collect_image_sources(questions: list[dict]) -> list[str]:
    return sorted(
        {
            block["src"]
            for question in questions
            for block in question.get("blocks") or []
            if block.get("type") == "image" and block.get("src")
        }
    )


def build_image_map(questions: list[dict], public_root: Path, max_side: int, quality: int) -> dict[str, str]:
    """把公式图压到适合屏幕/打印的尺寸，再转成 base64 data URI，保证 HTML 单文件可离线使用。"""
    from PIL import Image

    image_map: dict[str, str] = {}
    for src in collect_image_sources(questions):
        image_path = public_root / src.lstrip("/")
        if not image_path.is_file():
            print(f"  [警告] 找不到图片：{image_path}（已跳过）", file=sys.stderr)
            continue
        with Image.open(image_path) as image:
            image = image.convert("RGB")
            width, height = image.size
            scale = min(1.0, max_side / max(width, height))
            if scale < 1.0:
                image = image.resize(
                    (max(1, round(width * scale)), max(1, round(height * scale))),
                    Image.LANCZOS,
                )
            buffer = io.BytesIO()
            image.save(
                buffer,
                "JPEG",
                quality=quality,
                optimize=True,
                progressive=True,
                subsampling=1,
            )
        image_map[src] = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
    return image_map


# --------------------------------------------------------------------------- 渲染


def render_paragraph(block: dict, question_id: int, block_index: int) -> str:
    text = block.get("text") or ""
    clozes = block.get("clozes") or []
    chunks: list[str] = []
    cursor = 0
    for cloze_index, cloze in enumerate(clozes):
        start = int(cloze.get("start", 0))
        end = int(cloze.get("end", 0))
        # 防御：非法范围直接跳过，保证正文不丢字
        if start < cursor or start >= end or end > len(text):
            continue
        if start > cursor:
            chunks.append(esc(text[cursor:start]))
        answer = cloze.get("answer") or text[start:end]
        cloze_type = cloze.get("clozeType") or "keyword"
        blank_id = f"{question_id}-{block_index}-{cloze_index}"
        hint = CLOZE_HINTS.get(cloze_type, "关键词")
        chunks.append(
            f'<span class="blank" role="button" tabindex="0" aria-pressed="false"'
            f' data-bid="{blank_id}" data-t="{esc(cloze_type)}"'
            f' title="点击显示答案（{hint}）"><span class="blank-sizer">{esc(answer)}</span></span>'
        )
        cursor = end
    if cursor < len(text):
        chunks.append(esc(text[cursor:]))
    return "".join(chunks)


def render_question(question: dict, image_map: dict[str, str]) -> str:
    question_id = int(question["id"])
    chapter = question.get("chapter") or {}
    category = question.get("category") or ""
    title = question.get("title") or ""

    body_parts: list[str] = []
    for block_index, block in enumerate(question.get("blocks") or []):
        block_type = block.get("type")
        if block_type == "paragraph":
            body_parts.append(f"<p>{render_paragraph(block, question_id, block_index)}</p>")
        elif block_type == "spacer":
            body_parts.append('<div class="spacer" aria-hidden="true"></div>')
        elif block_type == "separator":
            body_parts.append('<hr class="sep">')
        elif block_type == "image":
            src = block.get("src") or ""
            data_uri = image_map.get(src)
            if not data_uri:
                continue
            figure_id = f"{question_id}-{block_index}"
            body_parts.append(
                f'<figure class="q-fig" data-fid="{figure_id}">'
                f'<img class="q-img" src="{data_uri}" alt="第 {question_id} 题公式或示意图"'
                f' loading="lazy" decoding="async">'
                f'<button type="button" class="fig-cover" aria-label="显示第 {question_id} 题的公式或示意图">'
                f'<span class="fig-txt screen-only">点击显示公式 / 示意图</span>'
                f'<span class="fig-txt print-only">（公式 / 示意图，见答案对照版）</span>'
                f"</button></figure>"
            )

    blank_total = count_blanks(question)
    type_label = TYPE_LABELS.get(category, "综合")
    return (
        f'<article class="card" id="q{question_id}" data-id="{question_id}"'
        f' data-ch="{int(chapter.get("number") or 0)}" data-title="{esc(title)}">'
        f'<header class="card-head">'
        f'<span class="q-no">第 {question_id} 题</span>'
        f'<span class="q-type">{esc(type_label)}</span>'
        f'<span class="q-count">0 / {blank_total}</span>'
        f'<button type="button" class="card-toggle" aria-pressed="false">显示本题</button>'
        f"</header>"
        f'<div class="card-body">{"".join(body_parts)}</div>'
        f"</article>"
    )


def render_chapters(questions: list[dict], image_map: dict[str, str]) -> tuple[str, str, int]:
    groups: dict[int, dict] = {}
    order: list[int] = []
    for question in questions:
        chapter = question.get("chapter") or {}
        number = int(chapter.get("number") or 0)
        if number not in groups:
            groups[number] = {
                "label": chapter.get("label") or f"第 {number} 章",
                "title": chapter.get("title") or "综合题",
                "questions": [],
            }
            order.append(number)
        groups[number]["questions"].append(question)

    sections: list[str] = []
    chips: list[str] = ['<button type="button" class="chip active" data-ch="">全部章节</button>']
    for number in order:
        group = groups[number]
        blank_total = sum(count_blanks(question) for question in group["questions"])
        cards = "\n".join(render_question(question, image_map) for question in group["questions"])
        sections.append(
            f'<section class="chapter" id="ch{number}" data-ch="{number}">'
            f'<h2 class="chapter-head"><span class="ch-no">{esc(group["label"])}</span>'
            f'<span class="ch-name">{esc(group["title"])}</span>'
            f'<span class="ch-meta">{len(group["questions"])} 题 · {blank_total} 空</span></h2>'
            f"{cards}</section>"
        )
        chips.append(
            f'<button type="button" class="chip" data-ch="{number}">'
            f'{esc(group["label"])} {esc(group["title"])}</button>'
        )
    return "\n".join(sections), "".join(chips), len(order)


# --------------------------------------------------------------------------- 模板


CSS = r"""
*,*::before,*::after{box-sizing:border-box}
:root{
  --font:-apple-system,BlinkMacSystemFont,"Segoe UI","Microsoft YaHei","PingFang SC","Hiragino Sans GB","Noto Sans CJK SC","Source Han Sans SC",sans-serif;
  --bg:#f2f5f3;--paper:#fff;--ink:#1c2a25;--ink-2:#43534c;--muted:#7d8d86;
  --accent:#147d69;--accent-ink:#0b5b4c;--accent-soft:#e2f2ec;
  --line:#dfe7e3;--line-strong:#c7d5cf;
  --shadow:0 1px 2px rgba(16,40,34,.04),0 12px 30px -22px rgba(16,40,34,.4);
}
html{-webkit-text-size-adjust:100%;scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--font);font-size:16px;line-height:1.8}
button{font:inherit;color:inherit}
[hidden]{display:none!important}
code{font-family:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;font-size:.92em;background:#eef4f1;border-radius:4px;padding:0 4px}
.print-only{display:none!important}

/* ---------- 顶部工具栏 ---------- */
.topbar{position:sticky;top:0;z-index:60;background:rgba(255,255,255,.94);backdrop-filter:blur(12px);border-bottom:1px solid var(--line);box-shadow:0 6px 18px -18px rgba(16,40,34,.5)}
.topbar-inner{max-width:1060px;margin:0 auto;padding:10px 20px 8px}
.bar{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.brand{display:flex;align-items:center;gap:10px;margin-right:auto;min-width:200px}
.brand-logo{width:40px;height:40px;flex:0 0 auto;border-radius:11px;display:grid;place-items:center;background:linear-gradient(140deg,#1a917a,#0d5f50);color:#fff;font-weight:700;font-size:14px;letter-spacing:.06em;box-shadow:0 8px 16px -10px rgba(13,95,80,.9)}
.brand-text h1{margin:0;font-size:15.5px;font-weight:700;letter-spacing:.02em;line-height:1.3}
.brand-text p{margin:0;font-size:11.5px;color:var(--muted);line-height:1.35}
.tools{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.search{position:relative;display:flex;align-items:center}
.search input{width:200px;height:34px;border:1px solid var(--line-strong);border-radius:9px;padding:0 30px 0 30px;background:#fff;font:inherit;font-size:13px;color:var(--ink);outline:none;transition:border-color .15s,box-shadow .15s}
.search input:focus{border-color:var(--accent);box-shadow:0 0 0 3px var(--accent-soft)}
.search .si{position:absolute;left:9px;font-size:16px;line-height:1;color:var(--muted);pointer-events:none}
.search .search-clear{position:absolute;right:5px;border:0;background:none;color:var(--muted);font-size:16px;line-height:1;padding:4px 6px;border-radius:6px;cursor:pointer;display:none}
.search.has-value .search-clear{display:block}
.jump{display:flex;align-items:center;gap:4px}
.jump input{width:64px;height:34px;border:1px solid var(--line-strong);border-radius:9px;background:#fff;text-align:center;font:inherit;font-size:13px;outline:none;padding:0 4px}
.jump input:focus{border-color:var(--accent)}
.jump button{height:34px;border:1px solid var(--line-strong);border-radius:9px;background:#fff;padding:0 10px;font-size:12.5px;cursor:pointer}
.jump button:hover{border-color:var(--accent);color:var(--accent)}
.tb{border:1px solid var(--line-strong);background:#fff;border-radius:9px;height:34px;padding:0 12px;font-size:12.5px;cursor:pointer;color:var(--ink-2);white-space:nowrap;transition:border-color .15s,color .15s,background .15s}
.tb:hover{border-color:var(--accent);color:var(--accent)}
.tb.primary{background:var(--accent);border-color:var(--accent);color:#fff}
.tb.primary:hover{background:var(--accent-ink);border-color:var(--accent-ink);color:#fff}
.chips{display:flex;gap:6px;overflow-x:auto;padding:9px 0 2px;scrollbar-width:none;-ms-overflow-style:none}
.chips::-webkit-scrollbar{display:none}
.chip{flex:0 0 auto;border:1px solid var(--line-strong);background:#fff;border-radius:999px;padding:4px 12px;font-size:12.5px;color:var(--ink-2);cursor:pointer;white-space:nowrap;transition:all .15s}
.chip:hover{border-color:var(--accent);color:var(--accent)}
.chip.active{background:var(--accent);border-color:var(--accent);color:#fff}
.progress-row{display:flex;align-items:center;gap:10px;padding:8px 0 3px;font-size:12px;color:var(--muted)}
.progress{flex:1;height:5px;background:#e5ece8;border-radius:999px;overflow:hidden}
.progress i{display:block;height:100%;width:0;border-radius:999px;background:linear-gradient(90deg,#2aa88a,#147d69);transition:width .25s ease}
.progress-text,.filter-text{font-variant-numeric:tabular-nums;white-space:nowrap}
.filter-text{color:var(--accent-ink)}

/* ---------- 页面与封面 ---------- */
.page{max-width:1060px;margin:0 auto;padding:0 20px 56px}
.hero{position:relative;overflow:hidden;margin:22px 0 6px;padding:28px 30px 24px;border-radius:18px;color:#fff;
  background:radial-gradient(120% 160% at 88% -20%,#3fc0a0 0%,rgba(63,192,160,0) 55%),linear-gradient(135deg,#0d5f50 0%,#147d69 52%,#1f9c81 100%);
  box-shadow:0 18px 40px -26px rgba(10,70,58,.7)}
.hero::after{content:"";position:absolute;right:-70px;bottom:-100px;width:280px;height:280px;border-radius:50%;border:1px solid rgba(255,255,255,.22);box-shadow:0 0 0 40px rgba(255,255,255,.05),0 0 0 80px rgba(255,255,255,.04);pointer-events:none}
.hero-kicker{margin:0;font-size:12px;letter-spacing:.2em;color:rgba(255,255,255,.72)}
.hero h1{position:relative;z-index:1;margin:8px 0 4px;font-size:clamp(23px,3.2vw,30px);line-height:1.28;letter-spacing:.02em;font-weight:700}
.hero h1 span{display:block;margin-top:6px;font-size:.6em;font-weight:600;letter-spacing:.1em;color:rgba(255,255,255,.86)}
.hero-stats{position:relative;z-index:1;display:flex;gap:26px;flex-wrap:wrap;margin:16px 0 0;padding:0;list-style:none}
.hero-stats li{font-size:12px;color:rgba(255,255,255,.72)}
.hero-stats b{display:block;font-size:22px;line-height:1.2;font-weight:700;color:#fff}
.hero-howto{position:relative;z-index:1;margin:16px 0 0;padding:11px 15px;border-radius:10px;background:rgba(255,255,255,.13);font-size:13px;line-height:1.75;color:rgba(255,255,255,.94)}
.hero-howto b{color:#fff}
.cover-fields{display:none}
.cf-item{white-space:nowrap}
.cf-line{display:inline-block;min-width:30mm;height:1.15em;margin-left:1mm;vertical-align:-.2em;border-bottom:none}

/* ---------- 章节与题目卡片 ---------- */
.chapter{margin-top:34px;scroll-margin-top:150px}
.chapter-head{position:relative;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;margin:0 0 14px;padding-left:14px;font-size:19px;font-weight:700;letter-spacing:.01em}
.chapter-head::before{content:"";position:absolute;left:0;top:.14em;bottom:.14em;width:4px;border-radius:2px;background:var(--accent)}
.ch-no{color:var(--accent);font-size:15px;font-weight:700}
.ch-meta{margin-left:auto;font-size:12px;font-weight:400;color:var(--muted);font-variant-numeric:tabular-nums}
.card{background:var(--paper);border:1px solid var(--line);border-radius:13px;padding:14px 20px 16px;margin:0 0 12px;box-shadow:0 1px 2px rgba(16,40,34,.03);transition:border-color .18s,box-shadow .18s;scroll-margin-top:150px}
.card:hover{border-color:#d0dcd6;box-shadow:var(--shadow)}
.card-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:0 0 5px}
.q-no{font-size:12px;font-weight:700;letter-spacing:.03em;color:var(--accent-ink);background:var(--accent-soft);border-radius:7px;padding:1px 8px}
.q-type{font-size:11.5px;line-height:1.7;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:0 8px}
.q-count{margin-left:auto;font-size:11.5px;color:#9aa8a2;font-variant-numeric:tabular-nums}
.card.is-done .q-count{color:var(--accent);font-weight:600}
.card-toggle{font-size:11.5px;line-height:1.6;border:1px solid var(--line-strong);background:#f8fbfa;border-radius:7px;padding:2px 9px;cursor:pointer;color:var(--ink-2);transition:all .15s}
.card-toggle:hover{border-color:var(--accent);color:var(--accent)}
.card-body{font-size:16px;line-height:2}
.card-body p{margin:0 0 10px}
.card-body p:last-child{margin-bottom:0}
.spacer{height:10px}
hr.sep{border:0;border-top:1px solid var(--line);margin:14px 0}

/* ---------- 挖空 ---------- */
.blank{display:inline;padding:1px 2px 0;border-bottom:2px solid var(--accent);border-radius:2px;background:rgba(20,125,105,.06);cursor:pointer;outline:none;
  -webkit-box-decoration-break:clone;box-decoration-break:clone;transition:background .12s,border-color .12s}
.blank-sizer{visibility:hidden}
.blank:hover{background:var(--accent-soft)}
.blank[data-t="mnemonic"]{border-bottom-style:dashed}
.blank:focus-visible{box-shadow:0 0 0 3px rgba(20,125,105,.22)}
.blank.on{background:var(--accent-soft);border-bottom-color:var(--accent-ink)}
.blank.on .blank-sizer{visibility:visible;color:var(--accent-ink);font-weight:600}

/* ---------- 公式图 ---------- */
.q-fig{position:relative;margin:12px 0;line-height:0;text-align:center}
.q-img{display:block;max-width:min(100%,620px);max-height:360px;margin:0 auto;border-radius:8px;background:#fff;object-fit:contain}
.fig-cover{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;min-height:96px;border:1px dashed var(--line-strong);border-radius:10px;background:repeating-linear-gradient(135deg,#f7faf9,#f7faf9 11px,#eff6f2 11px,#eff6f2 22px);color:var(--accent);font-size:13px;line-height:1.5;cursor:pointer;transition:border-color .15s}
.fig-cover:hover{border-color:var(--accent)}
.fig-txt{pointer-events:none}
.q-fig.on .fig-cover{display:none}

/* ---------- 页脚与浮钮 ---------- */
.empty{margin:40px 0;text-align:center;color:var(--muted);font-size:14px}
.foot{margin-top:42px;padding:18px 2px 6px;border-top:1px solid var(--line);font-size:12.5px;line-height:1.9;color:var(--muted)}
.foot p{margin:0 0 8px}
.foot button{border:0;background:none;padding:0;color:var(--accent);font-size:12.5px;text-decoration:underline;cursor:pointer}
.to-top{position:fixed;right:20px;bottom:22px;z-index:70;display:none;place-items:center;width:46px;height:46px;border:0;border-radius:50%;background:var(--accent);color:#fff;font-size:18px;cursor:pointer;box-shadow:0 12px 26px -12px rgba(13,95,80,.95)}
.to-top.show{display:grid}
@keyframes card-flash{0%{box-shadow:0 0 0 0 rgba(20,125,105,.4)}70%{box-shadow:0 0 0 12px rgba(20,125,105,0)}100%{box-shadow:0 0 0 0 rgba(20,125,105,0)}}
.card.flash{border-color:var(--accent);animation:card-flash 1.6s ease}
.noscript{max-width:1060px;margin:24px auto;padding:14px 18px;border-radius:10px;background:#fff5e5;border:1px solid #f0d6a8;color:#7a5200;font-size:14px}

/* ---------- 窄屏 ---------- */
@media (max-width:900px){
  .topbar{position:static}
  .topbar-inner{padding:10px 12px 6px}
  .page{padding:0 12px 44px}
  .brand{min-width:0;margin-right:0}
  .brand-text p{display:none}
  .tools{width:100%;gap:6px}
  .search{flex:1 1 100%}
  .search input{width:100%}
  .jump{display:none}
  .hero{margin-top:14px;padding:22px 20px 18px;border-radius:15px}
  .hero-stats{gap:18px}
  .hero-stats b{font-size:19px}
  .hero-howto{font-size:12.5px}
  .chapter{margin-top:26px}
  .chapter-head{font-size:17px}
  .card{padding:12px 14px 14px;border-radius:11px}
  .card-body{font-size:15.5px;line-height:1.95}
  .q-count{display:none}
}
@media (max-width:560px){
  .tb{height:32px;padding:0 9px;font-size:12px}
  .hero-howto{padding:10px 12px}
  .to-top{right:14px;bottom:16px;width:42px;height:42px}
}
@media (hover:none){
  .blank{padding:2px 3px 1px}
}

/* ---------- 打印 ---------- */
@page{size:A4;margin:15mm 14mm 16mm}
@media print{
  html{scroll-behavior:auto}
  body{background:#fff;color:#111;font-size:10.2pt;line-height:1.72;-webkit-print-color-adjust:exact;print-color-adjust:exact}
  .topbar,.to-top,.card-toggle,.q-count,.screen-only,.empty{display:none!important}
  .print-only{display:block!important}
  .page{max-width:none;margin:0;padding:0}

  .hero{min-height:225mm;margin:0;padding:0 0 8mm;border:0;border-bottom:1.5pt solid #147d69;border-radius:0;background:none!important;box-shadow:none;color:#111;break-after:page}
  .hero::after{display:none}
  .hero-kicker{color:#147d69;letter-spacing:.18em}
  .hero h1{margin:8mm 0 4mm;color:#111;font-size:25pt}
  .hero h1 span{color:#3d4d47;font-size:12pt}
  .hero-stats{margin:10mm 0 0;gap:22mm}
  .hero-stats li{color:#55635d;font-size:9.5pt}
  .hero-stats b{color:#147d69;font-size:17pt}
  .hero-howto{margin-top:10mm;padding:5mm 6mm;background:#f3f8f6;color:#222;font-size:9.8pt;line-height:1.85}
  .hero-howto b{color:#0b5b4c}
  .print-blank-only,.print-answer-only{display:none!important}
  body.print-blank .print-blank-only{display:block!important}
  body.print-answer .print-answer-only{display:block!important}
  .cover-fields{display:flex!important;flex-wrap:wrap;gap:9mm 16mm;margin-top:14mm;font-size:10.5pt;color:#222}
  .cf-line{display:inline-block;min-width:30mm;height:1.15em;margin-left:1.5mm;vertical-align:-.22em;border-bottom:.8pt solid #666}

  .chapter{margin-top:0}
  .chapter + .chapter{break-before:page}
  .chapter-head{margin:0 0 4mm;padding-left:9pt;font-size:14pt;break-after:avoid}
  .ch-no{font-size:11pt}
  .ch-meta{font-size:8.5pt;color:#666}
  .card{margin:0;padding:6.5pt 0 7.5pt;border:0;border-top:.6pt solid #dbe3df;border-radius:0;box-shadow:none}
  .card:hover{box-shadow:none}
  .card-head{margin:0 0 2.5pt;gap:6pt;break-after:avoid}
  .q-no{padding:0;background:none;color:#111;font-size:9.5pt;font-weight:700}
  .q-type{font-size:8pt;color:#666;border-color:#ccc}
  .card-body{font-size:10.2pt;line-height:1.72}
  .card-body p{margin:0 0 3pt;orphans:2;widows:2}
  .spacer{height:3.5pt}

  .blank{padding:0;border-radius:0;border-bottom:1pt solid #555;background:none!important;box-decoration-break:clone;-webkit-box-decoration-break:clone}
  .blank[data-t="mnemonic"]{border-bottom-style:dashed}
  .blank .blank-sizer{visibility:hidden!important}
  body.print-answer .blank{border-bottom:0}
  body.print-answer .blank .blank-sizer{visibility:visible!important;color:#0b5b4c;font-weight:600;text-decoration:underline;text-decoration-thickness:.8pt;text-underline-offset:2pt}

  .q-fig{margin:4pt 0}
  .q-img{max-width:100%;max-height:82mm;border-radius:0}
  body.print-blank .q-fig{min-height:32mm}
  body.print-blank .q-img{display:none!important}
  body.print-blank .fig-cover{position:static;display:flex!important;height:32mm;font-size:8.5pt;background:none}
  body.print-answer .fig-cover{display:none!important}

  .foot{margin-top:8mm;padding-top:4mm;border-top:.6pt solid #ccc;font-size:8.5pt;color:#555;break-inside:avoid}
}
"""

JS = r"""
(function () {
  'use strict';

  var STORE_KEY = 'cloze829.v1';
  var body = document.body;
  var blankEls = Array.prototype.slice.call(document.querySelectorAll('.blank'));
  var figEls = Array.prototype.slice.call(document.querySelectorAll('.q-fig'));
  var cards = Array.prototype.slice.call(document.querySelectorAll('.card'));
  var chapters = Array.prototype.slice.call(document.querySelectorAll('.chapter'));
  var totalBlanks = blankEls.length;

  var blankById = Object.create(null);
  blankEls.forEach(function (el) { blankById[el.getAttribute('data-bid')] = el; });
  var figById = Object.create(null);
  figEls.forEach(function (el) { figById[el.getAttribute('data-fid')] = el; });

  var revealed = new Set();
  var revealedFigs = new Set();
  var saveTimer = 0;

  try {
    var stored = JSON.parse(window.localStorage.getItem(STORE_KEY) || 'null');
    if (stored && Array.isArray(stored.blank)) {
      stored.blank.forEach(function (id) { if (blankById[id]) { revealed.add(id); } });
    }
    if (stored && Array.isArray(stored.fig)) {
      stored.fig.forEach(function (id) { if (figById[id]) { revealedFigs.add(id); } });
    }
  } catch (err) { /* 隐私模式或禁用存储时静默降级 */ }

  function scheduleSave() {
    if (saveTimer) { window.clearTimeout(saveTimer); }
    saveTimer = window.setTimeout(persist, 300);
  }

  function persist() {
    saveTimer = 0;
    try {
      window.localStorage.setItem(STORE_KEY, JSON.stringify({
        v: 1,
        blank: Array.from(revealed),
        fig: Array.from(revealedFigs)
      }));
    } catch (err) { /* 忽略存储不可用或超额 */ }
  }

  var progressBar = document.getElementById('progressBar');
  var progressText = document.getElementById('progressText');

  function updateProgress() {
    var shown = revealed.size;
    var percent = totalBlanks ? (shown / totalBlanks) * 100 : 0;
    if (progressBar) { progressBar.style.width = percent.toFixed(2) + '%'; }
    if (progressText) {
      progressText.textContent = '已揭示 ' + shown + ' / ' + totalBlanks + ' 空' + (shown === totalBlanks ? ' · 全部完成' : '');
    }
  }

  var cardStats = new Map();
  cards.forEach(function (card) {
    cardStats.set(card, {
      total: card.querySelectorAll('.blank').length,
      countEl: card.querySelector('.q-count'),
      toggleEl: card.querySelector('.card-toggle')
    });
  });

  function updateCard(card) {
    var stat = cardStats.get(card);
    if (!stat) { return; }
    var shown = card.querySelectorAll('.blank.on').length;
    if (stat.countEl) { stat.countEl.textContent = shown + ' / ' + stat.total; }
    var done = stat.total > 0 && shown === stat.total;
    card.classList.toggle('is-done', done);
    if (stat.toggleEl) {
      stat.toggleEl.textContent = done ? '收起本题' : '显示本题';
      stat.toggleEl.setAttribute('aria-pressed', done ? 'true' : 'false');
    }
  }

  function setBlank(el, on) {
    if (!el || el.classList.contains('on') === on) { return; }
    el.classList.toggle('on', on);
    el.setAttribute('aria-pressed', on ? 'true' : 'false');
    var blankId = el.getAttribute('data-bid');
    if (on) { revealed.add(blankId); } else { revealed.delete(blankId); }
    var card = el.closest('.card');
    if (card) { updateCard(card); }
  }

  function setFig(el, on) {
    if (!el || el.classList.contains('on') === on) { return; }
    el.classList.toggle('on', on);
    var figId = el.getAttribute('data-fid');
    if (on) { revealedFigs.add(figId); } else { revealedFigs.delete(figId); }
  }

  // 恢复上次进度
  revealed.forEach(function (id) {
    var el = blankById[id];
    if (el) { el.classList.add('on'); el.setAttribute('aria-pressed', 'true'); }
  });
  revealedFigs.forEach(function (id) {
    var el = figById[id];
    if (el) { el.classList.add('on'); }
  });
  cards.forEach(updateCard);
  updateProgress();

  // ---------- 点击 ----------
  document.addEventListener('click', function (event) {
    var target = event.target;
    if (!(target instanceof Element)) { return; }

    var blank = target.closest('.blank');
    if (blank) {
      setBlank(blank, !blank.classList.contains('on'));
      updateProgress();
      scheduleSave();
      return;
    }

    var cover = target.closest('.fig-cover');
    if (cover) {
      setFig(cover.closest('.q-fig'), true);
      scheduleSave();
      return;
    }

    var toggle = target.closest('.card-toggle');
    if (toggle) {
      var card = toggle.closest('.card');
      var stat = cardStats.get(card);
      var showAll = !(stat && card.querySelectorAll('.blank.on').length === stat.total);
      card.querySelectorAll('.blank').forEach(function (el) { setBlank(el, showAll); });
      updateCard(card);
      updateProgress();
      scheduleSave();
      return;
    }

    var actionBtn = target.closest('[data-act]');
    if (actionBtn) {
      var revealAll = actionBtn.getAttribute('data-act') === 'show-all';
      blankEls.forEach(function (el) { setBlank(el, revealAll); });
      figEls.forEach(function (el) { setFig(el, revealAll); });
      cards.forEach(updateCard);
      updateProgress();
      scheduleSave();
      return;
    }

    var printBtn = target.closest('[data-print]');
    if (printBtn) {
      printVersion(printBtn.getAttribute('data-print') === 'answer' ? 'answer' : 'blank');
    }
  });

  // 键盘：聚焦到空上时按回车 / 空格也能显示
  document.addEventListener('keydown', function (event) {
    if (event.key !== 'Enter' && event.key !== ' ') { return; }
    var target = event.target;
    if (!(target instanceof Element)) { return; }
    var blank = target.closest('.blank');
    if (!blank) { return; }
    event.preventDefault();
    setBlank(blank, !blank.classList.contains('on'));
    updateProgress();
    scheduleSave();
  });

  // ---------- 打印 ----------
  var printModeLabel = document.getElementById('printModeLabel');

  function printVersion(mode) {
    body.classList.remove('print-blank', 'print-answer');
    body.classList.add(mode === 'answer' ? 'print-answer' : 'print-blank');
    if (printModeLabel) {
      printModeLabel.textContent = mode === 'answer' ? '答案对照版' : '空白练习版';
    }
    window.setTimeout(function () { window.print(); }, 60);
  }

  window.addEventListener('afterprint', function () {
    body.classList.remove('print-blank', 'print-answer');
    if (printModeLabel) { printModeLabel.textContent = '交互练习版'; }
  });

  // 通过 ?mode=blank / ?mode=answer 打开时，直接进入对应版式（用于生成 PDF）
  var params = new URLSearchParams(window.location.search);
  var urlMode = params.get('mode');
  if (urlMode === 'blank' || urlMode === 'answer') {
    body.classList.add('print-' + urlMode);
    if (printModeLabel) {
      printModeLabel.textContent = urlMode === 'answer' ? '答案对照版' : '空白练习版';
    }
    document.title = '829 石油与天然气工程综合 · 完整挖空版（' + (urlMode === 'answer' ? '答案对照' : '空白练习') + '）';
    if (urlMode === 'answer') {
      blankEls.forEach(function (el) {
        if (!el.classList.contains('on')) {
          el.classList.add('on');
          el.setAttribute('aria-pressed', 'true');
          revealed.add(el.getAttribute('data-bid'));
        }
      });
      figEls.forEach(function (el) { el.classList.add('on'); });
      cards.forEach(updateCard);
      updateProgress();
    }
  }

  // ---------- 搜索 / 章节筛选 ----------
  var searchInput = document.getElementById('search');
  var searchBox = document.getElementById('searchBox');
  var searchClear = document.getElementById('searchClear');
  var filterText = document.getElementById('filterText');
  var emptyEl = document.getElementById('empty');
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip'));
  var activeChapter = '';

  cards.forEach(function (card) {
    var bodyEl = card.querySelector('.card-body');
    var text = (card.getAttribute('data-title') || '') + ' ' + (bodyEl ? bodyEl.textContent : '');
    card.setAttribute('data-search', text.replace(/\s+/g, ' ').toLowerCase());
  });

  function applyFilter() {
    var query = (searchInput.value || '').trim().toLowerCase().replace(/\s+/g, ' ');
    var visible = 0;
    cards.forEach(function (card) {
      var okChapter = !activeChapter || card.getAttribute('data-ch') === activeChapter;
      var okSearch = !query || (card.getAttribute('data-search') || '').indexOf(query) !== -1;
      var show = okChapter && okSearch;
      card.hidden = !show;
      if (show) { visible += 1; }
    });
    chapters.forEach(function (section) {
      section.hidden = !section.querySelector('.card:not([hidden])');
    });
    if (filterText) {
      filterText.textContent = (query || activeChapter) ? '显示 ' + visible + ' / ' + cards.length + ' 题' : '';
    }
    if (emptyEl) { emptyEl.hidden = visible !== 0; }
    searchBox.classList.toggle('has-value', Boolean(searchInput.value));
  }

  var filterTimer = 0;
  searchInput.addEventListener('input', function () {
    if (filterTimer) { window.clearTimeout(filterTimer); }
    filterTimer = window.setTimeout(applyFilter, 120);
  });
  searchInput.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      searchInput.value = '';
      applyFilter();
    }
  });
  searchClear.addEventListener('click', function () {
    searchInput.value = '';
    applyFilter();
    searchInput.focus();
  });
  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      activeChapter = chip.getAttribute('data-ch') || '';
      chips.forEach(function (item) { item.classList.toggle('active', item === chip); });
      applyFilter();
    });
  });

  // ---------- 跳题 ----------
  var jumpInput = document.getElementById('jump');
  var jumpBtn = document.getElementById('jumpBtn');
  var maxQuestionId = cards.length ? Number(cards[cards.length - 1].getAttribute('data-id')) : 0;

  function jumpToQuestion() {
    var number = parseInt(jumpInput.value, 10);
    if (!number || number < 1 || number > maxQuestionId) {
      jumpInput.focus();
      jumpInput.select();
      return;
    }
    var card = document.getElementById('q' + number);
    if (!card) { return; }
    if (card.hidden) {
      activeChapter = '';
      chips.forEach(function (chip) { chip.classList.toggle('active', !chip.getAttribute('data-ch')); });
      searchInput.value = '';
      applyFilter();
    }
    card.scrollIntoView({ behavior: 'smooth', block: 'start' });
    card.classList.remove('flash');
    void card.offsetWidth;
    card.classList.add('flash');
    window.setTimeout(function () { card.classList.remove('flash'); }, 1800);
    jumpInput.value = '';
  }

  jumpBtn.addEventListener('click', jumpToQuestion);
  jumpInput.addEventListener('keydown', function (event) {
    if (event.key === 'Enter') { jumpToQuestion(); }
  });

  // ---------- 回到顶部 ----------
  var toTop = document.getElementById('toTop');
  window.addEventListener('scroll', function () {
    toTop.classList.toggle('show', window.scrollY > 800);
  }, { passive: true });
  toTop.addEventListener('click', function () {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });

  // ---------- 重置 ----------
  var resetBtn = document.getElementById('reset');
  if (resetBtn) {
    resetBtn.addEventListener('click', function () {
      if (!window.confirm('确定要清除全部已揭示记录吗？')) { return; }
      revealed.clear();
      revealedFigs.clear();
      blankEls.forEach(function (el) {
        el.classList.remove('on');
        el.setAttribute('aria-pressed', 'false');
      });
      figEls.forEach(function (el) { el.classList.remove('on'); });
      cards.forEach(updateCard);
      updateProgress();
      persist();
    });
  }

  window.addEventListener('pagehide', function () {
    if (saveTimer) { persist(); }
  });
})();
"""

HTML_TEMPLATE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="format-detection" content="telephone=no">
<meta name="color-scheme" content="light">
<title>829 石油与天然气工程综合 · 完整挖空版</title>
<style>__CSS__</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <div class="bar">
      <div class="brand">
        <span class="brand-logo" aria-hidden="true">829</span>
        <div class="brand-text">
          <h1>完整挖空练习</h1>
          <p>石油与天然气工程综合 · __TOTAL_Q__ 题 / __TOTAL_BLANK__ 空 / __CHAPTER_COUNT__ 章</p>
        </div>
      </div>
      <div class="tools">
        <label class="search" id="searchBox">
          <span class="si" aria-hidden="true">⌕</span>
          <input id="search" type="search" placeholder="搜索题干 / 答案关键词" autocomplete="off" spellcheck="false" aria-label="搜索题目">
          <button type="button" class="search-clear" id="searchClear" aria-label="清空搜索">×</button>
        </label>
        <div class="jump">
          <input id="jump" type="number" min="1" max="__TOTAL_Q__" inputmode="numeric" placeholder="题号" aria-label="跳转到题号">
          <button type="button" id="jumpBtn">跳转</button>
        </div>
        <button type="button" class="tb" data-act="hide-all">全部隐藏</button>
        <button type="button" class="tb" data-act="show-all">显示全部</button>
        <button type="button" class="tb primary" data-print="blank">打印空白版</button>
        <button type="button" class="tb" data-print="answer">打印答案版</button>
      </div>
    </div>
    <nav class="chips" id="chips" aria-label="按章节筛选">__CHIPS__</nav>
    <div class="progress-row">
      <div class="progress" aria-hidden="true"><i id="progressBar"></i></div>
      <span class="progress-text" id="progressText">已揭示 0 / __TOTAL_BLANK__ 空</span>
      <span class="filter-text" id="filterText"></span>
    </div>
  </div>
</header>

<main class="page">
  <section class="hero" aria-labelledby="heroTitle">
    <p class="hero-kicker">829 考研专业课 · <span id="printModeLabel">交互练习版</span></p>
    <h1 id="heroTitle">石油与天然气工程综合<span>完整挖空练习 · __TOTAL_Q__ 题全收录</span></h1>
    <ul class="hero-stats">
      <li><b>__TOTAL_Q__</b>道题</li>
      <li><b>__TOTAL_BLANK__</b>个空</li>
      <li><b>__IMG_COUNT__</b>张公式图</li>
      <li><b>__CHAPTER_COUNT__</b>个章节</li>
    </ul>
    <p class="hero-howto screen-only"><b>怎么用：</b>点击正文里的横线显示该空答案，再点一次重新遮住；点击虚线框显示公式 / 示意图。顶部可以搜索题干或答案、按章节筛选、跳到指定题号；「显示本题 / 全部显示」适合快速对答案，「全部隐藏」可以重新开始。</p>
    <p class="hero-howto screen-only"><b>进度：</b>已经揭开的空会记录在本机浏览器里，下次打开接着看。需要打印或转成 PDF 时，点「打印空白版」或「打印答案版」，在打印窗口把目标改成「另存为 PDF」即可。</p>
    <p class="hero-howto print-only print-blank-only"><b>本册说明：</b>这是空白练习版。每一条横线都对应题库里的一个挖空，共 __TOTAL_BLANK__ 个空；请先自己回忆并在横线上默写，完成后再对照《答案对照版》检查。</p>
    <p class="hero-howto print-only print-answer-only"><b>本册说明：</b>这是答案对照版。绿色下划线文字就是答案，共 __TOTAL_BLANK__ 个空；建议先用《空白练习版》默写，再用本册逐题核对错处。</p>
    <p class="hero-howto print-only"><b>打印建议：</b>A4 纵向、缩放 100%、取消页眉页脚；每章自动另起一页，可按章节分次打印。</p>
    <div class="cover-fields print-only">
      <span class="cf-item">姓名：<span class="cf-line"></span></span>
      <span class="cf-item">日期：<span class="cf-line"></span></span>
      <span class="cf-item">轮次：<span class="cf-line"></span></span>
      <span class="cf-item">用时：<span class="cf-line"></span></span>
    </div>
  </section>

__CHAPTERS_HTML__

  <p class="empty" id="empty" hidden>没有找到匹配的题目，换个关键词试试。</p>

  <footer class="foot">
    <p class="screen-only">点击横线显示答案，再点一次收起；进度自动保存在本机浏览器中。<button type="button" id="reset">重置全部揭示记录</button></p>
    <p class="print-only">打印设置建议：A4 纵向、缩放 100%、取消页眉页脚。</p>
    <p>内容来源：<code>829题库.xlsx</code> → <code>public/data/questions.json</code>（semantic-cloze-v2）· 共 __TOTAL_Q__ 题、__TOTAL_BLANK__ 个空、__IMG_COUNT__ 张公式 / 示意图 · 生成时间 __GEN_TIME__</p>
  </footer>
</main>

<button type="button" class="to-top" id="toTop" aria-label="回到顶部">↑</button>
<noscript><p class="noscript">这个文件需要浏览器运行脚本：请用 Edge / Chrome / 手机浏览器打开，并允许网页运行脚本。</p></noscript>
<script>__JS__</script>
</body>
</html>
"""


# --------------------------------------------------------------------------- 组装


def build_html(questions: list[dict], image_map: dict[str, str], chapters_html: str, chips_html: str, chapter_count: int) -> str:
    total_blanks = sum(count_blanks(question) for question in questions)
    image_count = sum(
        1
        for question in questions
        for block in question.get("blocks") or []
        if block.get("type") == "image" and block.get("src") in image_map
    )
    generated_at = time.strftime("%Y-%m-%d %H:%M")
    replacements = {
        "__CSS__": CSS,
        "__JS__": JS,
        "__CHIPS__": chips_html,
        "__CHAPTERS_HTML__": chapters_html,
        "__TOTAL_Q__": str(len(questions)),
        "__TOTAL_BLANK__": str(total_blanks),
        "__CHAPTER_COUNT__": str(chapter_count),
        "__IMG_COUNT__": str(image_count),
        "__GEN_TIME__": generated_at,
    }
    result = HTML_TEMPLATE
    for placeholder, value in replacements.items():
        result = result.replace(placeholder, value)
    return result


def find_browser(explicit: str | None) -> Path | None:
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    for env_name in ("CLOZE_BROWSER", "CHROME_PATH", "EDGE_PATH"):
        value = os.environ.get(env_name)
        if value:
            candidates.append(Path(value))
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        candidates += [
            Path(local_app_data) / "Microsoft/Edge/Application/msedge.exe",
            Path(local_app_data) / "Google/Chrome/Application/chrome.exe",
        ]
    for base in (r"C:\Program Files (x86)", r"C:\Program Files"):
        candidates += [
            Path(base) / "Microsoft/Edge/Application/msedge.exe",
            Path(base) / "Google/Chrome/Application/chrome.exe",
        ]
    for name in ("msedge", "chrome", "chromium", "chromium-browser", "google-chrome"):
        found = shutil.which(name)
        if found:
            candidates.append(Path(found))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def render_pdf(browser: Path, html_path: Path, mode: str, output_path: Path) -> None:
    url = html_path.resolve().as_uri() + "?mode=" + mode
    if output_path.exists():
        output_path.unlink()
    with tempfile.TemporaryDirectory(prefix="cloze-pdf-") as profile:
        command = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-extensions",
            "--disable-sync",
            "--user-data-dir=" + profile,
            "--run-all-compositor-stages-before-draw",
            "--virtual-time-budget=30000",
            "--no-pdf-header-footer",
            "--print-to-pdf=" + str(output_path),
            url,
        ]
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )
    if not output_path.is_file() or output_path.stat().st_size == 0:
        detail = (completed.stderr or completed.stdout or "").strip()
        raise SystemExit(f"PDF 生成失败（{mode}）：\n{detail}")
    size_mb = output_path.stat().st_size / 1024 / 1024
    print(f"  PDF 已生成：{output_path.name}（{size_mb:.2f} MB）")


def write_readme(output_dir: Path, questions: list[dict], pdf_generated: bool, html_size: int, image_count: int) -> None:
    total_blanks = sum(count_blanks(question) for question in questions)
    size_mb = f"{html_size / 1024 / 1024:.1f}"
    lines = [
        "829 完整挖空版 使用说明",
        "=========================",
        "",
        "文件",
        "----",
        f"1. {HTML_NAME}",
        "   双击用浏览器打开（Edge / Chrome / 手机浏览器 / 微信里选择“用浏览器打开”都可以）。",
        "   * 点击正文里的横线 → 显示该空答案；再点一次 → 重新遮住。",
        "   * 点击虚线框 → 显示公式 / 示意图。",
        "   * 顶部可以搜索题干或答案关键词、按章节筛选、直接跳到指定题号。",
        "   * 「显示本题」只看这一题的答案；「全部显示 / 全部隐藏」快速过一遍。",
        "   * 已经揭开的答案会自动记在本机浏览器里，下次打开继续。",
        "",
    ]
    if pdf_generated:
        lines += [
            f"2. {PDF_BLANK_NAME}",
            f"   全部 {total_blanks} 个空都遮住，适合打印出来手写作答。",
            "",
            f"3. {PDF_ANSWER_NAME}",
            "   全部答案已显示，适合背完以后对照检查。",
            "",
        ]
    else:
        lines += [
            "2. 打印版 PDF 尚未生成；运行 `python tools/export_cloze_html.py --pdf` 可一并生成",
            "   「空白练习版」和「答案对照版」两个 PDF。",
            "",
        ]
    lines += [
        "小提示",
        "------",
        "* 想自己重新导出 PDF：用浏览器打开 HTML → 点「打印空白版」或「打印答案版」",
        "  → 打印目标选「另存为 PDF」，纸张 A4、纵向、取消页眉页脚。",
        f"* 手机上打开 HTML 时点一下空就能显示答案；因为内嵌了 {image_count} 张公式图，",
        f"  文件较大（约 {size_mb} MB），首次打开需要几秒钟。",
        f"* 内容来源：829题库.xlsx → public/data/questions.json（{len(questions)} 题、{total_blanks} 空）。",
        f"* 生成时间：{time.strftime('%Y-%m-%d %H:%M')}（由 tools/export_cloze_html.py 生成，题库更新后重新运行即可）。",
        "",
    ]
    (output_dir / README_NAME).write_text("\n".join(lines), encoding="utf-8-sig")


# --------------------------------------------------------------------------- 入口


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="从题库 JSON 生成单文件交互式挖空练习版（可选导出 PDF）。")
    parser.add_argument("--questions", default=str(DEFAULT_QUESTIONS), help="questions.json 路径")
    parser.add_argument("--public", default=str(DEFAULT_PUBLIC), help="public 目录（公式图所在位置）")
    parser.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="输出目录")
    parser.add_argument("--max-image-side", type=int, default=1200, help="内嵌图片最长边像素，默认 1200")
    parser.add_argument("--jpeg-quality", type=int, default=82, help="内嵌图片 JPEG 质量，默认 82")
    parser.add_argument("--pdf", action="store_true", help="同时导出空白练习版与答案对照版 PDF")
    parser.add_argument("--browser", default=None, help="用于导出 PDF 的 Edge / Chrome 可执行文件路径")
    args = parser.parse_args(argv)

    questions_path = Path(args.questions).expanduser()
    public_root = Path(args.public).expanduser()
    output_dir = Path(args.out).expanduser()
    output_dir.mkdir(parents=True, exist_ok=True)

    print("[1/4] 读取题库…")
    questions = load_questions(questions_path)
    questions.sort(key=lambda question: int(question["id"]))
    total_blanks = sum(count_blanks(question) for question in questions)
    image_sources = collect_image_sources(questions)
    print(f"      共 {len(questions)} 题、{total_blanks} 个空、{len(image_sources)} 张图")

    print("[2/4] 压缩并内嵌公式图…")
    image_map = build_image_map(questions, public_root, args.max_image_side, args.jpeg_quality)
    print(f"      已内嵌 {len(image_map)} 张图片")

    print("[3/4] 生成单文件 HTML…")
    chapters_html, chips_html, chapter_count = render_chapters(questions, image_map)
    html_text = build_html(questions, image_map, chapters_html, chips_html, chapter_count)
    html_path = output_dir / HTML_NAME
    html_path.write_text(html_text, encoding="utf-8")
    html_size = html_path.stat().st_size
    print(f"      已写入 {html_path}（{html_size / 1024 / 1024:.2f} MB）")

    pdf_generated = False
    if args.pdf:
        print("[4/4] 导出打印版 PDF…")
        browser = find_browser(args.browser)
        if browser is None:
            print("      [跳过] 没有找到 Edge / Chrome，可用 --browser 指定可执行文件。", file=sys.stderr)
        else:
            print(f"      使用浏览器：{browser}")
            render_pdf(browser, html_path, "blank", output_dir / PDF_BLANK_NAME)
            render_pdf(browser, html_path, "answer", output_dir / PDF_ANSWER_NAME)
            pdf_generated = True
    else:
        print("[4/4] 跳过 PDF（需要时加 --pdf 参数）")

    write_readme(output_dir, questions, pdf_generated, html_size, len(image_map))
    print(f"完成：{output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
