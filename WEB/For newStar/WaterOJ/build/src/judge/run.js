'use strict';
const fsp = require('fs/promises');
const path = require('path');
const { spawn } = require('child_process');
const config = require('../config');

const LANGS = {
    py: { file: 'main.py', cmd: () => ['/usr/bin/python3', ['main.py']] },
    js: { file: 'main.js', cmd: () => [process.execPath, ['main.js']] },
};

function killGroup(child) {
    try {
        process.kill(-child.pid, 'SIGKILL');
    } catch { /* group already gone */ }
}

function runProcess(cmd, args, opts = {}) {
    return new Promise((resolve) => {
        const child = spawn(cmd, args, { ...opts, detached: true, stdio: ['pipe', 'pipe', 'pipe'] });
        let stdout = '';
        let stderr = '';
        let killed = false;
        let grace = null;
        const timer = opts.timeoutMs
            ? setTimeout(() => { killed = true; killGroup(child); }, opts.timeoutMs)
            : null;
        const finish = (res) => {
            clearTimeout(timer);
            clearTimeout(grace);
            resolve(res);
        };

        child.stdout.on('data', (d) => { if (stdout.length < 1 << 20) stdout += d; });
        child.stderr.on('data', (d) => { if (stderr.length < 1 << 16) stderr += d; });
        child.on('error', (e) => finish({ code: -1, stdout, stderr: String(e), killed: false }));
        child.on('exit', (code) => {
            killGroup(child);
            // a process that left the group (setsid) can still hold the pipes open; don't wait on it forever
            grace = setTimeout(() => {
                child.stdout.destroy();
                child.stderr.destroy();
                finish({ code, stdout, stderr, killed });
            }, 1000);
        });
        child.on('close', (code) => finish({ code, stdout, stderr, killed }));
        if (opts.stdin !== undefined) child.stdin.end(opts.stdin);
        else child.stdin.end();
    });
}

async function runSubmission(record, dir, input, timeLimitMs) {
    const lang = LANGS[record.lang];
    if (!lang) return { status: 'SystemError', detail: `unsupported language ${record.lang}` };

    const [cmd, args] = lang.cmd();
    const res = await runProcess(cmd, args, {
        cwd: dir,
        uid: config.sandboxUid,
        gid: config.sandboxGid,
        env: { PATH: '/usr/bin:/bin', HOME: dir },
        timeoutMs: timeLimitMs,
        stdin: input,
    });

    if (res.killed) return { status: 'TimeLimitExceeded' };
    if (res.code !== 0) return { status: 'RuntimeError', detail: res.stderr.slice(0, 4000) };
    return { status: 'ok', out: res.stdout };
}

async function judge(record, problem, testdataDir) {
    const lang = LANGS[record.lang];
    if (!lang) return { status: 'SystemError', detail: `unsupported language ${record.lang}` };

    const dir = await fsp.mkdtemp(path.join(config.workDir, 'run-'));
    try {
        await fsp.writeFile(path.join(dir, lang.file), record.code);
        await fsp.chmod(dir, 0o755);

        const cases = (problem.data || [])
            .filter((d) => d.name.endsWith('.in'))
            .map((d) => [d.name.slice(0, -3), d.name]);

        if (!cases.length) return { status: 'SystemError', detail: 'no testdata available' };

        for (const [base] of cases) {
            const inFile = path.join(testdataDir, `${base}.in`);
            const outFile = path.join(testdataDir, `${base}.out`);
            let input;
            let expected;
            try {
                [input, expected] = await Promise.all([
                    fsp.readFile(inFile),
                    fsp.readFile(outFile, 'utf8'),
                ]);
            } catch (e) {
                return { status: 'SystemError', detail: `testdata ${base} unreadable: ${e.code || e.message}` };
            }

            const res = await runSubmission(record, dir, input, problem.timeLimitMs);
            if (res.status !== 'ok') return { status: res.status, detail: res.detail };
            if (res.out.trim() !== expected.trim()) return { status: 'WrongAnswer' };
        }
        return { status: 'Accepted' };
    } finally {
        fsp.rm(dir, { recursive: true, force: true }).catch(() => {});
    }
}

module.exports = { judge };
