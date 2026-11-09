'use strict';
const path = require('path');
const express = require('express');
const config = require('./config');
const db = require('./db');
const { resolveUser, sessionCookie } = require('./auth');
const { randomToken, hashPassword, escapeHtml } = require('./util');
const views = require('./views');
const admin = require('./admin');
const judgeApi = require('./judgeapi');

const app = express();
app.disable('x-powered-by');
app.set('query parser', 'simple');
app.use(express.json({ limit: '1mb' }));
app.use(express.urlencoded({ extended: false, limit: '1mb' }));
app.use('/static', express.static(path.join(__dirname, '..', 'static'), { maxAge: '1h' }));

app.use('/assets', express.static(path.join(config.storeDir, 'assets'), { maxAge: '5m' }));

app.use(async (req, res, next) => {
    try {
        req.user = await resolveUser(req);
        if (req.user) req.user.sid = req.headers.authorization
            ? req.headers.authorization.split(' ')[1]
            : require('./auth').readCookie(req, 'sid') || req.query.sid;
        if (req.user) {
            req.user.notifications = await db.notifications
                .find({ uid: req.user._id })
                .sort({ _id: -1 })
                .limit(30)
                .toArray();
        }
        next();
    } catch (e) {
        next(e);
    }
});

const requireLogin = (req, res, next) => (req.user ? next() : res.redirect('/login'));

app.get('/', async (req, res) => {
    const problems = await db.problems.find().sort({ _id: 1 }).toArray();
    const notices = await db.notices.find().sort({ _id: -1 }).limit(2).toArray();
    const body = `
${notices.length ? `<div class="card">
  <h1>公告</h1>
  ${notices.map((n) => `<div class="notice">
    <div>${escapeHtml(n.title)}</div>
    <div class="muted">${escapeHtml(n.content)}</div>
  </div>`).join('<hr style="border:0;border-top:1px solid #eef1f4;margin:12px 0">')}
</div>` : ''}
<div class="card">
  <h1>题库</h1>
  <table>
    <tr><th>#</th><th>题目</th><th>通过</th><th>提交</th></tr>
    ${problems.map((p) => `<tr>
      <td class="muted">${p._id}</td>
      <td><a href="/p/${p._id}">${escapeHtml(p.title)}</a></td>
      <td>${p.nAccept || 0}</td>
      <td>${p.nSubmit || 0}</td>
    </tr>`).join('')}
  </table>
</div>`;
    res.send(views.layout('题库', body, req.user));
});

app.get('/p/:pid', async (req, res, next) => {
    const pid = Number(req.params.pid);
    const problem = await db.problems.findOne({ _id: pid });
    if (!problem) return next();
    const body = `
<div class="card">
  <h1>${problem._id}. ${escapeHtml(problem.title)}</h1>
  <div class="muted">时间限制 ${problem.timeLimitMs} ms · 内存限制 ${problem.memoryLimitMb} MB</div>
  <hr style="border:0;border-top:1px solid #eef1f4;margin:14px 0">
  <div>${problem.content}</div>
</div>
<div class="card">
  <h2>提交</h2>
  <form method="post" action="/p/${problem._id}/submit">
    <p><span class="seg">
      <input type="radio" id="lang-py" name="lang" value="py" checked><label for="lang-py">Python 3</label>
      <input type="radio" id="lang-js" name="lang" value="js"><label for="lang-js">JavaScript (Node.js)</label>
    </span></p>
    <p><textarea name="code" placeholder="# 在此粘贴代码"></textarea></p>
    <p><button type="submit">提交</button></p>
  </form>
</div>`;
    res.send(views.layout(problem.title, body, req.user));
});

app.post('/p/:pid/submit', requireLogin, async (req, res, next) => {
    const pid = Number(req.params.pid);
    const problem = await db.problems.findOne({ _id: pid });
    if (!problem) return next();
    const code = String(req.body.code || '');
    const lang = String(req.body.lang || 'py');
    if (!code.trim()) return res.redirect(`/p/${pid}`);

    const { insertedId: rid } = await db.records.insertOne({
        pid, uid: req.user._id, lang, code, status: 'Waiting', score: 0, createdAt: new Date(),
    });
    await db.tasks.insertOne({
        type: 'judge', rid, pid, uid: req.user._id, status: 'pending', createdAt: new Date(),
    });
    await db.problems.updateOne({ _id: pid }, { $inc: { nSubmit: 1 } });
    res.redirect('/status');
});

app.get('/status', async (req, res) => {
    const records = await db.records.find().sort({ _id: -1 }).limit(30).toArray();
    const body = `
<div class="card">
  <h1>评测状态</h1>
  <table>
    <tr><th>#</th><th>题目</th><th>用户</th><th>结果</th><th>时间</th></tr>
    ${records.map((r) => `<tr>
      <td class="muted">${r._id}</td>
      <td>${r.pid}</td>
      <td>${r.uid}</td>
      <td><span class="tag">${escapeHtml(r.status)}</span></td>
      <td class="muted">${new Date(r.createdAt).toISOString().replace('T', ' ').slice(0, 19)}</td>
    </tr>`).join('') || '<tr><td colspan="5" class="muted">还没有提交</td></tr>'}
  </table>
</div>`;
    res.send(views.layout('评测状态', body, req.user));
});

app.get('/login', (req, res) => res.send(views.login()));
app.post('/login', async (req, res) => {
    const uname = String(req.body.uname || '');
    const password = String(req.body.password || '');
    const user = await db.users.findOne({ uname });
    if (!user || hashPassword(password, user.salt) !== user.pass) {
        return res.status(401).send(views.login('用户名或密码不正确'));
    }
    const token = randomToken(16);
    await db.tokens.insertOne({
        _id: token, uid: user._id, tokenType: 0, createAt: new Date(),
        expireAt: new Date(Date.now() + config.sessionDays * 86400 * 1000),
    });
    res.setHeader('Set-Cookie', sessionCookie(token, config.sessionDays * 86400));
    res.redirect('/');
});

app.get('/register', (req, res) => {
    res.send(views.layout('注册', `
<div class="card" style="max-width:380px;margin:60px auto">
  <h1>注册</h1>
  <form method="post" action="/register">
    <p><input type="text" name="uname" placeholder="用户名"></p>
    <p><input type="password" name="password" placeholder="密码"></p>
    <p><button type="submit">注册</button></p>
  </form>
</div>`, null));
});

app.post('/register', async (req, res) => {
    const uname = String(req.body.uname || '').trim();
    const password = String(req.body.password || '');
    if (!/^\w{3,24}$/.test(uname) || password.length < 6) {
        return res.status(400).send(views.login('用户名 3-24 位字母数字，密码至少 6 位'));
    }
    if (await db.users.findOne({ uname })) return res.status(409).send(views.login('用户名已被占用'));
    const salt = randomToken(8);
    const { insertedId } = await db.users.insertOne({
        uname, salt, pass: hashPassword(password, salt), isAdmin: false, isJudge: false, hasProfile: true, regat: new Date(),
    });
    await db.notifications.insertOne({
        uid: insertedId,
        title: '欢迎使用 WaterOJ',
        meta: '可以先在题库里挑一道题试试，提交后这里会显示评测结果。',
        at: new Date(),
        read: false,
    });
    const token = randomToken(16);
    await db.tokens.insertOne({
        _id: token, uid: insertedId, tokenType: 0, createAt: new Date(),
        expireAt: new Date(Date.now() + config.sessionDays * 86400 * 1000),
    });
    res.setHeader('Set-Cookie', sessionCookie(token, config.sessionDays * 86400));
    res.redirect('/');
});

app.post('/logout', (req, res) => {
    res.setHeader('Set-Cookie', 'sid=; Path=/; Max-Age=0');
    res.redirect('/');
});

app.post('/api/notifications/read', requireLogin, async (req, res) => {
    const ids = Array.isArray(req.body && req.body.ids) ? req.body.ids : null;
    const filter = { uid: req.user._id, read: false };
    if (ids && ids.length) filter._id = { $in: ids.map(Number).filter((n) => !Number.isNaN(n)) };
    const result = await db.notifications.updateMany(filter, { $set: { read: true } });
    res.json({ ok: true, updated: result.modifiedCount });
});

app.use('/manage', admin);
app.use('/api/judge', judgeApi);

app.use((req, res) => res.status(404).send(views.layout('404', '<div class="card">页面不存在</div>', req.user)));

app.use((err, req, res, _next) => {
    console.error('[app] %O', err);
    res.status(500).send(views.layout('500', '<div class="card">服务器内部错误</div>', req.user));
});

module.exports = app;
