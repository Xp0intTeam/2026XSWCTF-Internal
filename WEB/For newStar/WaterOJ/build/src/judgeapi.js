'use strict';
const express = require('express');
const db = require('./db');
const store = require('./store');
const ws = require('./ws');
const { digest } = require('./util');

const router = express.Router();

let judgeToken = null;

async function loadToken() {
    const doc = await db.settings.findOne({ _id: 'judge.token' });
    judgeToken = doc ? doc.value : null;
}

function sign(pid, name) {
    return digest(String(pid), name, judgeToken || '');
}

router.use(async (req, res, next) => {
    if (judgeToken === null) await loadToken();
    const header = req.headers.authorization || '';
    const token = header.startsWith('Bearer ') ? header.slice(7) : '';
    if (!judgeToken || token !== judgeToken) {
        return res.status(403).json({ error: 'judge credentials required' });
    }
    return next();
});

router.post('/claim', async (req, res) => {
    const task = await db.tasks.findOneAndUpdate(
        { status: 'pending' },
        { $set: { status: 'running', startedAt: new Date() } },
        { returnDocument: 'after' },
    );
    if (!task) return res.json({ task: null });

    if (task.type === 'judge') {
        const record = await db.records.findOne({ _id: task.rid });
        if (record) task.record = record;
    }
    res.json({ task });
});

router.post('/result', async (req, res) => {
    const { rid, status, detail } = req.body || {};
    if (!rid) return res.status(400).json({ error: 'rid required' });
    const record = await db.records.findOne({ _id: Number(rid) });
    await db.records.updateOne(
        { _id: Number(rid) },
        { $set: { status: String(status || 'SystemError'), ...(detail ? { detail: String(detail).slice(0, 4000) } : {}) } },
    );
    if (status === 'Accepted' && record) {
        await db.problems.updateOne({ _id: record.pid }, { $inc: { nAccept: 1 } });
    }
    if (record) {
        const note = {
            uid: record.uid,
            title: `题目 ${record.pid} 的提交 #${record._id}`,
            meta: String(status || 'SystemError'),
            at: new Date(),
            read: false,
        };
        const { insertedId } = await db.notifications.insertOne(note);
        ws.publish(`inbox:${record.uid}`, {
            kind: 'record',
            id: insertedId,
            rid: record._id,
            pid: record.pid,
            status: String(status || 'SystemError'),
        });
    }
    res.json({ ok: true });
});

router.post('/task-done', async (req, res) => {
    await db.tasks.updateOne({ _id: Number(req.body.id) }, { $set: { status: 'done', finishedAt: new Date() } });
    res.json({ ok: true });
});

router.get('/problem/:pid', async (req, res) => {
    const pid = Number(req.params.pid);
    const problem = await db.problems.findOne({ _id: pid });
    if (!problem) return res.status(404).json({ error: 'no such problem' });
    res.json({
        pid,
        title: problem.title,
        timeLimitMs: problem.timeLimitMs,
        memoryLimitMb: problem.memoryLimitMb,
        data: (problem.data || []).map((d) => ({ name: d.name, size: d.size, etag: d.etag })),
    });
});

router.post('/files', async (req, res) => {
    const pid = Number(req.body.pid);
    const names = Array.isArray(req.body.files) ? req.body.files : [];
    const problem = await db.problems.findOne({ _id: pid });
    if (!problem) return res.json({ links: null });

    const links = {};
    for (const name of names) {
        links[name] = `/api/judge/dl?pid=${pid}&name=${encodeURIComponent(name)}&sig=${sign(pid, name)}`;
    }
    res.json({ links });
});

router.get('/dl', async (req, res) => {
    const pid = Number(req.query.pid);
    const name = String(req.query.name ?? '');
    if (req.query.sig !== sign(pid, name)) return res.status(403).end();
    const stream = await store.get(`problem/${pid}/testdata/${name}`);
    if (!stream) return res.status(404).end();
    res.setHeader('Content-Type', 'application/octet-stream');
    stream.pipe(res);
});

module.exports = router;
