'use strict';
const fs = require('fs');
const { pipeline } = require('stream/promises');
const config = require('../config');

let token = null;
const setToken = (v) => { token = v; };

async function call(method, path, body) {
    const res = await fetch(`${config.judgeUrl}${path}`, {
        method,
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: body ? JSON.stringify(body) : undefined,
    });
    if (!res.ok) throw new Error(`${method} ${path} -> ${res.status}`);
    return res.json();
}

module.exports = {
    setToken,
    claim: () => call('POST', '/api/judge/claim'),
    problem: (pid) => call('GET', `/api/judge/problem/${pid}`),
    files: (pid, names) => call('POST', '/api/judge/files', { pid, files: names }),
    result: (payload) => call('POST', '/api/judge/result', payload),
    taskDone: (id) => call('POST', '/api/judge/task-done', { id }),
    async download(url, target) {
        const res = await fetch(`${config.judgeUrl}${url}`, { headers: { Authorization: `Bearer ${token}` } });
        if (!res.ok) throw new Error(`download ${url} -> ${res.status}`);
        await pipeline(res.body, fs.createWriteStream(target));
    },
};
