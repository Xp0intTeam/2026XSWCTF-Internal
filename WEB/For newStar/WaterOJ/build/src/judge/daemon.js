'use strict';
const fs = require('fs');
const fsp = require('fs/promises');
const config = require('../config');
const api = require('./api');
const { syncTestdata } = require('./sync');
const { judge } = require('./run');

async function readJudgeToken() {
    const deadline = Date.now() + 60000;
    for (;;) {
        try {
            const raw = JSON.parse(fs.readFileSync(config.dbFile, 'utf8'));
            const doc = (raw.settings || []).find((s) => s._id === 'judge.token');
            if (doc) return doc.value;
        } catch { /* store not written yet */ }
        if (Date.now() > deadline) throw new Error('judge token not configured');
        await new Promise((r) => setTimeout(r, 250));
    }
}

async function bootstrap() {
    await fsp.mkdir(config.cacheDir, { recursive: true });
    await fsp.mkdir(config.workDir, { recursive: true });
    api.setToken(process.env.JUDGE_TOKEN || await readJudgeToken());
    console.log(`[judge] daemon started cache=${config.cacheDir} oj=${config.judgeUrl}`);
}

async function handleJudge(task) {
    const record = task.record;
    if (!record) return;

    await api.result({ rid: record._id, pid: task.pid, status: 'Compiling' });

    const problem = await api.problem(task.pid);

    let dir;
    try {
        ({ dir } = await syncTestdata(problem));
    } catch (e) {
        console.error(`[judge] sync failed for ${task.pid}: ${e.message}`);
        await api.result({ rid: record._id, pid: task.pid, status: 'SystemError', detail: e.message });
        return;
    }

    try {
        const result = await judge(record, problem, dir);
        await api.result({
            rid: record._id, pid: task.pid, status: result.status, detail: result.detail,
        });
    } catch (e) {
        console.error('[judge] %s', e.stack || e.message);
        await api.result({ rid: record._id, pid: task.pid, status: 'SystemError', detail: e.message });
    }
}

async function handleSync(task) {
    const problem = await api.problem(task.pid);
    const { dir, fetched, cached } = await syncTestdata(problem);
    console.log(`[sync] problem ${task.pid} -> ${dir} (${fetched} fetched, ${cached} cached)`);
}

async function loop() {
    for (;;) {
        try {
            const { task } = await api.claim();
            if (!task) {
                await new Promise((r) => setTimeout(r, config.pollIntervalMs));
                continue;
            }
            try {
                await (task.type === 'sync' ? handleSync(task) : handleJudge(task));
            } catch (e) {
                console.error('[judge] task %s failed: %s', task._id, e.message);
            }
            await api.taskDone(task._id).catch(() => {});
        } catch (e) {
            console.error('[judge] poll failed: %s', e.message);
            await new Promise((r) => setTimeout(r, 2000));
        }
    }
}

bootstrap().then(loop).catch((e) => {
    console.error(e);
    process.exit(1);
});
