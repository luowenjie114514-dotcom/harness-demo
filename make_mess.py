#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成一个"像真的"的下载文件夹，用来演示整理。

45 个文件，够乱、够看清、跑得快。
只写 stage/workspace 内部，删之前也只删它。绝不碰真实的 Downloads。

几个刻意的坑（演示要用）：
  发票2024.pdf     改名成 pdf 的 PNG——考验"看内容不看后缀"
  ~$课件.docx      0 字节的 Word 锁文件残留
  备份_旧版.bak    损坏的 gzip 流
  课程资料/实验报告.pdf  与根目录同名、同大小、不同内容
另外所有 .png 用同一份字节，MD5 全同，便于演示"重复文件"。
"""

import os
import random
import shutil
import struct
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "stage", "workspace")

TOTAL = 45
SEED = 20261113

DOCS = ["高数作业第3章.pdf", "线性代数复习提纲.pdf", "实验报告.pdf", "课程论文终稿.pdf",
        "选课手册.pdf", "第4讲 机器学习入门.pptx", "组会汇报0912.pptx",
        "成绩汇总.xlsx", "班费明细.xlsx", "个人简历v3.docx", "读书笔记.docx",
        "~$课件.docx",]

PICS = ["IMG_20240913_142233.jpg", "IMG_20240915_083012.jpg", "IMG_20240920_191544.jpg",
        "相机导出_001.jpg", "表情包 (1).jpg",
        "微信图片_20240915083012.png", "微信图片_20240918142205.png",
        "Screenshot_2024-09-21.png", "屏幕截图 2024-09-23 140522.png", "头像.png",
        "扫码结果.png", "表情包 (2).jpg", "相机导出_002.jpg",
        "发票2024.pdf",]

PKGS = ["Setup_Chrome_v127.exe", "WeChatSetup.exe", "python-3.12.4-amd64.exe",
        "ffmpeg-release.zip", "数据集_sample.zip", "字体包.zip",]

MEDIA = ["录屏_高数第3讲.mp4", "答辩彩排.mp4", "英语听力材料.mp3", "背景音乐.mp3",]

MISC = ["readme.txt", "爬虫草稿.py", "config.json", "备份_旧版.bak", "下载失败.tmp",]

SUBDIRS = {
    "课程资料": ["实验报告.pdf", "讲义合集.pdf"],
    "2024备份": ["旧照片1.jpg", "论文v1.docx"],
}


def _inside(path, root):
    """路径必须真的落在 root 里面。

    以前用 assert + startswith，两个都不牢：
    前者在 python -O 下整条消失，后者会把 .../workspace2 当成 .../workspace 里面。
    """
    p = os.path.normcase(os.path.abspath(path))
    r = os.path.normcase(os.path.abspath(root))
    try:
        return os.path.commonpath([p, r]) == r
    except ValueError:          # 不同盘符
        return False


def wipe():
    """只清空 workspace，函数名就叫 wipe，提醒自己边界在哪。"""
    if os.path.isdir(ROOT):
        if not _inside(ROOT, os.path.join(HERE, "stage")):
            raise RuntimeError("拒绝操作 workspace 之外的路径：" + ROOT)
        shutil.rmtree(ROOT)
    os.makedirs(ROOT)


# ─────────────────────────── 各种"真文件"的内容 ───────────────────────────
MAGIC = {
    ".pdf": b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Catalog >>\n",
    ".jpg": b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00",
    ".jpeg": b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00",
    ".exe": b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00\xff\xff",
    ".msi": b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1\x00\x00\x00\x00",
    ".mp4": b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom",
    ".mp3": b"ID3\x03\x00\x00\x00\x00\x00\x00",
    ".bak": b"\x1f\x8b\x08\x00\x00\x00\x00\x00",
    ".tmp": b"\x00\x01\x02\x03",
}

TEXT = {".txt": "readme\n这是随手记的一些东西。\n".encode() * 80,
        ".py": "import os\n\n\ndef main():\n    print('hello')\n".encode() * 60,
        ".json": '{\n  "version": 1,\n  "items": [],\n  "note": "draft"\n}\n'.encode() * 60}


def real_png(w=1024, h=768, rgb=(118, 120, 124)):
    """造一张真正能打开的 PNG：IHDR 合法、IDAT 有数据、结尾有 IEND。"""

    def chunk(typ, data):
        return (struct.pack(">I", len(data)) + typ + data
                + struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF))

    raw = (b"\x00" + bytes(rgb) * w) * h
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


_PNG_CACHE = {}


def png_bytes():
    if "v" not in _PNG_CACHE:
        _PNG_CACHE["v"] = real_png()
    return _PNG_CACHE["v"]


def zip_bytes(entries):
    """把 [(名字, 文本)] 打包成真正能解压的 zip。

    固定时间戳，同一个文件每次生成字节完全一样——否则 md5 每次跑都变，
    演示"找出重复文件"时就没法复现。
    """
    import io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            info = zipfile.ZipInfo(name, date_time=(2024, 9, 13, 14, 22, 33))
            info.compress_type = zipfile.ZIP_DEFLATED
            if isinstance(data, str):
                data = data.encode("utf-8")
            z.writestr(info, data)
    return buf.getvalue()


_CT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
       '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
       '<Default Extension="rels" ContentType="application/vnd.openxmlformats-'
       'package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
       '{overrides}</Types>')
_RELS_ROOT = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
              'relationships"><Relationship Id="rId1" Type="http://schemas.'
              'openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
              'Target="{target}"/></Relationships>')


def docx_bytes(title):
    overrides = ('<Override PartName="/word/document.xml" ContentType="application/vnd.'
                 'openxmlformats-officedocument.wordprocessingml.document.main+xml"/>')
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/'
           'main"><w:body><w:p><w:r><w:t>' + title + '</w:t></w:r></w:p>'
           '<w:p><w:r><w:t>这是演示数据，不是真文档。'
           '</w:t></w:r></w:p></w:body></w:document>')
    return zip_bytes([
        ("[Content_Types].xml", _CT.format(overrides=overrides)),
        ("_rels/.rels", _RELS_ROOT.format(target="word/document.xml")),
        ("word/document.xml", doc),
    ])


XLSX_CT = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"


def xlsx_bytes(title):
    overrides = (f'<Override PartName="/xl/workbook.xml" ContentType="{XLSX_CT}"/>'
                 '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/'
                 'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
          '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<sheets><sheet name="' + title + '" sheetId="1" r:id="rId1"/></sheets></workbook>')
    wb_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
               'relationships"><Relationship Id="rId1" Type="http://schemas.'
               'openxmlformats.org/officeDocument/2006/relationships/worksheet" '
               'Target="worksheets/sheet1.xml"/></Relationships>')
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>项目</t></is></c>'
             '<c r="B1" t="inlineStr"><is><t>金额</t></is></c></row>'
             '<row r="2"><c r="A2" t="inlineStr"><is><t>示例</t></is></c>'
             '<c r="B2"><v>100</v></c></row></sheetData></worksheet>')
    return zip_bytes([
        ("[Content_Types].xml", _CT.format(overrides=overrides)),
        ("_rels/.rels", _RELS_ROOT.format(target="xl/workbook.xml")),
        ("xl/workbook.xml", wb),
        ("xl/_rels/workbook.xml.rels", wb_rels),
        ("xl/worksheets/sheet1.xml", sheet),
    ])


def pptx_bytes(title):
    overrides = ('<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.'
                 'openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
                 '<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.'
                 'openxmlformats-officedocument.presentationml.slide+xml"/>')
    pres = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/'
            '2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst>'
            '</p:presentation>')
    pres_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                 '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/'
                 'relationships"><Relationship Id="rId1" Type="http://schemas.'
                 'openxmlformats.org/officeDocument/2006/relationships/slide" '
                 'Target="slides/slide1.xml"/></Relationships>')
    slide = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
             '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
             'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
             '<p:cSld><p:spTree><p:sp><p:txBody><a:bodyPr/><a:p><a:r><a:t>' + title +
             '</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>')
    return zip_bytes([
        ("[Content_Types].xml", _CT.format(overrides=overrides)),
        ("_rels/.rels", _RELS_ROOT.format(target="ppt/presentation.xml")),
        ("ppt/presentation.xml", pres),
        ("ppt/_rels/presentation.xml.rels", pres_rels),
        ("ppt/slides/slide1.xml", slide),
    ])


def plain_zip_bytes(title):
    return zip_bytes([
        ("数据说明.txt", title + "\n这是演示用的样本包，里面没有真数据。\n"),
        ("清单.csv", "文件名,大小,备注\n示例.bin,1024,占位\n"),
    ])


def container_bytes(path):
    """按后缀造对应的真容器；造不了（比如 pdf）返回 None。"""
    stem = os.path.splitext(os.path.basename(path))[0]
    low = path.lower()
    if low.endswith(".docx"):
        return docx_bytes(stem)
    if low.endswith(".xlsx"):
        return xlsx_bytes(stem)
    if low.endswith(".pptx"):
        return pptx_bytes(stem)
    if low.endswith(".zip"):
        return plain_zip_bytes(stem)
    return None


def touch(path, size=None, head=None):
    """造一个占位文件：真的文件头 + 随机内容，看得出是什么格式。

    docx/xlsx/pptx/zip 走 container_bytes，生成真能解压的包；
    其余格式伪造文件头就够用了。head 参数用来故意伪造格式——
    演示里那个"假 PDF"就是靠它。
    """
    ext = os.path.splitext(path)[1].lower()
    if size == 0:
        open(path, "wb").close()          # 真的 0 字节，Word 锁文件就长这样
        return
    if head is None:
        real = container_bytes(path)
        if real is not None:
            with open(path, "wb") as f:
                f.write(real)
            return
    if head is not None:
        lead = head
    elif ext in TEXT:
        blob = TEXT[ext]
        n = size or random.choice([12_000, 48_000, 89_000])
        data = (blob * (n // len(blob) + 1))[:n]
        with open(path, "wb") as f:
            f.write(data)
        return
    else:
        lead = MAGIC.get(ext, b"\x00\x00\x00\x00")

    if size is None:
        size = random.choice([12_000, 48_000, 89_000, 156_000, 340_000])
    with open(path, "wb") as f:
        f.write(lead)
        rest = size - len(lead)
        if rest > 0:
            f.write(os.urandom(rest))


def build(seed=SEED):
    random.seed(seed)
    wipe()
    plan = [(n, "doc") for n in DOCS] + [(n, "pic") for n in PICS] \
         + [(n, "pkg") for n in PKGS] + [(n, "media") for n in MEDIA] \
         + [(n, "misc") for n in MISC]

    for name, _ in plan:
        p = os.path.join(ROOT, name)
        if name == "发票2024.pdf":
            # 坑 1：一张正常能打开的 PNG，只是名字被改成了 .pdf
            with open(p, "wb") as f:
                f.write(png_bytes())
        elif name.lower().endswith(".png"):
            with open(p, "wb") as f:
                f.write(png_bytes())
        elif name == "~$课件.docx":
            touch(p, size=0)                          # 坑 2：0 字节的 Word 残留
        else:
            touch(p)

    for d, names in SUBDIRS.items():
        dp = os.path.join(ROOT, d)
        os.makedirs(dp, exist_ok=True)
        for n in names:
            touch(os.path.join(dp, n))                # 坑 3：与根目录同名的 实验报告.pdf

    files, dirs = count()
    if files != TOTAL:
        raise RuntimeError(f"应生成 {TOTAL} 个文件，实际 {files}")
    print(f"{files} files / {dirs} folders -> stage/workspace")


def count():
    files = dirs = 0
    for _, dirnames, filenames in os.walk(ROOT):
        dirs += len(dirnames)
        files += len(filenames)
    return files, dirs


if __name__ == "__main__":
    build()
