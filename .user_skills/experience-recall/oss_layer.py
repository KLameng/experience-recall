# -*- coding: utf-8 -*-
"""记忆域 · 开源项目台账层（v6.69）

管一件事：**哪些东西开到仓库里去了、现在哪一版、每版改了什么。**

库根下 `开源项目/` 一个项目一份 md。md 是唯一真相（人写、人读），
本模块只做两件事：往表尾追加一行、检查这张表还站不站得住。
不生成第二份索引——项目层那次的教训是「派生件被当成事实件」，
索引一旦和正文分家，读的人就不知道该信哪个。

三条硬规矩：
R1 发版记录只追加、不改行。要更正就再追加一条，正文写明"更正第几条、改什么、为什么"。
   改过的历史等于没有历史，和"没有事件号不许编戳"是同一条。
R2 同一仓库、同一版本号不许出现两次。真要重发，版本号加 `-r2` 后缀。
R3 更新内容写"改了什么这件事"，不贴代码。这是交接管理，不是项目开发的完整流水。

为什么不设"开源时间"这个字段：每版那行的时间，第一条天然就是首次开源。
单列一个"开源时间"会诱使它只有一条、后面的人不敢碰——那反而拦住了堆叠。
"""
from __future__ import annotations

import os
import re
import sys
import time
import unicodedata

# 主程序由 recall.py 注入（脚本态下 import recall 会把主程序再执行一遍）
R = None

VISIBILITY = ('公开', '私有', '内部分发')
NATURES = ('新增', '修缺陷', '仅文档', '不兼容', '补记')
COLS = ('版本', '时间', '更新内容', '内部版', '提交', '包哈希', '验证', '性质')
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
META_KEYS = ('仓库名', '链接', '协议', '可见性', '文档站', '备注')
NO_PKG = '无包（仅源码提交）'
# 只写这些词等于没写：没说是跑了什么、结论从哪来。判 WARN，不判 ERROR——
# 它至少证明人想过这一格，逼急了只会写更多的"通过"。
VAGUE_VERIFY = ('通过', '已通过', '正常', '没问题', 'ok', 'OK', '全过', '无')


def _dir():
    return os.path.join(R.ROOT, '开源项目')


def _path(repo):
    return os.path.join(_dir(), repo + '.md')


def _projects():
    d = _dir()
    if not os.path.isdir(d):
        return []
    out = []
    for f in sorted(os.listdir(d)):
        if not f.endswith('.md') or f.startswith('_'):
            continue
        out.append(f[:-3])
    return out


def _age_days(date):
    """距今几天。算不出返回 ''（不拿 0 冒充"刚发过"）。"""
    if not DATE_RE.match(date or ''):
        return ''
    try:
        t = time.mktime(time.strptime(date, '%Y-%m-%d'))
    except (ValueError, OverflowError):
        return ''
    return int((time.time() - t) // 86400)


def _w(s):
    """终端显示宽度：中日韩全角算 2 格，否则 %-18s 按字节补齐，中文列必然错位。"""
    return sum(2 if unicodedata.east_asian_width(ch) in 'WF' else 1 for ch in s)


def _pad(s, n):
    s = s or ''
    return s + ' ' * max(1, n - _w(s))


def _split_row(s):
    """`| a | b |` → ['a','b']。正文里的竖线在写入时就换成全角，这里不用管转义。"""
    return [c.strip() for c in s.strip().strip('|').split('|')]


def _parse(path):
    """读一份 md：标题、项目级元信息、发版记录。返回 (title, meta, rows)。

    列按表头名字对位，不按位置硬套——表一旦加过列（v6.69 就从"锚点"拆成"提交/包哈希"），
    按位置读会把"性质"读成"包哈希"而毫无提示。表头缺了才退回按位置。
    """
    with open(path, encoding='utf-8') as f:
        lines = f.read().splitlines()
    title = ''
    meta = {}
    rows = []
    hdr = None
    for ln in lines:
        s = ln.strip()
        if s.startswith('# ') and not title:
            title = s[2:].strip()
            continue
        if s.startswith('> ') and '：' in s:
            k, v = s[2:].split('：', 1)
            k = k.strip()
            if k in META_KEYS:
                meta[k] = v.strip()
            continue
        if s.startswith('|'):
            cells = _split_row(s)
            if not cells:
                continue
            if all(ch in '-: ' for ch in cells[0]):
                continue                      # 分隔行
            if cells[0] == COLS[0]:
                hdr = cells                    # 表头，记住列序
                continue
            if hdr:
                row = [''] * len(COLS)
                for i, name in enumerate(hdr):
                    if name in COLS and i < len(cells):
                        row[COLS.index(name)] = cells[i]
            else:
                row = cells + [''] * (len(COLS) - len(cells))
            rows.append(row[:len(COLS)])
    return title, meta, rows


def _clean(s):
    """一格正文：竖线会破表格，换行会破行。"""
    return (s or '').replace('|', '／').replace('\r', ' ').replace('\n', ' ').strip()


def _render(title, meta, rows):
    out = ['# ' + title, '']
    for k in META_KEYS:
        out.append('> %s：%s' % (k, meta.get(k, '') or '（未填）'))
    out.append('')
    out.append('## 发版记录（只追加，不改行）')
    out.append('')
    out.append('| ' + ' | '.join(COLS) + ' |')
    out.append('|' + '|'.join(['---'] * len(COLS)) + '|')
    for r in rows:
        out.append('| ' + ' | '.join(_clean(c) for c in r) + ' |')
    out.append('')
    out.append('> 时间那一列：第一条就是首次开源，后面的就是更新。不单列"开源时间"，'
               '因为没有第二次开源。')
    out.append('> 提交＝tag 或 commit 前 8 位；包哈希＝产出的 zip/tar 的 sha256 前 8 位。'
               '纯源码发布没有包，写"无包（仅源码提交）"，别留空也别编一个。')
    out.append('> 验证＝这版跑了什么、结论如何（如"gate 静态+金标全过""临时库 11 例全过"）。'
               '只写"通过"等于没写：后人看不出结论是从哪来的。')
    out.append('')
    return '\n'.join(out)


def _write(path, text):
    """先写临时件再 replace：中断时旧文件仍完整（与 _atomic_json 同一口径）。"""
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _opt(argv, name, default=''):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def _flag(argv, name):
    return name in argv


def _pos(argv):
    """取第一个位置参数，跳过所有 --opt 及其值（flag 型选项自己跳一格）。"""
    flags = {'--backfill'}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith('--'):
            i += 1 if a in flags else 2
            continue
        return a
    return ''


# ---------------- 子命令 ----------------
def _new(argv):
    repo = _opt(argv, '--repo') or _pos(argv)
    name = _opt(argv, '--name')
    url = _opt(argv, '--url')
    lic = _opt(argv, '--license')
    vis = _opt(argv, '--visibility', '公开')
    if not repo:
        print('用法：oss new --repo <仓库名> --name <项目名> --url <链接> --license <协议> [--visibility 公开]')
        return 2
    if not re.match(r'^[A-Za-z0-9._-]+$', repo):
        print('仓库名只能用字母数字和 . _ -：%s' % repo)
        return 2
    if not name:
        print('缺 --name（项目名称，中文名也行）')
        return 2
    if not url:
        print('缺 --url（仓库链接）。没链接的项目不该进这张表')
        return 2
    if vis not in VISIBILITY:
        print('可见性只能是：%s' % ' / '.join(VISIBILITY))
        return 2
    if not lic and vis != '私有':
        print('缺 --license（协议）。公开或内部分发不填协议＝默认保留所有权利，'
              '别人不能用，开源等于只是公开了源码')
        print('  真要私有就先 --visibility 私有 建，等开出去那天再补协议')
        return 2
    p = _path(repo)
    if os.path.exists(p):
        print('已存在：%s，不覆盖。要加一版用 oss release' % p)
        return 4
    os.makedirs(_dir(), exist_ok=True)
    meta = {'仓库名': repo, '链接': url, '协议': lic or '', '可见性': vis,
            '文档站': _opt(argv, '--docs'), '备注': _opt(argv, '--note')}
    with R._wlock():
        if os.path.exists(p):
            print('已存在（并发建了同一份）：%s' % p)
            return 4
        _write(p, _render('开源项目 · ' + name, meta, []))
    print('已建：%s' % p)
    print('  项目名 %s｜仓库 %s｜可见性 %s' % (name, repo, vis))
    if not lic:
        print('  ⚠ 协议没填。没有协议＝默认保留所有权利，别人不能用，开源就等于只是公开了源码')
    print('  下一步：oss release %s --version 1.0.0 --content "首次开源：…"' % repo)
    return 0


def _release(argv):
    repo = _pos(argv)
    if not repo:
        print('用法：oss release <仓库名> --version <版本> --content "<改了什么>" '
              '--internal <内部版> --commit <tag或commit8> [--sha <包sha256前8> | --no-pkg] '
              '--verify "<跑了什么、结论如何>" '
              '[--nature 新增|修缺陷|仅文档|不兼容] [--date YYYY-MM-DD] [--backfill]')
        return 2
    p = _path(repo)
    if not os.path.exists(p):
        print('没有这个项目：%s' % repo)
        print('  现有：%s' % ('、'.join(_projects()) or '（空）'))
        return 4
    ver = _opt(argv, '--version').lstrip('vV')
    content = _opt(argv, '--content')
    internal = _opt(argv, '--internal')
    commit = _opt(argv, '--commit')
    sha = _opt(argv, '--sha')
    no_pkg = _flag(argv, '--no-pkg')
    verify = _opt(argv, '--verify')
    nature = _opt(argv, '--nature', '')
    date = _opt(argv, '--date') or R._today()
    if not ver:
        print('缺 --version')
        return 2
    if not content or len(content.strip()) < 4:
        print('缺 --content，或太短。写清这版改了什么这件事（不是贴代码）')
        return 2
    if not DATE_RE.match(date):
        print('时间要 YYYY-MM-DD：%s' % date)
        return 2
    try:
        time.strptime(date, '%Y-%m-%d')      # 非法日期（如 2026-02-31）当场拒，不静默存进去
    except ValueError:
        print('这个日期不存在：%s' % date)
        return 2
    if no_pkg and sha:
        print('--sha 与 --no-pkg 互相矛盾：有包就写哈希，没包才写"无包"')
        return 2

    title, meta, rows = _parse(p)
    for r in rows:
        if r[0].lstrip('vV') == ver:
            print('版本 %s 已经在表里了（第 %d 条）。R2：同一版本不许写两次' %
                  (ver, rows.index(r) + 1))
            print('  真要重发：版本号加 -r2；要更正那条：再追加一条 --nature 补记，正文写明更正哪条')
            return 4

    last_date = ''
    for r in rows:
        if DATE_RE.match(r[1] or ''):
            last_date = max(last_date, r[1])
    backfill = _flag(argv, '--backfill')
    if last_date and date < last_date and not backfill:
        print('补记被拦：%s 早于表里最新一条 %s。' % (date, last_date))
        print('  确认是后补的历史版本，加 --backfill（会记为「补记」，不改已有行）')
        return 4
    if date < last_date:
        nature = '补记'
    if nature and nature not in NATURES:
        print('性质只能是：%s' % ' / '.join(NATURES))
        return 2

    # 四个发版项必填，但补记例外：补记的常常是几个月前的版本，那时未必留了内部版和 commit。
    # 逼人现编一个,就是造假戳——宁可留空挂 WARN，由 check 一直提醒补齐。
    if nature != '补记':
        miss = []
        if not internal:
            miss.append('--internal（内部版本映射，如 v6.69）')
        if not commit:
            miss.append('--commit（tag 或 commit 前 8 位）')
        if not sha and not no_pkg:
            miss.append('--sha（包 sha256 前 8 位）或 --no-pkg（纯源码发布）')
        if not verify or len(verify.strip()) < 4:
            miss.append('--verify（这版跑了什么验证、结论如何）')
        if miss:
            print('缺必填项，这版不发：')
            for m in miss:
                print('  ' + m)
            print('  真不知道的不要编：加 --backfill 记为「补记」，缺项挂 WARN 由 check 追')
            return 2
    pkg = NO_PKG if no_pkg else sha
    row = [ver, date, content, internal, commit, pkg, verify, nature]
    with R._wlock():
        title, meta, rows = _parse(p)        # 拿锁后重读：锁外读到的那份可能已被别的会话加了行
        if any(r[0].lstrip('vV') == ver for r in rows):
            print('版本 %s 在等锁期间被写进去了，本次不重复写' % ver)
            return 4
        # 补记要插回它该在的日期位置，不能一律摞到最后：否则"末行=最新版"立刻变假，
        # list 会把旧版报成最新。行内容一个字不动，只换位置。
        pos = len(rows)
        if nature == '补记':
            for i, r in enumerate(rows):
                if DATE_RE.match(r[1] or '') and r[1] > date:
                    pos = i
                    break
        rows.insert(pos, row)
        _write(p, _render(title, meta, rows))
    print('已追加：%s %s ← %s' % (repo, ver, date))
    print('  %s' % content)
    if not internal:
        print('  ⚠ 没记内部版：对外版本和本地版本对不上号时，只能靠猜')
    if not commit:
        print('  ⚠ 没记提交：光有版本号，认不出是哪份代码')
    if not pkg:
        print('  ⚠ 没记包哈希：云端那份和仓库那份对不上账')
    if not verify:
        print('  ⚠ 没记验证：这版凭什么判定能发，后人对不上结论')
    elif verify.strip() in VAGUE_VERIFY:
        print('  ⚠ 验证只写了"%s"：没说跑了什么，等于没写' % verify.strip())
    print('  现共 %d 条：首条 %s %s｜最新 %s' %
          (len(rows), rows[0][1], rows[0][0], rows[-1][0]))
    return 0


def _list(argv):
    rows_out = []
    for repo in _projects():
        _t, meta, rows = _parse(_path(repo))
        name = (_t.split('·', 1)[1].strip() if '·' in _t else _t)
        if rows:
            # 按日期取最新，不按末行：手改过顺序的表也不能把旧版报成最新
            newest = max(rows, key=lambda r: r[1] if DATE_RE.match(r[1] or '') else '')
            ver, date = newest[0], newest[1]
            age = _age_days(date)
        else:
            ver, date, age = '（尚未发版）', '', ''
        rows_out.append((repo, name, ver, date, age, str(len(rows)), meta.get('协议', '')))
    if not rows_out:
        print('开源项目台账：空（%s）' % _dir())
        print('  建第一条：oss new --repo <仓库名> --name <项目名> --url <链接> --license MIT')
        return 0
    print('开源项目台账：%d 个（%s）' % (len(rows_out), _dir()))
    print(_pad('仓库', 26) + _pad('项目', 18) + _pad('最新', 10) +
          _pad('时间', 11) + _pad('距今', 6) + _pad('条数', 4) + '协议')
    for r in rows_out:
        print(_pad(r[0], 26) + _pad(r[1], 18) + _pad(r[2], 10) +
              _pad(r[3], 11) + _pad(str(r[4]), 6) + _pad(r[5], 4) + r[6])
    return 0


def _show(argv):
    repo = _pos(argv)
    if not repo:
        print('用法：oss show <仓库名>')
        return 2
    p = _path(repo)
    if not os.path.exists(p):
        print('没有这个项目：%s' % repo)
        return 4
    with open(p, encoding='utf-8') as f:
        print(f.read().rstrip())
    return 0


def _check(argv):
    """台账体检：error 才返回 1（与 lint 同一口径），warn 只提醒。"""
    days = _opt(argv, '--days', '180')
    try:
        days = int(days)
    except ValueError:
        print('--days 要整数：%s' % days)
        return 2
    errs, warns = [], []
    for repo in _projects():
        p = _path(repo)
        title, meta, rows = _parse(p)
        def E(m): errs.append((repo, m))
        def W(m): warns.append((repo, m))
        if not meta.get('链接', '').startswith('http'):
            E('链接不像 URL：%s' % (meta.get('链接') or '（空）'))
        if not meta.get('协议') and (meta.get('可见性') or '公开') != '私有':
            E('没填协议（等于默认保留所有权利）')
        if meta.get('可见性') and meta['可见性'] not in VISIBILITY:
            E('可见性非法：%s' % meta['可见性'])
        if not rows:
            W('一条发版记录都没有')
            continue
        seens = {}
        last = ''
        for i, r in enumerate(rows, 1):
            ver, date = r[0], r[1]
            backfill = (r[7] == '补记')
            if not ver:
                E('第 %d 条缺版本号' % i)
            if ver.lstrip('vV') in seens:
                E('版本 %s 重复（第 %d 与第 %d 条）' % (ver, seens[ver.lstrip('vV')], i))
            else:
                seens[ver.lstrip('vV')] = i
            if not DATE_RE.match(date or ''):
                E('第 %d 条时间不合格式：%s' % (i, date or '（空）'))
            elif last and date < last:
                E('第 %d 条时间倒序：%s < %s' % (i, date, last))
            else:
                last = date
            if not r[2] or len(r[2]) < 4:
                E('第 %d 条更新内容为空或太短' % i)
            # 补记降档：补的是几个月前的版本，那时未必留了内部版和锚点。
            # 逼人今天补一个编号，就是让他现编——那比空着更坏。
            for idx, label in ((3, '内部版'), (4, '提交')):
                if not r[idx]:
                    (W if backfill else E)('第 %d 条没记%s（%s）' % (i, label, ver))
            if not r[5]:
                (W if backfill else E)('第 %d 条没记包哈希（%s），纯源码发布请写"无包"' % (i, ver))
            # 验证这一格：空的算缺项；只写"通过""正常"的算走了个形式——两条都是提醒级，
            # 因为这一格没有"客观正确答案"可校验，只能靠人把话说全。
            if not r[6]:
                (W if backfill else E)('第 %d 条没记验证（%s），这版凭什么判定能发没有留痕' % (i, ver))
            elif r[6].strip() in VAGUE_VERIFY:
                W('第 %d 条验证只写了"%s"（%s），没说跑了什么' % (i, r[6].strip(), ver))
        new_days = _age_days(rows[-1][1])
        if new_days != '' and days > 0 and new_days > days:
            W('已经 %d 天没发新版了（阈值 %d 天）' % (new_days, days))
    print('开源项目台账体检：%d 个项目，%d 条发版记录' %
          (len(_projects()), sum(len(_parse(_path(r))[2]) for r in _projects())))
    for repo, m in errs:
        print('  [ERROR] %-22s %s' % (repo, m))
    for repo, m in warns:
        print('  [WARN ] %-22s %s' % (repo, m))
    if errs:
        print('结论：不合格（%d 条 ERROR / %d 条 WARN）｜退出码 1' % (len(errs), len(warns)))
        return 1
    print('结论：合格（0 条 ERROR / %d 条 WARN 只作提醒）｜退出码 0' % len(warns))
    return 0


def cmd_oss(argv):
    sub = argv[0] if argv else 'list'
    if sub in ('list', 'ls', ''):
        return _list(argv[1:])
    if sub in ('show', 'cat'):
        return _show(argv[1:])
    if sub == 'new':
        return _new(argv[1:])
    if sub in ('release', 'pub'):
        return _release(argv[1:])
    if sub in ('check', 'lint'):
        return _check(argv[1:])
    print('用法：oss（list | show <仓库> | new … | release <仓库> --version … | check [--days 180]）')
    return 2
