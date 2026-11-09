'use strict';
const fs = require('fs');
const path = require('path');
const AdmZip = require('adm-zip');
const express = require('express');
const db = require('./db');
const store = require('./store');
const upload = require('./upload');
const views = require('./views');
const {
    escapeHtml, validFilename, randomToken,
} = require('./util');

const router = express.Router();

router.use((req, res, next) => {
    if (!req.user) return res.redirect('/login');
    if (!req.user.isAdmin) return res.status(403).send(views.layout('403', '<div class="card">没有权限</div>', req.user));
    return next();
});

async function addTestdata(pid, name, source) {
    const key = `problem/${pid}/testdata/${name}`;
    const { size, hash } = await store.put(key, source);

    const problem = await db.problems.findOne({ _id: pid });
    const data = (problem.data || []).filter((d) => d.name !== name);
    data.push({ name, size, etag: hash });
    await db.problems.updateOne({ _id: pid }, { $set: { data } });
}

router.get('/dashboard', async (req, res) => {
    const problems = await db.problems.find().sort({ _id: 1 }).toArray();
    const tasks = await db.tasks.countDocuments({ status: 'pending' });
    const tokens = await db.tokens.countDocuments({ tokenType: 0 });
    const body = `
<div class="card">
  <h1>管理面板</h1>
  <table>
    <tr><th>题目</th><th>测试数据</th><th>操作</th></tr>
    ${problems.map((p) => `<tr>
      <td>${p._id}. ${escapeHtml(p.title)}</td>
      <td>${(p.data || []).length} 个文件</td>
      <td><a href="/manage/problem/${p._id}">管理测试数据</a></td>
    </tr>`).join('')}
  </table>
</div>
<div class="card">
  <h2>运行状态</h2>
  <p class="muted">待评测任务 ${tasks} · 活跃会话 ${tokens}</p>
</div>`;
    res.send(views.layout('管理', body, req.user));
});

router.get('/problem/:pid', async (req, res, next) => {
    const pid = Number(req.params.pid);
    const problem = await db.problems.findOne({ _id: pid });
    if (!problem) return next();
    const body = `
<div class="card">
  <h1>测试数据 · ${problem._id}. ${escapeHtml(problem.title)}</h1>
  <table>
    <tr><th>文件名</th><th>大小</th></tr>
    ${(problem.data || []).map((d) => `<tr>
      <td><code>${escapeHtml(d.name)}</code></td><td class="muted">${d.size} B</td>
    </tr>`).join('') || '<tr><td colspan="2" class="muted">还没有上传测试数据</td></tr>'}
  </table>
</div>
<div class="card">
  <h2>上传</h2>
  <form method="post" action="/manage/problem/${problem._id}/testdata" enctype="multipart/form-data">
    <p><input type="file" name="file"></p>
    <p><label class="muted">另存为（留空则使用原文件名）<br>
      <input type="text" name="filename" placeholder="留空即可"></label></p>
    <p><button type="submit">上传</button></p>
  </form>
  <p class="muted">支持单个文件，或上传 zip 批量导入（包内目录会被展平）。</p>
</div>
<div class="card">
  <h2>同步</h2>
  <form method="post" action="/manage/problem/${problem._id}/sync">
    <button type="submit">重新同步到评测机</button>
  </form>
</div>`;
    res.send(views.layout('测试数据', body, req.user));
});

router.post('/problem/:pid/testdata', upload.middleware(), async (req, res, next) => {
    if (!req.upload) return res.status(400).json({ error: 'missing file' });
    try {
        const pid = Number(req.params.pid);
        const problem = await db.problems.findOne({ _id: pid });
        if (!problem) return next();

        let name;
        if (req.form.filename) {
            name = validFilename(req.form.filename);
            if (!name) return res.status(400).json({ error: 'invalid filename' });
        } else {
            name = req.upload.originalFilename || randomToken(8);
        }

        if (name.endsWith('.zip')) {
            const zip = new AdmZip(req.upload.path);
            for (const entry of zip.getEntries()) {
                if (entry.isDirectory) continue;
                const entryName = path.basename(entry.entryName);
                if (!entryName) continue;
                await addTestdata(pid, entryName, entry.getData());
            }
        } else {
            await addTestdata(pid, name, req.upload.path);
        }
        res.redirect(`/manage/problem/${pid}`);
    } finally {
        fs.rmSync(req.upload.path, { force: true });
    }
});

router.post('/problem/:pid/sync', async (req, res, next) => {
    const pid = Number(req.params.pid);
    const problem = await db.problems.findOne({ _id: pid });
    if (!problem) return next();
    await db.tasks.insertOne({
        type: 'sync', rid: null, pid, uid: req.user._id, status: 'pending', createdAt: new Date(),
    });
    res.redirect(`/manage/problem/${pid}`);
});

module.exports = router;
